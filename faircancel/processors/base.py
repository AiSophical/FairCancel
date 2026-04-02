"""Base adapter interface for payment processors."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class CancelResult:
    """Result of a subscription cancellation."""
    success: bool
    processor: str
    subscription_id: str
    effective_date: str | None = None
    canceled_immediately: bool = False
    raw_response: dict = field(default_factory=dict)
    error: str | None = None


@dataclass
class RefundResult:
    """Result of a refund operation."""
    success: bool
    processor: str
    refund_id: str | None = None
    amount: float = 0.0
    currency: str = "USD"
    raw_response: dict = field(default_factory=dict)
    error: str | None = None


class ProcessorAdapter(ABC):
    """Abstract base for payment processor adapters."""

    processor_name: str = "unknown"

    @abstractmethod
    async def cancel_subscription(
        self, subscription_id: str, cancel_at_period_end: bool = True
    ) -> CancelResult:
        """Cancel a subscription."""

    @abstractmethod
    async def refund(
        self, subscription_id: str, amount: float | None = None, currency: str = "USD"
    ) -> RefundResult:
        """Issue a refund for a subscription."""

    @abstractmethod
    async def get_subscription(self, subscription_id: str) -> dict[str, Any]:
        """Retrieve subscription details."""

    @abstractmethod
    async def verify_webhook(self, payload: bytes, signature: str) -> dict | None:
        """Verify and parse a webhook payload. Returns parsed event or None."""
