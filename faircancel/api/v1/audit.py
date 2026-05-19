"""Audit endpoint — GET /api/v1/audit/{cancellation_id}.

Returns the tamper-evident audit trail for a specific cancellation.
Used for compliance evidence, FTC/ROSCA audits, and internal review.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from faircancel.api.v1.deps import get_current_company
from faircancel.api.v1.schemas import AuditTrailResponse, AuditEntryResponse
from faircancel.api.v1.services import audit_trail
from faircancel.database import get_db
from faircancel.models.company import Company

router = APIRouter(tags=["audit"])


@router.get("/audit/{cancellation_id}", response_model=AuditTrailResponse)
async def get_audit_trail(
    cancellation_id: str,
    company: Company = Depends(get_current_company),
    db: AsyncSession = Depends(get_db),
):
    """Get the audit trail for a cancellation.

    Returns the full chain of events with HMAC-SHA256 hashes for
    tamper-evidence verification. This data is suitable for
    FTC/ROSCA compliance evidence.
    """
    entries = await audit_trail.get_trail_async(
        cancellation_id, company_id=str(company.id), db=db
    )

    if not entries:
        raise HTTPException(status_code=404, detail=f"No audit trail for {cancellation_id}")

    is_valid, _ = audit_trail.verify_cancellation(entries)

    return AuditTrailResponse(
        cancellation_id=cancellation_id,
        chain_integrity="VERIFIED" if is_valid else "INTEGRITY_ERROR",
        entries_count=len(entries),
        entries=[
            AuditEntryResponse(
                index=e.index,
                timestamp=e.timestamp,
                event_type=e.event_type,
                data=e.data,
                hash=e.hash,
                prev_hash=e.prev_hash,
            )
            for e in entries
        ],
    )


@router.get("/audit/{cancellation_id}/export")
async def export_audit_trail(
    cancellation_id: str,
    company: Company = Depends(get_current_company),
    db: AsyncSession = Depends(get_db),
):
    """Export audit trail as JSON for compliance evidence.

    Returns a signed, self-contained JSON document suitable for
    submission to FTC, state attorneys general, or internal compliance teams.
    3-year retention policy per ROSCA requirements.
    """
    entries = await audit_trail.get_trail_async(
        cancellation_id, company_id=str(company.id), db=db
    )
    if not entries:
        raise HTTPException(status_code=404, detail=f"No audit trail for {cancellation_id}")

    return audit_trail.export_json(cancellation_id=cancellation_id, entries=entries)
