#!/usr/bin/env python3
import json
import os
from pathlib import Path
from urllib import request

ROOT = Path(__file__).parent
CASE_URL = os.getenv("CASE_SERVICE_URL", "http://localhost:8001")
KNOWLEDGE_URL = os.getenv("KNOWLEDGE_SERVICE_URL", "http://localhost:8003")


def post(url: str, payload: dict[str, str], access_token: str) -> dict:
    body = json.dumps(payload).encode()
    req = request.Request(
        url,
        data=body,
        headers={
            "content-type": "application/json",
            "Authorization": f"Bearer {access_token}",
        },
    )
    with request.urlopen(req, timeout=10) as response:
        if response.status not in {200, 201}:
            raise RuntimeError(f"Seed request failed: {url} ({response.status})")
        return json.loads(response.read())


def main() -> None:
    access_token = os.getenv("SEED_ACCESS_TOKEN", "").strip()
    if not access_token:
        raise RuntimeError(
            "SEED_ACCESS_TOKEN must contain a valid Keycloak bearer token with the admin role."
        )

    cases = json.loads((ROOT / "past_cases.json").read_text())
    for item in cases:
        case = post(
            f"{CASE_URL}/cases",
            {
                "title": item["title"],
                "description": item["summary"],
                "priority": "medium",
            },
            access_token,
        )
        # Knowledge keeps only the case id as a reference; it never reads the Case service's tables.
        post(
            f"{KNOWLEDGE_URL}/documents",
            {
                "title": item["title"],
                "content": item["resolution"],
                "source_type": "past_case",
                "source_ref": case["id"],
            },
            access_token,
        )

    for runbook in sorted((ROOT / "runbooks").glob("*.md")):
        post(
            f"{KNOWLEDGE_URL}/documents",
            {
                "title": runbook.stem.replace("-", " ").title(),
                "content": runbook.read_text(),
                "source_type": "runbook",
            },
            access_token,
        )

    print(f"Loaded {len(cases)} cases and runbooks into the services.")


if __name__ == "__main__":
    main()
