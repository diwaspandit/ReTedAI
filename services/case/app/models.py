from datetime import datetime, timezone
from uuid import uuid4

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Comment(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    author: str
    body: str
    created_at: datetime = Field(default_factory=utc_now)


class Action(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    action: str
    actor: str
    created_at: datetime = Field(default_factory=utc_now)


class KnowledgeSyncState(BaseModel):
    """Where this case stands with the knowledge base (SCRUM-78).

    Reported so a stalled queue is visible somewhere other than a container log. A
    failure here never fails the resolve: the case is resolved, and the knowledge copy
    is retried. `attempts` separates "queued a moment ago" from "has been failing".
    """

    operation: str  # "publish" or "withdraw"
    status: str  # "pending", "synced", "failed" or "superseded"
    attempts: int = 0


class Engineer(BaseModel):
    id: str
    name: str
    role: str
    availability: str = "available"


class Case(BaseModel):
    id: str
    title: str
    description: str
    priority: str
    status: str
    diagnosis: str | None = None
    # The engineer's confirmed final resolution. Required to resolve a case (SCRUM-78);
    # distinct from diagnosis, which is the AI's suggestion and never confirmed on its own.
    resolution: str | None = None
    # The newest knowledge sync for this case, or None if it has never been queued.
    knowledge_sync: KnowledgeSyncState | None = None
    assigned_to: str | None = None
    assigned_at: datetime | None = None
    assigned_engineer: Engineer | None = None
    comments: list[Comment] = Field(default_factory=list)
    actions: list[Action] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
