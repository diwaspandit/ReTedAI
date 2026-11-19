"""The queue that mirrors resolved cases into the Knowledge service (SCRUM-78).

Why a table and not a direct call: the case and its sync row are written in one
transaction, so a resolved case always carries a record of what the knowledge base still
owes it. The HTTP call happens after that commit, because a rollback cannot unsend a
request and a failed publish must not un-resolve the case.

Why a content hash and not a timestamp: a pending row describes the exact title and
resolution it was made for. If the engineer edits the resolution again before the first
attempt succeeds, the old row no longer describes the case and must not publish stale
text. Comparing hashes also means an unchanged re-publish is recognised as unchanged,
which is what lets the Knowledge service skip re-embedding.
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from uuid import uuid4

from psycopg import Error

from .db import repository
from .knowledge_client import KnowledgeSyncFailed, publish_past_case, withdraw_past_case

logger = logging.getLogger(__name__)

PUBLISH = "publish"
WITHDRAW = "withdraw"

# One sweep should not run forever; what it leaves behind is picked up by the next one.
DEFAULT_BATCH_SIZE = 100


def content_hash(title: str, resolution: str) -> str:
    """A stable digest of the text a published document would be built from."""
    return hashlib.sha256(f"{title.strip()}\n\n{resolution.strip()}".encode("utf-8")).hexdigest()


def enqueue(connection, case_id, operation: str, digest: str | None) -> None:
    """Queue a sync for this case, inside the caller's transaction.

    Supersedes any pending row for the same case first: the newest intent is the only
    one worth acting on, and a unique index would reject a second pending row anyway.
    """
    connection.execute(
        """
        UPDATE case_svc.knowledge_syncs
        SET status = 'superseded', updated_at = NOW()
        WHERE case_id = %s AND status = 'pending'
        """,
        (case_id,),
    )
    connection.execute(
        """
        INSERT INTO case_svc.knowledge_syncs (id, case_id, operation, content_hash)
        VALUES (%s, %s, %s, %s)
        """,
        (uuid4(), case_id, operation, digest),
    )


@dataclass
class SyncOutcome:
    """What a sweep did. Every count is a row that will not be looked at again."""

    published: int = 0
    withdrawn: int = 0
    superseded: int = 0
    failed: int = 0

    @property
    def processed(self) -> int:
        return self.published + self.withdrawn + self.superseded + self.failed

    def __str__(self) -> str:
        return (
            f"{self.processed} row(s): {self.published} published, {self.withdrawn} withdrawn, "
            f"{self.superseded} superseded, {self.failed} still pending"
        )


def _mark(connection, sync_id, status: str, error: str | None = None) -> None:
    connection.execute(
        """
        UPDATE case_svc.knowledge_syncs
        SET status = %s, last_error = %s, updated_at = NOW()
        WHERE id = %s
        """,
        (status, error, sync_id),
    )


def _record_failure(connection, sync_id, error: str) -> None:
    """Leave the row pending so it is retried, but count the attempt and keep the reason."""
    connection.execute(
        """
        UPDATE case_svc.knowledge_syncs
        SET attempts = attempts + 1, last_error = %s, updated_at = NOW()
        WHERE id = %s
        """,
        (error, sync_id),
    )


def _process_row(connection, row: dict) -> str:
    """Act on one locked pending row and return the status it ends in."""
    sync_id = row["id"]
    case_id = str(row["case_id"])
    resolved = row["status"] == "resolved"
    resolution = (row["resolution"] or "").strip()

    if row["operation"] == PUBLISH:
        # The case moved on since this row was queued: a newer row describes it instead.
        if not resolved or not resolution:
            _mark(connection, sync_id, "superseded", "case is no longer resolved with a confirmed resolution")
            return "superseded"
        if content_hash(row["title"], resolution) != row["content_hash"]:
            _mark(connection, sync_id, "superseded", "the confirmed resolution changed after this row was queued")
            return "superseded"
        try:
            publish_past_case(case_id, row["title"], row["description"], resolution)
        except KnowledgeSyncFailed as error:
            _record_failure(connection, sync_id, str(error))
            return "failed"
        _mark(connection, sync_id, "synced")
        return "published"

    # A withdraw whose case has been resolved again must not delete the fresh document.
    if resolved and resolution:
        _mark(connection, sync_id, "superseded", "case was resolved again before the withdrawal ran")
        return "superseded"
    try:
        withdraw_past_case(case_id)
    except KnowledgeSyncFailed as error:
        _record_failure(connection, sync_id, str(error))
        return "failed"
    _mark(connection, sync_id, "synced")
    return "withdrawn"


def process_pending(case_id=None, limit: int = DEFAULT_BATCH_SIZE) -> SyncOutcome:
    """Attempt every pending sync, oldest first, or only this case's when given.

    Each row is locked with SKIP LOCKED, so a sweeper and a resolve request running at
    the same time never attempt the same import. The case is re-read here, under that
    lock, rather than trusted from when the row was queued.
    """
    outcome = SyncOutcome()
    query = """
        SELECT s.id, s.case_id, s.operation, s.content_hash,
               c.title, c.description, c.status, c.resolution
        FROM case_svc.knowledge_syncs s
        JOIN case_svc.cases c ON c.id = s.case_id
        WHERE s.status = 'pending'
    """
    parameters: tuple = ()
    if case_id is not None:
        query += " AND s.case_id = %s"
        parameters = (case_id,)
    query += " ORDER BY s.created_at ASC LIMIT %s FOR UPDATE OF s SKIP LOCKED"
    parameters = (*parameters, limit)

    try:
        with repository._get_pool().connection() as connection:
            with connection.transaction():
                rows = connection.execute(query, parameters).fetchall()
                for row in rows:
                    result = _process_row(connection, row)
                    setattr(outcome, result, getattr(outcome, result) + 1)
    except Error as error:
        # The queue itself is unreachable. Nothing was lost: rows stay pending.
        logger.warning("Could not process knowledge syncs: %s", error)
        return outcome

    if outcome.processed:
        logger.info("Knowledge sync swept %s", outcome)
    return outcome


def enqueue_backfill(force: bool = False) -> int:
    """Queue a publish for every resolved case with a confirmed resolution.

    For cases resolved before this feature existed. A case that already has a pending or
    synced row for the same content is skipped, so running it twice costs nothing.

    That skip is based on this service's own record, not on what the Knowledge service
    holds, so it cannot notice a document that went missing there — if the knowledge
    store was rebuilt or pruned, every case still looks synced here. Pass force=True to
    queue them regardless and rebuild the knowledge base from the cases.
    """
    queued = 0
    with repository._get_pool().connection() as connection:
        with connection.transaction():
            cases = connection.execute(
                """
                SELECT id, title, resolution
                FROM case_svc.cases
                WHERE status = 'resolved' AND resolution IS NOT NULL AND btrim(resolution) <> ''
                ORDER BY created_at ASC
                """
            ).fetchall()
            for case in cases:
                digest = content_hash(case["title"], case["resolution"])
                already = (
                    None
                    if force
                    else connection.execute(
                        """
                        SELECT 1 FROM case_svc.knowledge_syncs
                        WHERE case_id = %s AND operation = 'publish' AND content_hash = %s
                          AND status IN ('pending', 'synced')
                        """,
                        (case["id"], digest),
                    ).fetchone()
                )
                if already is not None:
                    continue
                enqueue(connection, case["id"], PUBLISH, digest)
                queued += 1
    logger.info("Backfill queued %s case(s)", queued)
    return queued
