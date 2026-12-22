import asyncio
import logging
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from rxassist_api.dependencies import get_cache, get_engine, get_word_index
from rxassist_api.version import VERSION
from rxassist_core.cache import Cache
from rxassist_core.config import Settings, get_settings
from rxassist_core.retrieval.word_index import OpenSearchIndex

READINESS_TIMEOUT_SECONDS = 2

logger = logging.getLogger(__name__)
router = APIRouter(tags=["operations"])

DatabaseStatus = Literal["ok", "unreachable", "not_migrated"]


class HealthResponse(BaseModel):
    status: Literal["ok"]
    version: str
    environment: str


class ReadinessChecks(BaseModel):
    database: DatabaseStatus
    # Search falls back to meaning only, so this alone does not make the service unready.
    word_search: Literal["ok", "unavailable"]
    # Searches are slower without it, and nothing else changes.
    cache: Literal["ok", "unavailable"]


class CacheUse(BaseModel):
    """Searches since Redis started, over every copy of the API."""

    hits: int
    misses: int


class ReadinessResponse(BaseModel):
    status: Literal["ready", "not_ready"]
    checks: ReadinessChecks
    cache_use: CacheUse | None


async def check_database(engine: AsyncEngine) -> DatabaseStatus:
    try:
        async with asyncio.timeout(READINESS_TIMEOUT_SECONDS), engine.connect() as connection:
            vector_version = await connection.scalar(
                text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
            )
    except (SQLAlchemyError, OSError) as error:
        # The message can contain connection details, so log only the type.
        logger.warning("Database readiness check failed: %s", type(error).__name__)
        return "unreachable"
    return "ok" if vector_version else "not_migrated"


# Liveness only: a failing dependency must not make an orchestrator restart a
# healthy process. Dependency checks belong in /ready.
@router.get("/health", summary="Check that the service is running")
async def health(settings: Annotated[Settings, Depends(get_settings)]) -> HealthResponse:
    return HealthResponse(status="ok", version=VERSION, environment=settings.environment)


@router.get(
    "/ready",
    summary="Check that the service can handle requests",
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ReadinessResponse}},
)
async def ready(
    response: Response,
    engine: Annotated[AsyncEngine, Depends(get_engine)],
    word_index: Annotated[OpenSearchIndex, Depends(get_word_index)],
    cache: Annotated[Cache, Depends(get_cache)],
) -> ReadinessResponse:
    database, word_search, counts = await asyncio.gather(
        check_database(engine), word_index.is_available(), cache.counts()
    )
    if database != "ok":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return ReadinessResponse(
        status="ready" if database == "ok" else "not_ready",
        checks=ReadinessChecks(
            database=database,
            word_search="ok" if word_search else "unavailable",
            cache="ok" if counts else "unavailable",
        ),
        cache_use=CacheUse(hits=counts.hits, misses=counts.misses) if counts else None,
    )
