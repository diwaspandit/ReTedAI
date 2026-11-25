import logging
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ValidationError, field_validator

from shared.auth import CurrentUser, get_current_user, require_roles

from . import cache
from .case_client import CaseNotFound, CaseServiceUnavailable, DownstreamAuthError, fetch_case
from .db import SEARCH_LIMIT, KnowledgeStoreUnavailable, Ranking, repository
from .embeddings import EmbeddingUnavailable
from .models import CaseSearchResponse, Document, KnowledgeResultDetail, SearchResult, SourceType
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


def _read_cached(key: str) -> CaseSearchResponse | None:
    """The cached response for key, or None. An unreadable entry is a miss, never an error."""
    value = cache.get(key)
    if value is None:
        return None
    try:
        return CaseSearchResponse.model_validate_json(value)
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
def create_document(payload: CreateDocumentRequest, response: Response) -> Document:
    """Store a document, or update the one this source already has.

    A document that carries a source_ref is identified by it, so importing the same
    resolved case again updates that document instead of adding a second (SCRUM-78):
    201 when one was created, 200 when one was updated. Documents without a source_ref
    have no identity to match on and are always created.
    """
    try:
        if payload.source_ref is None:
            return repository.add(payload.title, payload.content, payload.source_type, None)
        document, created = repository.upsert_by_source(
            payload.title, payload.content, payload.source_type, payload.source_ref
        )
        if not created:
            response.status_code = status.HTTP_200_OK
        return document
    except EmbeddingUnavailable as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Embedding provider is unavailable"
        ) from error
    except KnowledgeStoreUnavailable as error:
        raise _store_unavailable() from error


@app.delete(
    "/documents/by-source/{source_type}/{source_ref}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_roles("admin"))],
    summary="Withdraw the document a source owns",
)
def withdraw_document(source_type: SourceType, source_ref: str) -> Response:
    """Remove the document for this source, chunks included.

    Idempotent on purpose: a document that is already gone is the state the caller
    asked for, so this answers 204 either way. A case that is reopened and reopened
    again must not start failing its withdrawals.
    """
    try:
        removed = repository.delete_by_source(source_type, source_ref)
    except KnowledgeStoreUnavailable as error:
        raise _store_unavailable() from error
    logger.info(
        "Withdrew %s %s from the knowledge base (existed=%s)", source_type, source_ref, removed
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get("/documents/{document_id}", response_model=KnowledgeResultDetail)
def get_document(document_id: str, user: CurrentUser = Depends(get_current_user)) -> KnowledgeResultDetail:
    try:
        parsed_document_id = UUID(document_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail="Knowledge result not found") from error

    try:
        document = repository.get_document(parsed_document_id, user.roles)
    except KnowledgeStoreUnavailable as error:
        raise _store_unavailable() from error
    if document is None:
        raise HTTPException(status_code=404, detail="Knowledge result not found")

    return KnowledgeResultDetail(
        id=document["id"],
        type=document["source_type"],
        title=document["title"],
        content=document["content"],
        source_ref=document["source_ref"],
    )


@app.get("/search", response_model=list[SearchResult])
def search_documents(
    response: Response,
    q: str = Query(min_length=1, max_length=500),
    offset: int | None = Query(default=None, ge=0),
    user: CurrentUser = Depends(get_current_user),
) -> list[SearchResult]:
    try:
        if offset is None:
            results, _ = search(q, user.roles)
            return results
        results, _ = search(q, user.roles, limit=SEARCH_LIMIT + 1, offset=offset)
    except KnowledgeStoreUnavailable as error:
        raise _store_unavailable() from error
    response.headers["X-Has-More"] = str(len(results) > SEARCH_LIMIT).lower()
    return results[:SEARCH_LIMIT]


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
        key = None
        if cache.enabled():  # only now: the case read above has already checked access
            key = cache.cache_key(str(parsed_case_id), query_text, user.roles, repository.index_version())
            cached = _read_cached(key)
            if cached is not None:
                return cached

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

    response = CaseSearchResponse(
        case_id=str(parsed_case_id),
        search_mode="hybrid" if by_meaning else "keyword_fallback",
        results=results,
    )
    # Keyword fallback means the embedding provider failed: never keep an outage's answer.
    if key is not None and by_meaning:
        cache.put(key, response.model_dump_json())
    return response
