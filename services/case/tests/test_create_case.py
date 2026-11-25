"""User Story 1 (SCRUM-6): create a support case. API tests for SCRUM-61.

The acceptance criteria these test names refer to:

AC1  The engineer can enter a title, a description, and a priority.
AC2  A case cannot be created when a required field is missing or invalid.
AC3  Creating a case generates a unique case ID.
AC4  The case is stored and can be retrieved afterwards.
AC5  A confirmation is displayed after a successful create. Covered in
     web/tests/create-case.test.tsx, not here: it is form behaviour.
"""

from datetime import datetime
from uuid import UUID

import pytest
from fastapi.testclient import TestClient

from app import main


def errors_for(response, field: str) -> list:
    """The 422 entries whose loc ends in `field`, e.g. loc == ["body", "title"]."""
    return [entry for entry in response.json()["detail"] if entry["loc"][-1] == field]


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


# --- AC1: the engineer can enter title, description and priority ---


def test_ac1_valid_case_is_created(client, valid_payload):
    response = client.post("/cases", json=valid_payload)

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == valid_payload["title"]
    assert body["description"] == valid_payload["description"]
    assert body["priority"] == valid_payload["priority"]


@pytest.mark.parametrize("priority", ["low", "medium", "high", "critical"])
def test_ac1_every_allowed_priority_is_accepted(client, valid_payload, priority):
    valid_payload["priority"] = priority

    assert client.post("/cases", json=valid_payload).status_code == 201


# --- AC2: missing or invalid required fields are rejected ---


@pytest.mark.parametrize("field", ["title", "description", "priority"])
def test_ac2_missing_required_field_is_rejected(client, repo, events, valid_payload, field):
    del valid_payload[field]

    response = client.post("/cases", json=valid_payload)

    assert response.status_code == 422
    assert errors_for(response, field), f"the 422 should name the '{field}' field"
    assert repo.list() == [], "a rejected case must not be stored"
    assert events == [], "a rejected case must not emit case.created"


INVALID_VALUES = [
    pytest.param("title", "ab", id="title-too-short"),
    pytest.param("title", "x" * 161, id="title-too-long"),
    pytest.param("title", 123, id="title-not-text"),
    pytest.param("title", "   ", id="title-whitespace-only"),
    pytest.param("description", "too short", id="description-too-short"),
    pytest.param("description", "x" * 5001, id="description-too-long"),
    pytest.param("description", 123, id="description-not-text"),
    pytest.param("description", " " * 12, id="description-whitespace-only"),
    pytest.param("priority", "urgent", id="priority-not-allowed"),
]


@pytest.mark.parametrize(("field", "value"), INVALID_VALUES)
def test_ac2_invalid_field_is_rejected(client, repo, events, valid_payload, field, value):
    valid_payload[field] = value

    response = client.post("/cases", json=valid_payload)

    assert response.status_code == 422
    assert errors_for(response, field), f"the 422 should name the '{field}' field"
    assert repo.list() == []
    assert events == []


def test_ac2_empty_body_is_rejected(client, repo, events):
    response = client.post("/cases", json={})

    assert response.status_code == 422
    assert errors_for(response, "title")
    assert errors_for(response, "description")
    assert errors_for(response, "priority")
    assert repo.list() == []
    assert events == []


@pytest.mark.parametrize(
    ("field", "value"),
    [("id", "my-own-id"), ("status", "closed"), ("created_at", "2020-01-01T00:00:00Z")],
)
def test_ac2_server_owned_fields_cannot_be_sent(client, repo, valid_payload, field, value):
    """Server-owned fields are rejected, not silently dropped (extra="forbid")."""
    valid_payload[field] = value

    response = client.post("/cases", json=valid_payload)

    assert response.status_code == 422
    assert repo.list() == []


# --- AC3: creating a case generates a unique ID ---


def test_ac3_each_case_gets_a_unique_uuid(client, valid_payload):
    ids = {client.post("/cases", json=valid_payload).json()["id"] for _ in range(5)}

    assert len(ids) == 5, "every create must return a distinct id"
    for case_id in ids:
        UUID(case_id)  # raises if it is not a valid UUID


# --- AC4: the case is stored and can be retrieved ---


def test_ac4_created_case_can_be_retrieved(client, valid_payload):
    created = client.post("/cases", json=valid_payload).json()

    response = client.get(f"/cases/{created['id']}")

    assert response.status_code == 200
    assert response.json() == created


def test_ac4_created_case_appears_in_case_list(client, valid_payload):
    created = client.post("/cases", json=valid_payload).json()

    listed_ids = [case["id"] for case in client.get("/cases").json()]

    assert created["id"] in listed_ids


def test_ac4_new_case_starts_open_with_timestamps(client, valid_payload):
    body = client.post("/cases", json=valid_payload).json()

    assert body["status"] == "open"
    created_at = parse_time(body["created_at"])
    updated_at = parse_time(body["updated_at"])
    assert created_at.tzinfo is not None, "timestamps must be timezone-aware"
    assert updated_at >= created_at


def test_ac4_unknown_case_returns_404(client):
    response = client.get("/cases/00000000-0000-0000-0000-0000000000ff")

    assert response.status_code == 404
    assert response.json() == {"detail": "Case not found"}


# --- Authorization and events (required by CLAUDE.md) ---


def test_creator_is_the_authenticated_user(client, valid_payload):
    body = client.post("/cases", json=valid_payload).json()

    assert body["actions"][0]["action"] == "case.created"
    assert body["actions"][0]["actor"] == "analyst-user"


def test_create_case_requires_authentication(repo, events, valid_payload):
    with TestClient(main.app) as anonymous_client:
        response = anonymous_client.post("/cases", json=valid_payload)

    assert response.status_code == 401
    assert repo.list() == []
    assert events == []


def test_case_created_event_is_emitted_once(client, events, valid_payload):
    body = client.post("/cases", json=valid_payload).json()

    assert [case.id for case in events] == [body["id"]]
