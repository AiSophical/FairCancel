"""Dashboard data endpoints — stats, cancellations list, compliance overview."""

from __future__ import annotations

from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from faircancel.api.v1.deps import get_current_company
from faircancel.api.v1.schemas import (
    DashboardStatsResponse, CancellationListResponse, CancellationListItem,
    ComplianceOverviewResponse, ComplianceRuleInfo,
)
from faircancel.database import get_db
from faircancel.models.company import Company
from faircancel.models.cancellation import CancellationRequest, CancellationStatus
from faircancel.compliance import ComplianceEngine

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/stats", response_model=DashboardStatsResponse)
async def get_stats(
    company: Company = Depends(get_current_company),
    db: AsyncSession = Depends(get_db),
):
    """Dashboard overview stats."""
    now = datetime.now(timezone.utc)
    thirty_days_ago = now - timedelta(days=30)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    base = select(CancellationRequest).where(CancellationRequest.company_id == company.id)

    total_30d = await db.scalar(
        select(func.count()).select_from(base.where(
            CancellationRequest.requested_at >= thirty_days_ago
        ).subquery())
    ) or 0

    today_count = await db.scalar(
        select(func.count()).select_from(base.where(
            CancellationRequest.requested_at >= today_start
        ).subquery())
    ) or 0

    avg_score = await db.scalar(
        select(func.avg(CancellationRequest.compliance_score)).where(
            CancellationRequest.company_id == company.id,
            CancellationRequest.requested_at >= thirty_days_ago,
        )
    ) or 100

    avg_time = await db.scalar(
        select(func.avg(CancellationRequest.processing_time_ms)).where(
            CancellationRequest.company_id == company.id,
            CancellationRequest.requested_at >= thirty_days_ago,
        )
    ) or 0

    failed = await db.scalar(
        select(func.count()).select_from(base.where(
            CancellationRequest.compliance_score < 70,
            CancellationRequest.requested_at >= thirty_days_ago,
        ).subquery())
    ) or 0

    fine_risk = f"${failed * 53088:,}" if failed > 0 else "$0"

    return {
        "total_cancellations": total_30d,
        "cancellations_today": today_count,
        "compliance_score": int(avg_score),
        "avg_processing_ms": int(avg_time),
        "fine_risk": fine_risk,
        "compliance_failures": failed,
    }


@router.get("/cancellations", response_model=CancellationListResponse)
async def list_cancellations(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    company: Company = Depends(get_current_company),
    db: AsyncSession = Depends(get_db),
):
    """List cancellations with pagination."""
    offset = (page - 1) * limit
    result = await db.execute(
        select(CancellationRequest)
        .where(CancellationRequest.company_id == company.id)
        .order_by(CancellationRequest.requested_at.desc())
        .offset(offset)
        .limit(limit)
    )
    cancellations = result.scalars().all()

    total = await db.scalar(
        select(func.count()).select_from(
            select(CancellationRequest)
            .where(CancellationRequest.company_id == company.id)
            .subquery()
        )
    ) or 0

    return {
        "cancellations": [
            {
                "cancellation_id": c.cancellation_id,
                "user_id": c.user_id,
                "user_email": c.user_email,
                "processor": c.processor,
                "reason": c.reason,
                "status": c.status.value if isinstance(c.status, CancellationStatus) else c.status,
                "compliance_score": c.compliance_score,
                "refund_amount": float(c.refund_amount) if c.refund_amount else 0,
                "refund_currency": c.refund_currency,
                "processing_time_ms": c.processing_time_ms,
                "requested_at": c.requested_at.isoformat() if c.requested_at else None,
            }
            for c in cancellations
        ],
        "total": total,
        "page": page,
        "limit": limit,
    }


@router.get("/compliance", response_model=ComplianceOverviewResponse)
async def compliance_overview(
    company: Company = Depends(get_current_company),
):
    """Get compliance rules overview for this company."""
    engine = ComplianceEngine(
        tier=company.tier,
        jurisdictions=[company.jurisdiction],
    )

    # Run a baseline check with ideal context to show rule list
    baseline_ctx = {
        "clicks_to_cancel": 1,
        "time_to_cancel_seconds": 10,
        "consent_recorded": True,
        "terms_disclosed": True,
        "cancel_online": True,
        "signup_online": True,
        "renewal_terms_disclosed": True,
        "enrollment_confirmation_sent": True,
        "data_deletion_scheduled": True,
        "data_deletion_days": 15,
        "checkout_disclosure": True,
        "receipt_includes_cancel_instructions": True,
        "pre_billing_notification": True,
    }
    result = engine.evaluate(baseline_ctx)

    return {
        "tier": company.tier,
        "jurisdictions": [company.jurisdiction],
        "applicable_rules": engine.applicable_rules,
        "total_rules": len(engine.applicable_rules),
        "baseline_score": result.score,
        "rules": [
            {
                "rule_id": c.rule_id,
                "name": c.name,
                "jurisdiction": c.jurisdiction,
                "passed": c.passed,
                "message": c.message,
                "severity": c.severity,
            }
            for c in result.checks
        ],
    }
