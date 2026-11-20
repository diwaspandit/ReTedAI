"""The Case service's own Keycloak identity (SCRUM-78).

Mirroring a resolved case into the Knowledge service is the Case service acting on its
own behalf: it also happens from `python -m app.sync_pending`, long after the engineer's
request ended and their token expired. So the call carries a client-credentials token for
a confidential Keycloak client of this service's own, never a borrowed user token.

The verifier in shared/auth.py accepts a token only when its `azp` is in
KEYCLOAK_ALLOWED_CLIENTS, so the Knowledge service must list this client id there.
"""

import logging
import os
import threading
import time

import httpx

logger = logging.getLogger(__name__)

# Renew this long before expiry, so a token never dies mid-request.
EXPIRY_LEEWAY_SECONDS = 30
# Keycloak is in the same network; a slow answer is a failure worth retrying later.
REQUEST_TIMEOUT_SECONDS = 5


class ServiceTokenUnavailable(Exception):
    """No service token could be obtained. The caller should leave its work pending."""


_lock = threading.Lock()
_token: str | None = None
_expires_at = 0.0


def _token_url() -> str:
    base = (os.getenv("KEYCLOAK_URL") or "http://localhost:8180").rstrip("/")
    realm = os.getenv("KEYCLOAK_REALM") or "retedai"
    return f"{base}/realms/{realm}/protocol/openid-connect/token"


def reset_cache() -> None:
    """Forget the cached token. For tests, and after a 401 from a downstream service."""
    global _token, _expires_at
    with _lock:
        _token = None
        _expires_at = 0.0


def get_service_token() -> str:
    """A valid access token for this service, from cache when one is still good.

    Raises ServiceTokenUnavailable when the client is not configured or Keycloak will
    not issue a token. Never raises with the client secret in the message.
    """
    global _token, _expires_at
    with _lock:
        if _token is not None and time.monotonic() < _expires_at:
            return _token

        client_id = os.getenv("KEYCLOAK_SYNC_CLIENT_ID")
        client_secret = os.getenv("KEYCLOAK_SYNC_CLIENT_SECRET")
        if not client_id or not client_secret:
            raise ServiceTokenUnavailable(
                "KEYCLOAK_SYNC_CLIENT_ID and KEYCLOAK_SYNC_CLIENT_SECRET must be set to sync knowledge"
            )

        try:
            with httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS) as client:
                response = client.post(
                    _token_url(),
                    data={
                        "grant_type": "client_credentials",
                        "client_id": client_id,
                        "client_secret": client_secret,
                    },
                )
        except httpx.HTTPError as error:
            raise ServiceTokenUnavailable(f"Keycloak is unreachable: {error}") from error

        if response.status_code != 200:
            # The body can echo the request, so report only the status.
            raise ServiceTokenUnavailable(f"Keycloak returned {response.status_code} for client {client_id}")

        payload = response.json()
        token = payload.get("access_token")
        if not token:
            raise ServiceTokenUnavailable("Keycloak returned no access_token")

        expires_in = payload.get("expires_in")
        lifetime = float(expires_in) if isinstance(expires_in, (int, float)) else 60.0
        _token = token
        _expires_at = time.monotonic() + max(lifetime - EXPIRY_LEEWAY_SECONDS, 0.0)
        logger.info("Obtained a service token for client %s, valid for %ss", client_id, lifetime)
        return token
