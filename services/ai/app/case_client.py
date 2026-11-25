import os
from uuid import UUID

import httpx


class CaseNotFound(Exception):
    pass


class CaseServiceUnavailable(Exception):
    pass


class DownstreamAuthError(Exception):
    """Case or Knowledge rejected the caller's forwarded token (401 or 403)."""

    def __init__(self, status_code: int) -> None:
        super().__init__(status_code)
        self.status_code = status_code


async def fetch_case(case_id: UUID, authorization: str) -> dict:
    """Read a case through the Case service API, never its tables, as the calling user."""
    case_url = os.getenv("CASE_SERVICE_URL", "http://localhost:8001")
    try:
        async with httpx.AsyncClient(timeout=3) as client:
            response = await client.get(
                f"{case_url}/cases/{case_id}", headers={"authorization": authorization}
            )
    except httpx.HTTPError as error:
        raise CaseServiceUnavailable(str(error)) from error

    if response.status_code == 404:
        raise CaseNotFound(str(case_id))
    if response.status_code in (401, 403):
        raise DownstreamAuthError(response.status_code)
    if response.status_code >= 400:
        raise CaseServiceUnavailable(f"Case service returned {response.status_code}")
    return response.json()
