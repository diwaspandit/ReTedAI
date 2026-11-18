import os
from uuid import UUID

import httpx

from shared.auth import CurrentUser

from .case_client import DownstreamAuthError, fetch_case
from .db import save_analysis
from .llm import call_llm, call_openai_analysis
from .prompts import build_case_analysis_prompt, build_prompt
from .schemas import AnalysisResponse

# The Knowledge service rejects search queries longer than this.
KNOWLEDGE_QUERY_MAX_LENGTH = 500


async def _get_knowledge(
    path: str, params: dict | None, authorization: str
) -> tuple[list[str], list[str]]:
    """Return matched document contents and ids; empty when Knowledge is unreachable.

    A rejected token (401/403) is raised instead, since it is the caller's problem, not an outage.
    """
    knowledge_url = os.getenv("KNOWLEDGE_SERVICE_URL", "http://localhost:8003")
    context: list[str] = []
    sources: list[str] = []
    try:
        async with httpx.AsyncClient(timeout=3) as client:
            response = await client.get(
                f"{knowledge_url}{path}", params=params, headers={"authorization": authorization}
            )
            if response.status_code in (401, 403):
                raise DownstreamAuthError(response.status_code)
            response.raise_for_status()
            body = response.json()
            results = body["results"] if isinstance(body, dict) else body
            for result in results[:5]:
                # The matching part of the document, not all of it, keeps the prompt small and on topic.
                context.append(result.get("chunk") or result["content"])
                sources.append(result["id"])
    except httpx.HTTPError:
        pass
    return context, sources


async def search_knowledge(query: str, authorization: str) -> tuple[list[str], list[str]]:
    """Free-text search, for questions that are not tied to a case."""
    return await _get_knowledge(
        "/search", {"q": query[:KNOWLEDGE_QUERY_MAX_LENGTH]}, authorization
    )


async def search_case_knowledge(case_id: UUID, authorization: str) -> tuple[list[str], list[str]]:
    """Knowledge relevant to one case, ranked by meaning and without the case's own record."""
    return await _get_knowledge(f"/cases/{case_id}/search", None, authorization)


async def diagnose(question: str, user: CurrentUser) -> tuple[str, list[str]]:
    context, sources = await search_knowledge(question, user.authorization)
    return await call_llm(build_prompt(question, context)), sources


async def analyze_case(case_id: UUID, user: CurrentUser) -> AnalysisResponse:
    case = await fetch_case(case_id, user.authorization)
    context, sources = await search_case_knowledge(case_id, user.authorization)
    result, model = await call_openai_analysis(build_case_analysis_prompt(case, context))
    return await save_analysis(case_id, user.id, result, sources, model)
