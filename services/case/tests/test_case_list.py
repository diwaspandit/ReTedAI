"""Automated tests for case retrieval, filtering, and permissions (SCRUM-66, User Story 2 / SCRUM-12).

Covers the acceptance criteria that the case service owns:
- existing cases are returned in a list,
- each case exposes its ID, title, priority, status, and assigned engineer,
- a single case can be retrieved by ID,
- cases can be filtered by status and priority,
- the list reflects updates made to a case,
- only approver and admin roles may approve a case.

The repository is replaced with an in-memory fake so these tests never need PostgreSQL.
"""

from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app import main
from app.db import AVAILABLE_ENGINEERS
from app.models import Action, Case


def make_case(
    case_id: str,
    title: str,
    priority: str,
    status: str,
    minutes_old: int,
    assigned_to: str | None = None,
) -> Case:
    created = datetime(2026, 9, 28, 12, 0, tzinfo=timezone.utc) - timedelta(minutes=minutes_old)
    engineer = next((item for item in AVAILABLE_ENGINEERS if item.id == assigned_to), None)
    return Case(
        id=case_id,
        title=title,
        description=f"Details for {title}",
        priority=priority,
        status=status,
        assigned_to=assigned_to,
        assigned_engineer=engineer,
        actions=[Action(action="case.created", actor="analyst-user")],
        created_at=created,
        updated_at=created,
    )


class FakeRepository:
    """Stores cases in memory and mirrors the CaseRepository methods the routes call."""

    def __init__(self, cases: list[Case]) -> None:
        self.cases = {item.id: item for item in cases}

    def list(self, status: str | None = None, priority: str | None = None) -> list[Case]:
        return [
            item for item in self.cases.values()
            if (status is None or item.status == status)
            and (priority is None or item.priority == priority)
        ]

    def get(self, case_id: str) -> Case | None:
        return self.cases.get(case_id)

    def engineers(self):
        return AVAILABLE_ENGINEERS.copy()

    def approve(self, case_id: str, payload, user) -> Case | None:
        item = self.cases.get(case_id)
        if item is None:
            return None
        approved = item.model_copy(update={"status": "approved"})
        self.cases[case_id] = approved
        return approved


OPEN_HIGH = "00000000-0000-0000-0000-000000000001"
OPEN_LOW = "00000000-0000-0000-0000-000000000002"
RESOLVED_CRITICAL = "00000000-0000-0000-0000-000000000003"


@pytest.fixture
def seeded_repo(monkeypatch) -> FakeRepository:
    repository = FakeRepository([
        make_case(OPEN_HIGH, "VPN drops", "high", "open", minutes_old=30, assigned_to="maya-chen"),
        make_case(OPEN_LOW, "Printer jam", "low", "open", minutes_old=10),
        make_case(RESOLVED_CRITICAL, "Database outage", "critical", "resolved", minutes_old=60, assigned_to="sofia-patel"),
    ])
    monkeypatch.setattr(main, "repository", repository)
    return repository


@pytest.fixture
def client(seeded_repo, auth_headers) -> TestClient:
    return TestClient(main.app, headers=auth_headers)


def ids(response) -> list[str]:
    return [item["id"] for item in response.json()]


# --- Retrieval -------------------------------------------------------------


def test_list_returns_every_existing_case(client) -> None:
    response = client.get("/cases")

    assert response.status_code == 200
    assert sorted(ids(response)) == sorted([OPEN_HIGH, OPEN_LOW, RESOLVED_CRITICAL])


def test_list_items_expose_id_title_priority_status_and_assignee(client) -> None:
    response = client.get("/cases")
    by_id = {item["id"]: item for item in response.json()}

    assert by_id[OPEN_HIGH]["title"] == "VPN drops"
    assert by_id[OPEN_HIGH]["priority"] == "high"
    assert by_id[OPEN_HIGH]["status"] == "open"
    assert by_id[OPEN_HIGH]["assigned_engineer"]["id"] == "maya-chen"
    assert by_id[OPEN_LOW]["assigned_engineer"] is None


def test_admin_can_list_case_created_by_another_user(seeded_repo, signed_token_headers) -> None:
    response = TestClient(main.app).get("/cases", headers=signed_token_headers("admin"))

    assert response.status_code == 200
    case = next(item for item in response.json() if item["id"] == OPEN_HIGH)
    assert case["actions"][0]["action"] == "case.created"
    assert case["actions"][0]["actor"] == "analyst-user"


def test_get_case_returns_details_for_a_selected_case(client) -> None:
    response = client.get(f"/cases/{OPEN_HIGH}")

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == OPEN_HIGH
    assert body["description"] == "Details for VPN drops"
    assert body["assigned_engineer"]["name"] == "Maya Chen"


def test_get_unknown_case_returns_404(client) -> None:
    response = client.get("/cases/00000000-0000-0000-0000-0000000000ff")

    assert response.status_code == 404
    assert response.json() == {"detail": "Case not found"}


def test_empty_list_returns_an_empty_array(monkeypatch, auth_headers) -> None:
    monkeypatch.setattr(main, "repository", FakeRepository([]))

    response = TestClient(main.app, headers=auth_headers).get("/cases")

    assert response.status_code == 200
    assert response.json() == []


# --- Filtering -------------------------------------------------------------


@pytest.mark.parametrize(
    "query, expected",
    [
        ("status=open", [OPEN_HIGH, OPEN_LOW]),
        ("status=resolved", [RESOLVED_CRITICAL]),
        ("status=approved", []),
        ("priority=high", [OPEN_HIGH]),
        ("priority=critical", [RESOLVED_CRITICAL]),
        ("priority=medium", []),
        ("status=open&priority=low", [OPEN_LOW]),
        ("status=resolved&priority=high", []),
    ],
)
def test_list_filters_by_status_and_priority(client, query, expected) -> None:
    response = client.get(f"/cases?{query}")

    assert response.status_code == 200
    assert sorted(ids(response)) == sorted(expected)


@pytest.mark.parametrize("query", ["priority=urgent", "status=", "status=" + "x" * 33])
def test_list_rejects_invalid_filter_values(client, query) -> None:
    response = client.get(f"/cases?{query}")

    assert response.status_code == 422


# --- Permissions -----------------------------------------------------------


@pytest.mark.parametrize("role", ["approver", "admin"])
def test_approver_and_admin_can_approve_a_case(client, seeded_repo, signed_token_headers, role) -> None:
    assert seeded_repo.cases[OPEN_HIGH].status == "open"

    response = client.post(
        f"/cases/{OPEN_HIGH}/approve",
        json={"note": "Validated"},
        headers=signed_token_headers(role),
    )

    assert response.status_code == 200
    assert response.json()["id"] == OPEN_HIGH
    assert response.json()["status"] == "approved"
    assert seeded_repo.cases[OPEN_HIGH].status == "approved"


def test_analyst_cannot_approve_a_case(client, seeded_repo, signed_token_headers) -> None:
    response = client.post(
        f"/cases/{OPEN_HIGH}/approve",
        json={"note": "Validated"},
        headers=signed_token_headers("analyst"),
    )

    assert response.status_code == 403
    assert seeded_repo.cases[OPEN_HIGH].status == "open"


def test_anonymous_user_cannot_approve_a_case(seeded_repo) -> None:
    response = TestClient(main.app).post(
        f"/cases/{OPEN_HIGH}/approve",
        json={"note": "Validated"},
    )

    assert response.status_code == 401
    assert seeded_repo.cases[OPEN_HIGH].status == "open"


def test_approve_unknown_case_returns_404_for_approver(client, signed_token_headers) -> None:
    response = client.post(
        "/cases/00000000-0000-0000-0000-0000000000ff/approve",
        json={"note": "Validated"},
        headers=signed_token_headers("approver"),
    )

    assert response.status_code == 404


def test_approve_forbids_valid_token_with_only_unsupported_role(
    client, seeded_repo, signed_token_headers
) -> None:
    response = client.post(
        f"/cases/{OPEN_HIGH}/approve",
        json={"note": "Validated"},
        headers=signed_token_headers("unsupported"),
    )

    assert response.status_code == 403
    assert seeded_repo.cases[OPEN_HIGH].status == "open"


# --- Updates reflected in the list -----------------------------------------


def test_list_reflects_a_status_change_after_approval(client, seeded_repo, signed_token_headers) -> None:
    headers = signed_token_headers("approver")
    before = client.get("/cases?status=open", headers=headers)
    assert OPEN_HIGH in ids(before)

    approval = client.post(
        f"/cases/{OPEN_HIGH}/approve",
        json={"note": "Validated"},
        headers=headers,
    )
    assert approval.status_code == 200
    assert approval.json()["status"] == "approved"

    after_open = client.get("/cases?status=open", headers=headers)
    after_approved = client.get("/cases?status=approved", headers=headers)
    assert OPEN_HIGH not in ids(after_open)
    assert ids(after_approved) == [OPEN_HIGH]


def test_patch_updates_case_and_list_shows_new_priority(monkeypatch, seeded_repo, auth_headers) -> None:
    connection = MagicMock()
    pool = MagicMock()
    pool.connection.return_value.__enter__.return_value = connection
    # The handler reads the stored case before writing (SCRUM-78), so the fake row
    # carries the columns that read selects.
    connection.execute.return_value.fetchone.return_value = {
        "id": UUID(OPEN_LOW),
        "title": "Seeded case",
        "description": "A seeded case description with enough detail.",
        "status": "open",
        "resolution": None,
    }
    monkeypatch.setattr(seeded_repo, "_get_pool", lambda: pool, raising=False)

    def updated_get(case_id: str) -> Case | None:
        item = seeded_repo.cases.get(case_id)
        if item is None:
            return None
        changed = item.model_copy(update={"priority": "high"})
        seeded_repo.cases[case_id] = changed
        return changed

    monkeypatch.setattr(seeded_repo, "get", updated_get)
    client = TestClient(main.app, headers=auth_headers)

    patched = client.patch(
        f"/cases/{OPEN_LOW}",
        json={"priority": "high"},
    )

    assert patched.status_code == 200
    assert patched.json()["priority"] == "high"
    assert OPEN_LOW in ids(client.get("/cases?priority=high"))
    assert OPEN_LOW not in ids(client.get("/cases?priority=low"))
