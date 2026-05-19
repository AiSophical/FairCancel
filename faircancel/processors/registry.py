"""Processor registry — maps processor names to adapter instances."""

from __future__ import annotations

from faircancel.processors.base import ProcessorAdapter
from faircancel.processors.stripe_adapter import StripeAdapter
from faircancel.processors.paypal_adapter import PayPalAdapter
from faircancel.processors.adyen_adapter import AdyenAdapter
from faircancel.processors.recurly_adapter import RecurlyAdapter

SUPPORTED_PROCESSORS = ["stripe", "paypal", "adyen", "recurly"]


class ProcessorRegistry:
    """Registry of available payment processor adapters."""

    _adapters: dict[str, ProcessorAdapter] = {}

    @classmethod
    def get(cls, processor: str) -> ProcessorAdapter:
        if processor not in cls._adapters:
            cls._adapters[processor] = cls._create(processor)
        return cls._adapters[processor]

    @classmethod
    def _create(cls, processor: str) -> ProcessorAdapter:
        match processor:
            case "stripe":
                return StripeAdapter()
            case "paypal":
                return PayPalAdapter()
            case "adyen":
                return AdyenAdapter()
            case "recurly":
                return RecurlyAdapter()
            case _:
                raise ValueError(
                    f"Unsupported processor: {processor}. "
                    f"Supported: {', '.join(SUPPORTED_PROCESSORS)}"
                )

    @classmethod
    def supported(cls) -> list[str]:
        return list(SUPPORTED_PROCESSORS)

    @classmethod
    def reset(cls) -> None:
        """Clear cached adapters (useful for testing)."""
        cls._adapters.clear()
