"""PostgreSQL integration tests for knowledge search."""

import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from shared.auth import TokenVerifier, get_verifier
from app.db import repository
from app.main import app

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not os.environ.get("TEST_DATABASE_URL"),
        reason="TEST_DATABASE_URL is required",
    ),
]

ISSUER = "https://issuer.test/realms/retedai"
AUDIENCE = "retedai-web"


@pytest.fixture
def auth_headers(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    signing_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    verifier = TokenVerifier(
        issuer=ISSUER,
        audience=AUDIENCE,
        get_signing_key=lambda _token: signing_key.public_key(),
    )
    monkeypatch.setitem(app.dependency_overrides, get_verifier, lambda: verifier)
    claims = {
        "iss": ISSUER,
        "aud": AUDIENCE,
        "sub": "knowledge-search-integration",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        "typ": "Bearer",
        "azp": AUDIENCE,
        "realm_access": {"roles": ["analyst"]},
    }
    import jwt

    token = jwt.encode(claims, signing_key, algorithm="RS256")
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def test_database(monkeypatch: pytest.MonkeyPatch):
    database_url = os.environ["TEST_DATABASE_URL"]
    monkeypatch.setenv("DATABASE_URL", database_url)
    repository._pool = None
    yield
    repository._pool = None


@pytest.fixture
def created_ids():
    ids = []
    yield ids
    if ids:
        with repository._get_pool().connection() as connection:
            connection.execute(
                "DELETE FROM knowledge_svc.documents WHERE id = ANY(%s::uuid[])",
                (ids,),
            )


def test_search_matching_ranking_no_match_empty_and_special_queries(
    test_database, auth_headers, created_ids
) -> None:
    marker = f"search-{uuid4().hex[:10]}"
    first = repository.add(
        f"{marker} {marker} latency",
        "The first matching runbook.",
        "runbook",
    )
    second = repository.add(
        f"{marker} restart guide",
        "The second document covers system restarts.",
        "doc",
    )
    created_ids.extend([first.id, second.id])
    client = TestClient(app)

    matched = client.get("/search", params={"q": marker}, headers=auth_headers)
    assert matched.status_code == 200
    matched_ids = [item["id"] for item in matched.json()]
    assert set([first.id, second.id]).issubset(matched_ids)
    assert matched_ids.index(first.id) < matched_ids.index(second.id)
    matched_by_id = {item["id"]: item for item in matched.json()}
    assert matched_by_id[first.id]["score"] > matched_by_id[second.id]["score"]

    no_match = client.get(
        "/search",
        params={"q": f"zzzqvx{uuid4().hex[:12]}"},
        headers=auth_headers,
    )
    assert no_match.status_code == 200
    assert no_match.json() == []

    empty = client.get("/search", params={"q": ""}, headers=auth_headers)
    assert empty.status_code == 422

    special = client.get(
        "/search",
        params={"q": f"{marker} & latency"},
        headers=auth_headers,
    )
    assert special.status_code == 200


def test_get_document_returns_full_content_and_hides_role_restricted_documents(
    test_database, auth_headers, created_ids
) -> None:
    document = repository.add(
        f"detail-{uuid4().hex[:10]}",
        "Complete document content for the selected knowledge result.",
        "runbook",
    )
    created_ids.append(document.id)
    client = TestClient(app)

    visible = client.get(f"/documents/{document.id}", headers=auth_headers)
    assert visible.status_code == 200
    assert visible.json() == {
        "id": document.id,
        "type": "runbook",
        "title": document.title,
        "content": document.content,
        "source_ref": None,
    }

    with repository._get_pool().connection() as connection:
        connection.execute(
            "UPDATE knowledge_svc.documents SET allowed_roles = ARRAY['admin']::text[] WHERE id = %s",
            (document.id,),
        )

    hidden = client.get(f"/documents/{document.id}", headers=auth_headers)
    assert hidden.status_code == 404


def test_search_offset_returns_second_and_last_page(test_database, auth_headers, created_ids) -> None:
    marker = f"paging-{uuid4().hex[:10]}"
    documents = [
        repository.add(
            f"{marker} document {index}",
            f"Instructions for {marker} document {index}.",
            "doc",
        )
        for index in range(12)
    ]
    created_ids.extend(document.id for document in documents)
    client = TestClient(app)

    first_page = client.get(
        "/search",
        params={"q": marker, "offset": 0},
        headers=auth_headers,
    )
    second_page = client.get(
        "/search",
        params={"q": marker, "offset": 10},
        headers=auth_headers,
    )

    assert first_page.status_code == 200
    assert second_page.status_code == 200
    first_ids = {item["id"] for item in first_page.json()}
    second_ids = {item["id"] for item in second_page.json()}
    assert len(first_ids) == 10
    assert first_page.headers["x-has-more"] == "true"
    assert len(second_ids) == 2
    assert second_page.headers["x-has-more"] == "false"
    assert first_ids.isdisjoint(second_ids)
    assert first_ids | second_ids == {document.id for document in documents}
