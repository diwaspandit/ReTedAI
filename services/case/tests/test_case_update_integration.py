"""PostgreSQL integration tests for the case update endpoint (SCRUM-21 Task 5).

These run against the real repository and database. They need TEST_DATABASE_URL and
the case_svc tables, and they are skipped otherwise. Every case gets a unique
title marker and is deleted afterwards.
"""

import os
import time
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from shared.auth import CurrentUser
from app.db import repository as real_repository
from app.main import app
from app.schemas import CreateCaseRequest

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(not os.environ.get("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL is required"),
]

ANALYST = CurrentUser(id="update-integration", roles=["analyst"])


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
            title=f"update-{uuid4().hex[:8]} original title",
            description="The original description used by the update tests.",
            priority="medium",
        ),
        ANALYST,
    )
    created_ids.append(item.id)
    return item.id


@pytest.fixture
def client(auth_headers) -> TestClient:
    return TestClient(app, headers=auth_headers)


def stored_row(case_id: str) -> dict:
    """Read the row straight from PostgreSQL, bypassing the repository."""
    with real_repository._get_pool().connection() as connection:
        row = connection.execute(
            "SELECT title, description, priority, status FROM case_svc.cases WHERE id = %s",
            (case_id,),
        ).fetchone()
    return dict(row)


def test_title_update_is_saved_to_postgresql(client, case_id) -> None:
    response = client.patch(f"/cases/{case_id}", json={"title": "Corrected title"})

    assert response.status_code == 200
    assert stored_row(case_id)["title"] == "Corrected title"


def test_description_priority_and_status_are_saved_to_postgresql(client, case_id) -> None:
    response = client.patch(
        f"/cases/{case_id}",
        json={
            "description": "A corrected description that is long enough.",
            "priority": "critical",
            "status": "approved",
        },
    )

    assert response.status_code == 200
    row = stored_row(case_id)
    assert row["description"] == "A corrected description that is long enough."
    assert row["priority"] == "critical"
    assert row["status"] == "approved"


def test_updated_at_changes_after_a_successful_update(client, case_id) -> None:
    before = client.get(f"/cases/{case_id}").json()["updated_at"]
    time.sleep(0.01)

    client.patch(f"/cases/{case_id}", json={"title": "Timestamp changes"})

    after = client.get(f"/cases/{case_id}").json()["updated_at"]
    assert after > before


def test_failed_update_leaves_the_stored_case_unchanged(client, case_id) -> None:
    before = stored_row(case_id)

    response = client.patch(f"/cases/{case_id}", json={"title": "ab"})

    assert response.status_code == 422
    assert stored_row(case_id) == before


def test_get_after_update_returns_the_new_values(client, case_id) -> None:
    client.patch(f"/cases/{case_id}", json={"title": "Reopened title", "priority": "low"})

    reopened = client.get(f"/cases/{case_id}").json()

    assert reopened["title"] == "Reopened title"
    assert reopened["priority"] == "low"


def test_update_is_recorded_in_the_case_history(client, case_id) -> None:
    client.patch(
        f"/cases/{case_id}",
        json={"title": "Audited title"},
    )

    actions = client.get(f"/cases/{case_id}").json()["actions"]
    update = [item for item in actions if item["action"] == "case.updated: title"]
    assert update and update[-1]["actor"] == "analyst-user"


def test_unknown_case_returns_404_and_changes_nothing(client, created_ids) -> None:
    missing = str(uuid4())

    response = client.patch(f"/cases/{missing}", json={"title": "Nobody home"})

    assert response.status_code == 404
    assert real_repository.get(missing) is None
