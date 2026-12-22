import asyncio
from collections.abc import Callable, Iterator
from datetime import UTC, date, datetime
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from rxassist_api.main import create_app
from rxassist_core.config import get_settings
from rxassist_core.models import Label, LabelCategory, LabelVersion, Medication, Product, Section
from rxassist_core.retrieval.embedding import EMBEDDING_DIMENSIONS
from rxassist_core.retrieval.indexing import index_labels, index_version
from rxassist_core.retrieval.local_model import ModelNotAvailableError
from rxassist_core.retrieval.search import Searcher

pytestmark = pytest.mark.integration

URL = "/api/v1/search"


class FakeEmbedder:
    def count_tokens(self, text: str) -> int:
        return len(text.split())

    def embed_passages(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return [1.0 + ("rash" in text)] + [1.0] * (EMBEDDING_DIMENSIONS - 1)


class FakeReranker:
    def score(self, question: str, passages: list[str]) -> list[float]:
        return [1.0 for _ in passages]


class MissingEmbedder(FakeEmbedder):
    def embed_query(self, text: str) -> list[float]:
        raise ModelNotAvailableError("The model is not available. Run rxassist-index.")


@pytest.fixture
def app(database: str) -> Iterator[TestClient]:
    async def add_label() -> None:
        engine = create_async_engine(database)
        async with AsyncSession(engine) as session, session.begin():
            session.add(
                LabelVersion(
                    label=Label(set_id=UUID(int=1)),
                    version=3,
                    category=LabelCategory.PRESCRIPTION,
                    title="Alpha",
                    manufacturer="Example Labs",
                    effective_date=date(2026, 1, 1),
                    source_url="https://example.test",
                    source_xml=b"<document/>",
                    content_hash="0" * 64,
                    retrieved_at=datetime(2026, 1, 1, tzinfo=UTC),
                    products=[
                        Product(
                            position=1,
                            name="Alpha",
                            routes=[],
                            medications=[Medication(rxcui="1", name="alphamine")],
                        )
                    ],
                    sections=[
                        Section(position=1, depth=0, number="5", title="WARNINGS", text=""),
                        Section(
                            position=2,
                            parent_position=1,
                            depth=1,
                            title="Adults > 65 Years",
                            text="May cause a rash.",
                        ),
                    ],
                )
            )
        await index_labels(engine, FakeEmbedder(), get_settings())
        await engine.dispose()

    asyncio.run(add_label())
    yield from _client(FakeEmbedder())


def _client(embedder: FakeEmbedder) -> Iterator[TestClient]:
    api: FastAPI = create_app()
    with TestClient(api) as client:
        api.state.searcher = Searcher(
            embedder, api.state.word_index, FakeReranker(), index_version(get_settings())
        )
        yield client


@pytest.mark.parametrize("method", ["keyword", "semantic", "hybrid", "reranked"])
def test_a_result_says_exactly_where_it_comes_from(app: TestClient, method: str) -> None:
    body = app.post(URL, json={"question": " Any rash?\x00 ", "method": method}).json()

    assert body["method"] == method
    [item] = body["items"]
    assert item.pop("score") > 0
    assert item == {
        "set_id": str(UUID(int=1)),
        "version": 3,
        "category": "prescription",
        "label_title": "Alpha",
        "manufacturer": "Example Labs",
        "section_position": 2,
        "headings": "5 WARNINGS > Adults > 65 Years",
        "text": "May cause a rash.",
        "start_offset": 0,
        "end_offset": 17,
    }


def test_words_that_are_nowhere_find_nothing(app: TestClient) -> None:
    response = app.post(URL, json={"question": "zebra", "method": "keyword"})
    assert (response.status_code, response.json()["items"]) == (200, [])


@pytest.mark.parametrize(
    "body",
    [{}, {"question": "  "}, {"question": "a" * 301}, {"question": "a", "limit": 21}],
)
def test_unusable_requests_are_refused(app: TestClient, body: dict[str, object]) -> None:
    assert app.post(URL, json=body).status_code == 422


def test_a_missing_index_is_reported(database: str) -> None:
    for client in _client(FakeEmbedder()):
        response = client.post(URL, json={"question": "rash"})
        assert response.status_code == 503
        assert "rxassist-index" in response.json()["detail"]


def test_word_search_works_without_the_model(app: TestClient) -> None:
    for client in _client(MissingEmbedder()):
        words = client.post(URL, json={"question": "rash", "method": "keyword"})
        meaning = client.post(URL, json={"question": "rash", "method": "semantic"})
        assert (words.status_code, meaning.status_code) == (200, 503)


def test_a_database_error_does_not_reveal_the_question(
    empty_database: str, use_database: Callable[[str], None]
) -> None:
    use_database(empty_database)  # Without tables, so that the query fails.
    for client in _client(FakeEmbedder()):
        with pytest.raises(ProgrammingError) as error:
            client.post(URL, json={"question": "private rash", "method": "keyword"})
        assert "private" not in str(error.value)


def test_search_continues_without_opensearch_and_says_so(app: TestClient) -> None:
    combined = app.post(URL, json={"question": "Can alphamine cause a rash?"}).json()
    only_words = app.post(URL, json={"question": "rash", "method": "bm25"})

    assert (combined["complete"], len(combined["items"])) == (False, 1)
    assert combined["medications"] == ["alphamine"]
    assert only_words.status_code == 503
