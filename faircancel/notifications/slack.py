"""Slack notification integration — sends compliance alerts to Slack channels.

Posts formatted messages for cancellation events, compliance failures,
and daily digests via Slack Incoming Webhooks.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import httpx

from faircancel.config import get_settings

logger = logging.getLogger("faircancel.notifications.slack")


@dataclass
class SlackResult:
    success: bool
    error: str | None = None


class SlackNotifier:
    """Sends notifications to Slack via Incoming Webhook."""

    def __init__(self, webhook_url: str | None = None):
        self._settings = get_settings()
        self._webhook_url = webhook_url or self._settings.slack_webhook_url

    async def send_compliance_alert(
        self,
        cancellation_id: str,
        subscription_id: str,
        score: int,
        critical_failures: list[dict],
        processor: str = "stripe",
    ) -> SlackResult:
        """Post a compliance failure alert to Slack.

        Triggered when a cancellation scores below the compliance threshold.
        """
        severity = ":red_circle:" if score < 50 else ":large_orange_circle:"
        failure_lines = "\n".join(
            f"  • *{f.get('rule_id', 'unknown')}*: {f.get('message', 'Failed')}"
            for f in critical_failures
        )

        blocks = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": f"{severity} Compliance Alert — Score {score}/100",
                },
            },
            {
                "type": "section",
                "fields": [
                    {"type": "mrkdwn", "text": f"*Cancellation:*\n`{cancellation_id}`"},
                    {"type": "mrkdwn", "text": f"*Subscription:*\n`{subscription_id}`"},
                    {"type": "mrkdwn", "text": f"*Processor:*\n{processor}"},
                    {"type": "mrkdwn", "text": f"*Score:*\n{score}/100"},
                ],
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*Critical Failures:*\n{failure_lines}" if failure_lines else "No critical failures",
                },
            },
            {"type": "divider"},
        ]

        return await self._post(blocks=blocks)

    async def send_cancellation_processed(
        self,
        cancellation_id: str,
        subscription_id: str,
        score: int,
        processor: str = "stripe",
        refund_amount: float | None = None,
    ) -> SlackResult:
        """Post a successful cancellation notification."""
        emoji = ":white_check_mark:" if score >= 80 else ":warning:"
        refund_text = f"${refund_amount:.2f}" if refund_amount else "None"

        blocks = [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": (
                        f"{emoji} *Cancellation Processed*\n"
                        f"Subscription `{subscription_id}` via {processor}\n"
                        f"Score: *{score}/100* | Refund: {refund_text}"
                    ),
                },
            },
        ]

        return await self._post(blocks=blocks)

    async def send_daily_digest(
        self,
        date: str,
        total_cancellations: int,
        avg_score: float,
        critical_failures: int,
        top_failing_rules: list[tuple[str, int]],
    ) -> SlackResult:
        """Post a daily compliance digest summary."""
        health = ":white_check_mark:" if critical_failures == 0 else ":red_circle:"

        top_rules_text = "\n".join(
            f"  • `{rule}` — {count} failures"
            for rule, count in top_failing_rules[:5]
        ) or "  No failures"

        blocks = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": f"📊 Daily Compliance Digest — {date}",
                },
            },
            {
                "type": "section",
                "fields": [
                    {"type": "mrkdwn", "text": f"*Cancellations:*\n{total_cancellations}"},
                    {"type": "mrkdwn", "text": f"*Avg Score:*\n{avg_score:.0f}/100"},
                    {"type": "mrkdwn", "text": f"*Critical Failures:*\n{critical_failures}"},
                    {"type": "mrkdwn", "text": f"*Health:*\n{health}"},
                ],
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*Top Failing Rules:*\n{top_rules_text}",
                },
            },
            {"type": "divider"},
        ]

        return await self._post(blocks=blocks)

    async def send_processor_health_alert(
        self,
        processor: str,
        status: str,
        success_rate: float,
        avg_response_ms: float,
    ) -> SlackResult:
        """Alert when a processor health degrades."""
        emoji = ":rotating_light:" if status == "unhealthy" else ":warning:"

        blocks = [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": (
                        f"{emoji} *Processor Health Alert*\n"
                        f"*{processor}* is `{status}`\n"
                        f"Success Rate: {success_rate:.1f}% | Avg Response: {avg_response_ms:.0f}ms"
                    ),
                },
            },
        ]

        return await self._post(blocks=blocks)

    async def _post(self, blocks: list[dict]) -> SlackResult:
        """Send a Block Kit message to the configured webhook URL."""
        if not self._webhook_url:
            logger.debug("Slack webhook not configured — skipping notification")
            return SlackResult(success=True, error=None)

        if self._settings.environment == "development":
            logger.info(f"[DEV] Slack notification: {len(blocks)} blocks")
            return SlackResult(success=True)

        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    self._webhook_url,
                    json={"blocks": blocks},
                    timeout=10.0,
                )
                if resp.status_code == 200:
                    return SlackResult(success=True)
                else:
                    return SlackResult(success=False, error=f"HTTP {resp.status_code}: {resp.text}")
        except httpx.HTTPError as e:
            logger.error(f"Slack notification failed: {e}")
            return SlackResult(success=False, error=str(e))
