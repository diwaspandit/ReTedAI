import os
from typing import Callable, Iterator
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app.db import repository as real_repository
from app.main import app

client = TestClient(app)

database_required = pytest.mark.skipif(
    not os.environ.get("TEST_DATABASE_URL"),
    reason="TEST_DATABASE_URL is required for PostgreSQL integration tests",
)


@pytest.fixture(autouse=True)
def set_client_auth(auth_headers) -> None:
    client.headers.update(auth_headers)


@pytest.fixture(autouse=True)
def use_test_database(monkeypatch: pytest.MonkeyPatch) -> None:
    if database_url := os.environ.get("TEST_DATABASE_URL"):
        monkeypatch.setenv("DATABASE_URL", database_url)


@pytest.fixture
def created_case_ids() -> Iterator[list[str]]:
    case_ids: list[str] = []
    yield case_ids
    if case_ids:
        with real_repository._get_pool().connection() as connection:
            connection.execute(
                "DELETE FROM case_svc.cases WHERE id = ANY(%s::uuid[])",
                (case_ids,),
            )


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "case"}


@pytest.mark.parametrize("missing_field", ["title", "description", "priority"])
def test_create_case_rejects_missing_required_fields(missing_field: str) -> None:
    payload = {
        "title": "Database latency",
        "description": "Checkout queries exceed two seconds.",
        "priority": "high",
    }
    payload.pop(missing_field)

    response = client.post("/cases", json=payload)

    assert response.status_code == 422


@pytest.mark.integration
@database_required
def test_create_get_and_approve_case(
    signed_token_headers: Callable[[str], dict[str, str]],
    created_case_ids: list[str],
) -> None:
    analyst_headers = signed_token_headers("analyst")
    created = client.post(
        "/cases",
        json={
            "title": "Database latency",
            "description": "Checkout queries exceed two seconds.",
            "priority": "high",
        },
        headers=analyst_headers,
    )
    if created.status_code == 201:
        created_case_ids.append(created.json()["id"])
    assert created.status_code == 201
    created_case = created.json()
    case_id = created_case["id"]
    UUID(case_id)
    assert created_case["title"] == "Database latency"
    assert created_case["description"] == "Checkout queries exceed two seconds."
    assert created_case["priority"] == "high"

    retrieved = client.get(f"/cases/{case_id}", headers=analyst_headers)
    assert retrieved.status_code == 200
    assert retrieved.json() == created_case

    forbidden = client.post(
        f"/cases/{case_id}/approve",
        json={"note": "looks good"},
        headers=analyst_headers,
    )
    assert forbidden.status_code == 403

    approved = client.post(
        f"/cases/{case_id}/approve",
        json={"note": "Validated"},
        headers=signed_token_headers("approver"),
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"


@pytest.mark.integration
@database_required
def test_create_case_is_persisted_in_postgresql(created_case_ids: list[str]) -> None:
    created = client.post(
        "/cases",
        json={
            "title": "Persisted database case",
            "description": "This case must remain available after the repository is recreated.",
            "priority": "medium",
        },
    )
    assert created.status_code == 201
    case_id = created.json()["id"]
    created_case_ids.append(case_id)

    import psycopg

    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        row = connection.execute(
            """
            SELECT id::text, title, description, priority, status
            FROM case_svc.cases
            WHERE id = %s
            """,
            (case_id,),
        ).fetchone()

    assert row == (
        case_id,
        "Persisted database case",
        "This case must remain available after the repository is recreated.",
        "medium",
        "open",
    )


@pytest.mark.integration
@database_required
def test_list_engineers_and_assign_case(created_case_ids: list[str]) -> None:
    created = client.post(
        "/cases",
        json={"title": "Queue backlog", "description": "The support queue is growing quickly.", "priority": "high"},
    )
    assert created.status_code == 201
    case_id = created.json()["id"]
    created_case_ids.append(case_id)

    engineers = client.get("/engineers")
    assert engineers.status_code == 200
    engineer = engineers.json()[0]

    assigned = client.post(
        f"/cases/{case_id}/assign",
        json={"assignee_id": engineer["id"]},
    )
    assert assigned.status_code == 200
    assert assigned.json()["assigned_to"] == engineer["id"]
    retrieved = client.get(f"/cases/{case_id}")
    assert retrieved.json()["assigned_engineer"]["id"] == engineer["id"]


def test_assignment_rejects_unknown_engineer() -> None:
    response = client.post(
        "/cases/00000000-0000-0000-0000-000000000001/assign",
        json={"assignee_id": "missing-engineer"},
    )
    assert response.status_code == 422

def test_list_engineers() -> None:
    response = client.get("/engineers")
    assert response.status_code == 200
    assert len(response.json()) == 3


@pytest.mark.parametrize("payload", [
    {"engineer_id": "maya-chen"},
    {"assignee_id": "   "},
    {},
])
def test_assignment_request_contracts(payload) -> None:
    response = client.post("/cases/invalid-id/assign", json=payload)
    assert response.status_code == 422


def test_assignment_rejects_invalid_case_id() -> None:
    response = client.post("/cases/invalid-id/assign", json={"assignee_id": "maya-chen"})
    assert response.status_code == 404


@pytest.mark.parametrize("case_exists", [True, False])
def test_engineer_assignment_uses_database_transaction(monkeypatch, case_exists) -> None:
    from datetime import datetime, timezone
    from unittest.mock import MagicMock
    from app import main
    from app.db import CaseRepository

    repository = CaseRepository()
    connection = MagicMock()
    pool = MagicMock()
    pool.connection.return_value.__enter__.return_value = connection
    monkeypatch.setattr(repository, "_get_pool", lambda: pool)
    case_id = "00000000-0000-0000-0000-000000000001"
    assigned_at = datetime.now(timezone.utc)
    connection.execute.return_value.fetchone.return_value = (
        {"assigned_to": "maya-chen", "assigned_at": assigned_at} if case_exists else None
    )
    monkeypatch.setattr(main, "repository", repository)

    response = client.post(
        f"/cases/{case_id}/assign", json={"assignee_id": "maya-chen"},
    )

    assert response.status_code == (200 if case_exists else 404)
    connection.transaction.assert_called_once()
    calls = connection.execute.call_args_list
    assert calls[0].args[1] == ("maya-chen", UUID(case_id))
    if case_exists:
        assert response.json()["assigned_to"] == "maya-chen"
        assert calls[1].args[1][1:] == (UUID(case_id), "case.assigned: Maya Chen", "analyst-user")
    else:
        assert len(calls) == 1


@pytest.mark.integration
@database_required
def test_update_case(created_case_ids: list[str]) -> None:
    created = client.post(
        "/cases",
        json={"title": "Original title", "description": "The original case description is detailed.", "priority": "medium"},
    )
    case_id = created.json()["id"]
    created_case_ids.append(case_id)

    updated = client.patch(
        f"/cases/{case_id}",
        json={
            "title": "Updated title",
            "description": "The updated case description has enough detail.",
            "priority": "high",
            "status": "resolved",
            # Resolving requires a confirmed resolution (SCRUM-78).
            "resolution": "Rotated the expired certificate and added an expiry alert.",
        },
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Updated title"
    assert updated.json()["priority"] == "high"
    assert updated.json()["status"] == "resolved"


@pytest.mark.parametrize("payload", [
    {}, {"title": "x"}, {"description": "short"}, {"priority": "urgent"},
    {"title": None}, {"summary": "Old field must not be accepted."},
])
def test_update_case_validates_fields(payload) -> None:
    response = client.patch(
        "/cases/00000000-0000-0000-0000-000000000001", json=payload,
    )
    assert response.status_code == 422


@pytest.mark.parametrize("case_exists", [True, False])
def test_update_case_transaction_and_audit(monkeypatch, case_exists) -> None:
    from datetime import datetime, timezone
    from unittest.mock import MagicMock
    from app import main
    from app.db import CaseRepository
    from app.models import Case
    from fakes import TEST_ENGINEERS

    repository = CaseRepository()
    connection = MagicMock()
    pool = MagicMock()
    pool.connection.return_value.__enter__.return_value = connection
    monkeypatch.setattr(repository, "_get_pool", lambda: pool)
    case_id = "00000000-0000-0000-0000-000000000001"
    # The handler reads the stored case under a lock before writing (SCRUM-78), so the
    # fake row carries the columns that read selects.
    connection.execute.return_value.fetchone.return_value = (
        {
            "id": UUID(case_id),
            "title": "Existing title",
            "description": "Existing description stays.",
            "status": "open",
            "resolution": None,
        }
        if case_exists
        else None
    )
    item = Case(
        id=case_id, title="Updated title", description="Existing description stays.",
        priority="critical", status="open", assigned_engineer=TEST_ENGINEERS[0],
        created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc),
    )
    monkeypatch.setattr(repository, "get", lambda _: item)
    monkeypatch.setattr(main, "repository", repository)
    response = client.patch(
        f"/cases/{case_id}", json={"title": "Updated title", "priority": "critical"},
    )
    assert response.status_code == (200 if case_exists else 404)
    connection.transaction.assert_called_once()
    # calls[0] is the locking read, so the UPDATE is second and the audit insert third.
    calls = connection.execute.call_args_list
    if case_exists:
        assert calls[1].args[1] == ("Updated title", "critical", UUID(case_id))
        assert "description =" not in calls[1].args[0]
        assert "assigned_to =" not in calls[1].args[0]
        assert response.json()["assigned_engineer"]["id"] == "maya-chen"
        assert calls[2].args[1][1:] == (
            UUID(case_id), "case.updated: priority, title", "analyst-user"
        )
    else:
        assert len(calls) == 1
