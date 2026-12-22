from dataclasses import dataclass

from mcp.server.mcpserver import Context
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from rxassist_core.retrieval.search import Searcher
from rxassist_core.sources.rxnorm import RxNorm


@dataclass(frozen=True)
class App:
    engine: AsyncEngine
    searcher: Searcher
    # Without it, no tool reaches beyond our own database.
    rxnorm: RxNorm | None

    def session(self) -> AsyncSession:
        return AsyncSession(self.engine, expire_on_commit=False)


def app_from(context: Context[App]) -> App:
    return context.request_context.lifespan_context
