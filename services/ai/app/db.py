import os
from uuid import UUID, uuid4

from psycopg import Error
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool

from .schemas import AnalysisResponse, AnalysisResult

# Fail fast like the 3-second Case and Knowledge calls, well inside Kong's 60-second limit.
POOL_TIMEOUT_SECONDS = 3

_COLUMNS = "case_id, causes, recommendations, sources, source_model, generated_at"

_pool: AsyncConnectionPool | None = None


class AnalysisStoreUnavailable(Exception):
    pass


async def _fetch_one(query: str, params: tuple) -> dict | None:
    global _pool
    try:
        if _pool is None:
            _pool = AsyncConnectionPool(
                conninfo=os.environ["DATABASE_URL"],
                kwargs={"row_factory": dict_row},
                min_size=1,
                max_size=5,
                timeout=POOL_TIMEOUT_SECONDS,
                open=False,
            )
        await _pool.open()
        async with _pool.connection() as connection:
            cursor = await connection.execute(query, params)
            return await cursor.fetchone()
    except Error as error:
        raise AnalysisStoreUnavailable(str(error)) from error


async def save_analysis(
    case_id: UUID, requested_by: str, result: AnalysisResult, sources: list[str], source_model: str
) -> AnalysisResponse:
    """Save one successful run; the database sets generated_at (SCRUM-23)."""
    analysis = result.model_dump()
    row = await _fetch_one(
        f"""
        INSERT INTO ai_svc.analyses
            (id, case_id, requested_by, causes, recommendations, sources, source_model)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        RETURNING {_COLUMNS}
        """,
        (
            uuid4(),
            case_id,
            requested_by,
            Jsonb(analysis["causes"]),
            Jsonb(analysis["recommendations"]),
            Jsonb(sources),
            source_model,
        ),
    )
    return AnalysisResponse(**row)


async def get_latest_analysis(case_id: UUID) -> AnalysisResponse | None:
    """Return this case's newest saved run, or None; never another case's row."""
    row = await _fetch_one(
        f"""
        SELECT {_COLUMNS} FROM ai_svc.analyses
        WHERE case_id = %s
        ORDER BY generated_at DESC
        LIMIT 1
        """,
        (case_id,),
    )
    return AnalysisResponse(**row) if row else None
