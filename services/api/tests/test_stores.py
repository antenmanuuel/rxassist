import asyncio
import json
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import create_async_engine

from rxassist_api.main import create_app
from rxassist_core.sources.http import SourceError
from rxassist_core.stores import parse_stores, replace_stores


def store_file(*places: tuple[str, float, float]) -> bytes:
    return json.dumps(
        {
            "features": [
                {
                    "properties": {
                        "ref": f"{name} {latitude}",
                        "name": name,
                        "addr:street_address": "1 Main St",
                        "addr:city": "Springfield",
                        "addr:state": "IL",
                        "addr:postcode": "00000",
                        "website": "javascript:alert(1)",
                    },
                    "geometry": {"type": "Point", "coordinates": [longitude, latitude]},
                }
                for name, latitude, longitude in places
            ]
        }
    ).encode()


def test_only_real_stores_and_web_addresses_are_kept() -> None:
    [store] = parse_stores(
        "Alpha", store_file(("Alpha", 40, -89), ("Alpha Specialty Pharmacy", 40, -89))
    )
    assert (store["latitude"], store["longitude"], store["website"]) == (40, -89, None)
    assert store["address"] == "1 Main St, Springfield, IL 00000"
    with pytest.raises(SourceError):
        parse_stores("Alpha", b"<html>Not found</html>")


@pytest.fixture
def client(database: str) -> Iterator[TestClient]:
    async def add() -> None:
        engine = create_async_engine(database)
        alpha = [("Alpha", 40 + step / 10, -89.0) for step in (4, 1, 3, 2, 30)]
        await replace_stores(
            engine,
            [
                *parse_stores("Alpha", store_file(*alpha)),
                *parse_stores("Beta", store_file(("Beta", 40.0, -89.0))),
            ],
        )
        await engine.dispose()

    asyncio.run(add())
    with TestClient(create_app()) as client:
        yield client


@pytest.mark.integration
def test_the_closest_stores_of_each_chain_come_first(client: TestClient) -> None:
    response = client.post("/api/v1/stores/nearby", json={"latitude": 40, "longitude": -89})

    found = [(item["chain"], round(item["miles"], 1)) for item in response.json()["items"]]
    # A tenth of a degree of latitude is 6.9 miles.
    assert found == [("Beta", 0.0), ("Alpha", 6.9), ("Alpha", 13.8), ("Alpha", 20.7)]


@pytest.mark.integration
def test_far_away_and_impossible_places(client: TestClient) -> None:
    far = client.post("/api/v1/stores/nearby", json={"latitude": -40, "longitude": 91})
    assert far.json() == {"items": []}
    wrong = client.post("/api/v1/stores/nearby", json={"latitude": 400, "longitude": 0})
    assert wrong.status_code == 422


@pytest.mark.integration
def test_a_zip_code_instead_of_a_location(client: TestClient) -> None:
    found = client.post("/api/v1/stores/nearby", json={"postal_code": "00000"})
    assert {item["chain"] for item in found.json()["items"]} == {"Alpha", "Beta"}
    unknown = client.post("/api/v1/stores/nearby", json={"postal_code": "99999"})
    assert unknown.status_code == 404
    for wrong in [
        {"postal_code": "606"},
        {"latitude": 40},
        {},
        {"postal_code": "00000", "latitude": 40, "longitude": -89},
    ]:
        assert client.post("/api/v1/stores/nearby", json=wrong).status_code == 422, wrong
