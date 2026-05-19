"""FairCancel tamper-evident audit trail — HMAC-SHA256 chain for cancellation events.

Provides:
1. HMAC-SHA256 tamper-evident chain
2. Per-cancellation event tracking
3. Database persistence via SQLAlchemy
4. JSON export for FTC/ROSCA compliance evidence
5. 3-year retention policy (ROSCA requirement)

The trail supports two modes:
- DB mode (production): async methods write to audit_entries table
- In-memory mode (tests): sync, no DB required
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import time
import uuid
import logging
from dataclasses import dataclass, asdict
from threading import Lock

from faircancel.config import get_settings

logger = logging.getLogger("faircancel.audit")

GENESIS_HASH = "0" * 64


@dataclass
class AuditEntryData:
    """A single audit trail entry (in-memory representation)."""
    index: int
    timestamp: float
    event_type: str
    cancellation_id: str
    company_id: str
    data: dict
    prev_hash: str
    hash: str

    def to_dict(self) -> dict:
        return asdict(self)


class FairCancelAuditTrail:
    """Tamper-evident audit trail for cancellation events.

    Each cancellation gets a chain of events:
    1. cancel_requested — initial request received
    2. compliance_checked — rules evaluated
    3. refund_calculated — refund amount determined
    4. cancel_completed — cancellation confirmed
    5. notification_sent — confirmation email sent
    """

    def __init__(self, secret: str | None = None):
        settings = get_settings()
        self._secret = (secret or settings.audit_hmac_secret).encode()
        # In-memory chain for sync operations (tests) and as write-through cache
        self._entries: list[AuditEntryData] = []
        self._head_hash: str = GENESIS_HASH
        self._lock = Lock()  # Thread safety for in-memory chain
        self._async_lock = asyncio.Lock()  # Async safety for concurrent requests

    def _compute_hash(
        self, index: int, timestamp: float, event_type: str,
        cancellation_id: str, canonical_data: str, prev_hash: str,
    ) -> str:
        payload = f"{index}:{timestamp}:{event_type}:{cancellation_id}:{canonical_data}:{prev_hash}"
        return hmac.new(self._secret, payload.encode(), hashlib.sha256).hexdigest()

    # ------------------------------------------------------------------
    # Sync API (used by tests and in-memory mode)
    # ------------------------------------------------------------------

    def record(self, event_type: str, cancellation_id: str, data: dict, company_id: str = "") -> AuditEntryData:
        """Record an event in the audit chain (sync, in-memory, thread-safe)."""
        with self._lock:
            index = len(self._entries)
            timestamp = time.time()
            canonical = json.dumps(data, sort_keys=True, default=str)
            entry_hash = self._compute_hash(
                index, timestamp, event_type, cancellation_id, canonical, self._head_hash
            )

            entry = AuditEntryData(
                index=index,
                timestamp=timestamp,
                event_type=event_type,
                cancellation_id=cancellation_id,
                company_id=company_id,
                data=data,
                prev_hash=self._head_hash,
                hash=entry_hash,
            )
            self._entries.append(entry)
            self._head_hash = entry_hash
            return entry

    # ------------------------------------------------------------------
    # Async API (production — writes to DB)
    # ------------------------------------------------------------------

    async def record_async(
        self, event_type: str, cancellation_id: str, data: dict,
        company_id: str = "", db=None,
    ) -> AuditEntryData:
        """Record an event and persist to database."""
        # First record in-memory (maintains chain)
        entry = self.record(event_type, cancellation_id, data, company_id=company_id)

        # Then persist to DB if session provided
        if db is not None:
            from faircancel.models.audit import AuditEntry as AuditEntryModel
            db_entry = AuditEntryModel(
                id=uuid.uuid4(),
                company_id=uuid.UUID(company_id) if company_id else uuid.uuid4(),
                cancellation_id=cancellation_id,
                chain_index=entry.index,
                chain_hash=entry.hash,
                prev_hash=entry.prev_hash,
                event_type=event_type,
                event_data=data,
            )
            db.add(db_entry)
            # Don't commit here — let the caller control the transaction

        return entry

    async def get_trail_async(self, cancellation_id: str, company_id: str | None = None, db=None) -> list[AuditEntryData]:
        """Get audit trail from DB."""
        if db is None:
            return self.get_trail(cancellation_id, company_id)

        from sqlalchemy import select
        from faircancel.models.audit import AuditEntry as AuditEntryModel

        stmt = select(AuditEntryModel).where(
            AuditEntryModel.cancellation_id == cancellation_id
        ).order_by(AuditEntryModel.chain_index)

        if company_id:
            stmt = stmt.where(AuditEntryModel.company_id == uuid.UUID(company_id))

        result = await db.execute(stmt)
        rows = result.scalars().all()

        return [
            AuditEntryData(
                index=row.chain_index,
                timestamp=row.timestamp.timestamp(),
                event_type=row.event_type,
                cancellation_id=row.cancellation_id,
                company_id=str(row.company_id),
                data=row.event_data,
                prev_hash=row.prev_hash,
                hash=row.chain_hash,
            )
            for row in rows
        ]

    async def verify_async(
        self,
        cancellation_id: str | None = None,
        company_id: str | None = None,
        db=None,
    ) -> tuple[bool, int | None]:
        """Verify chain integrity from DB entries."""
        if db is None or cancellation_id is None:
            return self.verify()

        entries = await self.get_trail_async(cancellation_id, company_id=company_id, db=db)
        return self._verify_entries(entries)

    # ------------------------------------------------------------------
    # Sync read methods (in-memory)
    # ------------------------------------------------------------------

    def verify(self) -> tuple[bool, int | None]:
        """Verify the entire in-memory chain integrity."""
        return self._verify_full_chain(self._entries)

    def verify_cancellation(self, entries: list[AuditEntryData]) -> tuple[bool, int | None]:
        """Verify integrity of entries for a specific cancellation.

        Checks both:
        1. HMAC authenticity — each entry's hash matches its data
        2. Chain linkage — each entry's prev_hash matches the previous entry's hash
           (proves entries haven't been reordered, duplicated, or deleted)
        Used for per-cancellation audit trail endpoints.
        """
        for i, entry in enumerate(entries):
            # Verify HMAC hash authenticity
            canonical = json.dumps(entry.data, sort_keys=True, default=str)
            expected = self._compute_hash(
                entry.index, entry.timestamp, entry.event_type,
                entry.cancellation_id, canonical, entry.prev_hash,
            )
            if entry.hash != expected:
                logger.warning(
                    f"INTEGRITY VIOLATION: entry {entry.index} for cancellation "
                    f"{entry.cancellation_id} — hash mismatch"
                )
                return False, entry.index

            # Verify chain linkage — prev_hash must reference the prior entry
            if i > 0 and entry.prev_hash != entries[i - 1].hash:
                logger.warning(
                    f"INTEGRITY VIOLATION: entry {entry.index} for cancellation "
                    f"{entry.cancellation_id} — chain linkage broken "
                    f"(prev_hash does not match entry {entries[i - 1].index})"
                )
                return False, entry.index
        return True, None

    def _verify_full_chain(self, entries: list[AuditEntryData]) -> tuple[bool, int | None]:
        """Verify a full chain from genesis (all entries, sequential)."""
        prev_hash = GENESIS_HASH
        for entry in entries:
            canonical = json.dumps(entry.data, sort_keys=True, default=str)
            expected = self._compute_hash(
                entry.index, entry.timestamp, entry.event_type,
                entry.cancellation_id, canonical, prev_hash,
            )
            if entry.hash != expected or entry.prev_hash != prev_hash:
                return False, entry.index
            prev_hash = entry.hash
        return True, None

    def _verify_entries(self, entries: list[AuditEntryData]) -> tuple[bool, int | None]:
        """Alias for backward compat — delegates to verify_cancellation."""
        return self.verify_cancellation(entries)

    def get_trail(self, cancellation_id: str, company_id: str | None = None) -> list[AuditEntryData]:
        """Get all entries for a specific cancellation (in-memory)."""
        entries = [e for e in self._entries if e.cancellation_id == cancellation_id]
        if company_id:
            entries = [e for e in entries if e.company_id == company_id]
        return entries

    def export_json(
        self,
        cancellation_id: str | None = None,
        *,
        entries: list[AuditEntryData] | None = None,
    ) -> dict:
        """Export audit trail as JSON (for FTC/ROSCA evidence).

        Pass ``entries`` when loading from PostgreSQL so export matches the
        authenticated tenant and does not rely on in-memory state.
        """
        if entries is not None:
            resolved = entries
            cid = cancellation_id or (resolved[0].cancellation_id if resolved else None)
        elif cancellation_id:
            resolved = self.get_trail(cancellation_id)
            cid = cancellation_id
        else:
            resolved = self._entries
            cid = None

        # Use per-cancellation verify for subsets, full chain for global export
        if cid:
            is_valid, break_at = self.verify_cancellation(resolved)
        else:
            is_valid, break_at = self.verify()

        return {
            "format": "faircancel-audit-trail",
            "version": "1.0",
            "exported_at": time.time(),
            "chain_integrity": "VERIFIED" if is_valid else f"BROKEN at index {break_at}",
            "entries_count": len(resolved),
            "head_hash": resolved[-1].hash if resolved else GENESIS_HASH,
            "algorithm": "HMAC-SHA256",
            "retention_policy": "3 years (ROSCA requirement)",
            "entries": [e.to_dict() for e in resolved],
        }

    @property
    def length(self) -> int:
        return len(self._entries)

    @property
    def head_hash(self) -> str:
        return self._head_hash
