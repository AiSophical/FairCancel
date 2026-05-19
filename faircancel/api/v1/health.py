"""Health check and processor monitoring endpoints."""

from fastapi import APIRouter

from faircancel import __version__
from faircancel.config import get_settings
from faircancel.processors import ProcessorRegistry
from faircancel.processors.orchestrator import orchestrator
from faircancel.compliance.rules import ALL_RULES
from faircancel.api.v1.schemas import (
    HealthResponse,
    ProcessorHealthResponse,
    ProcessorHealthListResponse,
)

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health():
    return HealthResponse(
        status="ok",
        version=__version__,
        environment=get_settings().environment,
        processors=ProcessorRegistry.supported(),
        compliance_rules=len(ALL_RULES),
    )


@router.get("/health/processors", response_model=ProcessorHealthListResponse)
async def processor_health():
    """Per-processor health: response times, success rates, circuit breaker status."""
    health_list = orchestrator.get_all_health()
    return ProcessorHealthListResponse(
        processors=[
            ProcessorHealthResponse(
                processor=h.processor,
                status=h.status,
                avg_response_ms=h.avg_response_ms,
                success_rate=h.success_rate,
                total_calls=h.total_calls,
                total_failures=h.total_failures,
                circuit_open=h.circuit_open,
            )
            for h in health_list
        ]
    )


@router.get("/health/processors/{processor_name}", response_model=ProcessorHealthResponse)
async def single_processor_health(processor_name: str):
    """Health status for a single processor."""
    h = orchestrator.get_health(processor_name)
    return ProcessorHealthResponse(
        processor=h.processor,
        status=h.status,
        avg_response_ms=h.avg_response_ms,
        success_rate=h.success_rate,
        total_calls=h.total_calls,
        total_failures=h.total_failures,
        circuit_open=h.circuit_open,
    )
