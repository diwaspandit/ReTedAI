import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID

import httpx
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from shared import auth

from app import case_client, db, llm, main, rag, schemas
from app.main import app

CASE_ID = UUID("12345678-1234-5678-1234-567812345678")
ANALYSIS_ENDPOINTS = [("GET", "analysis"), ("POST", "analyze")]


@pytest.fixture
def saved_analysis():
    return schemas.AnalysisResponse(
        case_id=CASE_ID,
        causes=["A recent deployment changed a dependency."],
        recommendations=[{"step": 1, "text": "Review the latest deployment."}],
        sources=["runbook-1"],
        source_model="test-model",
        generated_at="2026-01-01T00:00:00Z",
    )


@pytest.fixture
def backend_mocks(monkeypatch, saved_analysis):
    """Keep API tests independent of Case, Knowledge, OpenAI, and PostgreSQL."""
    mocks = SimpleNamespace(
        fetch_case=AsyncMock(return_value={
            "title": "Checkout latency",
            "description": "Requests are slow",
            "priority": "high",
            "status": "open",
        }),
        get_latest_analysis=AsyncMock(return_value=saved_analysis),
        search_case_knowledge=AsyncMock(return_value=(["Matched runbook"], ["runbook-1"])),
        call_openai_analysis=AsyncMock(return_value=(
            schemas.AnalysisResult(
                causes=saved_analysis.causes,
                recommendations=saved_analysis.recommendations,
            ),
            saved_analysis.source_model,
        )),
        save_analysis=AsyncMock(return_value=saved_analysis),
    )
    monkeypatch.setattr(main, "fetch_case", mocks.fetch_case)
    monkeypatch.setattr(rag, "fetch_case", mocks.fetch_case)
    monkeypatch.setattr(main, "get_latest_analysis", mocks.get_latest_analysis)
    monkeypatch.setattr(rag, "search_case_knowledge", mocks.search_case_knowledge)
    monkeypatch.setattr(rag, "call_openai_analysis", mocks.call_openai_analysis)
    monkeypatch.setattr(rag, "save_analysis", mocks.save_analysis)
    return mocks


@pytest.fixture(scope="module")
def token_material():
    return SimpleNamespace(
        signing_key=rsa.generate_private_key(public_exponent=65537, key_size=2048),
        other_key=rsa.generate_private_key(public_exponent=65537, key_size=2048),
    )


@pytest.fixture
def authenticated_api(token_material):
    """Use real token/role verification with a local signing key instead of Keycloak."""
    issuer = "https://issuer.test/realms/retedai"
    audience = "retedai-web"
    verifier = auth.TokenVerifier(
        issuer=issuer,
        audience=audience,
        get_signing_key=lambda _token: token_material.signing_key.public_key(),
    )

    def make_token(roles=("analyst",), *, expired=False, wrong_signature=False):
        expiration = datetime.now(timezone.utc) + timedelta(minutes=5)
        if expired:
            expiration = datetime.now(timezone.utc) - timedelta(seconds=auth.LEEWAY_SECONDS + 60)
        claims = {
            "iss": issuer,
            "aud": audience,
            "sub": "test-user",
            "exp": expiration,
            "typ": "Bearer",
            "azp": audience,
            "realm_access": {"roles": list(roles)},
        }
        key = token_material.other_key if wrong_signature else token_material.signing_key
        return jwt.encode(claims, key, algorithm="RS256")

    previous_overrides = app.dependency_overrides.copy()
    app.dependency_overrides.pop(auth.get_current_user, None)
    app.dependency_overrides[auth.get_verifier] = lambda: verifier
    try:
        with TestClient(app) as client:
            yield SimpleNamespace(client=client, make_token=make_token, verifier=verifier)
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)


def assert_no_generation(backend_mocks):
    backend_mocks.search_case_knowledge.assert_not_called()
    backend_mocks.call_openai_analysis.assert_not_called()
    backend_mocks.save_analysis.assert_not_called()


def assert_no_backend_calls(backend_mocks):
    backend_mocks.fetch_case.assert_not_called()
    backend_mocks.get_latest_analysis.assert_not_called()
    assert_no_generation(backend_mocks)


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


@pytest.mark.parametrize("method, action", ANALYSIS_ENDPOINTS)
def test_case_analysis_returns_not_found_for_missing_case(
    analysis_api, backend_mocks, method, action
) -> None:
    backend_mocks.fetch_case.side_effect = case_client.CaseNotFound(str(CASE_ID))

    response = analysis_api.client.request(method, f"/cases/{CASE_ID}/{action}")

    assert response.status_code == 404
    assert response.json() == {"detail": "Case not found"}
    backend_mocks.fetch_case.assert_awaited_once_with(CASE_ID, "Bearer test-token")
    backend_mocks.get_latest_analysis.assert_not_called()
    assert_no_generation(backend_mocks)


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


def test_get_saved_analysis_returns_saved_content_without_generating(
    analysis_api, backend_mocks, saved_analysis
) -> None:
    response = analysis_api.client.get(f"/cases/{CASE_ID}/analysis")

    assert response.status_code == 200
    assert response.json() == saved_analysis.model_dump(mode="json")
    backend_mocks.fetch_case.assert_awaited_once_with(CASE_ID, "Bearer test-token")
    backend_mocks.get_latest_analysis.assert_awaited_once_with(CASE_ID)
    assert_no_generation(backend_mocks)


def test_get_saved_analysis_returns_not_found_when_no_analysis_exists(
    analysis_api, backend_mocks
) -> None:
    backend_mocks.get_latest_analysis.return_value = None

    response = analysis_api.client.get(f"/cases/{CASE_ID}/analysis")

    assert response.status_code == 404
    assert response.json() == {"detail": "No analysis yet"}
    backend_mocks.fetch_case.assert_awaited_once_with(CASE_ID, "Bearer test-token")
    backend_mocks.get_latest_analysis.assert_awaited_once_with(CASE_ID)
    assert_no_generation(backend_mocks)


@pytest.mark.parametrize("method, action", ANALYSIS_ENDPOINTS)
@pytest.mark.parametrize("case_id", ["not-a-uuid", "12345"])
def test_case_analysis_rejects_invalid_case_id_before_backend_calls(
    analysis_api, backend_mocks, method, action, case_id
) -> None:
    response = analysis_api.client.request(method, f"/cases/{case_id}/{action}")

    assert response.status_code == 404
    assert response.json() == {"detail": "Case not found"}
    assert_no_backend_calls(backend_mocks)


@pytest.mark.parametrize("method, action", ANALYSIS_ENDPOINTS)
def test_case_analysis_rejects_omitted_case_id(
    analysis_api, backend_mocks, method, action
) -> None:
    response = analysis_api.client.request(method, f"/cases//{action}")

    assert response.status_code == 404
    assert_no_backend_calls(backend_mocks)


@pytest.mark.parametrize("method, action", ANALYSIS_ENDPOINTS)
def test_case_analysis_returns_503_when_case_service_is_unavailable(
    analysis_api, backend_mocks, method, action
) -> None:
    backend_mocks.fetch_case.side_effect = case_client.CaseServiceUnavailable(
        "private upstream connection details"
    )

    response = analysis_api.client.request(method, f"/cases/{CASE_ID}/{action}")

    assert response.status_code == 503
    assert response.json() == {"detail": "Case service is unavailable"}
    backend_mocks.get_latest_analysis.assert_not_called()
    assert_no_generation(backend_mocks)


def test_get_saved_analysis_returns_503_when_database_read_fails(
    analysis_api, backend_mocks
) -> None:
    backend_mocks.get_latest_analysis.side_effect = db.AnalysisStoreUnavailable(
        "private database connection details"
    )

    response = analysis_api.client.get(f"/cases/{CASE_ID}/analysis")

    assert response.status_code == 503
    assert response.json() == {"detail": "Analysis store is unavailable"}
    backend_mocks.fetch_case.assert_awaited_once_with(CASE_ID, "Bearer test-token")
    backend_mocks.get_latest_analysis.assert_awaited_once_with(CASE_ID)
    assert_no_generation(backend_mocks)


def test_analyze_case_returns_503_when_database_save_fails(
    analysis_api, backend_mocks
) -> None:
    backend_mocks.save_analysis.side_effect = db.AnalysisStoreUnavailable(
        "private database constraint details"
    )

    response = analysis_api.client.post(f"/cases/{CASE_ID}/analyze")

    assert response.status_code == 503
    assert response.json() == {"detail": "Analysis could not be saved"}
    backend_mocks.call_openai_analysis.assert_awaited_once()
    backend_mocks.save_analysis.assert_awaited_once()
    backend_mocks.get_latest_analysis.assert_not_called()


@pytest.mark.parametrize("method, action", ANALYSIS_ENDPOINTS)
@pytest.mark.parametrize("status_code", [401, 403])
def test_case_access_denial_is_propagated_without_reading_saved_analysis(
    analysis_api, backend_mocks, method, action, status_code
) -> None:
    backend_mocks.fetch_case.side_effect = case_client.DownstreamAuthError(status_code)

    response = analysis_api.client.request(method, f"/cases/{CASE_ID}/{action}")

    assert response.status_code == status_code
    assert response.json() == {"detail": (
        "Invalid or expired token" if status_code == 401
        else "Not allowed by a downstream service"
    )}
    if status_code == 401:
        assert response.headers["www-authenticate"] == "Bearer"
    backend_mocks.fetch_case.assert_awaited_once_with(CASE_ID, "Bearer test-token")
    backend_mocks.get_latest_analysis.assert_not_called()
    assert_no_generation(backend_mocks)


@pytest.mark.parametrize("status_code", [401, 403])
def test_knowledge_access_denial_prevents_generation_and_saving(
    analysis_api, backend_mocks, status_code
) -> None:
    backend_mocks.search_case_knowledge.side_effect = case_client.DownstreamAuthError(status_code)

    response = analysis_api.client.post(f"/cases/{CASE_ID}/analyze")

    assert response.status_code == status_code
    assert response.json() == {"detail": (
        "Invalid or expired token" if status_code == 401
        else "Not allowed by a downstream service"
    )}
    if status_code == 401:
        assert response.headers["www-authenticate"] == "Bearer"
    backend_mocks.search_case_knowledge.assert_awaited_once_with(CASE_ID, "Bearer test-token")
    backend_mocks.call_openai_analysis.assert_not_called()
    backend_mocks.save_analysis.assert_not_called()
    backend_mocks.get_latest_analysis.assert_not_called()


@pytest.mark.parametrize("method, action", ANALYSIS_ENDPOINTS)
@pytest.mark.parametrize("token_kind", ["missing", "malformed", "expired", "wrong-signature"])
def test_case_analysis_rejects_missing_or_invalid_tokens_before_backend_calls(
    authenticated_api, backend_mocks, method, action, token_kind
) -> None:
    headers = {}
    if token_kind != "missing":
        token = "not-a-jwt" if token_kind == "malformed" else authenticated_api.make_token(
            expired=token_kind == "expired",
            wrong_signature=token_kind == "wrong-signature",
        )
        headers = {"Authorization": f"Bearer {token}"}

    response = authenticated_api.client.request(
        method, f"/cases/{CASE_ID}/{action}", headers=headers
    )

    assert response.status_code == 401
    assert response.json() == {"detail": (
        "Bearer token required" if token_kind == "missing" else "Invalid or expired token"
    )}
    assert response.headers["www-authenticate"] == "Bearer"
    assert_no_backend_calls(backend_mocks)


@pytest.mark.parametrize("method, action", ANALYSIS_ENDPOINTS)
@pytest.mark.parametrize("roles", [(), ("unsupported",)], ids=["no-roles", "unsupported-role"])
def test_case_analysis_rejects_tokens_without_a_supported_role(
    authenticated_api, backend_mocks, method, action, roles
) -> None:
    token = authenticated_api.make_token(roles)

    response = authenticated_api.client.request(
        method, f"/cases/{CASE_ID}/{action}", headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 403
    assert response.json() == {"detail": "ReTedAI role required"}
    assert_no_backend_calls(backend_mocks)


@pytest.mark.parametrize("method, action", ANALYSIS_ENDPOINTS)
@pytest.mark.parametrize("role", ["analyst", "approver", "admin"])
def test_case_analysis_accepts_each_supported_role_and_forwards_the_callers_token(
    authenticated_api, backend_mocks, saved_analysis, method, action, role
) -> None:
    token = authenticated_api.make_token((role,))
    authorization = f"Bearer {token}"

    response = authenticated_api.client.request(
        method, f"/cases/{CASE_ID}/{action}", headers={"Authorization": authorization}
    )

    assert response.status_code == 200
    assert response.json() == saved_analysis.model_dump(mode="json")
    backend_mocks.fetch_case.assert_awaited_once_with(CASE_ID, authorization)
    if method == "GET":
        backend_mocks.get_latest_analysis.assert_awaited_once_with(CASE_ID)
        assert_no_generation(backend_mocks)
    else:
        backend_mocks.get_latest_analysis.assert_not_called()
        backend_mocks.search_case_knowledge.assert_awaited_once_with(CASE_ID, authorization)
        result, model = backend_mocks.call_openai_analysis.return_value
        backend_mocks.save_analysis.assert_awaited_once_with(
            CASE_ID, "test-user", result, ["runbook-1"], model
        )


@pytest.mark.parametrize("method, action", ANALYSIS_ENDPOINTS)
def test_case_analysis_forwards_exact_bearer_header_to_downstream_http_services(
    authenticated_api, monkeypatch, saved_analysis, method, action
) -> None:
    """Exercise the real HTTP clients without contacting Case or Knowledge."""
    monkeypatch.setenv("CASE_SERVICE_URL", "http://case.test")
    monkeypatch.setenv("KNOWLEDGE_SERVICE_URL", "http://knowledge.test")
    requests = []

    def handle_request(request):
        requests.append(request)
        if request.url.host == "case.test":
            return httpx.Response(200, json={
                "title": "Checkout latency",
                "description": "Requests are slow",
                "priority": "high",
                "status": "open",
            })
        if request.url.host == "knowledge.test":
            return httpx.Response(200, json={"results": [
                {"id": "runbook-1", "chunk": "Matched runbook"}
            ]})
        raise AssertionError(f"Unexpected downstream request: {request.url}")

    async_client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: async_client(
        transport=httpx.MockTransport(handle_request), **kwargs
    ))
    get_latest = AsyncMock(return_value=saved_analysis)
    provider = AsyncMock(return_value=(
        schemas.AnalysisResult(
            causes=saved_analysis.causes, recommendations=saved_analysis.recommendations
        ),
        saved_analysis.source_model,
    ))
    save = AsyncMock(return_value=saved_analysis)
    monkeypatch.setattr(main, "get_latest_analysis", get_latest)
    monkeypatch.setattr(rag, "call_openai_analysis", provider)
    monkeypatch.setattr(rag, "save_analysis", save)
    authorization = f"Bearer {authenticated_api.make_token()}"

    response = authenticated_api.client.request(
        method, f"/cases/{CASE_ID}/{action}", headers={"Authorization": authorization}
    )

    assert response.status_code == 200
    expected_urls = [f"http://case.test/cases/{CASE_ID}"]
    if method == "POST":
        expected_urls.append(f"http://knowledge.test/cases/{CASE_ID}/search")
        provider.assert_awaited_once()
        save.assert_awaited_once()
        get_latest.assert_not_called()
    else:
        get_latest.assert_awaited_once_with(CASE_ID)
        provider.assert_not_called()
        save.assert_not_called()
    assert [str(request.url) for request in requests] == expected_urls
    assert all(request.method == "GET" for request in requests)
    assert all(request.headers["authorization"] == authorization for request in requests)
