"""Email notification engine — sends cancellation confirmations.

Uses Resend API for transactional email (free tier: 3K emails/month).
Falls back to logging in development mode.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from html import escape

import httpx

from faircancel.config import get_settings

logger = logging.getLogger("faircancel.notifications.email")


@dataclass
class EmailResult:
    success: bool
    message_id: str | None = None
    error: str | None = None


class EmailNotifier:
    """Sends transactional emails via Resend API."""

    RESEND_API = "https://api.resend.com/emails"

    def __init__(self):
        self._settings = get_settings()

    async def send_cancel_confirmation(
        self,
        to_email: str,
        subscription_id: str,
        refund_amount: float | None = None,
        refund_currency: str = "USD",
        effective_date: str | None = None,
        company_name: str = "the service",
    ) -> EmailResult:
        """Send cancellation confirmation to the end user.

        Required by ROSCA: confirmation that cancellation has been processed.
        """
        subject = "Your subscription has been cancelled"

        # Escape all user-provided values to prevent HTML injection in emails
        safe_company = escape(str(company_name))
        safe_sub_id = escape(str(subscription_id))
        safe_currency = escape(str(refund_currency))

        refund_line = ""
        if refund_amount and refund_amount > 0:
            refund_line = f"<p><strong>Refund:</strong> {safe_currency} {refund_amount:.2f}</p>"

        effective_line = ""
        if effective_date:
            safe_date = escape(str(effective_date))
            effective_line = f"<p><strong>Effective date:</strong> {safe_date}</p>"

        html = f"""
        <div style="font-family: sans-serif; max-width: 600px; margin: 0 auto;">
            <h2>Subscription Cancelled</h2>
            <p>Your subscription with {safe_company} has been successfully cancelled.</p>
            <p><strong>Subscription ID:</strong> {safe_sub_id}</p>
            {refund_line}
            {effective_line}
            <hr>
            <p style="color: #666; font-size: 12px;">
                This cancellation has been processed and recorded in a tamper-evident audit trail.
                A compliance record has been generated for your protection.
            </p>
            <p style="color: #666; font-size: 12px;">
                Powered by FairCancel — Subscription Compliance
            </p>
        </div>
        """

        return await self._send(to_email, subject, html)

    async def send_company_digest(
        self,
        to_email: str,
        cancellation_count: int,
        compliance_issues: int,
        date: str,
    ) -> EmailResult:
        """Send daily digest to the SaaS company."""
        safe_date = escape(str(date))
        safe_count = escape(str(cancellation_count))
        safe_issues = escape(str(compliance_issues))
        subject = f"FairCancel Daily Digest — {safe_count} cancellations"
        html = f"""
        <div style="font-family: sans-serif; max-width: 600px; margin: 0 auto;">
            <h2>Daily Cancellation Digest — {safe_date}</h2>
            <p><strong>Cancellations processed:</strong> {safe_count}</p>
            <p><strong>Compliance issues:</strong> {safe_issues}</p>
            <p><a href="https://app.faircancel.com/dashboard">View Dashboard</a></p>
        </div>
        """
        return await self._send(to_email, subject, html)

    async def _send(self, to: str, subject: str, html: str) -> EmailResult:
        if self._settings.environment == "development" or not self._settings.resend_api_key:
            logger.info(f"[DEV] Email to {to}: {subject}")
            return EmailResult(success=True, message_id="dev-mode")

        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    self.RESEND_API,
                    headers={
                        "Authorization": f"Bearer {self._settings.resend_api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "from": self._settings.email_from,
                        "to": [to],
                        "subject": subject,
                        "html": html,
                    },
                    timeout=10.0,
                )
                if resp.status_code == 200:
                    data = resp.json()
                    return EmailResult(success=True, message_id=data.get("id"))
                else:
                    return EmailResult(success=False, error=f"HTTP {resp.status_code}: {resp.text}")
        except httpx.HTTPError as e:
            logger.error(f"Email send failed: {e}")
            return EmailResult(success=False, error=str(e))
