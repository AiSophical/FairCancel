"""Webhook receivers for all payment processors.

Each processor has its own endpoint with processor-specific verification.
Webhooks update subscription and cancellation records in the database.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from faircancel.api.v1.schemas import WebhookResponse, AdyenWebhookResponse
from faircancel.database import get_db
from faircancel.models.subscription import Subscription
from faircancel.models.cancellation import CancellationRequest, CancellationStatus
from faircancel.processors import ProcessorRegistry

logger = logging.getLogger("faircancel.api.webhooks")
router = APIRouter(tags=["webhooks"])


async def _update_subscription_status(
    db: AsyncSession, processor: str, processor_sub_id: str,
    status: str, canceled_at: datetime | None = None,
) -> None:
    """Update a subscription record in the DB from a webhook event."""
    result = await db.execute(
        select(Subscription).where(
            Subscription.processor == processor,
            Subscription.processor_subscription_id == processor_sub_id,
        )
    )
    sub = result.scalar_one_or_none()
    if sub:
        sub.status = status
        if canceled_at:
            sub.canceled_at = canceled_at
        sub.updated_at = datetime.now(timezone.utc)
        logger.info(f"Subscription {processor_sub_id} updated to {status}")
    else:
        logger.debug(f"Subscription {processor_sub_id} not found in DB (may not be tracked)")


async def _update_cancellation_status(
    db: AsyncSession, processor_sub_id: str, status: CancellationStatus,
) -> None:
    """Update a cancellation request from a webhook confirmation."""
    result = await db.execute(
        select(CancellationRequest).where(
            CancellationRequest.processor_subscription_id == processor_sub_id,
            CancellationRequest.status != CancellationStatus.COMPLETED,
        )
    )
    cancel = result.scalar_one_or_none()
    if cancel:
        cancel.status = status
        if status == CancellationStatus.COMPLETED:
            cancel.completed_at = datetime.now(timezone.utc)
        logger.info(f"Cancellation for {processor_sub_id} updated to {status.value}")


@router.post("/webhooks/stripe", response_model=WebhookResponse)
async def stripe_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    """Receive Stripe webhook events."""
    payload = await request.body()
    sig_header = request.headers.get("stripe-signature", "")

    adapter = ProcessorRegistry.get("stripe")
    event = await adapter.verify_webhook(payload, sig_header)

    if event is None:
        raise HTTPException(status_code=400, detail="Invalid webhook signature")

    event_type = event.get("type", "")
    event_data = event.get("data") if isinstance(event.get("data"), dict) else {}
    logger.info(f"Stripe webhook received: {event_type}")

    match event_type:
        case "customer.subscription.deleted":
            sub_id = event_data.get("id", "")
            if sub_id:
                await _update_subscription_status(db, "stripe", sub_id, "canceled",
                                                  canceled_at=datetime.now(timezone.utc))
                await _update_cancellation_status(db, sub_id, CancellationStatus.COMPLETED)

        case "customer.subscription.updated":
            sub_id = event_data.get("id", "")
            if sub_id:
                status = event_data.get("status", "active")
                if event_data.get("cancel_at_period_end"):
                    await _update_subscription_status(db, "stripe", sub_id, "pending_cancel")
                else:
                    await _update_subscription_status(db, "stripe", sub_id, status)

        case "charge.refunded":
            logger.info(f"Stripe refund confirmed: {event['id']}")

    await db.commit()
    return {"received": True}


@router.post("/webhooks/paypal", response_model=WebhookResponse)
async def paypal_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    """Receive PayPal webhook events."""
    payload = await request.body()
    sig_header = request.headers.get("paypal-transmission-sig", "")

    adapter = ProcessorRegistry.get("paypal")
    event = await adapter.verify_webhook(payload, sig_header)

    if event is None:
        raise HTTPException(status_code=400, detail="Invalid PayPal webhook")

    event_type = event.get("type", "")
    event_data = event.get("data") if isinstance(event.get("data"), dict) else {}
    logger.info(f"PayPal webhook received: {event_type}")

    match event_type:
        case "BILLING.SUBSCRIPTION.CANCELLED":
            sub_id = event_data.get("id", "")
            if sub_id:
                await _update_subscription_status(db, "paypal", sub_id, "canceled",
                                                  canceled_at=datetime.now(timezone.utc))
                await _update_cancellation_status(db, sub_id, CancellationStatus.COMPLETED)

        case "BILLING.SUBSCRIPTION.SUSPENDED":
            sub_id = event_data.get("id", "")
            if sub_id:
                await _update_subscription_status(db, "paypal", sub_id, "suspended")

        case "BILLING.SUBSCRIPTION.EXPIRED":
            sub_id = event_data.get("id", "")
            if sub_id:
                await _update_subscription_status(db, "paypal", sub_id, "expired")

        case "PAYMENT.CAPTURE.REFUNDED":
            logger.info(f"PayPal refund confirmed: {event.get('id', 'unknown')}")

    await db.commit()
    return {"received": True}


@router.post("/webhooks/adyen", response_model=AdyenWebhookResponse)
async def adyen_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    """Receive Adyen webhook notifications."""
    payload = await request.body()
    sig_header = request.headers.get("x-adyen-hmac", "")

    adapter = ProcessorRegistry.get("adyen")
    event = await adapter.verify_webhook(payload, sig_header)

    if event is None:
        raise HTTPException(status_code=400, detail="Invalid Adyen webhook")

    event_type = event.get("type", "")
    event_data = event.get("data") if isinstance(event.get("data"), dict) else {}
    logger.info(f"Adyen webhook received: {event_type}")

    match event_type:
        case "DISABLE_RECURRING":
            # Adyen uses shopperReference as the identifier
            shopper_ref = event_data.get("shopperReference", "")
            if shopper_ref:
                await _update_subscription_status(db, "adyen", shopper_ref, "canceled",
                                                  canceled_at=datetime.now(timezone.utc))

        case "CANCELLATION":
            logger.info(f"Adyen payment cancelled: {event.get('id', 'unknown')}")

        case "REFUND":
            logger.info(f"Adyen refund processed: {event.get('id', 'unknown')}")

    await db.commit()
    # Adyen requires "[accepted]" response
    return {"notificationResponse": "[accepted]"}


@router.post("/webhooks/recurly", response_model=WebhookResponse)
async def recurly_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    """Receive Recurly webhook notifications (XML-based)."""
    payload = await request.body()
    sig_header = request.headers.get("x-recurly-signature", "")

    adapter = ProcessorRegistry.get("recurly")
    event = await adapter.verify_webhook(payload, sig_header)

    if event is None:
        raise HTTPException(status_code=400, detail="Invalid Recurly webhook")

    event_type = event.get("type", "")
    event_data = event.get("data") if isinstance(event.get("data"), dict) else {}
    sub_id = event_data.get("subscription_id", "")
    logger.info(f"Recurly webhook received: {event_type} (sub={sub_id})")

    match event_type:
        case "canceled_subscription_notification":
            await _update_subscription_status(db, "recurly", sub_id, "canceled",
                                              canceled_at=datetime.now(timezone.utc))
            await _update_cancellation_status(db, sub_id, CancellationStatus.COMPLETED)

        case "expired_subscription_notification":
            await _update_subscription_status(db, "recurly", sub_id, "expired")

        case "successful_refund_notification":
            logger.info(f"Recurly refund confirmed for {sub_id}")

    await db.commit()
    return {"received": True}
