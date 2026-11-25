"""In-memory stand-in for CaseRepository so tests never need PostgreSQL.

Only create, get and list are overridden. Each instance has its own store, so
cases never leak between tests.
"""

from datetime import datetime, timezone
from uuid import uuid4

from app.db import CaseRepository
from app.models import Action, Case, Engineer


# The engineers every test can assign, standing in for the Keycloak group (see conftest.py).
TEST_ENGINEERS = [
    Engineer(id="maya-chen", name="Maya Chen", role="Platform engineer"),
    Engineer(id="noah-williams", name="Noah Williams", role="Systems engineer"),
    Engineer(id="sofia-patel", name="Sofia Patel", role="Application engineer"),
]


class MemoryCaseRepository(CaseRepository):
    def __init__(self) -> None:
        super().__init__()
        self._cases: dict[str, Case] = {}

    def create(self, payload, user) -> Case:
        now = datetime.now(timezone.utc)
        case = Case(
            id=str(uuid4()),
            title=payload.title,
            description=payload.description,
            priority=payload.priority,
            status="open",
            created_at=now,
            updated_at=now,
            actions=[Action(id=str(uuid4()), action="case.created", actor=user.id, created_at=now)],
        )
        self._cases[case.id] = case
        return case

    def get(self, case_id: str) -> Case | None:
        return self._cases.get(str(case_id))

    def list(self, status: str | None = None, priority: str | None = None) -> list[Case]:
        items = [
            item for item in self._cases.values()
            if (status is None or item.status == status)
            and (priority is None or item.priority == priority)
        ]
        return sorted(items, key=lambda item: item.created_at, reverse=True)
