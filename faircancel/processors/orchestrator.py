"""Processor orchestration layer.

Wraps processor calls with:
- Retry with exponential backoff (network/transient errors only)
- Per-processor timeout enforcement
- Circuit breaker (avoid hammering a down processor)
- Structured logging for observability
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import Any

from faircancel.processors.base import ProcessorAdapter, CancelResult, RefundResult
from faircancel.processors.registry import ProcessorRegistry

logger = logging.getLogger("faircancel.processors.orchestrator")

# Per-processor timeout defaults (seconds)
PROCESSOR_TIMEOUTS = {
    "stripe": 10,
    "paypal": 35,   # PayPal is slow (500-2000ms, sometimes more)
    "adyen": 20,
    "recurly": 15,
}

MAX_RETRIES = 3
RETRY_BASE_DELAY = 0.5  # seconds
RETRY_MAX_DELAY = 8.0

# Circuit breaker thresholds
CB_FAILURE_THRESHOLD = 5   # failures before opening circuit
CB_RECOVERY_TIMEOUT = 60   # seconds before half-open retry


@dataclass
class CircuitState:
    """Per-processor circuit breaker state."""
    failures: int = 0
    last_failure_time: float = 0
    is_open: bool = False

    def record_failure(self) -> None:
        self.failures += 1
        self.last_failure_time = time.monotonic()
        if self.failures >= CB_FAILURE_THRESHOLD:
            self.is_open = True
            logger.warning(f"Circuit breaker OPEN after {self.failures} failures")

    def record_success(self) -> None:
        self.failures = 0
        self.is_open = False

    def should_allow(self) -> bool:
        if not self.is_open:
            return True
        # Half-open: allow one request after recovery timeout
        elapsed = time.monotonic() - self.last_failure_time
        if elapsed >= CB_RECOVERY_TIMEOUT:
            logger.info("Circuit breaker half-open, allowing probe request")
            return True
        return False


@dataclass
class ProcessorHealth:
    """Health snapshot for a processor."""
    processor: str
    status: str  # "healthy", "degraded", "down"
    avg_response_ms: float = 0
    success_rate: float = 1.0
    total_calls: int = 0
    total_failures: int = 0
    circuit_open: bool = False


class ProcessorOrchestrator:
    """Orchestrates processor calls with reliability patterns."""

    def __init__(self) -> None:
        self._circuits: dict[str, CircuitState] = {}
        self._call_times: dict[str, list[float]] = {}  # last N response times
        self._call_counts: dict[str, int] = {}
        self._failure_counts: dict[str, int] = {}

    def _circuit(self, processor: str) -> CircuitState:
        if processor not in self._circuits:
            self._circuits[processor] = CircuitState()
        return self._circuits[processor]

    def _record_timing(self, processor: str, duration_ms: float) -> None:
        if processor not in self._call_times:
            self._call_times[processor] = []
        times = self._call_times[processor]
        times.append(duration_ms)
        # Keep last 100 measurements
        if len(times) > 100:
            self._call_times[processor] = times[-100:]

    def _record_call(self, processor: str, success: bool) -> None:
        self._call_counts[processor] = self._call_counts.get(processor, 0) + 1
        if not success:
            self._failure_counts[processor] = self._failure_counts.get(processor, 0) + 1

    async def cancel_subscription(
        self,
        processor: str,
        subscription_id: str,
        cancel_at_period_end: bool = True,
    ) -> CancelResult:
        """Cancel with retry + circuit breaker."""
        circuit = self._circuit(processor)

        if not circuit.should_allow():
            return CancelResult(
                success=False,
                processor=processor,
                subscription_id=subscription_id,
                error=f"Circuit breaker open for {processor}. Retry after {CB_RECOVERY_TIMEOUT}s.",
            )

        adapter = ProcessorRegistry.get(processor)
        timeout = PROCESSOR_TIMEOUTS.get(processor, 15)

        for attempt in range(1, MAX_RETRIES + 1):
            start = time.monotonic()
            try:
                result = await asyncio.wait_for(
                    adapter.cancel_subscription(subscription_id, cancel_at_period_end),
                    timeout=timeout,
                )
                duration_ms = (time.monotonic() - start) * 1000
                self._record_timing(processor, duration_ms)
                self._record_call(processor, result.success)

                if result.success:
                    circuit.record_success()
                    logger.info(
                        f"Cancel OK: {processor}/{subscription_id} "
                        f"({duration_ms:.0f}ms, attempt {attempt})"
                    )
                    return result

                # Non-retryable failure (e.g., invalid ID, auth error)
                if _is_permanent_error(result.error):
                    circuit.record_success()  # processor responded, not a circuit issue
                    return result

                # Retryable failure
                logger.warning(
                    f"Cancel attempt {attempt}/{MAX_RETRIES} failed for "
                    f"{processor}/{subscription_id}: {result.error}"
                )

            except asyncio.TimeoutError:
                duration_ms = (time.monotonic() - start) * 1000
                self._record_timing(processor, duration_ms)
                self._record_call(processor, False)
                logger.warning(
                    f"Cancel timeout ({timeout}s) for {processor}/{subscription_id} "
                    f"(attempt {attempt}/{MAX_RETRIES})"
                )
                result = CancelResult(
                    success=False,
                    processor=processor,
                    subscription_id=subscription_id,
                    error=f"Timeout after {timeout}s",
                )

            except Exception as e:
                duration_ms = (time.monotonic() - start) * 1000
                self._record_timing(processor, duration_ms)
                self._record_call(processor, False)
                logger.error(f"Cancel error for {processor}/{subscription_id}: {e}")
                result = CancelResult(
                    success=False,
                    processor=processor,
                    subscription_id=subscription_id,
                    error=str(e),
                )

            # Exponential backoff before retry
            if attempt < MAX_RETRIES:
                delay = min(RETRY_BASE_DELAY * (2 ** (attempt - 1)), RETRY_MAX_DELAY)
                await asyncio.sleep(delay)

        # All retries exhausted
        circuit.record_failure()
        return result

    async def refund(
        self,
        processor: str,
        subscription_id: str,
        amount: float | None = None,
        currency: str = "USD",
    ) -> RefundResult:
        """Refund with retry + circuit breaker."""
        circuit = self._circuit(processor)

        if not circuit.should_allow():
            return RefundResult(
                success=False,
                processor=processor,
                error=f"Circuit breaker open for {processor}. Retry after {CB_RECOVERY_TIMEOUT}s.",
            )

        adapter = ProcessorRegistry.get(processor)
        timeout = PROCESSOR_TIMEOUTS.get(processor, 15)

        for attempt in range(1, MAX_RETRIES + 1):
            start = time.monotonic()
            try:
                result = await asyncio.wait_for(
                    adapter.refund(subscription_id, amount, currency),
                    timeout=timeout,
                )
                duration_ms = (time.monotonic() - start) * 1000
                self._record_timing(processor, duration_ms)
                self._record_call(processor, result.success)

                if result.success:
                    circuit.record_success()
                    logger.info(
                        f"Refund OK: {processor}/{subscription_id} "
                        f"({duration_ms:.0f}ms, attempt {attempt})"
                    )
                    return result

                if _is_permanent_error(result.error):
                    circuit.record_success()
                    return result

                logger.warning(
                    f"Refund attempt {attempt}/{MAX_RETRIES} failed for "
                    f"{processor}/{subscription_id}: {result.error}"
                )

            except asyncio.TimeoutError:
                duration_ms = (time.monotonic() - start) * 1000
                self._record_timing(processor, duration_ms)
                self._record_call(processor, False)
                logger.warning(
                    f"Refund timeout ({timeout}s) for {processor}/{subscription_id} "
                    f"(attempt {attempt}/{MAX_RETRIES})"
                )
                result = RefundResult(
                    success=False,
                    processor=processor,
                    error=f"Timeout after {timeout}s",
                )

            except Exception as e:
                duration_ms = (time.monotonic() - start) * 1000
                self._record_timing(processor, duration_ms)
                self._record_call(processor, False)
                logger.error(f"Refund error for {processor}/{subscription_id}: {e}")
                result = RefundResult(
                    success=False,
                    processor=processor,
                    error=str(e),
                )

            if attempt < MAX_RETRIES:
                delay = min(RETRY_BASE_DELAY * (2 ** (attempt - 1)), RETRY_MAX_DELAY)
                await asyncio.sleep(delay)

        circuit.record_failure()
        return result

    def get_health(self, processor: str) -> ProcessorHealth:
        """Get health status for a processor."""
        total = self._call_counts.get(processor, 0)
        failures = self._failure_counts.get(processor, 0)
        success_rate = (total - failures) / total if total > 0 else 1.0

        times = self._call_times.get(processor, [])
        avg_ms = sum(times) / len(times) if times else 0

        circuit = self._circuit(processor)

        if circuit.is_open:
            status = "down"
        elif success_rate < 0.9:
            status = "degraded"
        else:
            status = "healthy"

        return ProcessorHealth(
            processor=processor,
            status=status,
            avg_response_ms=round(avg_ms, 1),
            success_rate=round(success_rate, 3),
            total_calls=total,
            total_failures=failures,
            circuit_open=circuit.is_open,
        )

    def get_all_health(self) -> list[ProcessorHealth]:
        """Get health for all supported processors."""
        return [self.get_health(p) for p in ProcessorRegistry.supported()]


def _is_permanent_error(error: str | None) -> bool:
    """Check if an error is non-retryable."""
    if not error:
        return False
    permanent_patterns = [
        "not found",
        "invalid",
        "unauthorized",
        "forbidden",
        "legacy paypal subscriber",
        "cannot be cancelled",
        "no such",
    ]
    error_lower = error.lower()
    return any(p in error_lower for p in permanent_patterns)


# Singleton orchestrator instance
orchestrator = ProcessorOrchestrator()
