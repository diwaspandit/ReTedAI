"""PostgreSQL integration tests for saved AI analyses.

Requires TEST_DATABASE_URL for a dedicated database with db/init/04_ai_svc.sql applied.
"""

import asyncio
import json
import os
import sys
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest

from shared import auth

from app import db, llm, rag
from app.schemas import AnalysisResult

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not os.environ.get("TEST_DATABASE_URL"),
        reason="TEST_DATABASE_URL must point to a dedicated test database",
    ),
]


@pytest.fixture(autouse=True)
def use_test_database(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", os.environ["TEST_DATABASE_URL"])


def run_database(coroutine):
    """Use Psycopg's supported event loop for async database tests on Windows."""
    loop_factory = asyncio.SelectorEventLoop if sys.platform == "win32" else None
    return asyncio.run(coroutine, loop_factory=loop_factory)


@pytest.fixture
def analysis_store():
    """Give the additional scenarios unique rows and close each async pool on its loop."""
    psycopg = pytest.importorskip("psycopg")
    requested_by = f"integration-{uuid4().hex}"

    def run(coroutine):
        async def run_and_close_pool():
            try:
                return await coroutine
            finally:
                if db._pool is not None:
                    await db._pool.close()
                    db._pool = None

        return run_database(run_and_close_pool())

    try:
        yield SimpleNamespace(
            case_id=uuid4(),
            requested_by=requested_by,
            run=run,
            result=AnalysisResult(
                causes=["The original saved cause."],
                recommendations=[{"step": 1, "text": "Review the saved finding."}],
            ),
        )
    finally:
        with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
            connection.execute(
                "DELETE FROM ai_svc.analyses WHERE requested_by = %s", (requested_by,)
            )


def test_save_analysis_persists_correct_case_id() -> None:
    case_id = uuid4()
    result = AnalysisResult(
        causes=["A persisted integration-test cause."],
        recommendations=[{"step": 1, "text": "Verify the saved row."}],
    )

    requested_by = f"integration-{uuid4().hex}"
    psycopg = pytest.importorskip("psycopg")

    async def save_and_close_pool() -> None:
        try:
            await db.save_analysis(
                case_id,
                requested_by,
                result,
                [],
                "integration-test-model",
            )
        finally:
            if db._pool is not None:
                await db._pool.close()
                db._pool = None

    try:
        run_database(save_and_close_pool())

        with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
            row = connection.execute(
                "SELECT case_id FROM ai_svc.analyses "
                "WHERE requested_by = %s ORDER BY generated_at DESC LIMIT 1",
                (requested_by,),
            ).fetchone()

        assert row is not None, "No saved analysis row found"
        assert row[0] == case_id
    finally:
        with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
            connection.execute(
                "DELETE FROM ai_svc.analyses WHERE requested_by = %s",
                (requested_by,),
            )


def test_save_and_retrieve_analysis_preserves_content() -> None:
    case_id = uuid4()
    result = AnalysisResult(
        causes=["A retrievable integration-test cause."],
        recommendations=[{"step": 2, "text": "Verify the retrieved analysis."}],
    )

    requested_by = f"integration-{uuid4().hex}"
    sources = ["runbook-1", "runbook-2"]
    source_model = "integration-test-model"
    psycopg = pytest.importorskip("psycopg")

    async def save_retrieve_and_close_pool():
        try:
            saved = await db.save_analysis(
                case_id,
                requested_by,
                result,
                sources,
                source_model,
            )
            return saved, await db.get_latest_analysis(case_id)
        finally:
            if db._pool is not None:
                await db._pool.close()
                db._pool = None

    try:
        saved, retrieved = run_database(save_retrieve_and_close_pool())

        assert retrieved is not None
        assert retrieved.case_id == case_id
        assert retrieved.causes == result.causes
        assert [recommendation.model_dump() for recommendation in retrieved.recommendations] == [
            recommendation.model_dump() for recommendation in result.recommendations
        ]
        assert saved.sources == retrieved.sources == sources
        assert saved.source_model == retrieved.source_model == source_model
        with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
            stored = connection.execute(
                "SELECT sources, source_model, generated_at FROM ai_svc.analyses "
                "WHERE requested_by = %s",
                (requested_by,),
            ).fetchone()
        assert stored is not None
        assert stored[0] == sources
        assert stored[1] == source_model
        assert saved.generated_at == retrieved.generated_at == stored[2]
    finally:
        with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
            connection.execute(
                "DELETE FROM ai_svc.analyses WHERE requested_by = %s",
                (requested_by,),
            )


def test_save_analysis_sets_server_generated_at() -> None:
    case_id = uuid4()
    requested_by = f"integration-{uuid4().hex}"
    old_timestamp = datetime(2000, 1, 1, tzinfo=timezone.utc)
    psycopg = pytest.importorskip("psycopg")

    try:
        with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
            connection.execute(
                """
                INSERT INTO ai_svc.analyses
                    (id, case_id, requested_by, causes, recommendations, sources,
                     source_model, generated_at)
                VALUES (%s, %s, %s, %s::jsonb, %s::jsonb, %s::jsonb, %s, %s)
                """,
                (
                    uuid4(),
                    case_id,
                    requested_by,
                    json.dumps(["A timestamped integration-test cause."]),
                    json.dumps([{"step": 3, "text": "Verify the server timestamp."}]),
                    json.dumps([]),
                    "integration-test-model",
                    old_timestamp,
                ),
            )
            stored = connection.execute(
                "SELECT generated_at FROM ai_svc.analyses WHERE requested_by = %s",
                (requested_by,),
            ).fetchone()

        assert stored is not None
        assert stored[0] != old_timestamp
        assert stored[0] > old_timestamp
    finally:
        with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
            connection.execute(
                "DELETE FROM ai_svc.analyses WHERE requested_by = %s",
                (requested_by,),
            )


def test_get_latest_analysis_returns_newest_saved_run() -> None:
    case_id = uuid4()
    requested_by = f"integration-{uuid4().hex}"
    first_result = AnalysisResult(
        causes=["The original cause."],
        recommendations=[{"step": 1, "text": "Review the original recommendation."}],
    )
    latest_result = AnalysisResult(
        causes=["The updated cause."],
        recommendations=[{"step": 1, "text": "Review the updated recommendation."}],
    )
    psycopg = pytest.importorskip("psycopg")

    async def save_retrieve_and_close_pool():
        try:
            first = await db.save_analysis(
                case_id, requested_by, first_result, ["original-source"], "original-model"
            )
            latest = await db.save_analysis(
                case_id, requested_by, latest_result, ["updated-source"], "updated-model"
            )
            return first, latest, await db.get_latest_analysis(case_id)
        finally:
            if db._pool is not None:
                await db._pool.close()
                db._pool = None

    try:
        first, latest, retrieved = run_database(save_retrieve_and_close_pool())

        assert latest.generated_at > first.generated_at
        assert retrieved is not None
        assert retrieved.model_dump() == latest.model_dump()
        with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
            count = connection.execute(
                "SELECT COUNT(*) FROM ai_svc.analyses WHERE requested_by = %s",
                (requested_by,),
            ).fetchone()
        assert count == (2,)
    finally:
        with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
            connection.execute(
                "DELETE FROM ai_svc.analyses WHERE requested_by = %s",
                (requested_by,),
            )


def test_analyses_are_isolated_by_case() -> None:
    first_case_id = uuid4()
    second_case_id = uuid4()
    requested_by = f"integration-{uuid4().hex}"
    first_result = AnalysisResult(
        causes=["First case cause."],
        recommendations=[{"step": 1, "text": "Fix the first case."}],
    )
    second_result = AnalysisResult(
        causes=["Second case cause."],
        recommendations=[{"step": 2, "text": "Fix the second case."}],
    )
    psycopg = pytest.importorskip("psycopg")

    async def save_retrieve_and_close_pool():
        try:
            await db.save_analysis(
                first_case_id, requested_by, first_result, [], "integration-test-model"
            )
            await db.save_analysis(
                second_case_id, requested_by, second_result, [], "integration-test-model"
            )
            return (
                await db.get_latest_analysis(first_case_id),
                await db.get_latest_analysis(second_case_id),
            )
        finally:
            if db._pool is not None:
                await db._pool.close()
                db._pool = None

    try:
        first, second = run_database(save_retrieve_and_close_pool())

        assert first is not None
        assert first.case_id == first_case_id
        assert first.causes == first_result.causes
        assert [item.model_dump() for item in first.recommendations] == [
            item.model_dump() for item in first_result.recommendations
        ]

        assert second is not None
        assert second.case_id == second_case_id
        assert second.causes == second_result.causes
        assert [item.model_dump() for item in second.recommendations] == [
            item.model_dump() for item in second_result.recommendations
        ]
    finally:
        with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
            connection.execute(
                "DELETE FROM ai_svc.analyses WHERE requested_by = %s",
                (requested_by,),
            )


def test_get_latest_analysis_returns_none_for_case_without_saved_runs(analysis_store) -> None:
    async def save_another_case_and_retrieve_missing_case():
        await db.save_analysis(
            uuid4(), analysis_store.requested_by, analysis_store.result, [], "test-model"
        )
        return await db.get_latest_analysis(analysis_store.case_id)

    assert analysis_store.run(save_another_case_and_retrieve_missing_case()) is None


@pytest.mark.parametrize("failure", ["provider", "database"])
def test_failed_regeneration_preserves_previous_saved_analysis(
    analysis_store, monkeypatch, failure
) -> None:
    monkeypatch.setattr(rag, "fetch_case", AsyncMock(return_value={
        "title": "Checkout latency",
        "description": "Requests are slow",
        "priority": "high",
        "status": "open",
    }))
    monkeypatch.setattr(rag, "search_case_knowledge", AsyncMock(return_value=([], [])))
    provider = AsyncMock(return_value=(
        AnalysisResult(
            causes=["An unsuccessful replacement."],
            recommendations=[{"step": 1, "text": "This run must not be persisted."}],
        ),
        "",  # A real database check rejects the missing model name.
    ))
    if failure == "provider":
        provider.side_effect = llm.AnalysisProviderError("provider unavailable")
    monkeypatch.setattr(rag, "call_openai_analysis", provider)
    save = AsyncMock(wraps=db.save_analysis)
    monkeypatch.setattr(rag, "save_analysis", save)
    user = auth.CurrentUser(id=analysis_store.requested_by, roles=["analyst"], token="test-token")

    async def save_attempt_failed_run_and_retrieve():
        original = await db.save_analysis(
            analysis_store.case_id, analysis_store.requested_by,
            analysis_store.result, ["original-runbook"], "original-model",
        )
        expected_error = llm.AnalysisProviderError if failure == "provider" else db.AnalysisStoreUnavailable
        with pytest.raises(expected_error):
            await rag.analyze_case(analysis_store.case_id, user)
        return original, await db.get_latest_analysis(analysis_store.case_id)

    original, retrieved = analysis_store.run(save_attempt_failed_run_and_retrieve())

    assert retrieved == original  # Includes unchanged content, sources, model, and timestamp.
    provider.assert_awaited_once()
    if failure == "provider":
        save.assert_not_called()
    else:
        save.assert_awaited_once()
    psycopg = pytest.importorskip("psycopg")
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM ai_svc.analyses WHERE case_id = %s",
            (analysis_store.case_id,),
        ).fetchone()[0]
    assert count == 1
