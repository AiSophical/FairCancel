"""Shared service instances used across API endpoints.

Avoids circular imports — cancel.py, audit.py, and reports.py
all need the same audit_trail instance.
"""

from faircancel.audit import FairCancelAuditTrail
from faircancel.refund import RefundCalculator
from faircancel.notifications import EmailNotifier, SlackNotifier

audit_trail = FairCancelAuditTrail()
refund_calculator = RefundCalculator()
email_notifier = EmailNotifier()
slack_notifier = SlackNotifier()
