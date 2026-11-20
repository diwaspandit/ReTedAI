"""Importing and withdrawing resolved cases (SCRUM-78).

A document that carries a source_ref is identified by it, so a retried import must
update that document rather than add a second, and a withdrawal must remove it.
"""

from datetime import datetime, timedelta, timezone
from typing import Callable
from unittest.mock import Mock

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from shared.auth import CurrentUser, TokenVerifier, get_current_user, get_verifier

from app import main
from app.db import KnowledgeStoreUnavailable
from app.models import Chunk, Document

CASE_ID = "11111111-2222-3333-4444-555555555555"
DOCUMENT_ID = "99999999-8888-7777-6666-555555555555"
TITLE = "Checkout database latency"
CONTENT = "## Problem\n\nCheckout was slow.\n\n## Confirmed solution\n\nAdded the missing index."

client = TestClient(main.app)


def past_case(title: str = TITLE, content: str = CONTENT) -> Document:
    return Document(
        id=DOCUMENT_ID,
        source_type="past_case",
        source_ref=CASE_ID,
        title=title,
        content=content,
        chunks=[Chunk(content=content)],
    )


@pytest.fixture
def admin_user(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(
        main.app.dependency_overrides,
        get_current_user,
        lambda: CurrentUser(id="case-sync", roles=["admin"]),
    )


@pytest.fixture
def analyst_user(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(
        main.app.dependency_overrides,
        get_current_user,
        lambda: CurrentUser(id="analyst", roles=["analyst"]),
    )


def import_payload(**overrides) -> dict:
    payload = {
        "title": TITLE,
        "content": CONTENT,
        "source_type": "past_case",
        "source_ref": CASE_ID,
    }
    payload.update(overrides)
    return payload


# --- Creating, updating, and never duplicating ---


def test_a_first_import_creates_the_document(admin_user, monkeypatch) -> None:
    monkeypatch.setattr(
        main.repository, "upsert_by_source", Mock(return_value=(past_case(), True))
    )

    response = client.post("/documents", json=import_payload())

    assert response.status_code == 201
    assert response.json()["source_ref"] == CASE_ID


def test_a_repeated_import_updates_instead_of_duplicating(admin_user, monkeypatch) -> None:
    upsert = Mock(return_value=(past_case(), False))
    monkeypatch.setattr(main.repository, "upsert_by_source", upsert)

    response = client.post("/documents", json=import_payload())

    assert response.status_code == 200  # updated, not created
    assert upsert.call_count == 1
    assert response.json()["id"] == DOCUMENT_ID


def test_an_updated_solution_replaces_the_stored_content(admin_user, monkeypatch) -> None:
    changed = "## Problem\n\nCheckout was slow.\n\n## Confirmed solution\n\nA better answer."
    upsert = Mock(return_value=(past_case(content=changed), False))
    monkeypatch.setattr(main.repository, "upsert_by_source", upsert)

    response = client.post("/documents", json=import_payload(content=changed))

    assert response.status_code == 200
    assert response.json()["content"] == changed
    assert upsert.call_args.args[1] == changed


def test_a_document_without_a_source_is_still_created_each_time(admin_user, monkeypatch) -> None:
    """Runbooks and plain docs have no identity to match on."""
    add = Mock(return_value=past_case())
    upsert = Mock()
    monkeypatch.setattr(main.repository, "add", add)
    monkeypatch.setattr(main.repository, "upsert_by_source", upsert)

    response = client.post(
        "/documents",
        json={"title": "A runbook", "content": "Steps to follow when the queue backs up."},
    )

    assert response.status_code == 201
    assert upsert.call_count == 0
    assert add.call_count == 1


def test_an_unavailable_store_is_reported_as_503(admin_user, monkeypatch) -> None:
    monkeypatch.setattr(
        main.repository,
        "upsert_by_source",
        Mock(side_effect=KnowledgeStoreUnavailable("no database")),
    )

    assert client.post("/documents", json=import_payload()).status_code == 503


# --- Withdrawing ---


def test_withdrawing_removes_the_document(admin_user, monkeypatch) -> None:
    delete = Mock(return_value=True)
    monkeypatch.setattr(main.repository, "delete_by_source", delete)

    response = client.delete(f"/documents/by-source/past_case/{CASE_ID}")

    assert response.status_code == 204
    assert delete.call_args.args == ("past_case", CASE_ID)


def test_withdrawing_a_document_that_is_already_gone_succeeds(admin_user, monkeypatch) -> None:
    """A reopened case may be withdrawn twice; the second time is not an error."""
    monkeypatch.setattr(main.repository, "delete_by_source", Mock(return_value=False))

    assert client.delete(f"/documents/by-source/past_case/{CASE_ID}").status_code == 204


def test_withdrawing_an_unknown_source_type_is_rejected(admin_user) -> None:
    assert client.delete(f"/documents/by-source/not_a_type/{CASE_ID}").status_code == 422


def test_withdrawing_needs_the_admin_role(analyst_user, monkeypatch) -> None:
    delete = Mock(return_value=True)
    monkeypatch.setattr(main.repository, "delete_by_source", delete)

    assert client.delete(f"/documents/by-source/past_case/{CASE_ID}").status_code == 403
    assert delete.call_count == 0


def test_withdrawing_reports_an_unavailable_store(admin_user, monkeypatch) -> None:
    monkeypatch.setattr(
        main.repository,
        "delete_by_source",
        Mock(side_effect=KnowledgeStoreUnavailable("no database")),
    )

    assert client.delete(f"/documents/by-source/past_case/{CASE_ID}").status_code == 503


# --- Which clients may call as themselves ---


@pytest.fixture
def token_for() -> Callable[..., dict[str, str]]:
    """Signs a token for a given azp, so the verifier's client check can be exercised."""
    signing_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    issuer = "https://issuer.test/realms/retedai"

    def make(azp: str, audience: str = "retedai-web", role: str = "admin") -> dict[str, str]:
        claims = {
            "iss": issuer,
            "aud": audience,
            "sub": f"{azp}-subject",
            "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
            "typ": "Bearer",
            "azp": azp,
            "realm_access": {"roles": [role]},
        }
        return {"Authorization": f"Bearer {jwt.encode(claims, signing_key, algorithm='RS256')}"}

    make.issuer = issuer  # type: ignore[attr-defined]
    make.public_key = signing_key.public_key()  # type: ignore[attr-defined]
    return make


def verifier_for(token_for, *allowed: str) -> TokenVerifier:
    return TokenVerifier(
        issuer=token_for.issuer,
        audience="retedai-web",
        get_signing_key=lambda _token: token_for.public_key,
        allowed_clients=allowed or None,
    )


def test_the_sync_client_is_accepted_when_listed(token_for, monkeypatch) -> None:
    monkeypatch.setitem(
        main.app.dependency_overrides,
        get_verifier,
        lambda: verifier_for(token_for, "retedai-web", "retedai-case-sync"),
    )
    monkeypatch.setattr(
        main.repository, "upsert_by_source", Mock(return_value=(past_case(), True))
    )

    response = client.post(
        "/documents", json=import_payload(), headers=token_for("retedai-case-sync")
    )

    assert response.status_code == 201


def test_the_sync_client_is_rejected_when_not_listed(token_for, monkeypatch) -> None:
    """The default stays as it was: only the web app's own client."""
    monkeypatch.setitem(
        main.app.dependency_overrides, get_verifier, lambda: verifier_for(token_for)
    )

    response = client.post(
        "/documents", json=import_payload(), headers=token_for("retedai-case-sync")
    )

    assert response.status_code == 401


def test_the_web_client_keeps_working_when_others_are_listed(token_for, monkeypatch) -> None:
    monkeypatch.setitem(
        main.app.dependency_overrides,
        get_verifier,
        lambda: verifier_for(token_for, "retedai-web", "retedai-case-sync"),
    )
    monkeypatch.setattr(
        main.repository, "upsert_by_source", Mock(return_value=(past_case(), True))
    )

    response = client.post("/documents", json=import_payload(), headers=token_for("retedai-web"))

    assert response.status_code == 201


def test_an_unknown_client_is_still_rejected(token_for, monkeypatch) -> None:
    monkeypatch.setitem(
        main.app.dependency_overrides,
        get_verifier,
        lambda: verifier_for(token_for, "retedai-web", "retedai-case-sync"),
    )

    response = client.post(
        "/documents", json=import_payload(), headers=token_for("some-other-client")
    )

    assert response.status_code == 401
