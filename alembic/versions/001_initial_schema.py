"""Initial schema — companies, subscriptions, cancellation_requests, audit_entries.

Revision ID: 001
Revises: None
Create Date: 2026-04-02
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Companies (FairCancel's customers)
    op.create_table(
        "companies",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False, server_default=""),
        sa.Column("api_key", sa.String(64), nullable=False),
        sa.Column("stripe_connected", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("webhook_url", sa.String(512)),
        sa.Column("tier", sa.String(20), nullable=False, server_default="starter"),
        sa.Column("jurisdiction", sa.String(10), nullable=False, server_default="US"),
        sa.Column("jurisdictions", postgresql.JSONB()),
        sa.Column("processor", sa.String(20), nullable=False, server_default="stripe"),
        sa.Column("stripe_customer_id", sa.String(64)),
        sa.Column("stripe_subscription_id", sa.String(64)),
        sa.Column("trial_ends_at", sa.DateTime(timezone=True)),
        sa.Column("billing_status", sa.String(20), nullable=False, server_default="trialing"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("onboarding_complete", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("notification_settings", postgresql.JSONB()),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_companies_email", "companies", ["email"], unique=True)
    op.create_index("ix_companies_api_key", "companies", ["api_key"], unique=True)

    # Subscriptions
    op.create_table(
        "subscriptions",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("processor", sa.String(20), nullable=False),
        sa.Column("processor_subscription_id", sa.String(255), nullable=False),
        sa.Column("processor_customer_id", sa.String(255)),
        sa.Column("user_id", sa.String(255), nullable=False),
        sa.Column("user_email", sa.String(255)),
        sa.Column("amount", sa.Numeric(10, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="USD"),
        sa.Column("billing_cycle", sa.String(20), nullable=False),
        sa.Column("period_start", sa.DateTime(timezone=True)),
        sa.Column("period_end", sa.DateTime(timezone=True)),
        sa.Column("trial_active", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("canceled_at", sa.DateTime(timezone=True)),
        sa.Column("extra_data", postgresql.JSONB()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
    )
    op.create_index("ix_subscriptions_company_id", "subscriptions", ["company_id"])
    op.create_index("ix_subscriptions_processor_sub_id", "subscriptions", ["processor_subscription_id"])

    # Cancellation status enum (raw SQL with IF NOT EXISTS for robustness)
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE cancellationstatus AS ENUM (
                'pending', 'compliance_check', 'processing',
                'completed', 'failed', 'refund_pending'
            );
        EXCEPTION
            WHEN duplicate_object THEN null;
        END $$;
    """)

    # Cancellation Requests
    cancellation_status = postgresql.ENUM(
        "pending", "compliance_check", "processing", "completed", "failed", "refund_pending",
        name="cancellationstatus",
        create_type=False,
    )
    op.create_table(
        "cancellation_requests",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("cancellation_id", sa.String(40), nullable=False),
        sa.Column("subscription_id", sa.UUID()),
        sa.Column("processor", sa.String(20), nullable=False),
        sa.Column("processor_subscription_id", sa.String(255), nullable=False),
        sa.Column("user_id", sa.String(255), nullable=False),
        sa.Column("user_email", sa.String(255)),
        sa.Column("reason", sa.String(255)),
        sa.Column("source", sa.String(20), nullable=False, server_default="api"),
        sa.Column("clicks_to_cancel", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("time_to_cancel_seconds", sa.Integer()),
        sa.Column("compliance_checks", postgresql.JSONB()),
        sa.Column("compliance_score", sa.Integer()),
        sa.Column("compliance_issues", postgresql.JSONB()),
        sa.Column("refund_amount", sa.Numeric(10, 2)),
        sa.Column("refund_currency", sa.String(3), nullable=False, server_default="USD"),
        sa.Column("refund_type", sa.String(20)),
        sa.Column("status", cancellation_status, nullable=False),
        sa.Column("processor_response", postgresql.JSONB()),
        sa.Column("error_message", sa.String(500)),
        sa.Column("audit_chain_hash", sa.String(64)),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("processing_time_ms", sa.Integer()),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
        sa.ForeignKeyConstraint(["subscription_id"], ["subscriptions.id"]),
    )
    op.create_index("ix_cancellations_company_id", "cancellation_requests", ["company_id"])
    op.create_index("ix_cancellations_cancellation_id", "cancellation_requests", ["cancellation_id"], unique=True)

    # Audit Entries (tamper-evident chain)
    op.create_table(
        "audit_entries",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("company_id", sa.UUID(), nullable=False),
        sa.Column("cancellation_id", sa.String(40), nullable=False),
        sa.Column("chain_index", sa.Integer(), nullable=False),
        sa.Column("chain_hash", sa.String(64), nullable=False),
        sa.Column("prev_hash", sa.String(64), nullable=False),
        sa.Column("event_type", sa.String(50), nullable=False),
        sa.Column("event_data", postgresql.JSONB(), nullable=False),
        sa.Column("timestamp", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["company_id"], ["companies.id"]),
    )
    op.create_index("ix_audit_cancellation_id", "audit_entries", ["cancellation_id"])
    op.create_index("ix_audit_company_id", "audit_entries", ["company_id"])
    op.create_index("ix_audit_chain", "audit_entries", ["cancellation_id", "chain_index"], unique=True)


def downgrade() -> None:
    op.drop_table("audit_entries")
    op.drop_table("cancellation_requests")
    op.drop_table("subscriptions")
    op.drop_table("companies")
    postgresql.ENUM(name="cancellationstatus").drop(op.get_bind(), checkfirst=True)
