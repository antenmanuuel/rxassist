import asyncio
from collections.abc import Iterator
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from rxassist_api.main import create_app
from rxassist_core.models import Label, LabelCategory, LabelVersion, Medication, Product, Section

pytestmark = pytest.mark.integration


def label(
    number: int, name: str, medication: Medication, category: LabelCategory, **texts: str
) -> LabelVersion:
    codes = {"uses": "34067-9", "do_not_use": "50570-1", "alert": "42229-5", "warnings": "34071-1"}
    return LabelVersion(
        label=Label(set_id=UUID(int=number)),
        version=1,
        category=category,
        title=name,
        manufacturer="Example Labs",
        effective_date=date(2026, 1, 1),
        source_url="https://example.test",
        source_xml=b"<document/>",
        content_hash="0" * 64,
        retrieved_at=datetime(2026, 2, 1, tzinfo=UTC),
        products=[Product(position=1, name=name, routes=["ORAL"], medications=[medication])],
        sections=[
            Section(position=position, depth=0, loinc_code=codes[key], text=text)
            for position, (key, text) in enumerate(texts.items(), start=1)
        ],
    )


@pytest.fixture
def client(database: str) -> Iterator[TestClient]:
    async def add_labels() -> None:
        alpha, beta = (
            Medication(rxcui="101", name="alphamine"),
            Medication(rxcui="102", name="betazide"),
        )
        otc, rx = LabelCategory.OTC, LabelCategory.PRESCRIPTION
        engine = create_async_engine(database)
        async with AsyncSession(engine) as session, session.begin():
            session.add_all(
                [
                    label(1, "Brandex", alpha, otc, uses="relieves headache"),
                    label(2, "Store", alpha, otc, uses="for headache", do_not_use="with alcohol"),
                    label(3, "Slow", beta, otc, uses="will not relieve headache"),
                    label(4, "Strong", beta, rx, uses="treats headache"),
                ]
            )
        await engine.dispose()

    asyncio.run(add_labels())
    with TestClient(create_app()) as client:
        yield client


def ask(client: TestClient, question: str) -> dict[str, Any]:
    response = client.post("/api/v1/suggestions", json={"question": question})
    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    return body


def test_only_products_whose_label_names_the_symptom_are_listed(client: TestClient) -> None:
    found = ask(client, "I have a headache, suggest me medicine")

    assert (found["need"], found["symptoms"]) == ("options", ["headache"])
    # One entry for the ingredient. The label that states its warnings comes first.
    [option] = found["options"]
    assert option["ingredients"] == ["alphamine"]
    assert [product["title"] for product in option["products"]] == ["Store", "Brandex"]
    assert (option["uses"], option["do_not_use"]) == ("for headache", "with alcohol")


@pytest.mark.parametrize(
    ("question", "need"),
    [
        ("the worst headache of my life", "emergency"),
        ("I am pregnant and have a headache", "ask_first"),
        # Whether we have a label for the medicine or not.
        ("I take alphamine and have a headache", "ask_first"),
        ("I take unknownol and have a headache", "ask_first"),
        ("I take alphamine for headaches, is that safe?", "nothing"),
        ("I take alphamine, can I drink wine?", "nothing"),
        ("Does alphamine help a headache?", "nothing"),
        # A misspelled name counts, but never before these checks.
        ("Does alphamin help a headache?", "nothing"),
        ("I am pregnant, does alphamin help a headache?", "ask_first"),
        ("I took alphamin and have the worst headache of my life", "emergency"),
        ("How many alphamin can I take for a headache?", "which_medicine"),
        ("I have a cough", "nothing"),
    ],
)
def test_nothing_is_listed_when_something_else_is_needed(
    client: TestClient, question: str, need: str
) -> None:
    found = ask(client, question)
    assert (found["need"], found["options"]) == (need, [])


def test_every_kind_of_warning_is_shown(client: TestClient, database: str) -> None:
    async def add() -> None:
        engine = create_async_engine(database)
        gamma = Medication(rxcui="103", name="gammol", brand_names=["Gam-Ease"])
        otc = LabelCategory.OTC
        texts = {
            "uses": "for heartburn",
            "alert": "Allergy alert: Do not use if allergic.",
            "warnings": "Warnings\nFor adults only.",
            "do_not_use": "\u2022 if you have chest pain. See your doctor.\n\u2022 with alcohol",
        }
        async with AsyncSession(engine) as session, session.begin():
            session.add_all(
                label(number, name, gamma, otc, **texts)
                for number, name in ((5, "A store version"), (6, "GAM EASE Chews"))
            )
        await engine.dispose()

    asyncio.run(add())
    found = ask(client, "What can I buy for heartburn?")

    [option] = found["options"]
    # A well-known name comes first when the labels say equally much.
    assert [item["title"] for item in option["products"]] == ["GAM EASE Chews", "A store version"]
    assert option["warnings"] == "Allergy alert: Do not use if allergic.\n\nFor adults only."
    [sign] = found["danger_signs"]
    assert (sign["text"], sign["label_title"]) == ("chest pain", "GAM EASE Chews")
