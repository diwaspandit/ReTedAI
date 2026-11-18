"""PostgreSQL integration tests for case retrieval, filtering, and list updates (SCRUM-66).

These run against the real CaseRepository and case_svc tables. The API route
filters repository results in Python; a separate test checks repository SQL
filters directly. The suite requires TEST_DATABASE_URL and is skipped otherwise.

Every case created here gets a unique marker in its title and is deleted afterwards,
so the test never depends on or changes the seed data.
"""

import os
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

ANALYST = CurrentUser(id="integration-test", roles=["analyst"])
@pytest.fixture(autouse=True)
def use_test_database(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])


@pytest.fixture
def marker() -> str:
    return f"it-{uuid4().hex[:10]}"


@pytest.fixture
def created_ids():
    """Collects ids created by a test so they can be deleted afterwards."""
    ids: list[str] = []
    yield ids
    if ids:
        with real_repository._get_pool().connection() as connection:
            connection.execute("DELETE FROM case_svc.cases WHERE id = ANY(%s::uuid[])", (ids,))


@pytest.fixture
def cases(marker, created_ids):
    """Three cases: open/high, open/low, and a case that will be resolved by the tests."""
    def make(suffix: str, priority: str) -> str:
        item = real_repository.create(
            CreateCaseRequest(
                title=f"{marker} {suffix}",
                description=f"Integration case {suffix} for list filtering.",
                priority=priority,
            ),
            ANALYST,
        )
        created_ids.append(item.id)
        return item.id

    return {
        "high": make("high", "high"),
        "low": make("low", "low"),
        "spare": make("spare", "medium"),
    }


@pytest.fixture
def client(auth_headers) -> TestClient:
    return TestClient(app, headers=auth_headers)


def ids_for(
    client: TestClient,
    query: str,
    cases_by_name: dict,
    headers: dict[str, str] | None = None,
) -> set[str]:
    """Case ids from the route that belong to this test, so the seed data is ignored."""
    response = client.get(f"/cases?{query}", headers=headers)
    assert response.status_code == 200
    ours = set(cases_by_name.values())
    return {item["id"] for item in response.json() if item["id"] in ours}


def test_new_cases_are_retrieved_by_id(client, cases) -> None:
    response = client.get(f"/cases/{cases['high']}")

    assert response.status_code == 200
    assert response.json()["priority"] == "high"
    assert response.json()["status"] == "open"


def test_status_filter_returns_only_open_cases(client, cases) -> None:
    open_ids = ids_for(client, "status=open", cases)

    assert open_ids == {cases["high"], cases["low"], cases["spare"]}


def test_priority_filter_returns_only_matching_cases(client, cases) -> None:
    assert ids_for(client, "priority=high", cases) == {cases["high"]}
    assert ids_for(client, "priority=low", cases) == {cases["low"]}


def test_combined_filters_are_applied_together(client, cases) -> None:
    assert ids_for(client, "status=open&priority=medium", cases) == {cases["spare"]}
    assert ids_for(client, "status=resolved&priority=high", cases) == set()


def test_sql_filters_on_the_repository_match_the_route(cases) -> None:
    """The repository applies status and priority in SQL; check it directly too."""
    by_priority = {item.id for item in real_repository.list(priority="high")}
    by_status = {item.id for item in real_repository.list(status="open")}

    assert cases["high"] in by_priority
    assert cases["low"] not in by_priority
    assert {cases["high"], cases["low"], cases["spare"]} <= by_status


def test_approval_moves_a_case_between_status_filters(
    client: TestClient,
    cases: dict[str, str],
    signed_token_headers,
) -> None:
    approver_headers = signed_token_headers("approver")
    approved = client.post(
        f"/cases/{cases['high']}/approve",
        json={"note": "Validated by integration test"},
        headers=approver_headers,
    )

    assert approved.status_code == 200
    assert ids_for(client, "status=approved", cases, approver_headers) == {cases["high"]}
    assert cases["high"] not in ids_for(client, "status=open", cases, approver_headers)


def test_priority_update_is_reflected_in_the_priority_filter(client, cases) -> None:
    patched = client.patch(
        f"/cases/{cases['low']}",
        json={"priority": "critical"},
    )

    assert patched.status_code == 200
    assert patched.json()["priority"] == "critical"
    assert ids_for(client, "priority=critical", cases) == {cases["low"]}
    assert cases["low"] not in ids_for(client, "priority=low", cases)


def test_unknown_case_id_is_not_found_in_the_database(client) -> None:
    response = client.get(f"/cases/{uuid4()}")

    assert response.status_code == 404
