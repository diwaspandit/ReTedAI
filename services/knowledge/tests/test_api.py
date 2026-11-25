from datetime import datetime, timedelta, timezone
from typing import Callable
from unittest.mock import Mock
from uuid import UUID, uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from app import main
from shared.auth import CurrentUser, TokenVerifier, get_current_user, get_verifier
from app.db import KnowledgeStoreUnavailable
from app.models import Document, SearchResult

client = TestClient(main.app)


@pytest.fixture
def analyst_user(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(
        main.app.dependency_overrides,
        get_current_user,
        lambda: CurrentUser(id="analyst", roles=["analyst"]),
    )


def test_health() -> None:
    assert client.get("/health").json() == {"status": "ok", "service": "knowledge"}


@pytest.fixture
def signed_token_headers(monkeypatch) -> Callable[[str], dict[str, str]]:
    signing_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    issuer = "https://issuer.test/realms/retedai"
    audience = "retedai-web"
    verifier = TokenVerifier(
        issuer=issuer,
        audience=audience,
        get_signing_key=lambda _token: signing_key.public_key(),
    )
    monkeypatch.setitem(main.app.dependency_overrides, get_verifier, lambda: verifier)

    def headers_for_role(role: str) -> dict[str, str]:
        claims = {
            "iss": issuer,
            "aud": audience,
            "sub": f"{role}-user",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
            "typ": "Bearer",
            "azp": audience,
            "realm_access": {"roles": [role]},
        }
        token = jwt.encode(claims, signing_key, algorithm="RS256")
        return {"Authorization": f"Bearer {token}"}

    return headers_for_role


@pytest.mark.parametrize("role", ["analyst", "approver"])
def test_non_admin_cannot_create_document(monkeypatch, signed_token_headers, role: str) -> None:
    add_document = Mock()
    monkeypatch.setattr(main.repository, "add", add_document)

    response = client.post(
        "/documents",
        json={"title": "Network guide", "content": "Steps to troubleshoot network access."},
        headers=signed_token_headers(role),
    )

    assert response.status_code == 403
    add_document.assert_not_called()


def test_admin_can_create_document(monkeypatch, signed_token_headers) -> None:
    document = Document(
        id="document-1",
        source_type="doc",
        title="Network guide",
        content="Steps to troubleshoot network access.",
    )
    add_document = Mock(return_value=document)
    monkeypatch.setattr(main.repository, "add", add_document)

    response = client.post(
        "/documents",
        json={"title": "Network guide", "content": "Steps to troubleshoot network access."},
        headers=signed_token_headers("admin"),
    )

    assert response.status_code == 201
    assert response.json()["id"] == "document-1"
    assert response.json()["title"] == "Network guide"
    add_document.assert_called_once_with(
        "Network guide", "Steps to troubleshoot network access.", "doc", None
    )


def test_get_document_returns_full_details_and_passes_roles(
    monkeypatch: pytest.MonkeyPatch, analyst_user: None
) -> None:
    document_id = uuid4()
    stored = {
        "id": str(document_id),
        "source_type": "runbook",
        "source_ref": None,
        "title": "VPN troubleshooting",
        "content": "Complete runbook content.",
    }
    calls: list[tuple[UUID, list[str]]] = []

    def get_document(requested_id: UUID, roles: list[str]) -> dict[str, str | None]:
        calls.append((requested_id, roles))
        return stored

    monkeypatch.setattr(main.repository, "get_document", get_document)

    response = client.get(f"/documents/{document_id}")

    assert response.status_code == 200
    assert response.json() == {
        "id": str(document_id),
        "type": "runbook",
        "title": "VPN troubleshooting",
        "content": "Complete runbook content.",
        "source_ref": None,
    }
    assert calls == [(document_id, ["analyst"])]


def test_get_document_returns_not_found_for_invalid_or_missing_id(
    monkeypatch: pytest.MonkeyPatch, analyst_user: None
) -> None:
    monkeypatch.setattr(main.repository, "get_document", lambda *_args: None)

    invalid = client.get("/documents/not-a-uuid")
    missing = client.get(f"/documents/{uuid4()}")

    assert invalid.status_code == 404
    assert missing.status_code == 404


def test_get_document_requires_authentication() -> None:
    response = client.get(f"/documents/{uuid4()}")

    assert response.status_code == 401


def test_get_document_reports_store_unavailable(
    monkeypatch: pytest.MonkeyPatch, analyst_user: None
) -> None:
    def unavailable(*_args):
        raise KnowledgeStoreUnavailable("database unavailable")

    monkeypatch.setattr(main.repository, "get_document", unavailable)

    response = client.get(f"/documents/{uuid4()}")

    assert response.status_code == 503
    assert response.json() == {"detail": "Knowledge store is unavailable"}


def _search_results(count: int) -> list[SearchResult]:
    return [
        SearchResult(
            id=f"document-{index}",
            type="doc",
            title=f"Network guide {index}",
            snippet="Network guide",
            content="Network troubleshooting steps.",
            chunk="Network troubleshooting steps.",
            score=0.5,
        )
        for index in range(count)
    ]


def test_search_offset_returns_at_most_ten_and_reports_more(monkeypatch, signed_token_headers) -> None:
    search = Mock(return_value=(_search_results(11), True))
    monkeypatch.setattr(main, "search", search)

    response = client.get(
        "/search",
        params={"q": "network", "offset": 10},
        headers=signed_token_headers("analyst"),
    )

    assert response.status_code == 200
    assert len(response.json()) == 10
    assert response.json()[0]["id"] == "document-0"
    assert response.headers["x-has-more"] == "true"
    search.assert_called_once_with("network", ["analyst"], limit=11, offset=10)


@pytest.mark.parametrize("result_count", [2, 10])
def test_search_last_page_reports_no_more(monkeypatch, signed_token_headers, result_count: int) -> None:
    monkeypatch.setattr(main, "search", Mock(return_value=(_search_results(result_count), True)))

    response = client.get(
        "/search",
        params={"q": "network", "offset": 10},
        headers=signed_token_headers("analyst"),
    )

    assert response.status_code == 200
    assert len(response.json()) == result_count
    assert response.headers["x-has-more"] == "false"


def test_search_rejects_negative_offset(monkeypatch, signed_token_headers) -> None:
    search = Mock()
    monkeypatch.setattr(main, "search", search)

    response = client.get(
        "/search",
        params={"q": "network", "offset": -1},
        headers=signed_token_headers("analyst"),
    )

    assert response.status_code == 422
    search.assert_not_called()


def test_search_without_offset_keeps_legacy_response(monkeypatch, signed_token_headers) -> None:
    search = Mock(return_value=(_search_results(10), True))
    monkeypatch.setattr(main, "search", search)

    response = client.get("/search", params={"q": "network"}, headers=signed_token_headers("analyst"))

    assert response.status_code == 200
    assert len(response.json()) == 10
    assert "x-has-more" not in response.headers
    search.assert_called_once_with("network", ["analyst"])
