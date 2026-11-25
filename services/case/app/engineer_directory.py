"""Who a case can be assigned to: the members of one Keycloak group.

The assignee list used to be three hard-coded demo engineers, so the people actually set
up in Keycloak could never be picked. It is now read from the group named by
KEYCLOAK_ASSIGNEE_GROUP (Test-SWE by default) through the Keycloak admin API, using this
service's own client-credentials token (see service_token.py). That client's service
account needs the realm-management roles view-users and query-groups.

An engineer's id is their Keycloak username, which is what case_svc.cases.assigned_to
stores. The list is cached briefly so a page of cases costs one lookup, and when Keycloak
cannot be reached the last good list is served instead of emptying the dropdown.
"""

import logging
import os
import threading
import time
from urllib.parse import quote

import httpx

from .models import Engineer
from .service_token import ServiceTokenUnavailable, get_service_token
from .service_token import reset_cache as reset_token_cache

logger = logging.getLogger(__name__)

DEFAULT_GROUP = "Test-SWE"
# Shown next to each name in the "Assign to" list.
ENGINEER_ROLE = "Engineer"
CACHE_SECONDS = 60.0
PAGE_SIZE = 100
# Keycloak is in the same network; a slow answer is a failure, not something to wait on.
REQUEST_TIMEOUT_SECONDS = 5


class EngineerDirectoryUnavailable(Exception):
    """Keycloak could not say who the engineers are, and no earlier list is cached."""


_lock = threading.Lock()
_engineers: list[Engineer] | None = None
_loaded_at = 0.0


def reset_cache() -> None:
    """Forget the cached list. For tests, and to pick up group changes immediately."""
    global _engineers, _loaded_at
    with _lock:
        _engineers = None
        _loaded_at = 0.0


def _admin_url() -> str:
    base = (os.getenv("KEYCLOAK_URL") or "http://localhost:8180").rstrip("/")
    realm = os.getenv("KEYCLOAK_REALM") or "retedai"
    return f"{base}/admin/realms/{quote(realm, safe='')}"


def _group_path() -> str:
    return (os.getenv("KEYCLOAK_ASSIGNEE_GROUP") or DEFAULT_GROUP).strip().strip("/")


def _to_engineer(member: dict) -> Engineer:
    name = " ".join(
        part.strip() for part in (member.get("firstName"), member.get("lastName")) if part and part.strip()
    )
    return Engineer(id=member["username"], name=name or member["username"], role=ENGINEER_ROLE)


def _fetch() -> list[Engineer]:
    """Read the group's enabled members from Keycloak, sorted by name."""
    try:
        token = get_service_token()
    except ServiceTokenUnavailable as error:
        raise EngineerDirectoryUnavailable(str(error)) from error

    group_path = _group_path()
    headers = {"Authorization": f"Bearer {token}"}
    members: list[dict] = []
    try:
        with httpx.Client(timeout=REQUEST_TIMEOUT_SECONDS, headers=headers) as client:
            group = client.get(f"{_admin_url()}/group-by-path/{quote(group_path, safe='/')}")
            if group.status_code == 401:
                # The cached service token is no longer accepted; get a new one next time.
                reset_token_cache()
            if group.status_code != 200:
                raise EngineerDirectoryUnavailable(
                    f"Keycloak returned {group.status_code} for group {group_path}"
                )
            group_id = group.json()["id"]

            first = 0
            while True:
                page = client.get(
                    f"{_admin_url()}/groups/{quote(group_id, safe='')}/members",
                    params={"first": first, "max": PAGE_SIZE, "briefRepresentation": "true"},
                )
                if page.status_code != 200:
                    raise EngineerDirectoryUnavailable(
                        f"Keycloak returned {page.status_code} for members of {group_path}"
                    )
                batch = page.json()
                members.extend(batch)
                if len(batch) < PAGE_SIZE:
                    break
                first += PAGE_SIZE
    except httpx.HTTPError as error:
        raise EngineerDirectoryUnavailable(f"Keycloak is unreachable: {error}") from error

    engineers = [
        _to_engineer(member)
        for member in members
        if member.get("username") and member.get("enabled", True)
    ]
    return sorted(engineers, key=lambda item: (item.name.lower(), item.id))


def list_engineers() -> list[Engineer]:
    """The engineers a case can be assigned to.

    Raises EngineerDirectoryUnavailable only when Keycloak cannot be read and there is
    no earlier list to fall back on.
    """
    global _engineers, _loaded_at
    with _lock:
        if _engineers is not None and time.monotonic() - _loaded_at < CACHE_SECONDS:
            return list(_engineers)
        cached = _engineers

    try:
        fresh = _fetch()
    except EngineerDirectoryUnavailable:
        if cached is None:
            raise
        logger.warning("Could not refresh engineers from Keycloak; serving the last known list", exc_info=True)
        with _lock:
            # Wait a full cache period before asking again, so an outage does not make
            # every request sit through a Keycloak timeout.
            _loaded_at = time.monotonic()
        return list(cached)

    with _lock:
        _engineers = fresh
        _loaded_at = time.monotonic()
    return list(fresh)


def find_engineer(engineer_id: str) -> Engineer | None:
    return next((item for item in list_engineers() if item.id == engineer_id), None)
