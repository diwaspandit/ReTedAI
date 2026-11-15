from datetime import datetime, timedelta, timezone
from typing import Callable
from unittest.mock import Mock

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from app import main
from app.auth import TokenVerifier, get_verifier
from app.models import Document

client = TestClient(main.app)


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
