"""Shared fixtures for the case service tests (SCRUM-61, User Story 1).

Every fixture here exists to keep one test from seeing another test's data.
``app/main.py`` binds the repository singleton with ``from .db import repository``,
so the patch target is ``app.main.repository``.
"""

from datetime import datetime, timedelta, timezone
from typing import Callable

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from app import engineer_directory, main
from shared.auth import TokenVerifier, get_verifier
from fakes import TEST_ENGINEERS, MemoryCaseRepository


@pytest.fixture(autouse=True)
def engineers(request, monkeypatch) -> list:
    """Every test assigns from the same fixed engineers instead of asking Keycloak.

    Patched on the directory module, which both the routes and the repository read
    through. Tests marked real_engineer_directory exercise the real directory.
    """
    if request.node.get_closest_marker("real_engineer_directory") is None:
        monkeypatch.setattr(engineer_directory, "list_engineers", lambda: list(TEST_ENGINEERS))
    return TEST_ENGINEERS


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


@pytest.fixture
def auth_headers(signed_token_headers) -> dict[str, str]:
    return signed_token_headers("analyst")


@pytest.fixture
def repo(monkeypatch) -> MemoryCaseRepository:
    """A fresh, empty in-memory repository per test so cases never leak between tests."""
    fresh = MemoryCaseRepository()
    monkeypatch.setattr(main, "repository", fresh)
    return fresh


@pytest.fixture
def events(monkeypatch) -> list:
    """Collects every case handed to emit_case_created instead of logging it."""
    sent: list = []
    monkeypatch.setattr(main, "emit_case_created", sent.append)
    return sent


@pytest.fixture
def client(repo, events, auth_headers) -> TestClient:
    """A test client bound to the fresh repository and the event spy."""
    return TestClient(main.app, headers=auth_headers)


@pytest.fixture
def valid_payload() -> dict:
    """A case that satisfies every rule in the create-case contract."""
    return {
        "title": "VPN disconnects every 10 minutes",
        "description": "Remote staff lose VPN on home Wi-Fi since Monday's client update.",
        "priority": "high",
    }
