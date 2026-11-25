from copy import deepcopy
from datetime import datetime, timedelta, timezone
from typing import Iterator

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from shared.auth import LEEWAY_SECONDS, TokenVerifier, get_verifier
from app.main import app

client = TestClient(app)

ISSUER = "https://issuer.test/realms/retedai"
AUDIENCE = "retedai-web"


@pytest.fixture(scope="module")
def token_material() -> tuple[dict[str, object], rsa.RSAPrivateKey, rsa.RSAPrivateKey, rsa.RSAPublicKey]:
    signing_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    other_signing_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    claims: dict[str, object] = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "sub": "test-user",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        "typ": "Bearer",
        "azp": AUDIENCE,
        "email": "test-user@example.test",
        "name": "Test User",
        "realm_access": {"roles": ["analyst"]},
    }
    return claims, signing_key, other_signing_key, signing_key.public_key()


@pytest.fixture
def auth_client(
    monkeypatch: pytest.MonkeyPatch,
    token_material: tuple[dict[str, object], rsa.RSAPrivateKey, rsa.RSAPrivateKey, rsa.RSAPublicKey],
) -> Iterator[TestClient]:
    _, _, _, public_key = token_material
    verifier = TokenVerifier(
        issuer=ISSUER,
        audience=AUDIENCE,
        get_signing_key=lambda _token: public_key,
    )
    monkeypatch.setitem(app.dependency_overrides, get_verifier, lambda: verifier)
    with TestClient(app) as test_client:
        yield test_client


def test_health() -> None:
    assert client.get("/health").json() == {"status": "ok", "service": "auth"}
    assert client.get("/auth/health").json() == {"status": "ok", "service": "auth"}


def test_auth_me_accepts_token_signed_by_matching_private_key(
    auth_client: TestClient,
    token_material: tuple[dict[str, object], rsa.RSAPrivateKey, rsa.RSAPrivateKey, rsa.RSAPublicKey],
) -> None:
    claims, signing_key, _, _ = token_material
    token = jwt.encode(claims, signing_key, algorithm="RS256")

    response = auth_client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json() == {
        "id": "test-user",
        "email": "test-user@example.test",
        "name": "Test User",
        "roles": ["analyst"],
    }


def test_auth_me_rejects_token_signed_by_different_private_key(
    auth_client: TestClient,
    token_material: tuple[dict[str, object], rsa.RSAPrivateKey, rsa.RSAPrivateKey, rsa.RSAPublicKey],
) -> None:
    claims, _, other_signing_key, _ = token_material
    token = jwt.encode(claims, other_signing_key, algorithm="RS256")

    response = auth_client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or expired token"


@pytest.mark.parametrize("missing_claim", ["exp", "iss", "aud", "sub"])
def test_auth_me_rejects_token_missing_required_claim(
    auth_client: TestClient,
    token_material: tuple[dict[str, object], rsa.RSAPrivateKey, rsa.RSAPrivateKey, rsa.RSAPublicKey],
    missing_claim: str,
) -> None:
    baseline_claims, signing_key, _, _ = token_material
    claims = deepcopy(baseline_claims)
    claims.pop(missing_claim)
    token = jwt.encode(claims, signing_key, algorithm="RS256")

    response = auth_client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or expired token"


@pytest.mark.parametrize(
    ("claim", "invalid_value"),
    [("iss", "https://issuer.test/realms/other"), ("aud", "other-client")],
)
def test_auth_me_rejects_token_with_incorrect_issuer_or_audience(
    auth_client: TestClient,
    token_material: tuple[dict[str, object], rsa.RSAPrivateKey, rsa.RSAPrivateKey, rsa.RSAPublicKey],
    claim: str,
    invalid_value: str,
) -> None:
    baseline_claims, signing_key, _, _ = token_material
    claims = deepcopy(baseline_claims)
    claims[claim] = invalid_value
    token = jwt.encode(claims, signing_key, algorithm="RS256")

    response = auth_client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or expired token"


@pytest.mark.parametrize(
    ("claim", "invalid_value"),
    [("typ", "ID"), ("azp", "other-client")],
)
def test_auth_me_rejects_token_with_incorrect_access_token_marker(
    auth_client: TestClient,
    token_material: tuple[dict[str, object], rsa.RSAPrivateKey, rsa.RSAPrivateKey, rsa.RSAPublicKey],
    claim: str,
    invalid_value: str,
) -> None:
    baseline_claims, signing_key, _, _ = token_material
    claims = deepcopy(baseline_claims)
    claims[claim] = invalid_value
    token = jwt.encode(claims, signing_key, algorithm="RS256")

    response = auth_client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or expired token"


def test_auth_me_returns_503_when_signing_key_retrieval_fails(
    auth_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    token_material: tuple[dict[str, object], rsa.RSAPrivateKey, rsa.RSAPrivateKey, rsa.RSAPublicKey],
) -> None:
    claims, signing_key, _, _ = token_material
    token = jwt.encode(claims, signing_key, algorithm="RS256")

    def unavailable_signing_key(_token: str) -> rsa.RSAPublicKey:
        raise jwt.PyJWKClientConnectionError("JWKS endpoint unavailable")

    verifier = TokenVerifier(
        issuer=ISSUER,
        audience=AUDIENCE,
        get_signing_key=unavailable_signing_key,
    )
    monkeypatch.setitem(app.dependency_overrides, get_verifier, lambda: verifier)

    response = auth_client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 503
    assert response.json()["detail"] == "Authentication is unavailable"


def test_auth_me_requires_authorization_header(auth_client: TestClient) -> None:
    response = auth_client.get("/auth/me")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_auth_me_rejects_expired_token_beyond_leeway(
    auth_client: TestClient,
    token_material: tuple[dict[str, object], rsa.RSAPrivateKey, rsa.RSAPrivateKey, rsa.RSAPublicKey],
) -> None:
    baseline_claims, signing_key, _, _ = token_material
    claims = deepcopy(baseline_claims)
    claims["exp"] = datetime.now(timezone.utc) - timedelta(seconds=LEEWAY_SECONDS + 60)
    token = jwt.encode(claims, signing_key, algorithm="RS256")

    response = auth_client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or expired token"


def test_auth_me_forbids_valid_token_without_supported_role(
    auth_client: TestClient,
    token_material: tuple[dict[str, object], rsa.RSAPrivateKey, rsa.RSAPrivateKey, rsa.RSAPublicKey],
) -> None:
    baseline_claims, signing_key, _, _ = token_material
    claims = deepcopy(baseline_claims)
    claims["realm_access"] = {"roles": ["unsupported"]}
    token = jwt.encode(claims, signing_key, algorithm="RS256")

    response = auth_client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 403
    assert response.json()["detail"] == "ReTedAI role required"


def test_auth_me_filters_unsupported_role_from_valid_token(
    auth_client: TestClient,
    token_material: tuple[dict[str, object], rsa.RSAPrivateKey, rsa.RSAPrivateKey, rsa.RSAPublicKey],
) -> None:
    baseline_claims, signing_key, _, _ = token_material
    claims = deepcopy(baseline_claims)
    claims["realm_access"] = {"roles": ["analyst", "unsupported"]}
    token = jwt.encode(claims, signing_key, algorithm="RS256")

    response = auth_client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 200
    assert response.json()["roles"] == ["analyst"]