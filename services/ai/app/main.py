import logging
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from shared.auth import CurrentUser, get_current_user

from .case_client import CaseNotFound, CaseServiceUnavailable, DownstreamAuthError, fetch_case
from .db import AnalysisStoreUnavailable, get_latest_analysis
from .llm import AnalysisProviderError
from .rag import analyze_case, diagnose
from .schemas import AnalysisResponse

logger = logging.getLogger(__name__)

app = FastAPI(title="reTedAI AI Service", version="0.3.0")


class DiagnoseRequest(BaseModel):
    case_id: str
    question: str = Field(min_length=5, max_length=5000)


class DiagnoseResponse(BaseModel):
    case_id: str
    diagnosis: str
    sources: list[str]


@app.exception_handler(DownstreamAuthError)
def downstream_auth_error(request: Request, error: DownstreamAuthError) -> JSONResponse:
    """Case or Knowledge rejected the forwarded token: report it as the caller's auth error, not an outage."""
    if error.status_code == 401:
        return JSONResponse(
            {"detail": "Invalid or expired token"},
            status_code=401,
            headers={"WWW-Authenticate": "Bearer"},
        )
    return JSONResponse({"detail": "Not allowed by a downstream service"}, status_code=403)


@app.get("/", dependencies=[Depends(get_current_user)])
def root() -> dict[str, str]:
    return {"service": "ai"}


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "ai"}


@app.post("/diagnose", response_model=DiagnoseResponse)
async def create_diagnosis(
    payload: DiagnoseRequest, user: CurrentUser = Depends(get_current_user)
) -> DiagnoseResponse:
    diagnosis, sources = await diagnose(payload.question, user)
    return DiagnoseResponse(
        case_id=payload.case_id,
        diagnosis=diagnosis,
        sources=sources,
    )


@app.post(
    "/cases/{case_id}/analyze",
    response_model=AnalysisResponse,
    summary="Analyze a support case with AI",
    response_description="Possible causes and numbered troubleshooting steps",
    responses={
        404: {"description": "Case not found"},
        502: {"description": "The AI provider failed or returned an invalid analysis"},
        503: {"description": "The Case service is unavailable, or the analysis could not be saved"},
    },
)
async def create_case_analysis(
    case_id: str, user: CurrentUser = Depends(get_current_user)
) -> AnalysisResponse:
    """Read the case, gather knowledge context, and save and return a structured analysis."""
    try:
        parsed_case_id = UUID(case_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail="Case not found") from error

    try:
        return await analyze_case(parsed_case_id, user)
    except CaseNotFound as error:
        raise HTTPException(status_code=404, detail="Case not found") from error
    except CaseServiceUnavailable as error:
        logger.warning("Case service unavailable for case %s: %s", parsed_case_id, error)
        raise HTTPException(status_code=503, detail="Case service is unavailable") from error
    except AnalysisProviderError as error:
        logger.warning("AI analysis failed for case %s: %s", parsed_case_id, error)
        raise HTTPException(
            status_code=502, detail="A new AI analysis could not be generated because the AI service is unavailable."
        ) from error
    except AnalysisStoreUnavailable as error:
        logger.warning("Saving the analysis failed for case %s: %s", parsed_case_id, error)
        raise HTTPException(status_code=503, detail="Analysis could not be saved") from error


@app.get(
    "/cases/{case_id}/analysis",
    response_model=AnalysisResponse,
    summary="Get the latest saved analysis for a case",
    response_description="The newest saved analysis for this case; the model is never called",
    responses={
        404: {"description": "Case not found, or the case has no saved analysis yet"},
        503: {"description": "The Case service or the analysis store is unavailable"},
    },
)
async def get_case_analysis(
    case_id: str, user: CurrentUser = Depends(get_current_user)
) -> AnalysisResponse:
    """Check the caller can read the case, then return its newest saved analysis."""
    try:
        parsed_case_id = UUID(case_id)
    except ValueError as error:
        raise HTTPException(status_code=404, detail="Case not found") from error

    try:
        await fetch_case(parsed_case_id, user.authorization)
        analysis = await get_latest_analysis(parsed_case_id)
    except CaseNotFound as error:
        raise HTTPException(status_code=404, detail="Case not found") from error
    except CaseServiceUnavailable as error:
        logger.warning("Case service unavailable for case %s: %s", parsed_case_id, error)
        raise HTTPException(status_code=503, detail="Case service is unavailable") from error
    except AnalysisStoreUnavailable as error:
        logger.warning("Reading the analysis failed for case %s: %s", parsed_case_id, error)
        raise HTTPException(status_code=503, detail="Analysis store is unavailable") from error

    if analysis is None:
        raise HTTPException(status_code=404, detail="No analysis yet")
    return analysis
