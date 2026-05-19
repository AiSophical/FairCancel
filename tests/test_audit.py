"""Tests for the Audit Trail."""

import pytest
from faircancel.audit.trail import FairCancelAuditTrail


@pytest.fixture
def trail():
    return FairCancelAuditTrail(secret="test-secret-key")


class TestAuditTrail:
    def test_record_event(self, trail):
        entry = trail.record("cancel_requested", "CR-001", {"user_id": "u1"})
        assert entry.event_type == "cancel_requested"
        assert entry.cancellation_id == "CR-001"
        assert entry.index == 0
        assert len(entry.hash) == 64

    def test_chain_grows(self, trail):
        trail.record("cancel_requested", "CR-001", {"user_id": "u1"})
        trail.record("compliance_checked", "CR-001", {"score": 100})
        trail.record("cancel_completed", "CR-001", {"status": "ok"})
        assert trail.length == 3

    def test_chain_integrity_valid(self, trail):
        trail.record("cancel_requested", "CR-001", {"user_id": "u1"})
        trail.record("compliance_checked", "CR-001", {"score": 100})
        trail.record("cancel_completed", "CR-001", {"status": "ok"})
        is_valid, break_at = trail.verify()
        assert is_valid is True
        assert break_at is None

    def test_chain_hash_linking(self, trail):
        e1 = trail.record("cancel_requested", "CR-001", {"user_id": "u1"})
        e2 = trail.record("compliance_checked", "CR-001", {"score": 100})
        assert e2.prev_hash == e1.hash

    def test_get_trail_by_cancellation(self, trail):
        trail.record("cancel_requested", "CR-001", {"user_id": "u1"})
        trail.record("cancel_requested", "CR-002", {"user_id": "u2"})
        trail.record("compliance_checked", "CR-001", {"score": 100})

        entries = trail.get_trail("CR-001")
        assert len(entries) == 2
        assert all(e.cancellation_id == "CR-001" for e in entries)

    def test_export_json(self, trail):
        trail.record("cancel_requested", "CR-001", {"user_id": "u1"})
        trail.record("cancel_completed", "CR-001", {"status": "done"})

        export = trail.export_json("CR-001")
        assert export["format"] == "faircancel-audit-trail"
        assert export["chain_integrity"] == "VERIFIED"
        assert export["entries_count"] == 2
        assert "3 years" in export["retention_policy"]

    def test_export_json_accepts_entries_list(self, trail):
        """Production path passes DB-loaded entries so export does not use RAM."""
        trail.record("cancel_requested", "CR-001", {"user_id": "u1"})
        trail.record("cancel_completed", "CR-001", {"status": "done"})
        entries = trail.get_trail("CR-001")
        export = trail.export_json(cancellation_id="CR-001", entries=entries)
        assert export["entries_count"] == 2
        assert export["chain_integrity"] == "VERIFIED"

    def test_get_trail_filters_by_company_id(self, trail):
        trail.record("a", "CR-001", {"n": 1}, company_id="co-a")
        trail.record("b", "CR-001", {"n": 2}, company_id="co-b")
        assert len(trail.get_trail("CR-001")) == 2
        assert len(trail.get_trail("CR-001", company_id="co-a")) == 1
        assert trail.get_trail("CR-001", company_id="co-a")[0].data["n"] == 1

    def test_tamper_detection(self, trail):
        trail.record("cancel_requested", "CR-001", {"user_id": "u1"})
        trail.record("cancel_completed", "CR-001", {"status": "done"})

        # Tamper with an entry
        trail._entries[0].data["user_id"] = "TAMPERED"

        is_valid, break_at = trail.verify()
        assert is_valid is False
        assert break_at == 0

    def test_different_secrets_different_hashes(self):
        trail1 = FairCancelAuditTrail(secret="secret-1")
        trail2 = FairCancelAuditTrail(secret="secret-2")

        e1 = trail1.record("test", "CR-001", {"data": "same"})
        e2 = trail2.record("test", "CR-001", {"data": "same"})

        assert e1.hash != e2.hash

    def test_empty_trail_verify(self, trail):
        is_valid, break_at = trail.verify()
        assert is_valid is True

    def test_genesis_hash(self, trail):
        entry = trail.record("first", "CR-001", {})
        assert entry.prev_hash == "0" * 64

    def test_head_hash_updates(self, trail):
        initial = trail.head_hash
        trail.record("test", "CR-001", {})
        assert trail.head_hash != initial
