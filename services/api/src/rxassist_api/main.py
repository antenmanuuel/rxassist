from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from rxassist_api.health import router as health_router
from rxassist_api.labels import router as labels_router
from rxassist_api.version import VERSION
from rxassist_core.config import get_settings
from rxassist_core.database import create_engine


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    engine = create_engine(get_settings())
    app.state.engine = engine
    try:
        yield
    finally:
        await engine.dispose()


def create_app() -> FastAPI:
    # Read settings now so that invalid configuration stops startup instead of
    # failing the first request.
    get_settings()

    app = FastAPI(
        title="RxAssist API",
        version=VERSION,
        description=(
            "Search and verification of public medication documentation. "
            "For educational use only; not medical advice."
        ),
        lifespan=lifespan,
    )
    app.include_router(health_router)
    app.include_router(labels_router)
    return app
