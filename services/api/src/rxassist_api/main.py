from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from rxassist_agent.assistant import Assistant
from rxassist_agent.chat_models import create_model
from rxassist_api.answers import router as answers_router
from rxassist_api.assistant import router as assistant_router
from rxassist_api.health import router as health_router
from rxassist_api.labels import router as labels_router
from rxassist_api.search import router as search_router
from rxassist_api.stores import router as stores_router
from rxassist_api.suggestions import router as suggestions_router
from rxassist_api.tools import open_tools
from rxassist_api.tools import router as tools_router
from rxassist_api.version import VERSION
from rxassist_core.config import get_settings
from rxassist_core.generation.providers import create_provider
from rxassist_core.generation.writer import Writer
from rxassist_core.services import open_services
from rxassist_core.workflow.graph import Workflow


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    async with open_services(settings) as services:
        app.state.engine = services.engine
        app.state.word_index = services.word_index
        app.state.searcher = services.searcher
        app.state.cache = services.cache
        provider = create_provider(settings)
        writer = Writer(provider, services.engine, settings)
        # The Phase 8 workflow. The fixed steps stay as the baseline in the evaluation.
        app.state.answerer = Workflow(services.engine, services.searcher, writer)
        try:
            async with open_tools(settings, services.searcher) as app.state.tools:
                app.state.assistant = Assistant(
                    services.engine, app.state.tools, settings, create_model(settings)
                )
                yield
        finally:
            if provider:
                await provider.close()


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
    app.include_router(search_router)
    app.include_router(answers_router)
    app.include_router(assistant_router)
    app.include_router(suggestions_router)
    app.include_router(stores_router)
    app.include_router(tools_router)
    return app
