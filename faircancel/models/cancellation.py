"""Cancellation request model — core entity in FairCancel."""

import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import String, DateTime, Integer, Numeric, ForeignKey, Enum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB

from faircancel.database import Base


class CancellationStatus(str, enum.Enum):
    PENDING = "pending"
    COMPLIANCE_CHECK = "compliance_check"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    REFUND_PENDING = "refund_pending"


class CancellationRequest(Base):
    __tablename__ = "cancellation_requests"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    company_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("companies.id"), index=True
    )

    # Identifiers
    cancellation_id: Mapped[str] = mapped_column(String(40), unique=True, index=True)

    # Subscription reference
    subscription_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("subscriptions.id"), nullable=True
    )
    processor: Mapped[str] = mapped_column(String(20))  # stripe/paypal/adyen/recurly
    processor_subscription_id: Mapped[str] = mapped_column(String(255))
    user_id: Mapped[str] = mapped_column(String(255), index=True)
    user_email: Mapped[str | None] = mapped_column(String(255), nullable=True)

    # Cancellation metadata
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source: Mapped[str] = mapped_column(String(20), default="api")  # api/widget/webhook

    # Flow metrics (for compliance checking)
    clicks_to_cancel: Mapped[int] = mapped_column(Integer, default=1)
    time_to_cancel_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Compliance
    compliance_checks: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    compliance_score: Mapped[int | None] = mapped_column(Integer, nullable=True)  # 0-100
    compliance_issues: Mapped[list | None] = mapped_column(JSONB, nullable=True)

    # Refund
    refund_amount: Mapped[float | None] = mapped_column(Numeric(10, 2), nullable=True)
    refund_currency: Mapped[str] = mapped_column(String(3), default="USD")
    refund_type: Mapped[str | None] = mapped_column(String(20), nullable=True)  # full/prorated/none

    # Status
    status: Mapped[CancellationStatus] = mapped_column(
        Enum(CancellationStatus), default=CancellationStatus.PENDING
    )
    processor_response: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    error_message: Mapped[str | None] = mapped_column(String(500), nullable=True)

    # Audit
    audit_chain_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)

    # Timestamps
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    processing_time_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Relationships
    company: Mapped["Company"] = relationship(back_populates="cancellations")
