"""Unit tests for the case update endpoint (PATCH /cases/{id}), SCRUM-21 Task 5.

The database is replaced with a mock connection, so these run without PostgreSQL.
The PostgreSQL behaviour is covered in test_case_update_integration.py.
"""

from datetime import datetime, timezone
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app import main
from app.models import Action, Case

CASE_ID = "00000000-0000-0000-0000-000000000042"


def make_case(**overrides) -> Case:
    now = datetime(2026, 9, 28, 12, 0, tzinfo=timezone.utc)
    values = {
        "id": CASE_ID,
        "title": "VPN disconnects every 10 minutes",
        "description": "Remote staff lose VPN on home Wi-Fi since Monday's update.",
        "priority": "high",
        "status": "open",
        "actions": [Action(action="case.created", actor="analyst-user")],
        "created_at": now,
        "updated_at": now,
    }
    values.update(overrides)
    return Case(**values)


class FakeRepository:
    """Gives the route a mock pool and a fixed case to return after the update."""

    def __init__(self, item: Case | None, row_exists: bool = True) -> None:
        self.item = item
        self.connection = MagicMock()
        # The handler reads the stored case first (SCRUM-78), because whether a resolve
        # is allowed depends on the resolution already on the row, so the fake row has
        # to carry the columns that read selects.
        self.connection.execute.return_value.fetchone.return_value = (
            {
                "id": UUID(CASE_ID),
                "title": "VPN disconnects every 10 minutes",
                "description": "Remote staff lose VPN on home Wi-Fi since Monday's update.",
                "status": "open",
                "resolution": None,
            }
            if row_exists
            else None
        )
        pool = MagicMock()
        pool.connection.return_value.__enter__.return_value = self.connection
        self._pool = pool

    def _get_pool(self):
        return self._pool

    def get(self, case_id: str) -> Case | None:
        return self.item


@pytest.fixture
def repo(monkeypatch) -> FakeRepository:
    fake = FakeRepository(make_case(title="Updated VPN title"))
    monkeypatch.setattr(main, "repository", fake)
    return fake


@pytest.fixture
def client(auth_headers) -> TestClient:
    return TestClient(main.app, headers=auth_headers)


@pytest.mark.parametrize("role", ["approver", "admin"])
def test_approver_and_admin_can_view_case_created_by_another_user(
    client, repo, signed_token_headers, role: str
) -> None:
    response = client.get(f"/cases/{CASE_ID}", headers=signed_token_headers(role))

    assert response.status_code == 200
    assert response.json()["actions"][0]["action"] == "case.created"
    assert response.json()["actions"][0]["actor"] == "analyst-user"


@pytest.mark.parametrize("role", ["approver", "admin"])
def test_approver_and_admin_can_edit_case_created_by_another_user(
    client, repo, signed_token_headers, role: str
) -> None:
    response = client.patch(
        f"/cases/{CASE_ID}",
        json={"title": f"Edited by {role}"},
        headers=signed_token_headers(role),
    )

    assert response.status_code == 200
    assert response.json()["actions"][0]["actor"] == "analyst-user"
    update_sql, parameters = repo.connection.execute.call_args_list[1].args
    assert "SET title = %s, updated_at = NOW()" in update_sql
    assert parameters == (f"Edited by {role}", UUID(CASE_ID))


# --- Successful partial updates ---


@pytest.mark.parametrize(
    "payload, column",
    [
        ({"title": "Updated VPN title"}, "title"),
        ({"description": "A corrected description of the VPN fault."}, "description"),
        ({"priority": "critical"}, "priority"),
        ({"status": "approved"}, "status"),
    ],
)
def test_each_field_can_be_updated_on_its_own(client, repo, payload, column) -> None:
    response = client.patch(f"/cases/{CASE_ID}", json=payload)

    assert response.status_code == 200
    update_sql, parameters = repo.connection.execute.call_args_list[1].args
    assert f"SET {column} = %s, updated_at = NOW()" in update_sql
    assert list(parameters[:-1]) == list(payload.values())
    assert parameters[-1] == UUID(CASE_ID)


def test_only_the_submitted_fields_are_written(client, repo) -> None:
    client.patch(f"/cases/{CASE_ID}", json={"title": "Only the title changes"})

    update_sql, _ = repo.connection.execute.call_args_list[1].args
    assert "description =" not in update_sql
    assert "priority =" not in update_sql
    assert "status =" not in update_sql


def test_update_is_recorded_in_the_case_history(client, repo) -> None:
    client.patch(f"/cases/{CASE_ID}", json={"priority": "low", "title": "Renamed case"})

    audit_call = repo.connection.execute.call_args_list[2]
    assert audit_call.args[1][1:] == (UUID(CASE_ID), "case.updated: priority, title", "analyst-user")


def test_response_returns_the_case_after_the_update(client, repo) -> None:
    response = client.patch(f"/cases/{CASE_ID}", json={"title": "Updated VPN title"})

    assert response.json()["title"] == "Updated VPN title"


# --- Rejected requests ---


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"title": None},
        {"description": None},
        {"priority": None},
        {"status": None},
    ],
)
def test_empty_or_null_fields_are_rejected(client, repo, payload) -> None:
    response = client.patch(f"/cases/{CASE_ID}", json=payload)

    assert response.status_code == 422
    repo.connection.execute.assert_not_called()


@pytest.mark.parametrize(
    "payload",
    [
        {"title": "ab"},
        {"title": "x" * 161},
        {"description": "too short"},
        {"description": "x" * 5001},
        {"priority": "urgent"},
        {"status": ""},
        {"status": "x" * 33},
    ],
)
def test_invalid_values_are_rejected(client, repo, payload) -> None:
    response = client.patch(f"/cases/{CASE_ID}", json=payload)

    assert response.status_code == 422
    repo.connection.execute.assert_not_called()


@pytest.mark.parametrize("field", ["id", "created_at", "assigned_to"])
def test_server_owned_fields_cannot_be_changed(client, repo, field) -> None:
    response = client.patch(f"/cases/{CASE_ID}", json={field: "tampered"})

    assert response.status_code == 422
    repo.connection.execute.assert_not_called()


def test_invalid_case_id_returns_404_without_touching_the_database(client, repo) -> None:
    response = client.patch("/cases/not-a-uuid", json={"title": "Updated title"})

    assert response.status_code == 404
    repo.connection.execute.assert_not_called()


def test_unknown_case_returns_404_and_writes_no_history(monkeypatch, client) -> None:
    fake = FakeRepository(None, row_exists=False)
    monkeypatch.setattr(main, "repository", fake)

    response = client.patch(f"/cases/{CASE_ID}", json={"title": "Updated title"})

    assert response.status_code == 404
    assert fake.connection.execute.call_count == 1, "only the UPDATE should run, not the audit insert"
