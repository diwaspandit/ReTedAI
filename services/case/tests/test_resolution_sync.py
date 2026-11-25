"""Local-only tests for SCRUM-78: confirmed resolutions and knowledge sync.

Run with `cd services/case && python -m pytest -q tests/test_resolution_sync.py`.
Not committed, per the Sprint 3 arrangement: test work belongs to SCRUM-56.
"""

from datetime import datetime, timezone
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from app import main, service_token, sync
from app.knowledge_client import KnowledgeSyncFailed, build_document_content
from app.models import Case

CASE_ID = "00000000-0000-0000-0000-000000000042"
TITLE = "VPN disconnects every 10 minutes"
DESCRIPTION = "Remote staff lose VPN on home Wi-Fi since Monday's update."
RESOLUTION = "Rolled back the firmware and pinned the driver version."


def make_case(**overrides) -> Case:
    now = datetime(2026, 11, 17, 12, 0, tzinfo=timezone.utc)
    values = {
        "id": CASE_ID,
        "title": TITLE,
        "description": DESCRIPTION,
        "priority": "high",
        "status": "open",
        "created_at": now,
        "updated_at": now,
    }
    values.update(overrides)
    return Case(**values)


class FakeRepository:
    """A mock pool whose single read returns the stored case row."""

    def __init__(self, stored: dict | None, item: Case | None = None) -> None:
        self.item = item if item is not None else make_case()
        self.connection = MagicMock()
        self.connection.execute.return_value.fetchone.return_value = stored
        pool = MagicMock()
        pool.connection.return_value.__enter__.return_value = self.connection
        self._pool = pool

    def _get_pool(self):
        return self._pool

    def get(self, case_id: str) -> Case | None:
        return self.item


def stored_row(status: str = "open", resolution: str | None = None) -> dict:
    return {
        "id": UUID(CASE_ID),
        "title": TITLE,
        "description": DESCRIPTION,
        "status": status,
        "resolution": resolution,
    }


@pytest.fixture
def no_http(monkeypatch):
    """The handler's post-commit attempt, recorded instead of performed."""
    calls = []
    monkeypatch.setattr(sync, "process_pending", lambda **kwargs: calls.append(kwargs))
    monkeypatch.setattr(main.sync, "process_pending", lambda **kwargs: calls.append(kwargs))
    return calls


@pytest.fixture
def client(auth_headers) -> TestClient:
    return TestClient(main.app, headers=auth_headers)


def executed(repo) -> str:
    return "\n".join(str(call.args[0]) for call in repo.connection.execute.call_args_list)


# --- Frontend-facing validation: a case cannot be resolved without a resolution ---


def test_resolving_without_a_resolution_is_rejected(client, monkeypatch, no_http) -> None:
    repo = FakeRepository(stored_row())
    monkeypatch.setattr(main, "repository", repo)

    response = client.patch(f"/cases/{CASE_ID}", json={"status": "resolved"})

    assert response.status_code == 422
    assert "confirmed resolution" in response.json()["detail"]
    assert "knowledge_syncs" not in executed(repo)


def test_resolving_with_a_blank_resolution_is_rejected(client, monkeypatch, no_http) -> None:
    repo = FakeRepository(stored_row())
    monkeypatch.setattr(main, "repository", repo)

    response = client.patch(f"/cases/{CASE_ID}", json={"status": "resolved", "resolution": "   "})

    assert response.status_code == 422


def test_resolving_uses_a_resolution_stored_earlier(client, monkeypatch, no_http) -> None:
    """A resolution saved by an earlier request is enough: the rule reads the row."""
    repo = FakeRepository(stored_row(resolution=RESOLUTION), item=make_case(status="resolved", resolution=RESOLUTION))
    monkeypatch.setattr(main, "repository", repo)

    response = client.patch(f"/cases/{CASE_ID}", json={"status": "resolved"})

    assert response.status_code == 200
    assert "knowledge_syncs" in executed(repo)


def test_an_unknown_status_is_rejected(client, monkeypatch, no_http) -> None:
    repo = FakeRepository(stored_row())
    monkeypatch.setattr(main, "repository", repo)

    assert client.patch(f"/cases/{CASE_ID}", json={"status": "closed"}).status_code == 422


# --- Queueing ---


def test_resolving_queues_a_publish_and_attempts_it(client, monkeypatch, no_http) -> None:
    repo = FakeRepository(stored_row(), item=make_case(status="resolved", resolution=RESOLUTION))
    monkeypatch.setattr(main, "repository", repo)

    response = client.patch(
        f"/cases/{CASE_ID}", json={"status": "resolved", "resolution": RESOLUTION}
    )

    assert response.status_code == 200
    assert response.json()["resolution"] == RESOLUTION
    sql = executed(repo)
    assert "FOR UPDATE" in sql  # the stored case is read under a lock first
    assert "INSERT INTO case_svc.knowledge_syncs" in sql
    assert no_http == [{"case_id": UUID(CASE_ID)}]


def test_reopening_a_resolved_case_queues_a_withdraw(client, monkeypatch, no_http) -> None:
    repo = FakeRepository(
        stored_row(status="resolved", resolution=RESOLUTION), item=make_case(status="open")
    )
    monkeypatch.setattr(main, "repository", repo)

    response = client.patch(f"/cases/{CASE_ID}", json={"status": "open"})

    assert response.status_code == 200
    operations = [
        call.args[1] for call in repo.connection.execute.call_args_list
        if "INSERT INTO case_svc.knowledge_syncs" in str(call.args[0])
    ]
    assert operations and operations[0][2] == sync.WITHDRAW


def test_an_unchanged_resolution_does_not_queue_again(client, monkeypatch, no_http) -> None:
    """Re-sending the same resolution on a resolved case is not new work."""
    repo = FakeRepository(
        stored_row(status="resolved", resolution=RESOLUTION),
        item=make_case(status="resolved", resolution=RESOLUTION),
    )
    monkeypatch.setattr(main, "repository", repo)

    response = client.patch(f"/cases/{CASE_ID}", json={"resolution": RESOLUTION})

    assert response.status_code == 200
    assert "INSERT INTO case_svc.knowledge_syncs" not in executed(repo)
    assert no_http == []


def test_editing_the_resolution_queues_a_fresh_publish(client, monkeypatch, no_http) -> None:
    repo = FakeRepository(
        stored_row(status="resolved", resolution=RESOLUTION),
        item=make_case(status="resolved", resolution="A better explanation of the fix."),
    )
    monkeypatch.setattr(main, "repository", repo)

    response = client.patch(
        f"/cases/{CASE_ID}", json={"resolution": "A better explanation of the fix."}
    )

    assert response.status_code == 200
    assert "INSERT INTO case_svc.knowledge_syncs" in executed(repo)


def test_a_missing_case_is_not_found(client, monkeypatch, no_http) -> None:
    repo = FakeRepository(None, item=None)
    monkeypatch.setattr(main, "repository", repo)

    assert client.patch(f"/cases/{CASE_ID}", json={"title": "New title"}).status_code == 404


# --- The content hash that decides staleness ---


def test_content_hash_ignores_surrounding_whitespace() -> None:
    assert sync.content_hash(TITLE, RESOLUTION) == sync.content_hash(f"  {TITLE} ", f"\n{RESOLUTION}\t")


def test_content_hash_changes_with_the_title_and_the_resolution() -> None:
    base = sync.content_hash(TITLE, RESOLUTION)
    assert sync.content_hash("Another title", RESOLUTION) != base
    assert sync.content_hash(TITLE, "Another resolution entirely.") != base


# --- The sweeper's decisions, with the database mocked ---


def pending(operation: str, digest: str | None, **case) -> dict:
    row = {
        "id": uuid4(),
        "case_id": UUID(CASE_ID),
        "operation": operation,
        "content_hash": digest,
        "title": TITLE,
        "description": DESCRIPTION,
        "status": "resolved",
        "resolution": RESOLUTION,
    }
    row.update(case)
    return row


def test_a_publish_for_unchanged_content_is_sent(monkeypatch) -> None:
    sent = []
    monkeypatch.setattr("app.sync.publish_past_case", lambda *args: sent.append(args))
    connection = MagicMock()

    result = sync._process_row(connection, pending(sync.PUBLISH, sync.content_hash(TITLE, RESOLUTION)))

    assert result == "published"
    assert sent and sent[0][0] == CASE_ID


def test_a_publish_whose_resolution_changed_is_superseded(monkeypatch) -> None:
    sent = []
    monkeypatch.setattr("app.sync.publish_past_case", lambda *args: sent.append(args))
    connection = MagicMock()

    result = sync._process_row(connection, pending(sync.PUBLISH, "0" * 64))

    assert result == "superseded"
    assert sent == []  # outdated text never reaches the knowledge base


def test_a_publish_for_a_reopened_case_is_superseded(monkeypatch) -> None:
    monkeypatch.setattr("app.sync.publish_past_case", lambda *args: pytest.fail("must not publish"))
    connection = MagicMock()

    row = pending(sync.PUBLISH, sync.content_hash(TITLE, RESOLUTION), status="open")
    assert sync._process_row(connection, row) == "superseded"


def test_a_failed_publish_stays_pending(monkeypatch) -> None:
    def explode(*_args):
        raise KnowledgeSyncFailed("knowledge is down")

    monkeypatch.setattr("app.sync.publish_past_case", explode)
    connection = MagicMock()

    result = sync._process_row(connection, pending(sync.PUBLISH, sync.content_hash(TITLE, RESOLUTION)))

    assert result == "failed"
    written = "\n".join(str(call.args[0]) for call in connection.execute.call_args_list)
    assert "attempts = attempts + 1" in written
    assert "status = 'synced'" not in written


def test_a_withdraw_is_sent_for_a_reopened_case(monkeypatch) -> None:
    sent = []
    monkeypatch.setattr("app.sync.withdraw_past_case", lambda case_id: sent.append(case_id))
    connection = MagicMock()

    row = pending(sync.WITHDRAW, None, status="open", resolution=None)
    assert sync._process_row(connection, row) == "withdrawn"
    assert sent == [CASE_ID]


def test_a_withdraw_for_a_case_resolved_again_is_superseded(monkeypatch) -> None:
    monkeypatch.setattr("app.sync.withdraw_past_case", lambda case_id: pytest.fail("must not withdraw"))
    connection = MagicMock()

    assert sync._process_row(connection, pending(sync.WITHDRAW, None)) == "superseded"


# --- Backfill ---


def backfill_connection(monkeypatch, already_synced: bool):
    """A pool whose only case is resolved, optionally already recorded as synced."""
    connection = MagicMock()
    case_row = {"id": UUID(CASE_ID), "title": TITLE, "resolution": RESOLUTION}
    connection.execute.return_value.fetchall.return_value = [case_row]
    connection.execute.return_value.fetchone.return_value = {"exists": 1} if already_synced else None
    pool = MagicMock()
    pool.connection.return_value.__enter__.return_value = connection
    monkeypatch.setattr(sync.repository, "_get_pool", lambda: pool)
    return connection


def inserts(connection) -> int:
    return sum(
        1 for call in connection.execute.call_args_list
        if "INSERT INTO case_svc.knowledge_syncs" in str(call.args[0])
    )


def test_backfill_queues_a_case_that_was_never_synced(monkeypatch) -> None:
    connection = backfill_connection(monkeypatch, already_synced=False)

    assert sync.enqueue_backfill() == 1
    assert inserts(connection) == 1


def test_backfill_skips_a_case_already_recorded_as_synced(monkeypatch) -> None:
    """Running it twice costs nothing."""
    connection = backfill_connection(monkeypatch, already_synced=True)

    assert sync.enqueue_backfill() == 0
    assert inserts(connection) == 0


def test_forced_backfill_queues_it_anyway(monkeypatch) -> None:
    """The skip reads this service's own record, which cannot see a document that went
    missing in the knowledge store, so --force exists to rebuild from the cases."""
    connection = backfill_connection(monkeypatch, already_synced=True)

    assert sync.enqueue_backfill(force=True) == 1
    assert inserts(connection) == 1


# --- The document that gets published ---


def test_document_content_carries_the_problem_and_the_solution() -> None:
    content = build_document_content(DESCRIPTION, RESOLUTION)

    assert DESCRIPTION in content
    assert RESOLUTION in content
    assert content.index("## Problem") < content.index("## Confirmed solution")


# --- The service's own identity ---


def test_a_missing_client_configuration_is_reported(monkeypatch) -> None:
    service_token.reset_cache()
    monkeypatch.delenv("KEYCLOAK_SYNC_CLIENT_ID", raising=False)
    monkeypatch.delenv("KEYCLOAK_SYNC_CLIENT_SECRET", raising=False)

    with pytest.raises(service_token.ServiceTokenUnavailable):
        service_token.get_service_token()


def test_a_token_is_fetched_once_and_reused(monkeypatch) -> None:
    service_token.reset_cache()
    monkeypatch.setenv("KEYCLOAK_SYNC_CLIENT_ID", "retedai-case-sync")
    monkeypatch.setenv("KEYCLOAK_SYNC_CLIENT_SECRET", "secret")
    posts = []

    class FakeClient:
        def __init__(self, **_kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args) -> None:
            return None

        def post(self, url, data):
            posts.append(data)
            return httpx.Response(200, json={"access_token": "service.token", "expires_in": 300})

    monkeypatch.setattr(httpx, "Client", FakeClient)

    assert service_token.get_service_token() == "service.token"
    assert service_token.get_service_token() == "service.token"
    assert len(posts) == 1
    assert posts[0]["grant_type"] == "client_credentials"
    service_token.reset_cache()


def test_a_keycloak_error_does_not_leak_the_secret(monkeypatch) -> None:
    service_token.reset_cache()
    monkeypatch.setenv("KEYCLOAK_SYNC_CLIENT_ID", "retedai-case-sync")
    monkeypatch.setenv("KEYCLOAK_SYNC_CLIENT_SECRET", "top-secret-value")

    class FakeClient:
        def __init__(self, **_kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_args) -> None:
            return None

        def post(self, url, data):
            return httpx.Response(401, json={"error": "invalid_client"})

    monkeypatch.setattr(httpx, "Client", FakeClient)

    with pytest.raises(service_token.ServiceTokenUnavailable) as error:
        service_token.get_service_token()
    assert "top-secret-value" not in str(error.value)
    service_token.reset_cache()
