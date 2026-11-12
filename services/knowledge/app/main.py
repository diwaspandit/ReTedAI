import logging
from typing import Literal
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ValidationError, field_validator

from . import cache
from .auth import CurrentUser, get_current_user, require_roles
from .case_client import CaseNotFound, CaseServiceUnavailable, DownstreamAuthError, fetch_case
from .db import KnowledgeStoreUnavailable, Ranking, repository
from .embeddings import EmbeddingUnavailable
from .models import CaseSearchResponse, Document, SearchResult, SourceType
from .search import search

app = FastAPI(title="reTedAI Knowledge Service", version="0.1.0")
logger = logging.getLogger(__name__)

CASE_SEARCH_LIMIT = 5
# A case's title and description share a few common words with almost any document, so
# shared words cannot decide relevance: measured on mock and seed data, unrelated cases
# shared up to 3 distinct words with some document, while meaning separated them cleanly
# (correct documents 0.677-0.834, best unrelated 0.594-0.646). So a document must pass
# MIN_VECTOR_SCORE, and words only order the results. Against 0.9/0.1 with a word-only
# path, this found the same 10/10 documents, ranked 8/10 first instead of 4/10, and left
# 4/4 unrelated cases empty instead of 1/4. In keyword fallback a word match needs a
# rank of 0.3, more than one mention of one word in a document's body (0.286).
CASE_RANKING = Ranking(keyword_weight=0.3, vector_weight=0.7, min_keyword_score=0.3, meaning_required=True)


class CreateDocumentRequest(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    content: str = Field(min_length=10)
    source_type: SourceType = "doc"
    source_ref: str | None = Field(default=None, max_length=255)

    @field_validator("content")
    @classmethod
    def content_not_blank(cls, value: str) -> str:
        # Blank content has no chunks to embed, so the document could never be found by meaning.
        if not value.strip():
            raise ValueError("content must not be blank")
        return value


class _CachedCaseSearch(BaseModel):
    """What the cache stores for a case search. The case id is not stored: it always comes from the request."""

    search_mode: Literal["hybrid", "keyword_fallback"]
    results: list[SearchResult]


def _read_cached(key: str) -> _CachedCaseSearch | None:
    """The cached ranked results for key, or None. An unreadable entry is a miss, never an error."""
    value = cache.get(key)
    if value is None:
        return None
    try:
        return _CachedCaseSearch.model_validate_json(value)
    except ValidationError:
        logger.warning("Ignoring an unreadable knowledge cache entry")
        return None


def _store_unavailable() -> HTTPException:
    return HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Knowledge store is unavailable")


@app.exception_handler(DownstreamAuthError)
def downstream_auth_error(request: Request, error: DownstreamAuthError) -> JSONResponse:
    """The Case service rejected the forwarded token: report it as the caller's auth error, not an outage."""
    if error.status_code == 401:
        return JSONResponse(
            {"detail": "Invalid or expired token"},
            status_code=401,
            headers={"WWW-Authenticate": "Bearer"},
        )
    return JSONResponse({"detail": "Not allowed by a downstream service"}, status_code=403)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "knowledge"}


@app.post(
    "/documents",
    response_model=Document,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_roles("admin"))],
)
def create_document(payload: CreateDocumentRequest) -> Document:
    try:
        return repository.add(payload.title, payload.content, payload.source_type, payload.source_ref)
    except EmbeddingUnavailable as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Embedding provider is unavailable"
        ) from error
    except KnowledgeStoreUnavailable as error:
        raise _store_unavailable() from error


@app.get("/search", response_model=list[SearchResult])
def search_documents(
    q: str = Query(min_length=1, max_length=500),
    user: CurrentUser = Depends(get_current_user),
) -> list[SearchResult]:
    try:
        results, _ = search(q, user.roles)
    except KnowledgeStoreUnavailable as error:
        raise _store_unavailable() from error
    return results


@app.get("/cases/{case_id}/search", response_model=CaseSearchResponse)
def search_for_case(case_id: str, user: CurrentUser = Depends(get_current_user)) -> CaseSearchResponse:
    """Knowledge relevant to one case, found from its title and description."""
    try:
        parsed_case_id = UUID(case_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail="Case not found") from error

    try:
        # Read as the caller on every request, so the case and the caller's access are always current.
        case = fetch_case(parsed_case_id, user.authorization)
    except CaseNotFound as error:
        raise HTTPException(status_code=404, detail="Case not found") from error
    except CaseServiceUnavailable as error:
        logger.warning("Case service unavailable for case %s: %s", parsed_case_id, error)
        raise HTTPException(status_code=503, detail="Case service is unavailable") from error

    query_text = f"{case['title']}\n\n{case['description']}"
    try:
        # Only after the case read above has confirmed the caller's access. The key covers the
        # case, its text, the caller's roles, and the knowledge index version, so an edit to
        # the case, the knowledge base, or the caller's roles always reaches a fresh entry.
        key = None
        if cache.enabled():
            key = cache.cache_key(str(parsed_case_id), query_text, user.roles, repository.index_version())
            cached = _read_cached(key)
            if cached is not None:
                return CaseSearchResponse(case_id=str(parsed_case_id), **cached.model_dump())

        results, by_meaning = search(
            query_text,
            user.roles,
            CASE_SEARCH_LIMIT,
            ranking=CASE_RANKING,
            # A resolved case is also a past-case document; it is not knowledge about itself.
            exclude_source_ref=str(parsed_case_id),
        )
    except KnowledgeStoreUnavailable as error:
        raise _store_unavailable() from error

    entry = _CachedCaseSearch(search_mode="hybrid" if by_meaning else "keyword_fallback", results=results)
    # Keyword fallback means the embedding provider failed: never keep an outage's answer.
    if key is not None and by_meaning:
        cache.put(key, entry.model_dump_json())
    return CaseSearchResponse(case_id=str(parsed_case_id), **entry.model_dump())
