from fastapi.testclient import TestClient

from shared import auth

from app import rag
from app.main import app

client = TestClient(app)


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "ai"}


def test_diagnose_uses_local_fallback_without_provider_keys(monkeypatch) -> None:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    async def no_knowledge_results(
        query: str, authorization: str
    ) -> tuple[list[str], list[str]]:
        return [], []

    monkeypatch.setattr(rag, "search_knowledge", no_knowledge_results)
    monkeypatch.setitem(
        app.dependency_overrides,
        auth.get_current_user,
        lambda: auth.CurrentUser(id="test-user", roles=["analyst"]),
    )

    response = client.post(
        "/diagnose",
        json={"case_id": "case-1", "question": "Why is checkout latency high?"},
    )
    assert response.status_code == 200
    assert response.json()["case_id"] == "case-1"
    assert "Local fallback" in response.json()["diagnosis"]
