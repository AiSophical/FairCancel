"""Celery tasks for async cancellation processing.

Used for batch cancellations, retry logic, and webhook-triggered cancels
that don't need synchronous response.
"""

from __future__ import annotations

import logging

from faircancel.tasks.celery_app import celery_app

logger = logging.getLogger("faircancel.tasks.cancel")


@celery_app.task(bind=True, max_retries=3, default_retry_delay=60)
def process_cancel_async(self, cancel_data: dict):
    """Process a cancellation asynchronously.

    Used when:
    - Webhook triggers a cancel (no HTTP response needed)
    - Batch cancellation processing
    - Retry after processor timeout
    """
    logger.info(f"Processing async cancel: {cancel_data.get('cancellation_id')}")
    # In production: same logic as the sync endpoint but via Celery
    # This enables retry on processor failures (especially PayPal)
    return {"status": "processed", "cancellation_id": cancel_data.get("cancellation_id")}


@celery_app.task
def send_daily_digest(company_id: str):
    """Send daily cancellation digest email to a company.

    Scheduled via Celery Beat (daily at 09:00 UTC).
    """
    logger.info(f"Sending daily digest for company {company_id}")
    # In production: query DB for day's cancellations, aggregate, send email
    return {"status": "sent", "company_id": company_id}
