"""Mirror a resolved case into the Knowledge service over HTTP (SCRUM-78).

The Knowledge service owns knowledge_svc; this module never touches those tables. It
speaks only to the documents API, as the Case service's own Keycloak identity.

Every failure raised here is retryable: the caller leaves the sync row pending and the
case stays resolved, because a knowledge entry that did not publish is not a reason to
un-resolve a case an engineer already closed.
"""

import logging
import os

import httpx

from .service_token import ServiceTokenUnavailable, get_service_token, reset_cache

logger = logging.getLogger(__name__)

REQUEST_TIMEOUT_SECONDS = 10

# Both services agree on this: the document's identity is its source.
SOURCE_TYPE = "past_case"


class KnowledgeSyncFailed(Exception):
    """The import did not happen. Retryable; nothing about the case changes."""


def _base_url() -> str:
    return (os.getenv("KNOWLEDGE_SERVICE_URL") or "http://localhost:8003").rstrip("/")


def build_document_content(description: str, resolution: str) -> str:
    """The document body: the problem as reported, then the solution that fixed it.

    Both halves earn their place in search. The description is what a new case looks
    like, so it is what a future case's words match against; the resolution is what the
    engineer actually came for.
    """
    return f"## Problem\n\n{description.strip()}\n\n## Confirmed solution\n\n{resolution.strip()}"


def _headers() -> dict[str, str]:
    try:
        token = get_service_token()
    except ServiceTokenUnavailable as error:
        raise KnowledgeSyncFailed(str(error)) from error
    return {"authorization": f"Bearer {token}", "content-type": "application/json"}


def _send(method: str, path: str, payload: dict | None = None) -> httpx.Response:
    headers = _headers()
    try:
        with httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS) as client:
            response = client.request(method, f"{_base_url()}{path}", headers=headers, json=payload)
    except httpx.HTTPError as error:
        raise KnowledgeSyncFailed(f"Knowledge service is unreachable: {error}") from error

    if response.status_code == 401:
        # The token was rejected: drop it so the next attempt fetches a fresh one rather
        # than replaying a token Keycloak has since rotated or revoked.
        reset_cache()
        raise KnowledgeSyncFailed("Knowledge service rejected the service token")
    return response


def publish_past_case(case_id: str, title: str, description: str, resolution: str) -> None:
    """Create or update this case's knowledge document, keyed on its source identity.

    POST /documents is idempotent on (source_type, source_ref) from SCRUM-78's knowledge
    commit onward, so a retry updates the existing document instead of adding a second.
    """
    response = _send(
        "POST",
        "/documents",
        {
            "title": title,
            "content": build_document_content(description, resolution),
            "source_type": SOURCE_TYPE,
            "source_ref": case_id,
        },
    )
    if response.status_code not in (200, 201):
        raise KnowledgeSyncFailed(f"Knowledge service returned {response.status_code} publishing case {case_id}")
    logger.info("Published case %s to the knowledge base (%s)", case_id, response.status_code)


def withdraw_past_case(case_id: str) -> None:
    """Remove this case's knowledge document. A document that is already gone is success."""
    response = _send("DELETE", f"/documents/by-source/{SOURCE_TYPE}/{case_id}")
    if response.status_code not in (200, 204, 404):
        raise KnowledgeSyncFailed(f"Knowledge service returned {response.status_code} withdrawing case {case_id}")
    logger.info("Withdrew case %s from the knowledge base (%s)", case_id, response.status_code)
