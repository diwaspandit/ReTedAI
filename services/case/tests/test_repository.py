"""Persistence tests for User Story 1 (SCRUM-6), written for SCRUM-61.

Two acceptance criteria are checked at the storage layer:

AC3  Creating a case generates a unique case ID.
AC4  The case is stored and can be retrieved afterwards.

These test the repository interface against the in-memory fake and the current
PostgreSQL implementation:

- memory:   MemoryCaseRepository (tests/fakes.py). Always runs.
- postgres: CaseRepository (app/db.py). Runs only when TEST_DATABASE_URL is set.
"""

import os
import time
from uuid import uuid4

import pytest

from shared.auth import CurrentUser
from app.db import CaseRepository
from app.schemas import CreateCaseRequest
from fakes import MemoryCaseRepository

USER = CurrentUser(id="tester", roles=["analyst"])


def memory_repo() -> MemoryCaseRepository:
    return MemoryCaseRepository()


def postgres_repo(monkeypatch) -> CaseRepository:
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("set TEST_DATABASE_URL to run the PostgreSQL tests")
    monkeypatch.setenv("DATABASE_URL", url)
    return CaseRepository()


@pytest.fixture(
    params=[
        pytest.param("memory", id="memory"),
        pytest.param("postgres", id="postgres", marks=pytest.mark.integration),
    ]
)
def any_repo(request, monkeypatch):
    is_postgres = request.param == "postgres"
    repo = postgres_repo(monkeypatch) if is_postgres else memory_repo()
    created_ids: list[str] = []

    if is_postgres:
        original_create = repo.create

        def create_and_track(payload, user):
            created = original_create(payload, user)
            created_ids.append(created.id)
            return created

        monkeypatch.setattr(repo, "create", create_and_track)

    yield repo

    if is_postgres:
        pool = repo._get_pool()
        try:
            if created_ids:
                with pool.connection() as connection:
                    connection.execute(
                        "DELETE FROM case_svc.cases WHERE id = ANY(%s::uuid[])",
                        (created_ids,),
                    )
        finally:
            pool.close()


@pytest.fixture
def new_case(valid_payload) -> CreateCaseRequest:
    return CreateCaseRequest(**valid_payload)


def test_ac4_create_then_get_returns_the_same_case(any_repo, new_case):
    created = any_repo.create(new_case, USER)

    fetched = any_repo.get(created.id)

    assert fetched is not None
    assert fetched.id == created.id
    assert fetched.title == new_case.title
    assert fetched.description == new_case.description


def test_ac4_unknown_id_returns_none(any_repo):
    assert any_repo.get(str(uuid4())) is None


def test_ac4_new_case_is_open(any_repo, new_case):
    created = any_repo.create(new_case, USER)

    assert created.status == "open"
    assert created.actions[0].action == "case.created"
    assert created.actions[0].actor == USER.id


def test_ac3_two_creates_do_not_collide(any_repo, new_case):
    first = any_repo.create(new_case, USER)
    second = any_repo.create(new_case, USER)

    assert first.id != second.id
    assert any_repo.get(first.id) is not None
    assert any_repo.get(second.id) is not None


def test_list_returns_newest_first(any_repo, new_case):
    older = any_repo.create(new_case, USER)
    # created_at has microsecond resolution and list() sorts on it. Two creates
    # in the same microsecond tie, and a stable reverse sort would return them
    # oldest-first, so give the clock something to separate.
    time.sleep(0.01)
    newer = any_repo.create(new_case, USER)

    ids = [case.id for case in any_repo.list()]

    assert ids.index(newer.id) < ids.index(older.id)


def test_ac1_new_fields_are_persisted(any_repo, new_case, valid_payload):
    fetched = any_repo.get(any_repo.create(new_case, USER).id)

    assert fetched.priority == valid_payload["priority"]
    assert fetched.description == valid_payload["description"]


@pytest.mark.integration
def test_ac4_case_survives_a_new_repository_instance(new_case, monkeypatch):
    """The real proof it reached PostgreSQL: a brand-new repository still finds it."""
    first_repo = postgres_repo(monkeypatch)
    second_repo = CaseRepository()
    created = first_repo.create(new_case, USER)

    try:
        assert second_repo.get(created.id) is not None
    finally:
        try:
            with first_repo._get_pool().connection() as connection:
                connection.execute(
                    "DELETE FROM case_svc.cases WHERE id = %s",
                    (created.id,),
                )
        finally:
            first_repo._get_pool().close()
            second_repo._get_pool().close()
