#!/usr/bin/env python3
"""End-to-end smoke test for a running Docker Compose stack.

Enters through Kong for everything the browser would reach, and goes straight to
Keycloak for the token, because Keycloak is not behind the gateway. The seeded
`approver` account is used: approving a case needs the approver or admin role.

Every service verifies the token itself, so the header is forwarded on every call. The
old version of this script used `/api/auth/dev-token`, which was removed with the rest
of the development-token seam when Keycloak arrived (SCRUM-53).
"""

import json
import os
from urllib import error, parse, request

BASE_URL = os.getenv("GATEWAY_BASE_URL", "http://localhost:8080").rstrip("/")
# Keycloak has no Kong route: the browser is redirected to it directly.
KEYCLOAK_URL = os.getenv("KEYCLOAK_PUBLIC_URL", "http://localhost:8180").rstrip("/")
REALM = os.getenv("KEYCLOAK_REALM", "retedai")
CLIENT_ID = os.getenv("KEYCLOAK_CLIENT_ID", "retedai-web")
# The realm's seeded accounts, for local development only.
USERNAME = os.getenv("SMOKE_USERNAME", "approver")
PASSWORD = os.getenv("SMOKE_PASSWORD", "approver")

RESOLUTION = "Smoke test resolution: the disposable case was closed by scripts/smoke_test.py."


def call(
    path: str,
    method: str = "GET",
    payload: dict[str, str] | None = None,
    headers: dict[str, str] | None = None,
):
    body = json.dumps(payload).encode() if payload is not None else None
    request_headers = dict(headers or {})
    if body:
        request_headers["content-type"] = "application/json"
    req = request.Request(
        f"{BASE_URL}{path}",
        method=method,
        data=body,
        headers=request_headers,
    )
    try:
        with request.urlopen(req, timeout=15) as response:
            content_type = response.headers.get("content-type", "")
            body = response.read()
            if response.status >= 400:
                raise RuntimeError(f"{method} {path} returned {response.status}")
            return json.loads(body) if "application/json" in content_type else body.decode()
    except error.HTTPError as failure:
        # urlopen raises on 4xx/5xx, so without this every failure reads as a stack
        # trace instead of the status and message the service actually sent.
        detail = failure.read().decode(errors="replace")[:300]
        raise RuntimeError(f"{method} {path} returned {failure.code}: {detail}") from failure


def access_token() -> str:
    """A Keycloak access token for the seeded account, by password grant."""
    form = parse.urlencode(
        {
            "grant_type": "password",
            "client_id": CLIENT_ID,
            "username": USERNAME,
            "password": PASSWORD,
        }
    ).encode()
    url = f"{KEYCLOAK_URL}/realms/{REALM}/protocol/openid-connect/token"
    try:
        with request.urlopen(request.Request(url, data=form), timeout=15) as response:
            return json.loads(response.read())["access_token"]
    except error.HTTPError as failure:
        raise RuntimeError(
            f"Keycloak refused a token for {USERNAME} ({failure.code}). "
            "Is the realm imported and the account seeded?"
        ) from failure


def main() -> None:
    home = call("/")
    # The case list renders only after the browser has a token, so the signed-out page
    # is the application shell. Asserting more than this would test the login state.
    if "reTedAI" not in home:
        raise RuntimeError("Web home page did not render through the gateway")

    token = access_token()
    auth = {"authorization": f"Bearer {token}"}

    identity = call("/api/auth/me", headers=auth)
    if "approver" not in identity["roles"]:
        raise RuntimeError("Auth gateway did not resolve the approver's roles")

    existing = call("/api/cases", headers=auth)
    if not isinstance(existing, list):
        raise RuntimeError("Case gateway did not return a list")

    created = call(
        "/api/cases",
        "POST",
        {
            "title": "Docker end-to-end smoke test",
            "description": "A disposable case created by the repository smoke-test script.",
            "priority": "low",
        },
        headers=auth,
    )
    case_id = created["id"]
    detail = call(f"/api/cases/{case_id}", headers=auth)
    if detail["status"] != "open":
        raise RuntimeError("Created case was not open")

    approved = call(
        f"/api/cases/{case_id}/approve",
        "POST",
        {"note": "Approved by Docker smoke test"},
        headers=auth,
    )
    if approved["status"] != "approved":
        raise RuntimeError("Gateway approval flow did not complete")

    # Resolving requires a confirmed resolution (SCRUM-78) and queues the case for the
    # knowledge base.
    resolved = call(
        f"/api/cases/{case_id}",
        "PATCH",
        {"status": "resolved", "resolution": RESOLUTION},
        headers=auth,
    )
    if resolved["status"] != "resolved" or resolved["resolution"] != RESOLUTION:
        raise RuntimeError("Gateway resolve flow did not store the confirmed resolution")
    sync = resolved.get("knowledge_sync")
    if not sync or sync["operation"] != "publish":
        raise RuntimeError("Resolving did not queue the case for the knowledge base")

    results = call(f"/api/knowledge/search?q={parse.quote('database latency')}", headers=auth)
    if not isinstance(results, list):
        raise RuntimeError("Knowledge gateway did not return a list")

    print(
        json.dumps(
            {
                "status": "ok",
                "home": "rendered",
                "auth": identity.get("email") or identity["id"],
                "case_id": case_id,
                "approval": approved["status"],
                # "pending" is a pass: the publish is retryable and does not gate the
                # resolve. It stays pending without an embedding provider.
                "knowledge_sync": sync["status"],
                "knowledge_results": len(results),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
