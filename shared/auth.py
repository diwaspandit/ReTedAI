"""Keycloak access-token verification (SCRUM-53).

The one implementation, shared by auth, case, ai and knowledge (SCRUM-78). It was copied
into each service until services/{auth,case,ai,knowledge}/app/auth.py became re-export
shims over this module: a service importing it is importing shared infrastructure, never
another service's package.

Nothing service-specific belongs here. Only cross-cutting infrastructure that every
service must apply identically, so that one change cannot leave two services disagreeing
about who a caller is.
"""

import logging
import os
from functools import cache
from typing import Any, Callable, Iterable, Literal, get_args

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

# The only token roles ReTedAI understands; Keycloak's own roles are ignored.
Role = Literal["analyst", "approver", "admin"]
RETEDAI_ROLES = frozenset(get_args(Role))
LEEWAY_SECONDS = 30


class CurrentUser(BaseModel):
    """The caller, as verified from a Keycloak access token."""

    id: str  # the token's "sub"
    email: str | None = None
    name: str | None = None
    roles: list[Role]
    # Raw bearer token, kept only for forwarding downstream; never serialized or shown in repr.
    token: str = Field(default="", exclude=True, repr=False)

    @property
    def authorization(self) -> str:
        return f"Bearer {self.token}"


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status_code=401, detail=detail, headers={"WWW-Authenticate": "Bearer"})


class TokenVerifier:
    def __init__(
        self,
        *,
        issuer: str,
        audience: str,
        get_signing_key: Callable[[str], Any],
        allowed_clients: Iterable[str] | None = None,
    ) -> None:
        self._issuer = issuer
        self._audience = audience
        self._get_signing_key = get_signing_key
        # Which clients may have been issued the token. Defaults to the audience alone,
        # which is every caller that reaches a service through the web app.
        self._allowed_clients = frozenset(allowed_clients) if allowed_clients else frozenset({audience})

    def verify(self, token: str) -> dict[str, Any]:
        try:
            claims = jwt.decode(
                token,
                self._get_signing_key(token),
                algorithms=["RS256"],
                audience=self._audience,
                issuer=self._issuer,
                leeway=LEEWAY_SECONDS,
                options={"require": ["exp", "iss", "aud", "sub"]},
            )
        except jwt.PyJWKClientConnectionError as error:  # a PyJWTError subclass: catch it first
            logger.warning("Keycloak signing keys are unavailable: %s", error)
            raise HTTPException(status_code=503, detail="Authentication is unavailable") from error
        except jwt.PyJWTError as error:
            logger.warning("Rejected bearer token: %s", error)
            raise _unauthorized("Invalid or expired token") from error

        # Keycloak's ID token shares iss, aud and azp; "typ" is what tells them apart.
        #
        # azp names the client the token was issued to, and no protocol mapper can
        # change it, so a service calling with its own client-credentials token is a
        # different azp even when an audience mapper puts this service's audience in
        # aud (SCRUM-78). Hence a set, not one id. Tokens still have to carry the
        # configured audience, so widening this does not widen who may call.
        if claims.get("typ") != "Bearer" or claims.get("azp") not in self._allowed_clients:
            logger.warning("Rejected bearer token: not an access token for an accepted client")
            raise _unauthorized("Invalid or expired token")
        return claims


@cache
def get_verifier() -> TokenVerifier:
    """Build the verifier once from the environment. Tests override this dependency."""
    keycloak_url = (os.getenv("KEYCLOAK_URL") or "http://localhost:8180").rstrip("/")
    realm = os.getenv("KEYCLOAK_REALM") or "retedai"
    jwks = jwt.PyJWKClient(
        f"{keycloak_url}/realms/{realm}/protocol/openid-connect/certs", cache_keys=True, timeout=3
    )
    audience = os.getenv("KEYCLOAK_CLIENT_ID") or "retedai-web"
    # Comma-separated client ids this service accepts tokens from, the audience alone by
    # default. A service needs its own client listed here to call as itself.
    configured = os.getenv("KEYCLOAK_ALLOWED_CLIENTS") or ""
    allowed = {name.strip() for name in configured.split(",") if name.strip()} or {audience}
    return TokenVerifier(
        issuer=os.getenv("KEYCLOAK_ISSUER") or f"http://localhost:8180/realms/{realm}",
        audience=audience,
        get_signing_key=lambda token: jwks.get_signing_key_from_jwt(token).key,
        allowed_clients=allowed,
    )


_bearer = HTTPBearer(auto_error=False)


# A plain def on purpose: fetching Keycloak's keys blocks, and FastAPI runs sync
# dependencies in its thread pool instead of on the event loop.
def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    verifier: TokenVerifier = Depends(get_verifier),
) -> CurrentUser:
    if credentials is None:
        raise _unauthorized("Bearer token required")
    claims = verifier.verify(credentials.credentials)

    granted = claims.get("realm_access", {}).get("roles", [])
    roles = sorted(RETEDAI_ROLES.intersection(granted))
    if not roles:
        raise HTTPException(status_code=403, detail="ReTedAI role required")
    return CurrentUser(
        id=claims["sub"],
        email=claims.get("email"),
        name=claims.get("name"),
        roles=roles,
        token=credentials.credentials,
    )


def require_roles(*roles: Role) -> Callable[..., CurrentUser]:
    """Dependency that also requires the caller to hold one of ``roles``."""

    def dependency(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if not set(roles) & set(user.roles):
            raise HTTPException(status_code=403, detail=f"{roles[0].capitalize()} role required")
        return user

    return dependency
