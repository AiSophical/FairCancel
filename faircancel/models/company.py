"""Company model — FairCancel's paying customers (SaaS companies)."""

import uuid
import secrets
from datetime import datetime, timezone

from sqlalchemy import String, DateTime, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB

from faircancel.database import Base


def _generate_api_key() -> str:
    return f"sg_live_{secrets.token_urlsafe(32)}"


class Company(Base):
    __tablename__ = "companies"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), default="")
    api_key: Mapped[str] = mapped_column(
        String(64), unique=True, index=True, default=_generate_api_key
    )
    stripe_connected: Mapped[bool] = mapped_column(Boolean, default=False)
    webhook_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    tier: Mapped[str] = mapped_column(String(20), default="starter")  # starter/growth/scale/enterprise
    jurisdiction: Mapped[str] = mapped_column(String(10), default="US")  # primary jurisdiction
    jurisdictions: Mapped[dict | None] = mapped_column(JSONB, nullable=True)  # list of jurisdiction IDs
    processor: Mapped[str] = mapped_column(String(20), default="stripe")  # primary processor

    # FairCancel's own Stripe billing
    stripe_customer_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    stripe_subscription_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    trial_ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    billing_status: Mapped[str] = mapped_column(String(20), default="trialing")  # trialing/active/past_due/canceled

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    onboarding_complete: Mapped[bool] = mapped_column(Boolean, default=False)
    notification_settings: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    cancellations: Mapped[list["CancellationRequest"]] = relationship(back_populates="company")
