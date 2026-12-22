import asyncio
from collections.abc import Iterator
from datetime import UTC, date, datetime
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from rxassist_api.main import create_app
from rxassist_core.models import Label, LabelCategory, LabelVersion, Medication, Product, Section

pytestmark = pytest.mark.integration

FIRST = UUID(int=1)
SECOND = UUID(int=2)
UNKNOWN = UUID(int=9)


def version(
    label: Label,
    number: int,
    name: str,
    *medications: Medication,
    category: LabelCategory = LabelCategory.PRESCRIPTION,
) -> LabelVersion:
    return LabelVersion(
        label=label,
        version=number,
        category=category,
        title=name,
        manufacturer="Example Labs",
        effective_date=date(2026, 1, number),
        source_url=f"https://example.test/{number}",
        source_xml=b"<document/>",
        content_hash="0" * 64,
        retrieved_at=datetime(2026, 2, 1, tzinfo=UTC),
        products=[
            Product(position=1, name=name, routes=["ORAL"], medications=list(medications)),
        ],
        sections=[
            Section(position=2, parent_position=1, depth=1, number="1.1", text=f"v{number}"),
            Section(position=1, depth=0, number="1", title="USES", text=""),
        ],
    )


@pytest.fixture
def client(database: str) -> Iterator[TestClient]:
    async def add_labels() -> None:
        alpha = Medication(rxcui="101", name="alphamine")
        beta = Medication(rxcui="102", name="betazide 5%")
        dropped = Medication(rxcui="103", name="formerly included")
        first, second = Label(set_id=FIRST), Label(set_id=SECOND)
        engine = create_async_engine(database)
        async with AsyncSession(engine) as session, session.begin():
            session.add_all(
                [
                    version(first, 2, "Brandex", alpha, beta),
                    version(first, 1, "Oldname", alpha, dropped),
                    version(second, 1, "Alphamine", alpha),
                ]
            )
        await engine.dispose()

    asyncio.run(add_labels())
    with TestClient(create_app()) as client:
        yield client


def names(client: TestClient, **params: str | int) -> list[str]:
    response = client.get("/api/v1/medications", params=params)
    assert response.status_code == 200
    return [item["name"] for item in response.json()["items"]]


def test_medications_are_listed_from_current_labels_only(client: TestClient) -> None:
    shared = {"categories": ["prescription"], "brands": []}
    assert client.get("/api/v1/medications").json() == {
        "items": [
            {"rxcui": "101", "name": "alphamine", "label_count": 2, **shared},
            {"rxcui": "102", "name": "betazide 5%", "label_count": 1, **shared},
        ],
        "total": 2,
    }


def test_search_matches_ingredient_and_brand_names_literally(client: TestClient) -> None:
    assert names(client, search="ALPHA") == ["alphamine"]
    assert names(client, search=" brandex ") == ["alphamine", "betazide 5%"]
    assert names(client, search="%") == ["betazide 5%"]
    assert names(client, search="oldname") == []
    assert names(client, search="a\x00lpha") == ["alphamine"]


def test_search_by_post_gives_the_same_result(client: TestClient) -> None:
    url = "/api/v1/medications"
    assert (
        client.post(f"{url}/search", json={"search": "brandex"}).json()
        == client.get(url, params={"search": "brandex"}).json()
    )
    assert client.post(f"{url}/search", json={"search": "a" * 101}).status_code == 422


def test_pages_report_the_full_total(client: TestClient) -> None:
    page = client.get("/api/v1/medications", params={"limit": 1, "offset": 1}).json()
    assert ([item["rxcui"] for item in page["items"]], page["total"]) == (["102"], 2)


def test_a_medication_shows_the_current_version_of_each_label(client: TestClient) -> None:
    medication = client.get("/api/v1/medications/101").json()
    assert [(label["title"], label["version"]) for label in medication["labels"]] == [
        ("Alphamine", 1),
        ("Brandex", 2),
    ]


def test_a_label_can_be_read_at_any_stored_version(client: TestClient) -> None:
    url = f"/api/v1/labels/{FIRST}"

    assert client.get(url).json()["title"] == "Brandex"
    assert client.get(url, params={"version": 1}).json()["title"] == "Oldname"
    assert [item["version"] for item in client.get(f"{url}/versions").json()] == [2, 1]


def test_sections_come_from_the_chosen_version_in_document_order(client: TestClient) -> None:
    url = f"/api/v1/labels/{FIRST}/sections"

    for params, number in (({}, 2), ({"version": 1}, 1)):
        body = client.get(url, params=params).json()
        assert body["version"] == number
        assert [item["position"] for item in body["items"]] == [1, 2]
        assert body["items"][1]["text"] == f"v{number}"


@pytest.mark.parametrize(
    "path",
    [
        "medications/999",
        "medications/abc%00",
        f"labels/{UNKNOWN}",
        f"labels/{FIRST}?version=7",
        f"labels/{UNKNOWN}/versions",
        f"labels/{UNKNOWN}/sections",
    ],
)
def test_missing_items_return_404(client: TestClient, path: str) -> None:
    assert client.get(f"/api/v1/{path}").status_code == 404


@pytest.mark.parametrize(
    "path",
    ["medications?limit=1000", "medications?offset=-1", "labels/nope", f"labels/{FIRST}?version=0"],
)
def test_invalid_input_returns_422(client: TestClient, path: str) -> None:
    assert client.get(f"/api/v1/{path}").status_code == 422


def test_medications_can_be_limited_to_over_the_counter_labels(
    client: TestClient, database: str
) -> None:
    async def add() -> None:
        engine = create_async_engine(database)
        async with AsyncSession(engine) as session, session.begin():
            gamma = Medication(rxcui="104", name="gammadol", brand_names=["Gammex"])
            label = Label(set_id=UUID(int=3))
            session.add(version(label, 1, "Store brand", gamma, category=LabelCategory.OTC))
        await engine.dispose()

    asyncio.run(add())

    assert names(client, category="otc") == ["gammadol"]
    assert "gammadol" not in names(client, category="prescription")
    # Nothing here is sold as Gammex, but it is the same ingredient.
    assert names(client, search="gammex") == ["gammadol"]
    assert client.get("/api/v1/medications", params={"category": "free"}).status_code == 422


def test_medications_can_be_narrowed_by_kind_form_and_manufacturer(
    client: TestClient, database: str
) -> None:
    products = [
        # Manufacturer, product name, generic name, dosage form
        ("WALGREENS CO", "Wal-Delta", "Deltadine", "TABLET, FILM COATED"),
        ("Walgreens", "Deltadine", "Deltadine", "POWDER, FOR SOLUTION"),
        ("Example Labs Inc.", "Deltadine Forte", "DELTADINE HCl", "LOTION/SHAMPOO"),
        ("Example Labs Inc", "Deltora", "deltadine", "CAPSULE, LIQUID FILLED"),
        ("Example Labs Inc", "Deltora Plus", None, None),
    ]

    async def add() -> None:
        engine = create_async_engine(database)
        async with AsyncSession(engine) as session, session.begin():
            delta = Medication(rxcui="105", name="deltadine")
            for number, (maker, name, generic, form) in enumerate(products, start=10):
                label = version(Label(set_id=UUID(int=number)), 1, name, delta)
                label.manufacturer = maker
                label.products[0].generic_name = generic
                label.products[0].dosage_form = form
                session.add(label)
        await engine.dispose()

    asyncio.run(add())

    def count(**filters: str) -> int:
        body = {"search": "deltadine", **filters}
        items = client.post("/api/v1/medications/search", json=body).json()["items"]
        return sum(item["label_count"] for item in items)

    assert count() == 5
    assert (count(kind="store"), count(kind="generic"), count(kind="brand")) == (2, 1, 2)
    forms = ("tablet", "liquid", "skin", "capsule", "other")
    assert [count(form=form) for form in forms] == [1, 1, 1, 1, 1]
    # Every spelling of a chain is one manufacturer.
    assert count(manufacturer="Walgreens") == 2
    assert count(manufacturer="Example Labs Inc") == 3
    # One product has to meet all of them.
    assert count(kind="store", form="tablet") == 1
    assert count(kind="brand", form="tablet") == 0
    assert client.get("/api/v1/manufacturers").json() == [
        {"name": "Example Labs", "label_count": 2},
        {"name": "Example Labs Inc", "label_count": 3},
        {"name": "Walgreens", "label_count": 2},
    ]
    assert client.get("/api/v1/medications", params={"kind": "best"}).status_code == 422
