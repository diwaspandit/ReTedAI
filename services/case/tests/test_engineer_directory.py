"""Unit tests for the Keycloak-backed engineer directory.

Keycloak is replaced by a fake HTTP client that answers the two admin endpoints the
directory calls, so these never touch the network.
"""

import httpx
import pytest

from app import engineer_directory
from app.engineer_directory import EngineerDirectoryUnavailable
from app.models import Engineer
from app.service_token import ServiceTokenUnavailable

# conftest.py swaps the directory for fixed engineers everywhere else; these tests
# exercise the real one.
pytestmark = pytest.mark.real_engineer_directory

GROUP_ID = "5f0c7a52-group"


def member(username: str, first: str = "", last: str = "", enabled: bool = True) -> dict:
    return {"id": f"id-{username}", "username": username, "firstName": first, "lastName": last, "enabled": enabled}


class FakeResponse:
    def __init__(self, status_code: int, payload=None) -> None:
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


class FakeKeycloak:
    """Stands in for httpx.Client and records every request the directory makes."""

    def __init__(self) -> None:
        self.members: list[dict] = []
        self.group_status = 200
        self.members_status = 200
        self.error: Exception | None = None
        self.requests: list[tuple[str, dict | None]] = []
        self.client_headers: dict | None = None

    def __call__(self, *args, **kwargs) -> "FakeKeycloak":
        self.client_headers = kwargs.get("headers")
        return self

    def __enter__(self) -> "FakeKeycloak":
        return self

    def __exit__(self, *exc) -> bool:
        return False

    def get(self, url: str, params: dict | None = None) -> FakeResponse:
        self.requests.append((url, params))
        if self.error is not None:
            raise self.error
        if "/group-by-path/" in url:
            return FakeResponse(self.group_status, {"id": GROUP_ID, "name": "Test-SWE"})
        first, size = params["first"], params["max"]
        return FakeResponse(self.members_status, self.members[first:first + size])

    def group_lookups(self) -> list[str]:
        return [url for url, _ in self.requests if "/group-by-path/" in url]

    def member_pages(self) -> list[dict]:
        return [params for url, params in self.requests if url.endswith("/members")]


@pytest.fixture(autouse=True)
def fresh_directory(monkeypatch):
    engineer_directory.reset_cache()
    monkeypatch.setenv("KEYCLOAK_URL", "http://keycloak.test/")
    monkeypatch.setenv("KEYCLOAK_REALM", "retedai")
    monkeypatch.delenv("KEYCLOAK_ASSIGNEE_GROUP", raising=False)
    monkeypatch.setattr(engineer_directory, "get_service_token", lambda: "service-token")
    yield
    engineer_directory.reset_cache()


@pytest.fixture
def keycloak(monkeypatch) -> FakeKeycloak:
    fake = FakeKeycloak()
    monkeypatch.setattr(engineer_directory.httpx, "Client", fake)
    return fake


# --- Reading the group ---


def test_group_members_become_assignable_engineers(keycloak) -> None:
    keycloak.members = [member("diwas_pandit", "Diwas", "Pandit")]

    engineers = engineer_directory.list_engineers()

    assert engineers == [Engineer(id="diwas_pandit", name="Diwas Pandit", role="Engineer")]
    assert keycloak.group_lookups() == ["http://keycloak.test/admin/realms/retedai/group-by-path/Test-SWE"]
    assert keycloak.requests[1][0] == f"http://keycloak.test/admin/realms/retedai/groups/{GROUP_ID}/members"
    assert keycloak.client_headers == {"Authorization": "Bearer service-token"}


def test_engineers_are_sorted_by_name(keycloak) -> None:
    keycloak.members = [
        member("zorba", "Ray", "Zorba"),
        member("acharya", "suman", "Acharya"),
        member("basnet", "Anup", "Basnet"),
    ]

    names = [item.name for item in engineer_directory.list_engineers()]

    assert names == ["Anup Basnet", "Ray Zorba", "suman Acharya"]


def test_disabled_members_cannot_be_assigned(keycloak) -> None:
    keycloak.members = [member("active", "Active", "User"), member("gone", "Gone", "User", enabled=False)]

    assert [item.id for item in engineer_directory.list_engineers()] == ["active"]


def test_member_without_a_name_is_shown_by_username(keycloak) -> None:
    keycloak.members = [member("no_name"), member("first_only", "Only", " ")]

    by_id = {item.id: item.name for item in engineer_directory.list_engineers()}

    assert by_id == {"no_name": "no_name", "first_only": "Only"}


def test_group_comes_from_the_environment(keycloak, monkeypatch) -> None:
    monkeypatch.setenv("KEYCLOAK_ASSIGNEE_GROUP", "/Support/Night Shift/")

    engineer_directory.list_engineers()

    assert keycloak.group_lookups() == [
        "http://keycloak.test/admin/realms/retedai/group-by-path/Support/Night%20Shift"
    ]


def test_large_groups_are_read_page_by_page(keycloak, monkeypatch) -> None:
    monkeypatch.setattr(engineer_directory, "PAGE_SIZE", 2)
    keycloak.members = [member(f"user{n}", "User", str(n)) for n in range(5)]

    engineers = engineer_directory.list_engineers()

    assert len(engineers) == 5
    assert [page["first"] for page in keycloak.member_pages()] == [0, 2, 4]
    assert all(page["max"] == 2 and page["briefRepresentation"] == "true" for page in keycloak.member_pages())


def test_find_engineer_by_username(keycloak) -> None:
    keycloak.members = [member("diwas_pandit", "Diwas", "Pandit")]

    assert engineer_directory.find_engineer("diwas_pandit").name == "Diwas Pandit"
    assert engineer_directory.find_engineer("maya-chen") is None


# --- Caching ---


def test_list_is_cached_between_calls(keycloak) -> None:
    keycloak.members = [member("diwas_pandit", "Diwas", "Pandit")]

    engineer_directory.list_engineers()
    engineer_directory.find_engineer("diwas_pandit")

    assert len(keycloak.group_lookups()) == 1


def test_list_is_read_again_once_the_cache_expires(keycloak, monkeypatch) -> None:
    monkeypatch.setattr(engineer_directory, "CACHE_SECONDS", 0)
    keycloak.members = [member("first", "First", "Person")]
    engineer_directory.list_engineers()

    keycloak.members.append(member("second", "Second", "Person"))

    assert [item.id for item in engineer_directory.list_engineers()] == ["first", "second"]
    assert len(keycloak.group_lookups()) == 2


def test_callers_cannot_change_the_cached_list(keycloak) -> None:
    keycloak.members = [member("diwas_pandit", "Diwas", "Pandit")]

    engineer_directory.list_engineers().clear()

    assert len(engineer_directory.list_engineers()) == 1


# --- When Keycloak cannot be read ---


@pytest.mark.parametrize("failure", ["group", "members"])
def test_refused_request_makes_the_directory_unavailable(keycloak, failure) -> None:
    if failure == "group":
        keycloak.group_status = 403
    else:
        keycloak.members_status = 403

    with pytest.raises(EngineerDirectoryUnavailable, match="403"):
        engineer_directory.list_engineers()


def test_unreachable_keycloak_makes_the_directory_unavailable(keycloak) -> None:
    keycloak.error = httpx.HTTPError("connection refused")

    with pytest.raises(EngineerDirectoryUnavailable, match="unreachable"):
        engineer_directory.list_engineers()


def test_missing_service_token_makes_the_directory_unavailable(keycloak, monkeypatch) -> None:
    def no_token() -> str:
        raise ServiceTokenUnavailable("KEYCLOAK_SYNC_CLIENT_ID is not set")

    monkeypatch.setattr(engineer_directory, "get_service_token", no_token)

    with pytest.raises(EngineerDirectoryUnavailable, match="KEYCLOAK_SYNC_CLIENT_ID"):
        engineer_directory.list_engineers()
    assert keycloak.requests == []


def test_rejected_service_token_is_dropped(keycloak, monkeypatch) -> None:
    dropped = []
    monkeypatch.setattr(engineer_directory, "reset_token_cache", lambda: dropped.append(True))
    keycloak.group_status = 401

    with pytest.raises(EngineerDirectoryUnavailable):
        engineer_directory.list_engineers()

    assert dropped == [True]


def test_last_known_list_is_served_while_keycloak_is_down(keycloak, monkeypatch) -> None:
    monkeypatch.setattr(engineer_directory, "CACHE_SECONDS", 0)
    keycloak.members = [member("diwas_pandit", "Diwas", "Pandit")]
    engineer_directory.list_engineers()

    keycloak.error = httpx.HTTPError("connection refused")

    assert [item.id for item in engineer_directory.list_engineers()] == ["diwas_pandit"]


def test_outage_is_not_retried_on_every_request(keycloak) -> None:
    keycloak.members = [member("diwas_pandit", "Diwas", "Pandit")]
    engineer_directory.list_engineers()
    # Make the cached list stale, then take Keycloak down.
    engineer_directory._loaded_at -= engineer_directory.CACHE_SECONDS + 1
    keycloak.error = httpx.HTTPError("connection refused")

    engineer_directory.list_engineers()
    engineer_directory.list_engineers()

    assert len(keycloak.group_lookups()) == 2, "one good read, then one failed retry, then the cache"
