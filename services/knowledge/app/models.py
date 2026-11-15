from typing import Literal

from pydantic import BaseModel, Field

# Matches the CHECK constraint on knowledge_svc.documents.source_type.
SourceType = Literal["runbook", "past_case", "doc"]


class Chunk(BaseModel):
    content: str
    vector: list[float] = Field(default_factory=list)


class Document(BaseModel):
    id: str
    source_type: SourceType
    source_ref: str | None = None
    title: str
    content: str
    chunks: list[Chunk] = Field(default_factory=list)


class SearchResult(BaseModel):
    id: str
    type: SourceType
    title: str
    snippet: str  # HTML-escaped; only <mark> tags, at most SNIPPET_MAX_CHARS visible characters
    content: str
    # The document's best-matching chunk (whole content if it has none): what to give an AI as context.
    chunk: str
    source_ref: str | None = None  # the case id for a past case
    score: float


class KnowledgeResultDetail(BaseModel):
    id: str
    type: SourceType
    title: str
    content: str
    source_ref: str | None = None


class CaseSearchResponse(BaseModel):
    case_id: str
    # "hybrid": matched by meaning and by words; "keyword_fallback": by words only.
    search_mode: Literal["hybrid", "keyword_fallback"]
    results: list[SearchResult]
