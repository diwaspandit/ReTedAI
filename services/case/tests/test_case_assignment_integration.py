"""PostgreSQL integration tests for case assignment (SCRUM-30 Task 5).

These run against the real repository and database. They need TEST_DATABASE_URL and
the case_svc tables, and they are skipped otherwise. Every case gets a unique
title marker and is deleted afterwards.
"""

import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from shared.auth import CurrentUser
from app.db import AVAILABLE_ENGINEERS
from app.db import repository as real_repository
from app.main import app
from app.schemas import CreateCaseRequest

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL is required"),
]

ANALYST = CurrentUser(id="assignment-integration", roles=["analyst"])
MAYA = AVAILABLE_ENGINEERS[0]
NOAH = AVAILABLE_ENGINEERS[1]


@pytest.fixture(autouse=True)
def use_test_database(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])


@pytest.fixture
def created_ids():
    ids: list[str] = []
    yield ids
    if ids:
        with real_repository._get_pool().connection() as connection:
            connection.execute("DELETE FROM case_svc.cases WHERE id = ANY(%s::uuid[])", (ids,))


@pytest.fixture
def case_id(created_ids) -> str:
    item = real_repository.create(
        CreateCaseRequest(
            title=f"assign-{uuid4().hex[:8]} queue backlog",
            description="The support queue is growing and needs an owner.",
            priority="high",
        ),
        ANALYST,
    )
    created_ids.append(item.id)
    return item.id


@pytest.fixture
def client(auth_headers) -> TestClient:
    return TestClient(app, headers=auth_headers)


def assign(client: TestClient, case_id: str, engineer_id: str):
    return client.post(
        f"/cases/{case_id}/assign",
        json={"assignee_id": engineer_id},
    )


def stored_assignee(case_id: str) -> tuple:
    """Read the assignee straight from PostgreSQL, bypassing the repository."""
    with real_repository._get_pool().connection() as connection:
        row = connection.execute(
            "SELECT assigned_to, assigned_at FROM case_svc.cases WHERE id = %s",
            (case_id,),
        ).fetchone()
    return row["assigned_to"], row["assigned_at"]


def test_assigned_engineer_is_saved_to_postgresql(client, case_id) -> None:
    response = assign(client, case_id, MAYA.id)

    assert response.status_code == 200
    assigned_to, assigned_at = stored_assignee(case_id)
    assert assigned_to == MAYA.id
    assert assigned_at is not None


def test_retrieved_case_returns_the_assigned_engineer(client, case_id) -> None:
    assign(client, case_id, MAYA.id)

    body = client.get(f"/cases/{case_id}").json()

    assert body["assigned_engineer"]["id"] == MAYA.id
    assert body["assigned_engineer"]["name"] == MAYA.name


def test_unassigned_case_has_no_engineer_on_retrieval(client, case_id) -> None:
    body = client.get(f"/cases/{case_id}").json()

    assert body["assigned_engineer"] is None
    assert body["assigned_to"] is None


def test_reassignment_replaces_the_stored_assignee(client, case_id) -> None:
    assign(client, case_id, MAYA.id)

    response = assign(client, case_id, NOAH.id)

    assert response.status_code == 200
    assert stored_assignee(case_id)[0] == NOAH.id
    assert client.get(f"/cases/{case_id}").json()["assigned_engineer"]["id"] == NOAH.id


def test_reassignment_keeps_both_assignments_in_the_history(client, case_id) -> None:
    assign(client, case_id, MAYA.id)
    assign(client, case_id, NOAH.id)

    actions = [item["action"] for item in client.get(f"/cases/{case_id}").json()["actions"]]

    assert f"case.assigned: {MAYA.name}" in actions
    assert f"case.assigned: {NOAH.name}" in actions


def test_nonexistent_engineer_leaves_the_stored_assignee_unchanged(client, case_id) -> None:
    assign(client, case_id, MAYA.id)
    before = stored_assignee(case_id)

    response = assign(client, case_id, "nobody")

    assert response.status_code == 422
    assert stored_assignee(case_id) == before


def test_assignment_to_unknown_case_returns_404(client) -> None:
    response = assign(client, str(uuid4()), MAYA.id)

    assert response.status_code == 404
