from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class Recommendation(BaseModel):
    step: int = Field(ge=1)
    text: str = Field(min_length=1)

    @field_validator("text")
    @classmethod
    def validate_recommendation_text(cls, value: str) -> str:
        value = value.strip()

        if len(value) == 0:
            raise ValueError("No recommendation available")

        return value


class AnalysisResult(BaseModel):
    """What a model run must produce before it is returned to the caller."""

    causes: list[str] = Field(min_length=1)
    recommendations: list[Recommendation] = Field(min_length=1)

    @field_validator("causes")
    @classmethod
    def validate_cause_text(cls, causes: list[str]) -> list[str]:
        validated_causes: list[str] = []

        for cause in causes:
            validated_cause = cause.strip()

            if len(validated_cause) == 0:
                raise ValueError ("Cause text must not be blank")

            validated_causes.append(validated_cause)

        return validated_causes

class AnalysisResponse(AnalysisResult):
    """One analysis run; fields mirror the ai_svc.analyses columns (SCRUM-22)."""

    case_id: UUID
    sources: list[str]
    source_model: str
    generated_at: datetime
