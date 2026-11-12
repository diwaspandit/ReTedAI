"""Shared cache of ranked knowledge search results for a case (SCRUM-83).

Valkey holds the entries, so every replica of this service reads the same cache. The
cache is only ever a shortcut: every function here swallows Valkey errors, so a missing,
stopped, or slow cache turns into a miss and search runs as if it were not there.
"""

import hashlib
import json
import logging
import os
import threading
import time

import valkey
from valkey.exceptions import ValkeyError

logger = logging.getLogger(__name__)

# Bump the version when the cached payload's shape changes, so old entries are never read.
KEY_PREFIX = "knowledge:case-search:v1:"
DEFAULT_TTL_SECONDS = 300
# A cache that does not answer quickly costs more than it saves.
SOCKET_TIMEOUT_SECONDS = 0.25
# After a failure, skip the cache for this long instead of paying the timeout on every request.
RETRY_AFTER_SECONDS = 30.0

_client: valkey.Valkey | None = None
_client_url: str | None = None
_lock = threading.Lock()
_unavailable_until = 0.0


def _get_client() -> valkey.Valkey | None:
    """The shared client, or None when no cache is configured or it recently failed."""
    global _client, _client_url
    url = os.getenv("KNOWLEDGE_CACHE_URL")
    if not url or time.monotonic() < _unavailable_until:
        return None
    with _lock:
        if _client is None or _client_url != url:
            # Creating the client does not connect; the first command does.
            _client = valkey.Valkey.from_url(
                url,
                socket_timeout=SOCKET_TIMEOUT_SECONDS,
                socket_connect_timeout=SOCKET_TIMEOUT_SECONDS,
                decode_responses=True,
            )
            _client_url = url
    return _client


def _failed(operation: str, error: Exception) -> None:
    global _unavailable_until
    if time.monotonic() >= _unavailable_until:  # log once per outage, not once per request
        logger.warning(
            "Knowledge cache %s failed, searching without it for %ss: %s", operation, RETRY_AFTER_SECONDS, error
        )
    _unavailable_until = time.monotonic() + RETRY_AFTER_SECONDS


def enabled() -> bool:
    """Whether to use the cache now: one is configured and it has not just failed.

    Callers check this before preparing a key, so an unconfigured or failing cache costs
    nothing, not even the index version read.
    """
    return _get_client() is not None


def ttl_seconds() -> int:
    """How long an entry lives: KNOWLEDGE_CACHE_TTL_SECONDS, or the default if unset or invalid."""
    raw = os.getenv("KNOWLEDGE_CACHE_TTL_SECONDS", "")
    try:
        value = int(raw)
    except ValueError:
        value = 0
    return value if value > 0 else DEFAULT_TTL_SECONDS


def cache_key(case_id: str, query_text: str, roles: list[str], index_version: str) -> str:
    """One key per case, search text, set of roles, and knowledge index version.

    Roles are part of the key, so callers who may see different documents never share an
    entry. The parts are JSON-encoded rather than joined, so no case text can be crafted
    to make two different inputs produce the same key material.
    """
    material = json.dumps([case_id, query_text, sorted(set(roles)), index_version], separators=(",", ":"))
    return KEY_PREFIX + hashlib.sha256(material.encode("utf-8")).hexdigest()


def get(key: str) -> str | None:
    """The stored value, or None on a miss or any cache failure."""
    client = _get_client()
    if client is None:
        return None
    try:
        return client.get(key)
    except (ValkeyError, OSError) as error:
        _failed("read", error)
        return None


def put(key: str, value: str) -> None:
    """Store a value for ttl_seconds(); a failure is logged and otherwise ignored."""
    client = _get_client()
    if client is None:
        return
    try:
        client.set(key, value, ex=ttl_seconds())
    except (ValkeyError, OSError) as error:
        _failed("write", error)
