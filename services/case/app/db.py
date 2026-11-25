from __future__ import annotations

import os
from uuid import UUID, uuid4

from pydantic import BaseModel
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from shared.auth import CurrentUser

from . import engineer_directory
from .engineer_directory import EngineerDirectoryUnavailable
from .models import Action, Case, Engineer, KnowledgeSyncState
from .schemas import ApproveCaseRequest, CreateCaseRequest


class CaseRepository:
    def __init__(self) -> None:
        self._pool: ConnectionPool | None = None

    def _get_pool(self) -> ConnectionPool:
        if self._pool is None:
            self._pool = ConnectionPool(
                conninfo=os.environ["DATABASE_URL"],
                kwargs={"row_factory": dict_row},
                min_size=1,
                max_size=5,
            )
        return self._pool

    def _case_from_row(self, row: dict, actions: list[dict], sync: dict | None = None) -> Case:
        return Case(
            knowledge_sync=(
                KnowledgeSyncState(
                    operation=sync["operation"], status=sync["status"], attempts=sync["attempts"]
                )
                if sync is not None
                else None
            ),
            id=str(row["id"]),
            title=row["title"],
            description=row["description"],
            priority=row["priority"],
            status=row["status"],
            diagnosis=row["diagnosis"],
            resolution=row.get("resolution"),
            assigned_to=row.get("assigned_to"),
            assigned_at=row.get("assigned_at"),
            assigned_engineer=self._assigned_engineer(row.get("assigned_to")),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            actions=[
                Action(
                    id=str(action["id"]),
                    action=action["action"],
                    actor=action["actor"],
                    created_at=action["created_at"],
                )
                for action in actions
            ],
        )

    def list(
        self,
        status: str | None = None,
        priority: str | None = None,
    ) -> list[Case]:
        conditions = []
        params = []
        if status is not None:
            conditions.append("status = %s")
            params.append(status)
        if priority is not None:
            conditions.append("priority = %s")
            params.append(priority)

        query = """
            SELECT id, title, description, priority, status, diagnosis, resolution,
                   assigned_to, assigned_at, created_at, updated_at
            FROM case_svc.cases
        """
        if conditions:
            query += "WHERE " + " AND ".join(conditions) + "\n"
        query += "ORDER BY created_at DESC"

        with self._get_pool().connection() as connection:
            rows = connection.execute(query, tuple(params)).fetchall()
            actions = connection.execute(
                """
                SELECT id, case_id, action, actor, created_at
                FROM case_svc.case_actions
                ORDER BY created_at ASC
                """
            ).fetchall()
            # The newest sync per case, so a list can show which cases are still
            # waiting on the knowledge base (SCRUM-78).
            syncs = connection.execute(
                """
                SELECT DISTINCT ON (case_id) case_id, operation, status, attempts
                FROM case_svc.knowledge_syncs
                ORDER BY case_id, created_at DESC
                """
            ).fetchall()

        actions_by_case: dict[UUID, list[dict]] = {}
        for action in actions:
            actions_by_case.setdefault(action["case_id"], []).append(action)
        sync_by_case = {sync["case_id"]: sync for sync in syncs}
        return [
            self._case_from_row(
                row, actions_by_case.get(row["id"], []), sync_by_case.get(row["id"])
            )
            for row in rows
        ]

    def get(self, case_id: str) -> Case | None:
        try:
            parsed_case_id = UUID(case_id)
        except ValueError:
            return None

        with self._get_pool().connection() as connection:
            row = connection.execute(
                """
                SELECT id, title, description, priority, status, diagnosis, resolution,
                   assigned_to, assigned_at, created_at, updated_at
                FROM case_svc.cases
                WHERE id = %s
                """,
                (parsed_case_id,),
            ).fetchone()
            if row is None:
                return None
            actions = connection.execute(
                """
                SELECT id, action, actor, created_at
                FROM case_svc.case_actions
                WHERE case_id = %s
                ORDER BY created_at ASC
                """,
                (parsed_case_id,),
            ).fetchall()
            sync = connection.execute(
                """
                SELECT operation, status, attempts
                FROM case_svc.knowledge_syncs
                WHERE case_id = %s
                ORDER BY created_at DESC
                LIMIT 1
                """,
                (parsed_case_id,),
            ).fetchone()

        return self._case_from_row(row, actions, sync)

    def engineers(self) -> list[Engineer]:
        """The members of the Keycloak assignee group (see engineer_directory.py)."""
        return engineer_directory.list_engineers()

    def _assigned_engineer(self, assignee_id: str | None) -> Engineer | None:
        """Who a case is assigned to, as Keycloak currently describes them.

        A case keeps showing its assignee, by the stored id, when that person has since
        left the group or when Keycloak cannot be reached, rather than looking unassigned.
        """
        if not assignee_id:
            return None
        try:
            engineer = engineer_directory.find_engineer(assignee_id)
        except EngineerDirectoryUnavailable:
            engineer = None
        return engineer or Engineer(
            id=assignee_id, name=assignee_id, role=engineer_directory.ENGINEER_ROLE
        )

    def create(self, payload: CreateCaseRequest, user: CurrentUser) -> Case:
        case_id = uuid4()
        action_id = uuid4()
        with self._get_pool().connection() as connection:
            with connection.transaction():
                connection.execute(
                    """
                    INSERT INTO case_svc.cases
                        (id, title, description, priority, status, created_by)
                    VALUES (%s, %s, %s, %s, 'open', %s)
                    """,
                    (case_id, payload.title, payload.description, payload.priority, user.id),
                )
                connection.execute(
                    """
                    INSERT INTO case_svc.case_actions (id, case_id, action, actor)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (action_id, case_id, "case.created", user.id),
                )
        item = self.get(str(case_id))
        assert item is not None
        return item

    def update(self, case_id: str, payload: BaseModel) -> Case | None:
        try:
            parsed_case_id = UUID(case_id)
        except ValueError:
            return None

        allowed_fields = {"title", "description", "priority", "status"}
        changes = {
            field: value
            for field, value in payload.model_dump(exclude_unset=True).items()
            if field in allowed_fields
        }
        if not changes:
            return self.get(case_id)

        assignments = ", ".join(
            f"{field} = COALESCE(%s, {field})" for field in changes
        )
        parameters = (*changes.values(), parsed_case_id)
        with self._get_pool().connection() as connection:
            with connection.transaction():
                updated = connection.execute(
                    f"""
                    UPDATE case_svc.cases
                    SET {assignments}, updated_at = NOW()
                    WHERE id = %s
                    RETURNING id
                    """,
                    parameters,
                ).fetchone()
                if updated is None:
                    return None

        return self.get(case_id)

    def approve(
        self,
        case_id: str,
        payload: ApproveCaseRequest,
        user: CurrentUser,
    ) -> Case | None:
        try:
            parsed_case_id = UUID(case_id)
        except ValueError:
            return None

        with self._get_pool().connection() as connection:
            with connection.transaction():
                updated = connection.execute(
                    """
                    UPDATE case_svc.cases
                    SET status = 'approved', updated_at = NOW()
                    WHERE id = %s
                    RETURNING id
                    """,
                    (parsed_case_id,),
                ).fetchone()
                if updated is None:
                    return None
                connection.execute(
                    """
                    INSERT INTO case_svc.case_actions (id, case_id, action, actor)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (
                        uuid4(),
                        parsed_case_id,
                        f"diagnosis.approved: {payload.note}",
                        user.id,
                    ),
                )

        return self.get(case_id)



repository = CaseRepository()
