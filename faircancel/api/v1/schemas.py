"""Pydantic schemas for API request/response validation."""

from __future__ import annotations

import uuid
from datetime import datetime
from pydantic import BaseModel, EmailStr, Field


# --- Cancel endpoint ---

class CancelRequest(BaseModel):
    """POST /api/v1/cancel request body."""
    model_config = {"extra": "forbid"}

    subscription_id: str = Field(..., min_length=1, max_length=255, pattern=r"^[a-zA-Z0-9_:.\-]+$", description="Processor subscription ID (e.g., sub_1MowQV)")
    user_id: str = Field(..., min_length=1, max_length=255, pattern=r"^[a-zA-Z0-9_:@.\-]+$", description="Your internal user ID")
    processor: str = Field(default="stripe", description="Payment processor: stripe, paypal, adyen, recurly")
    reason: str | None = Field(default=None, max_length=1000, description="Cancellation reason")
    user_email: EmailStr | None = Field(default=None, description="User email for confirmation")

    # Compliance context (optional — enriches compliance scoring)
    clicks_to_cancel: int = Field(default=1, ge=1, le=100)
    time_to_cancel_seconds: int | None = Field(default=None, ge=0, le=3600)
    source: str = Field(default="api", pattern=r"^(api|widget|webhook)$", description="Source: api / widget / webhook")


class ComplianceCheckResult(BaseModel):
    """Individual compliance rule result."""
    rule_id: str
    name: str
    jurisdiction: str
    passed: bool
    message: str
    severity: str


class RefundInfo(BaseModel):
    refund_type: str = Field(..., pattern=r"^(full|prorated|none|cancel_at_period_end)$")
    amount: float = Field(..., ge=0)
    currency: str = Field(..., min_length=3, max_length=3, pattern=r"^[A-Z]{3}$")
    effective_date: str | None = None
    note: str = Field("", max_length=500)


class CancelResponse(BaseModel):
    """POST /api/v1/cancel response."""
    cancellation_id: str
    status: str
    compliance_score: int
    compliance_passed: bool
    compliance_checks: dict[str, ComplianceCheckResult]
    refund: RefundInfo | None = None
    audit_hash: str
    message: str


# --- Audit endpoint ---

class AuditEntryResponse(BaseModel):
    index: int
    timestamp: float
    event_type: str
    data: dict
    hash: str
    prev_hash: str


class AuditTrailResponse(BaseModel):
    """GET /api/v1/audit/{cancellation_id} response."""
    cancellation_id: str
    chain_integrity: str
    entries_count: int
    entries: list[AuditEntryResponse]


# --- Health ---

class HealthResponse(BaseModel):
    status: str
    version: str
    environment: str
    processors: list[str]
    compliance_rules: int


# --- Processor Health ---

class ProcessorHealthResponse(BaseModel):
    processor: str
    status: str  # healthy, degraded, down
    avg_response_ms: float
    success_rate: float
    total_calls: int
    total_failures: int
    circuit_open: bool


class ProcessorHealthListResponse(BaseModel):
    processors: list[ProcessorHealthResponse]


# --- Dashboard ---

class DashboardStatsResponse(BaseModel):
    total_cancellations: int
    cancellations_today: int
    compliance_score: int
    avg_processing_ms: int
    fine_risk: str
    compliance_failures: int


class CancellationListItem(BaseModel):
    cancellation_id: str
    user_id: str | None = None
    user_email: str | None = None
    processor: str
    reason: str | None = None
    status: str
    compliance_score: int | None = None
    refund_amount: float = 0
    refund_currency: str | None = None
    processing_time_ms: int | None = None
    requested_at: str | None = None


class CancellationListResponse(BaseModel):
    cancellations: list[CancellationListItem]
    total: int
    page: int
    limit: int


class ComplianceRuleInfo(BaseModel):
    rule_id: str
    name: str
    jurisdiction: str
    passed: bool
    message: str
    severity: str


class ComplianceOverviewResponse(BaseModel):
    tier: str
    jurisdictions: list[str]
    applicable_rules: list[str]
    total_rules: int
    baseline_score: int
    rules: list[ComplianceRuleInfo]


# --- Webhooks ---

class WebhookResponse(BaseModel):
    received: bool = True


class AdyenWebhookResponse(BaseModel):
    notificationResponse: str = "[accepted]"
