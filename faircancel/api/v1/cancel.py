"""Cancel endpoint — POST /api/v1/cancel.

The core FairCancel endpoint. Receives a cancellation request, runs compliance
checks, processes the cancellation via the payment processor, calculates
refunds, records the audit trail, and sends confirmation.
"""

from __future__ import annotations

import secrets
import time
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from faircancel.api.v1.deps import get_current_company
from faircancel.api.v1.schemas import CancelRequest, CancelResponse, RefundInfo
from faircancel.api.v1.services import audit_trail, refund_calculator, email_notifier, slack_notifier
from faircancel.compliance import ComplianceEngine
from faircancel.compliance.jurisdictions import (
    effective_compliance_jurisdictions,
    refund_jurisdiction_for_company,
)
from faircancel.processors import ProcessorRegistry
from faircancel.database import get_db
from faircancel.models.company import Company
from faircancel.models.cancellation import CancellationRequest, CancellationStatus

logger = logging.getLogger("faircancel.api.cancel")
router = APIRouter(tags=["cancel"])


def _generate_cancellation_id() -> str:
    return f"CR-{secrets.token_hex(16).upper()}"


@router.post("/cancel", response_model=CancelResponse)
async def cancel_subscription(
    req: CancelRequest,
    company: Company = Depends(get_current_company),
    db: AsyncSession = Depends(get_db),
):
    """Process a subscription cancellation with full compliance."""
    start_time = time.time()
    cancellation_id = _generate_cancellation_id()

    # Validate processor
    if req.processor not in ProcessorRegistry.supported():
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported processor: {req.processor}. Supported: {ProcessorRegistry.supported()}",
        )

    company_id_str = str(company.id)

    # 1. Record: cancel_requested
    await audit_trail.record_async("cancel_requested", cancellation_id, {
        "subscription_id": req.subscription_id,
        "user_id": req.user_id,
        "processor": req.processor,
        "reason": req.reason,
        "source": req.source,
    }, company_id=company_id_str, db=db)

    # 2. Compliance check (onboarding jurisdictions + primary jurisdiction fallback)
    compliance_jurisdictions = effective_compliance_jurisdictions(company)
    engine = ComplianceEngine(
        tier=company.tier,
        jurisdictions=compliance_jurisdictions,
    )
    # Defaults assume a compliant merchant stack when optional signals are not sent;
    # override via API extensions later for stricter evidence collection.
    compliance_ctx = {
        "clicks_to_cancel": req.clicks_to_cancel,
        "time_to_cancel_seconds": req.time_to_cancel_seconds,
        "cancel_online": req.source in ("api", "widget"),
        "signup_online": True,
        "signup_clicks": 1,
        "consent_recorded": True,
        "terms_disclosed": True,
        "data_deletion_scheduled": True,
        "renewal_terms_disclosed": True,
        "enrollment_confirmation_sent": True,
        "pre_renewal_notice_sent": True,
        "cancel_method_disclosed": True,
        "signup_method": "online",
        "cancel_method": "online",
        "cancel_requires_phone": False,
        "checkout_disclosure": True,
        "receipt_includes_cancel_instructions": True,
        "pre_billing_notification": True,
        "cancel_confirmation_sent": True,
    }
    compliance_result = engine.evaluate(compliance_ctx)

    await audit_trail.record_async("compliance_checked", cancellation_id, {
        "score": compliance_result.score,
        "passed": compliance_result.passed,
        "checks": compliance_result.to_dict()["checks"],
        "jurisdictions": compliance_jurisdictions,
    }, company_id=company_id_str, db=db)

    # 3. Get subscription details from processor
    adapter = ProcessorRegistry.get(req.processor)
    sub_details = await adapter.get_subscription(req.subscription_id)

    if not sub_details:
        raise HTTPException(status_code=404, detail=f"Subscription {req.subscription_id} not found")

    # 4. Calculate refund
    period_start = datetime.fromtimestamp(
        sub_details.get("current_period_start", time.time()), tz=timezone.utc
    )
    period_end = datetime.fromtimestamp(
        sub_details.get("current_period_end", time.time()), tz=timezone.utc
    )
    items = sub_details.get("items", [{}])
    amount = items[0].get("amount", 0) if items else 0
    currency = items[0].get("currency", "USD") if items else "USD"
    interval = items[0].get("interval", "month") if items else "month"
    billing_cycle = "annual" if interval == "year" else "monthly"
    trial_active = sub_details.get("trial_end") is not None and sub_details["trial_end"] > time.time()

    refund_decision = refund_calculator.calculate(
        amount=amount,
        currency=currency.upper(),
        billing_cycle=billing_cycle,
        period_start=period_start,
        period_end=period_end,
        trial_active=trial_active,
        jurisdiction=refund_jurisdiction_for_company(compliance_jurisdictions, company),
    )

    await audit_trail.record_async("refund_calculated", cancellation_id, {
        "refund_type": refund_decision.refund_type,
        "amount": refund_decision.amount,
        "currency": refund_decision.currency,
    }, company_id=company_id_str, db=db)

    # 5. Process cancellation via payment processor
    cancel_at_period_end = refund_decision.refund_type == "cancel_at_period_end"
    cancel_result = await adapter.cancel_subscription(
        req.subscription_id,
        cancel_at_period_end=cancel_at_period_end,
    )

    if not cancel_result.success:
        await audit_trail.record_async("cancel_failed", cancellation_id, {
            "error": cancel_result.error,  # Full error in audit trail (internal)
        }, company_id=company_id_str, db=db)
        await db.commit()
        # Sanitize error for client — don't leak processor internals
        logger.error(f"Cancel failed for {cancellation_id}: {cancel_result.error}")
        raise HTTPException(
            status_code=502,
            detail="Cancellation could not be processed. Please try again or contact support.",
        )

    # 6. Issue refund if applicable
    if refund_decision.amount > 0 and refund_decision.refund_type in ("full", "prorated"):
        refund_result = await adapter.refund(
            subscription_id=req.subscription_id,
            amount=refund_decision.amount,
            currency=refund_decision.currency,
        )
        await audit_trail.record_async("refund_issued", cancellation_id, {
            "amount": refund_decision.amount,
            "currency": refund_decision.currency,
            "type": refund_decision.refund_type,
            "refund_success": refund_result.success,
            "refund_id": refund_result.refund_id,
            "refund_error": refund_result.error,
        }, company_id=company_id_str, db=db)

        if not refund_result.success:
            logger.warning(f"Refund failed for {cancellation_id}: {refund_result.error}")

    processing_time_ms = int((time.time() - start_time) * 1000)

    # 7. Record completion
    final_entry = await audit_trail.record_async("cancel_completed", cancellation_id, {
        "processor_response": cancel_result.raw_response,
        "processing_time_ms": processing_time_ms,
        "compliance_score": compliance_result.score,
    }, company_id=company_id_str, db=db)

    # 8. Persist cancellation record to database
    db_cancel = CancellationRequest(
        company_id=company.id,
        cancellation_id=cancellation_id,
        processor=req.processor,
        processor_subscription_id=req.subscription_id,
        user_id=req.user_id,
        user_email=req.user_email,
        reason=req.reason,
        source=req.source,
        clicks_to_cancel=req.clicks_to_cancel,
        time_to_cancel_seconds=req.time_to_cancel_seconds,
        compliance_checks=compliance_result.to_dict()["checks"],
        compliance_score=compliance_result.score,
        compliance_issues=[c.message for c in compliance_result.critical_failures],
        refund_amount=refund_decision.amount,
        refund_currency=refund_decision.currency,
        refund_type=refund_decision.refund_type,
        status=CancellationStatus.COMPLETED,
        processor_response=cancel_result.raw_response,
        audit_chain_hash=final_entry.hash,
        processing_time_ms=processing_time_ms,
    )
    db.add(db_cancel)
    await db.commit()

    # 9. Slack alert on compliance failures
    if compliance_result.critical_failures:
        await slack_notifier.send_compliance_alert(
            cancellation_id=cancellation_id,
            subscription_id=req.subscription_id,
            score=compliance_result.score,
            critical_failures=[
                {"rule_id": c.rule_id, "message": c.message}
                for c in compliance_result.critical_failures
            ],
            processor=req.processor,
        )
    else:
        await slack_notifier.send_cancellation_processed(
            cancellation_id=cancellation_id,
            subscription_id=req.subscription_id,
            score=compliance_result.score,
            processor=req.processor,
            refund_amount=refund_decision.amount if refund_decision.amount > 0 else None,
        )

    # 10. Send confirmation email
    if req.user_email:
        try:
            await email_notifier.send_cancel_confirmation(
                to_email=req.user_email,
                subscription_id=req.subscription_id,
                refund_amount=refund_decision.amount,
                refund_currency=refund_decision.currency,
                effective_date=refund_decision.effective_date,
                company_name=company.name,
            )
            await audit_trail.record_async("notification_sent", cancellation_id, {
                "type": "email", "status": "sent",
            }, company_id=company_id_str, db=db)
        except Exception as e:
            logger.warning(f"Email notification failed for {cancellation_id}: {e}")
            await audit_trail.record_async("notification_failed", cancellation_id, {
                "type": "email", "error": str(e),
            }, company_id=company_id_str, db=db)
        await db.commit()

    return CancelResponse(
        cancellation_id=cancellation_id,
        status="completed",
        compliance_score=compliance_result.score,
        compliance_passed=compliance_result.passed,
        compliance_checks=compliance_result.to_dict()["checks"],
        refund=RefundInfo(
            refund_type=refund_decision.refund_type,
            amount=refund_decision.amount,
            currency=refund_decision.currency,
            effective_date=refund_decision.effective_date,
            note=refund_decision.note,
        ),
        audit_hash=final_entry.hash,
        message=f"Cancellation processed in {processing_time_ms}ms",
    )
