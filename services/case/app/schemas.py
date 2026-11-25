from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CreateCaseRequest(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    description: str = Field(min_length=10, max_length=5000)
    priority: str = Field(min_length=1, max_length=32)


class UpdateCaseRequest(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    summary: str = Field(min_length=10, max_length=5000)
    priority: str = Field(pattern="^(low|medium|high|urgent)$")
    status: str = Field(pattern="^(open|approved|resolved)$")


class ApproveCaseRequest(BaseModel):
    note: str = Field(default="Approved", max_length=1000)


class AssignCaseRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    assignee_id: str = Field(min_length=1, max_length=220)


class AssignCaseResponse(BaseModel):
    case_id: str
    assigned_to: str
    assigned_at: datetime
    assigned_by: str


