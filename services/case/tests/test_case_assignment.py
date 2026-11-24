"""Unit tests for case assignment (SCRUM-30 Task 5).

Covers POST /cases/{id}/assign, the single assignment route the web UI calls. The database is a
mock connection, so these run without PostgreSQL. PostgreSQL behaviour is in
test_case_assignment_integration.py.
"""

from datetime import datetime, timezone
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app import engineer_directory, main
from shared.auth import CurrentUser
from app.db import CaseRepository
from app.engineer_directory import EngineerDirectoryUnavailable
from app.models import Case, Engineer
from app.schemas import CreateCaseRequest
from fakes import TEST_ENGINEERS

CASE_ID = "00000000-0000-0000-0000-000000000077"
MAYA = TEST_ENGINEERS[0]
NOAH = TEST_ENGINEERS[1]


def make_case(engineer=None) -> Case:
    now = datetime(2026, 9, 28, 12, 0, tzinfo=timezone.utc)
    return Case(
        id=CASE_ID,
        title="Queue backlog",
        description="The support queue is growing quickly.",
        priority="high",
        status="open",
        assigned_to=engineer.id if engineer else None,
        assigned_engineer=engineer,
        created_at=now,
        updated_at=now,
    )


@pytest.fixture
def connection() -> MagicMock:
    mock = MagicMock()
    mock.execute.return_value.fetchone.return_value = {
        "assigned_to": MAYA.id,
        "assigned_at": datetime(2026, 9, 28, 12, 0, tzinfo=timezone.utc),
    }
    return mock


@pytest.fixture
def repository(monkeypatch, connection) -> CaseRepository:
    """The real repository, with its database pool replaced by the mock connection."""
    repo = CaseRepository()
    pool = MagicMock()
    pool.connection.return_value.__enter__.return_value = connection
    monkeypatch.setattr(repo, "_get_pool", lambda: pool)
    monkeypatch.setattr(main, "repository", repo)
    return repo


@pytest.fixture
def client(repository, auth_headers) -> TestClient:
    return TestClient(main.app, headers=auth_headers)


def assign(client, engineer_id: str, case_id: str = CASE_ID):
    return client.post(
        f"/cases/{case_id}/assign",
        json={"assignee_id": engineer_id},
    )


def create_case_as_analyst(repo) -> Case:
    return repo.create(
        CreateCaseRequest(
            title="Case created by another user",
            description="This case is assigned by a different user.",
            priority="high",
        ),
        CurrentUser(id="analyst-user", roles=["analyst"]),
    )


@pytest.fixture
def memory_client(repo, connection, monkeypatch) -> TestClient:
    pool = MagicMock()
    pool.connection.return_value.__enter__.return_value = connection
    monkeypatch.setattr(repo, "_get_pool", lambda: pool)
    return TestClient(main.app)


# --- Assigning an available engineer ---


def test_available_engineer_can_be_assigned(client, repository, connection, monkeypatch) -> None:
    monkeypatch.setattr(repository, "get", lambda _: make_case(MAYA))

    response = assign(client, MAYA.id)

    assert response.status_code == 200
    update_sql, parameters = connection.execute.call_args_list[0].args
    assert "SET assigned_to = %s, assigned_at = NOW()" in update_sql
    assert parameters == (MAYA.id, UUID(CASE_ID))


def test_assignment_is_recorded_in_the_case_history(client, repository, connection, monkeypatch) -> None:
    monkeypatch.setattr(repository, "get", lambda _: make_case(MAYA))

    assign(client, MAYA.id)

    audit = connection.execute.call_args_list[1].args[1]
    assert audit[1:] == (UUID(CASE_ID), f"case.assigned: {MAYA.name}", "analyst-user")


def test_response_returns_the_assigned_engineer(client) -> None:
    body = assign(client, MAYA.id).json()

    assert body["case_id"] == CASE_ID
    assert body["assigned_to"] == MAYA.id
    assert body["assigned_by"] == "analyst-user"


@pytest.mark.parametrize("role", ["approver", "admin"])
def test_approver_and_admin_can_assign_case_created_by_another_user(
    memory_client, repo, connection, signed_token_headers, role: str
) -> None:
    case = create_case_as_analyst(repo)
    assert case.actions[0].actor == "analyst-user"

    response = memory_client.post(
        f"/cases/{case.id}/assign",
        json={"assignee_id": MAYA.id},
        headers=signed_token_headers(role),
    )

    assert response.status_code == 200
    assert response.json()["assigned_to"] == MAYA.id
    assert response.json()["assigned_by"] == f"{role}-user"
    update_sql, parameters = connection.execute.call_args_list[0].args
    assert "SET assigned_to = %s, assigned_at = NOW()" in update_sql
    assert parameters == (MAYA.id, UUID(case.id))


# --- Reassigning ---


def test_case_can_be_reassigned_to_another_engineer(client, repository, connection, monkeypatch) -> None:
    monkeypatch.setattr(repository, "get", lambda _: make_case(MAYA))
    assign(client, MAYA.id)

    monkeypatch.setattr(repository, "get", lambda _: make_case(NOAH))
    connection.execute.return_value.fetchone.return_value = {
        "assigned_to": NOAH.id,
        "assigned_at": datetime(2026, 9, 28, 12, 5, tzinfo=timezone.utc),
    }
    response = assign(client, NOAH.id)

    assert response.status_code == 200
    assert response.json()["assigned_to"] == NOAH.id
    second_update = connection.execute.call_args_list[2].args[1]
    assert second_update == (NOAH.id, UUID(CASE_ID))


@pytest.mark.parametrize("role", ["approver", "admin"])
def test_approver_and_admin_can_reassign_case_created_by_another_user(
    memory_client, repo, connection, signed_token_headers, role: str
) -> None:
    case = create_case_as_analyst(repo)
    assert case.actions[0].actor == "analyst-user"
    connection.execute.return_value.fetchone.side_effect = [
        {
            "assigned_to": MAYA.id,
            "assigned_at": datetime(2026, 9, 28, 12, 0, tzinfo=timezone.utc),
        },
        {
            "assigned_to": NOAH.id,
            "assigned_at": datetime(2026, 9, 28, 12, 5, tzinfo=timezone.utc),
        },
    ]
    headers = signed_token_headers(role)

    assigned = memory_client.post(
        f"/cases/{case.id}/assign",
        json={"assignee_id": MAYA.id},
        headers=headers,
    )
    reassigned = memory_client.post(
        f"/cases/{case.id}/assign",
        json={"assignee_id": NOAH.id},
        headers=headers,
    )

    assert assigned.status_code == 200
    assert assigned.json()["assigned_to"] == MAYA.id
    assert reassigned.status_code == 200
    assert reassigned.json()["assigned_to"] == NOAH.id
    assert reassigned.json()["assigned_by"] == f"{role}-user"
    updates = [
        call for call in connection.execute.call_args_list
        if "SET assigned_to = %s, assigned_at = NOW()" in call.args[0]
    ]
    assert [call.args[1] for call in updates] == [
        (MAYA.id, UUID(case.id)),
        (NOAH.id, UUID(case.id)),
    ]


# --- Rejected assignments ---


@pytest.mark.parametrize("engineer_id", ["nobody", "maya-chen-old", "MAYA-CHEN"])
def test_nonexistent_engineer_is_rejected_without_touching_the_database(client, connection, engineer_id) -> None:
    response = assign(client, engineer_id)

    assert response.status_code == 422
    assert response.json() == {"detail": "Assignee is not an available engineer"}
    connection.execute.assert_not_called()


@pytest.mark.parametrize("engineer_id", ["", "   "])
def test_blank_engineer_is_rejected(client, connection, engineer_id) -> None:
    response = assign(client, engineer_id)

    assert response.status_code == 422
    connection.execute.assert_not_called()


@pytest.mark.parametrize("payload", [{}, {"engineer_id": MAYA.id}, {"assignee_id": None}])
def test_missing_or_misnamed_engineer_field_is_rejected(client, connection, payload) -> None:
    response = client.post(f"/cases/{CASE_ID}/assign", json=payload)

    assert response.status_code == 422
    connection.execute.assert_not_called()


def test_unknown_case_returns_404_and_writes_no_history(client, connection) -> None:
    connection.execute.return_value.fetchone.return_value = None

    response = assign(client, MAYA.id)

    assert response.status_code == 404
    assert connection.execute.call_count == 1, "the audit insert must not run for a missing case"


def test_malformed_case_id_returns_404(client, connection) -> None:
    response = assign(client, MAYA.id, case_id="not-a-uuid")

    assert response.status_code == 404
    connection.execute.assert_not_called()


# --- Engineer list and retrieval ---


def test_available_engineers_are_listed(client) -> None:
    response = client.get("/engineers")

    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [item.id for item in TEST_ENGINEERS]


def test_retrieved_case_keeps_its_current_assignment(client, repository, monkeypatch) -> None:
    monkeypatch.setattr(repository, "get", lambda _: make_case(MAYA))

    body = client.get(f"/cases/{CASE_ID}").json()

    assert body["assigned_engineer"]["id"] == MAYA.id


# --- The old /assignment route is removed; /assign is the only assignment route ---


def test_old_assignment_route_no_longer_exists(client, connection) -> None:
    response = client.post(f"/cases/{CASE_ID}/assignment", json={"engineer_id": MAYA.id})

    assert response.status_code == 404
    connection.execute.assert_not_called()


# --- Engineers come from the Keycloak group ---


def directory_down() -> list:
    raise EngineerDirectoryUnavailable("Keycloak is unreachable")


def test_engineer_list_returns_503_when_keycloak_is_unavailable(client, monkeypatch) -> None:
    monkeypatch.setattr(engineer_directory, "list_engineers", directory_down)

    response = client.get("/engineers")

    assert response.status_code == 503
    assert response.json() == {"detail": "The engineer directory is unavailable"}


def test_assignment_returns_503_without_touching_the_database_when_keycloak_is_unavailable(
    client, connection, monkeypatch
) -> None:
    monkeypatch.setattr(engineer_directory, "list_engineers", directory_down)

    response = assign(client, MAYA.id)

    assert response.status_code == 503
    connection.execute.assert_not_called()


def test_group_member_from_keycloak_can_be_assigned(client, connection, monkeypatch) -> None:
    student = Engineer(id="diwas_pandit", name="Diwas Pandit", role="Engineer")
    monkeypatch.setattr(engineer_directory, "list_engineers", lambda: [student])
    connection.execute.return_value.fetchone.return_value = {
        "assigned_to": student.id,
        "assigned_at": datetime(2026, 11, 23, 12, 0, tzinfo=timezone.utc),
    }

    response = assign(client, student.id)

    assert response.status_code == 200
    assert connection.execute.call_args_list[0].args[1] == (student.id, UUID(CASE_ID))
    assert connection.execute.call_args_list[1].args[1][2] == "case.assigned: Diwas Pandit"


def test_engineer_who_left_the_group_keeps_their_assignment(repository, monkeypatch) -> None:
    monkeypatch.setattr(engineer_directory, "list_engineers", lambda: [])

    engineer = repository._assigned_engineer("someone-who-left")

    assert (engineer.id, engineer.name) == ("someone-who-left", "someone-who-left")


def test_assignee_is_still_shown_when_keycloak_is_unavailable(repository, monkeypatch) -> None:
    monkeypatch.setattr(engineer_directory, "list_engineers", directory_down)

    assert repository._assigned_engineer(MAYA.id).id == MAYA.id
    assert repository._assigned_engineer(None) is None
