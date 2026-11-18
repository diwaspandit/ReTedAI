import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app import auth, case_client, llm, main, rag, schemas
from app.main import app

CASE_ID = UUID("12345678-1234-5678-1234-567812345678")


@pytest.fixture
def analysis_api():
    user = auth.CurrentUser(id="test-user", roles=["analyst"], token="test-token")
    previous_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[auth.get_current_user] = lambda: user
    try:
        with TestClient(app) as client:
            yield SimpleNamespace(
                client=client,
                main=main,
                case_client=case_client,
                llm=llm,
                rag=rag,
                schemas=schemas,
            )
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)


@pytest.fixture
def saved_analysis_api(analysis_api, monkeypatch):
    fetch_case = AsyncMock(return_value={"title": "Checkout latency"})
    get_latest_analysis = AsyncMock(return_value=None)
    analyze_case = AsyncMock()
    call_openai_analysis = AsyncMock()

    monkeypatch.setattr(analysis_api.main, "fetch_case", fetch_case)
    monkeypatch.setattr(analysis_api.main, "get_latest_analysis", get_latest_analysis)
    monkeypatch.setattr(analysis_api.main, "analyze_case", analyze_case)
    monkeypatch.setattr(analysis_api.rag, "call_openai_analysis", call_openai_analysis)

    yield SimpleNamespace(
        client=analysis_api.client,
        schemas=analysis_api.schemas,
        fetch_case=fetch_case,
        get_latest_analysis=get_latest_analysis,
    )

    analyze_case.assert_not_called()
    call_openai_analysis.assert_not_called()


def test_get_case_analysis_returns_saved_result_without_generation(saved_analysis_api) -> None:
    saved_analysis = saved_analysis_api.schemas.AnalysisResponse(
        case_id=CASE_ID,
        causes=["A recent deployment changed a dependency."],
        recommendations=[{"step": 1, "text": "Review the latest deployment."}],
        sources=["runbook-1"],
        source_model="test-model",
        generated_at="2026-01-01T00:00:00Z",
    )
    saved_analysis_api.get_latest_analysis.return_value = saved_analysis

    response = saved_analysis_api.client.get(f"/cases/{CASE_ID}/analysis")

    assert response.status_code == 200
    assert response.json() == saved_analysis.model_dump(mode="json")
    saved_analysis_api.fetch_case.assert_awaited_once_with(CASE_ID, "Bearer test-token")
    saved_analysis_api.get_latest_analysis.assert_awaited_once_with(CASE_ID)


def test_get_case_analysis_returns_not_found_when_no_analysis_exists(saved_analysis_api) -> None:
    response = saved_analysis_api.client.get(f"/cases/{CASE_ID}/analysis")

    assert response.status_code == 404
    assert response.json() == {"detail": "No analysis yet"}
    saved_analysis_api.fetch_case.assert_awaited_once_with(CASE_ID, "Bearer test-token")
    saved_analysis_api.get_latest_analysis.assert_awaited_once_with(CASE_ID)


def test_get_case_analysis_returns_not_found_for_missing_case(saved_analysis_api) -> None:
    saved_analysis_api.fetch_case.side_effect = case_client.CaseNotFound(str(CASE_ID))

    response = saved_analysis_api.client.get(f"/cases/{CASE_ID}/analysis")

    assert response.status_code == 404
    assert response.json() == {"detail": "Case not found"}
    saved_analysis_api.fetch_case.assert_awaited_once_with(CASE_ID, "Bearer test-token")
    saved_analysis_api.get_latest_analysis.assert_not_called()


def test_get_case_analysis_rejects_malformed_case_id_without_reading_storage(saved_analysis_api) -> None:
    response = saved_analysis_api.client.get("/cases/not-a-uuid/analysis")

    assert response.status_code == 404
    assert response.json() == {"detail": "Case not found"}
    saved_analysis_api.fetch_case.assert_not_called()
    saved_analysis_api.get_latest_analysis.assert_not_called()


def test_get_case_analysis_forbids_access_without_reading_storage(saved_analysis_api) -> None:
    saved_analysis_api.fetch_case.side_effect = case_client.DownstreamAuthError(403)

    response = saved_analysis_api.client.get(f"/cases/{CASE_ID}/analysis")

    assert response.status_code == 403
    assert response.json() == {"detail": "Not allowed by a downstream service"}
    saved_analysis_api.fetch_case.assert_awaited_once_with(CASE_ID, "Bearer test-token")
    saved_analysis_api.get_latest_analysis.assert_not_called()


@pytest.mark.parametrize(
    ("dependency", "error", "detail"),
    [
        (
            "fetch_case",
            case_client.CaseServiceUnavailable("private service details"),
            "Case service is unavailable",
        ),
        (
            "get_latest_analysis",
            main.AnalysisStoreUnavailable("private database details"),
            "Analysis store is unavailable",
        ),
    ],
)
def test_get_case_analysis_returns_safe_service_errors(
    saved_analysis_api, dependency, error, detail
) -> None:
    getattr(saved_analysis_api, dependency).side_effect = error

    response = saved_analysis_api.client.get(f"/cases/{CASE_ID}/analysis")

    assert response.status_code == 503
    assert response.json() == {"detail": detail}
    saved_analysis_api.fetch_case.assert_awaited_once_with(CASE_ID, "Bearer test-token")
    if dependency == "fetch_case":
        saved_analysis_api.get_latest_analysis.assert_not_called()
    else:
        saved_analysis_api.get_latest_analysis.assert_awaited_once_with(CASE_ID)


def test_analyze_case_returns_structured_result(analysis_api, monkeypatch) -> None:
    result = analysis_api.schemas.AnalysisResult(
        causes=["A recent deployment changed a dependency."],
        recommendations=[{"step": 1, "text": "Review the latest deployment."}],
    )

    async def fake_fetch_case(case_id, authorization):
        assert case_id == CASE_ID
        assert authorization == "Bearer test-token"
        return {
            "title": "Checkout latency",
            "description": "Requests are slow",
            "priority": "high",
            "status": "open",
        }

    async def fake_search_case_knowledge(case_id, authorization):
        assert case_id == CASE_ID
        assert authorization == "Bearer test-token"
        return ["Matched runbook"], ["runbook-1"]

    async def fake_call_openai_analysis(prompt):
        assert "Matched runbook" in prompt
        return result, "test-model"

    saved_analysis = analysis_api.schemas.AnalysisResponse(
        case_id=CASE_ID,
        causes=result.causes,
        recommendations=result.recommendations,
        sources=["runbook-1"],
        source_model="test-model",
        generated_at="2026-01-01T00:00:00Z",
    )
    save_analysis = AsyncMock(return_value=saved_analysis)

    monkeypatch.setattr(analysis_api.rag, "fetch_case", fake_fetch_case)
    monkeypatch.setattr(analysis_api.rag, "search_case_knowledge", fake_search_case_knowledge)
    monkeypatch.setattr(
        analysis_api.rag, "call_openai_analysis", fake_call_openai_analysis
    )
    monkeypatch.setattr(analysis_api.rag, "save_analysis", save_analysis)

    response = analysis_api.client.post(f"/cases/{CASE_ID}/analyze")

    save_analysis.assert_awaited_once_with(
        CASE_ID, "test-user", result, ["runbook-1"], "test-model"
    )
    assert response.status_code == 200
    assert response.json()["case_id"] == str(CASE_ID)
    assert response.json()["causes"] == result.causes
    assert response.json()["recommendations"] == [
        {"step": 1, "text": "Review the latest deployment."}
    ]
    assert response.json()["sources"] == ["runbook-1"]
    assert response.json()["source_model"] == "test-model"


def test_analyze_case_returns_not_found_for_missing_case(
    analysis_api, monkeypatch
) -> None:
    async def missing_case(case_id, authorization):
        raise analysis_api.case_client.CaseNotFound(str(case_id))

    monkeypatch.setattr(analysis_api.rag, "fetch_case", missing_case)

    response = analysis_api.client.post(f"/cases/{CASE_ID}/analyze")

    assert response.status_code == 404
    assert response.json() == {"detail": "Case not found"}


def test_analyze_case_returns_bad_gateway_for_provider_error(
    analysis_api, monkeypatch
) -> None:
    async def fake_fetch_case(case_id, authorization):
        return {
            "title": "Checkout latency",
            "description": "Requests are slow",
            "priority": "high",
            "status": "open",
        }

    async def fake_search_case_knowledge(case_id, authorization):
        assert case_id == CASE_ID
        assert authorization == "Bearer test-token"
        return [], []

    class FakeResponses:
        async def parse(self, **kwargs):
            raise analysis_api.llm.OpenAIError("provider details stay server-side")

    class FakeOpenAIClient:
        responses = FakeResponses()

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

    monkeypatch.setattr(analysis_api.rag, "fetch_case", fake_fetch_case)
    monkeypatch.setattr(analysis_api.rag, "search_case_knowledge", fake_search_case_knowledge)
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setattr(
        analysis_api.llm,
        "AsyncOpenAI",
        lambda **kwargs: FakeOpenAIClient(),
    )

    response = analysis_api.client.post(f"/cases/{CASE_ID}/analyze")

    assert response.status_code == 502
    assert response.json() == {
        "detail": "A new AI analysis could not be generated because the AI service is unavailable."
    }


def test_failed_regeneration_preserves_previous_analysis_for_get(
    analysis_api, monkeypatch
) -> None:
    result = analysis_api.schemas.AnalysisResult(
        causes=["A recent deployment changed a dependency."],
        recommendations=[{"step": 1, "text": "Review the latest deployment."}],
    )
    saved_analyses = {}

    async def fake_save_analysis(case_id, requested_by, result, sources, source_model):
        saved = analysis_api.schemas.AnalysisResponse(
            case_id=case_id,
            **result.model_dump(),
            sources=sources,
            source_model=source_model,
            generated_at="2026-01-01T00:00:00Z",
        )
        saved_analyses[case_id] = saved
        return saved

    fetch_case = AsyncMock(return_value={
        "title": "Checkout latency",
        "description": "Requests are slow",
        "priority": "high",
        "status": "open",
    })
    search_knowledge = AsyncMock(return_value=(["Matched runbook"], ["runbook-1"]))
    call_openai_analysis = AsyncMock(side_effect=[
        (result, "test-model"),
        analysis_api.llm.AnalysisProviderError("provider details stay server-side"),
    ])
    save_analysis = AsyncMock(side_effect=fake_save_analysis)
    get_latest_analysis = AsyncMock(side_effect=lambda case_id: saved_analyses.get(case_id))

    monkeypatch.setattr(analysis_api.rag, "fetch_case", fetch_case)
    monkeypatch.setattr(analysis_api.main, "fetch_case", fetch_case)
    monkeypatch.setattr(analysis_api.rag, "search_case_knowledge", search_knowledge)
    monkeypatch.setattr(analysis_api.rag, "call_openai_analysis", call_openai_analysis)
    monkeypatch.setattr(analysis_api.rag, "save_analysis", save_analysis)
    monkeypatch.setattr(analysis_api.main, "get_latest_analysis", get_latest_analysis)

    initial_response = analysis_api.client.post(f"/cases/{CASE_ID}/analyze")
    assert initial_response.status_code == 200
    original_analysis = initial_response.json()

    failed_response = analysis_api.client.post(f"/cases/{CASE_ID}/analyze")
    assert failed_response.status_code == 502
    assert failed_response.json() == {
        "detail": "A new AI analysis could not be generated because the AI service is unavailable."
    }

    retrieved_response = analysis_api.client.get(f"/cases/{CASE_ID}/analysis")
    assert retrieved_response.status_code == 200
    assert retrieved_response.json() == original_analysis
    save_analysis.assert_awaited_once_with(
        CASE_ID, "test-user", result, ["runbook-1"], "test-model"
    )
    get_latest_analysis.assert_awaited_once_with(CASE_ID)
    assert call_openai_analysis.await_count == 2


def test_openai_unparsed_response_is_reported_as_provider_error(
    analysis_api, monkeypatch
) -> None:
    class FakeResponses:
        async def parse(self, **kwargs):
            return SimpleNamespace(output_parsed=None)

    class FakeOpenAIClient:
        responses = FakeResponses()

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setattr(
        analysis_api.llm,
        "AsyncOpenAI",
        lambda **kwargs: FakeOpenAIClient(),
    )

    async def call_provider():
        with pytest.raises(
            analysis_api.llm.AnalysisProviderError,
            match="OpenAI returned no analysis",
        ):
            await analysis_api.llm.call_openai_analysis("test prompt")

    asyncio.run(call_provider())


def test_analyze_case_returns_bad_gateway_for_malformed_openai_response(
    analysis_api, monkeypatch
) -> None:
    async def fake_fetch_case(case_id, authorization):
        return {
            "title": "Checkout latency",
            "description": "Requests are slow",
            "priority": "high",
            "status": "open",
        }

    async def fake_search_case_knowledge(case_id, authorization):
        assert case_id == CASE_ID
        assert authorization == "Bearer test-token"
        return [], []

    class FakeResponses:
        async def parse(self, **kwargs):
            return analysis_api.schemas.AnalysisResult.model_validate(
                {"causes": [], "recommendations": []}
            )

    class FakeOpenAIClient:
        responses = FakeResponses()

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc_value, traceback):
            return None

    monkeypatch.setattr(analysis_api.rag, "fetch_case", fake_fetch_case)
    monkeypatch.setattr(analysis_api.rag, "search_case_knowledge", fake_search_case_knowledge)
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setattr(
        analysis_api.llm,
        "AsyncOpenAI",
        lambda **kwargs: FakeOpenAIClient(),
    )

    response = analysis_api.client.post(f"/cases/{CASE_ID}/analyze")

    assert response.status_code == 502
    assert response.json() == {
        "detail": "A new AI analysis could not be generated because the AI service is unavailable."
    }
