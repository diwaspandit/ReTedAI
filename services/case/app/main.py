from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field, model_validator

from shared.auth import CurrentUser, get_current_user, require_roles

from . import sync
from .db import repository
from .engineer_directory import EngineerDirectoryUnavailable
from .events import emit_case_created
from .models import Case, Engineer
from .schemas import (
    ApproveCaseRequest, AssignCaseRequest, AssignCaseResponse,
)

app = FastAPI(title="reTedAI Case Service", version="0.4.0")

# The status that requires a confirmed resolution and publishes to the knowledge base.
RESOLVED = "resolved"
CASE_STATUSES = ("open", "approved", RESOLVED)


class CreateCasePayload(BaseModel):
    """Client-owned fields from SCRUM-60's case_svc.cases table."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=3, max_length=160)
    description: str = Field(min_length=10, max_length=5000)
    priority: Literal["low", "medium", "high", "critical"]


class UpdateCasePayload(BaseModel):
    """Fields that may be changed on an existing support case."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str | None = Field(default=None, min_length=3, max_length=160)
    description: str | None = Field(default=None, min_length=10, max_length=5000)
    priority: Literal["low", "medium", "high", "critical"] | None = None
    # A closed set on purpose: an unrecognised status used to be accepted, which would
    # now also mean silently skipping the resolution rule and the knowledge sync.
    status: Literal["open", "approved", "resolved"] | None = None
    # The engineer's confirmed final resolution. str_strip_whitespace plus min_length=1
    # rejects a blank one here; a resolve that sends no resolution at all is caught in
    # the handler, which can see what is already stored.
    resolution: str | None = Field(default=None, min_length=1, max_length=10000)

    @model_validator(mode="after")
    def validate_changes(self) -> "UpdateCasePayload":
        if not self.model_fields_set:
            raise ValueError("At least one case field must be provided")

        null_fields = [
            field for field in self.model_fields_set if getattr(self, field) is None
        ]
        if null_fields:
            raise ValueError(f"Fields cannot be null: {', '.join(sorted(null_fields))}")
        return self


def parse_case_id(case_id: str) -> UUID:
    try:
        return UUID(case_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail="Case not found") from error


def available_engineers() -> list[Engineer]:
    """The engineers a case can be assigned to; 503 when Keycloak cannot say who they are."""
    try:
        return repository.engineers()
    except EngineerDirectoryUnavailable as error:
        raise HTTPException(
            status_code=503, detail="The engineer directory is unavailable"
        ) from error


@app.get("/", dependencies=[Depends(get_current_user)])
def root() -> dict[str, str]:
    return {"service": "case"}


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "case"}


@app.get(
    "/cases",
    response_model=list[Case],
    dependencies=[Depends(get_current_user)],
    summary="List support cases",
    response_description="Support cases matching the requested filters",
)
def list_cases(
    status: Annotated[
        str | None,
        Query(
            min_length=1,
            max_length=32,
            description="Only return cases with this status",
        ),
    ] = None,
    priority: Annotated[
        Literal["low", "medium", "high", "critical"] | None,
        Query(description="Only return cases with this priority"),
    ] = None,
) -> list[Case]:
    """Return support cases, optionally filtered by status and priority."""
    cases = repository.list()
    return [
        item
        for item in cases
        if (status is None or item.status == status)
        and (priority is None or getattr(item, "priority", None) == priority)
    ]


@app.post(
    "/cases",
    response_model=Case,
    status_code=status.HTTP_201_CREATED,
    summary="Create a support case",
    response_description="The newly created and persisted support case",
    responses={
        422: {"description": "Required case information is missing or invalid"}
    },
)
def create_case(
    payload: CreateCasePayload,
    response: Response,
    user: CurrentUser = Depends(get_current_user),
) -> Case:
    """Create a validated case and return its generated identifier."""
    item = repository.create(payload, user)
    emit_case_created(item)
    response.headers["Location"] = f"/cases/{item.id}"
    return item


@app.post(
    "/cases/{case_id}/assign",
    response_model=AssignCaseResponse,
    summary="Assign a support case",
    response_description="The case with its current assignee and assignment time",
    responses={
        404: {"description": "Case not found"},
        422: {"description": "Assignee information is missing or invalid"},
    },
)
def assign_case(
    case_id: str,
    payload: AssignCaseRequest,
    user: CurrentUser = Depends(get_current_user),
) -> AssignCaseResponse:
    """Persist the current assignee and append an assignment audit action."""
    parsed_case_id = parse_case_id(case_id)
    engineer = next(
        (item for item in available_engineers() if item.id == payload.assignee_id), None
    )
    if engineer is None:
        raise HTTPException(status_code=422, detail="Assignee is not an available engineer")

    with repository._get_pool().connection() as connection:
        with connection.transaction():
            assigned = connection.execute(
                """
                UPDATE case_svc.cases
                SET assigned_to = %s, assigned_at = NOW(), updated_at = NOW()
                WHERE id = %s
                RETURNING assigned_to, assigned_at
                """,
                (payload.assignee_id, parsed_case_id),
            ).fetchone()
            if assigned is None:
                raise HTTPException(status_code=404, detail="Case not found")

            connection.execute(
                """
                INSERT INTO case_svc.case_actions (id, case_id, action, actor)
                VALUES (%s, %s, %s, %s)
                """,
                (
                    uuid4(),
                    parsed_case_id,
                    f"case.assigned: {engineer.name}",
                    user.id,
                ),
            )

    return AssignCaseResponse(
        case_id=str(parsed_case_id),
        assigned_to=assigned["assigned_to"],
        assigned_at=assigned["assigned_at"],
        assigned_by=user.id,
    )


@app.get("/cases/{case_id}", response_model=Case, dependencies=[Depends(get_current_user)])
def get_case(case_id: str) -> Case:
    item = repository.get(case_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Case not found")
    return item


@app.patch(
    "/cases/{case_id}",
    response_model=Case,
    summary="Update a support case",
    response_description="The updated support case",
    responses={
        404: {"description": "Case not found"},
        422: {"description": "Submitted case information is invalid"},
    },
)
def update_case(
    case_id: str,
    payload: UpdateCasePayload,
    user: CurrentUser = Depends(get_current_user),
) -> Case:
    """Validate and persist changes to an existing support case.

    Resolving a case requires a confirmed resolution, which cannot be checked on the
    payload alone: a request may send `status: "resolved"` while the resolution was
    saved earlier. So the stored row is read first, under a lock, and the case, its
    audit action and its knowledge sync are written in that same transaction.
    """
    parsed_case_id = parse_case_id(case_id)
    changes = payload.model_dump(exclude_unset=True)
    assignments = ", ".join(f"{column} = %s" for column in changes)
    parameters = (*changes.values(), parsed_case_id)

    with repository._get_pool().connection() as connection:
        with connection.transaction():
            # FOR UPDATE: two requests resolving the same case in parallel would
            # otherwise both see the old status and both queue a sync.
            current = connection.execute(
                """
                SELECT title, description, status, resolution
                FROM case_svc.cases
                WHERE id = %s
                FOR UPDATE
                """,
                (parsed_case_id,),
            ).fetchone()
            if current is None:
                raise HTTPException(status_code=404, detail="Case not found")

            was_resolved = current["status"] == RESOLVED
            new_status = changes.get("status", current["status"])
            new_title = changes.get("title", current["title"])
            new_description = changes.get("description", current["description"])
            # An omitted resolution keeps the stored one; that is what lets a case be
            # resolved in one request and its wording corrected in the next.
            new_resolution = (changes.get("resolution", current["resolution"]) or "").strip()

            if new_status == RESOLVED and not new_resolution:
                raise HTTPException(
                    status_code=422,
                    detail="A confirmed resolution is required to resolve a case",
                )

            connection.execute(
                f"""
                UPDATE case_svc.cases
                SET {assignments}, updated_at = NOW()
                WHERE id = %s
                """,
                parameters,
            )

            changed_fields = ", ".join(sorted(changes))
            connection.execute(
                """
                INSERT INTO case_svc.case_actions (id, case_id, action, actor)
                VALUES (%s, %s, %s, %s)
                """,
                (
                    uuid4(),
                    parsed_case_id,
                    f"case.updated: {changed_fields}",
                    user.id,
                ),
            )

            # What the knowledge base now owes this case. Queued here so a resolved case
            # can never exist without its sync recorded; the HTTP call is made below,
            # after this transaction commits.
            queued = None
            if new_status == RESOLVED:
                digest = sync.content_hash(new_title, new_resolution)
                if not was_resolved or digest != sync.content_hash(
                    current["title"], (current["resolution"] or "").strip()
                ):
                    sync.enqueue(connection, parsed_case_id, sync.PUBLISH, digest)
                    queued = sync.PUBLISH
            elif was_resolved:
                # Reopened: the published solution is no longer confirmed.
                sync.enqueue(connection, parsed_case_id, sync.WITHDRAW, None)
                queued = sync.WITHDRAW

    if queued is not None:
        # Best effort, and deliberately after the commit: a knowledge base that is down
        # leaves the row pending for `python -m app.sync_pending`, and the case stays
        # resolved either way.
        sync.process_pending(case_id=parsed_case_id)

    item = repository.get(case_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Case not found")
    return item


@app.get("/engineers", response_model=list[Engineer], dependencies=[Depends(get_current_user)])
def list_engineers() -> list[Engineer]:
    return available_engineers()


@app.post("/cases/{case_id}/approve", response_model=Case)
def approve_case(
    case_id: str,
    payload: ApproveCaseRequest,
    user: CurrentUser = Depends(require_roles("approver", "admin")),
) -> Case:
    item = repository.approve(case_id, payload, user)
    if item is None:
        raise HTTPException(status_code=404, detail="Case not found")
    return item
