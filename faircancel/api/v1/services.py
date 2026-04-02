"""Shared service instances used across API endpoints.

Avoids circular imports — cancel.py, audit.py, and reports.py
all need the same audit_trail instance.
"""

from subguard.audit import SubGuardAuditTrail
from subguard.refund import RefundCalculator
from subguard.notifications import EmailNotifier, SlackNotifier

audit_trail = SubGuardAuditTrail()
refund_calculator = RefundCalculator()
email_notifier = EmailNotifier()
slack_notifier = SlackNotifier()
