from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from rxassist_core.cache import Cache
from rxassist_core.retrieval.search import Searcher
from rxassist_core.retrieval.word_index import OpenSearchIndex
from rxassist_core.workflow.graph import Workflow


def get_engine(request: Request) -> AsyncEngine:
    engine: AsyncEngine = request.app.state.engine
    return engine


async def get_session(
    engine: Annotated[AsyncEngine, Depends(get_engine)],
) -> AsyncIterator[AsyncSession]:
    async with AsyncSession(engine, expire_on_commit=False) as session:
        yield session


def get_word_index(request: Request) -> OpenSearchIndex:
    word_index: OpenSearchIndex = request.app.state.word_index
    return word_index


def get_cache(request: Request) -> Cache:
    cache: Cache = request.app.state.cache
    return cache


def get_searcher(request: Request) -> Searcher:
    searcher: Searcher = request.app.state.searcher
    return searcher


def get_answerer(request: Request) -> Workflow:
    answerer: Workflow = request.app.state.answerer
    return answerer


SessionDependency = Annotated[AsyncSession, Depends(get_session)]
SearcherDependency = Annotated[Searcher, Depends(get_searcher)]
AnswererDependency = Annotated[Workflow, Depends(get_answerer)]
