"""Store locations, loaded once with `rxassist-stores`, and the nearest ones to a place.

All the Places collects them from the websites of the chains and gives them away (CC0). With
our own copy, nobody else learns where a reader is.
"""

import asyncio
import logging
import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import httpx
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import Float, cast, delete, func, insert, select
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from rxassist_core.config import get_settings
from rxassist_core.database import create_engine
from rxassist_core.models import Store
from rxassist_core.sources.http import SourceClient, SourceError

SOURCE = "https://data.alltheplaces.xyz/runs/latest/output"
CHAINS = {"CVS": "cvs_us", "Walgreens": "walgreens", "Walmart": "walmart_us"}
# Each chain has thousands of stores. Far fewer means that the file is broken.
MIN_STORES = 1000
EARTH_RADIUS_MILES = 3958.8


class _Properties(BaseModel):
    ref: str
    name: str
    street: str = Field(alias="addr:street_address")
    city: str = Field(alias="addr:city")
    state: str = Field(alias="addr:state")
    postcode: str = Field(alias="addr:postcode")
    phone: str | None = None
    website: str | None = None


class _Point(BaseModel):
    # Longitude comes first in GeoJSON.
    coordinates: tuple[float, float]


class _Feature(BaseModel):
    properties: _Properties
    geometry: _Point


class _Collection(BaseModel):
    features: list[_Feature]


@dataclass(frozen=True)
class NearbyStore:
    chain: str
    name: str
    address: str
    phone: str | None
    website: str | None
    miles: float


def parse_stores(chain: str, content: bytes) -> list[dict[str, Any]]:
    try:
        features = _Collection.model_validate_json(content).features
    except ValidationError as error:
        raise SourceError(f"Unexpected store list for {chain}") from error
    stores = []
    for feature in features:
        store = feature.properties
        # These serve patients by mail or in clinics and do not sell from a shelf.
        if "specialty" in store.name.lower():
            continue
        longitude, latitude = feature.geometry.coordinates
        stores.append(
            {
                "chain": chain,
                "source_id": store.ref,
                "name": store.name,
                "address": f"{store.street}, {store.city}, {store.state} {store.postcode}",
                "phone": store.phone,
                # Links are shown to readers, so only a web address may pass.
                "website": store.website if (store.website or "").startswith("https://") else None,
                "latitude": latitude,
                "longitude": longitude,
            }
        )
    return stores


async def replace_stores(engine: AsyncEngine, stores: Sequence[dict[str, Any]]) -> None:
    async with AsyncSession(engine) as session, session.begin():
        await session.execute(delete(Store))
        await session.execute(insert(Store), stores)


async def nearest_stores(
    session: AsyncSession, latitude: float, longitude: float, *, per_chain: int, within: float
) -> list[NearbyStore]:
    """The closest stores of each chain in a straight line, closest first."""
    lat, lon = math.radians(latitude), math.radians(longitude)
    store_lat, store_lon = func.radians(Store.latitude), func.radians(Store.longitude)
    half = func.power(func.sin((store_lat - lat) / 2), 2) + math.cos(lat) * func.cos(
        store_lat
    ) * func.power(func.sin((store_lon - lon) / 2), 2)
    # Rounding can push the value just above 1, where asin fails.
    miles = cast(2 * EARTH_RADIUS_MILES * func.asin(func.sqrt(func.least(1.0, half))), Float)
    ranked = select(
        Store.chain,
        Store.name,
        Store.address,
        Store.phone,
        Store.website,
        miles.label("miles"),
        func.row_number().over(partition_by=Store.chain, order_by=miles).label("place"),
    ).subquery()
    rows = await session.execute(
        select(ranked)
        .where(ranked.c.place <= per_chain, ranked.c.miles <= within)
        .order_by(ranked.c.miles)
    )
    return [
        NearbyStore(row.chain, row.name, row.address, row.phone, row.website, row.miles)
        for row in rows
    ]


async def find_postal_code(session: AsyncSession, code: str) -> tuple[float, float] | None:
    """Roughly where a ZIP code is: the middle of the stores in it.

    Without a store there, use the wider area that shares its first three digits.
    """
    for prefix in (code, code[:3]):
        row = (
            await session.execute(
                select(func.avg(Store.latitude), func.avg(Store.longitude)).where(
                    Store.address.regexp_match(rf" {prefix}\d{{{5 - len(prefix)}}}(-\d{{4}})?$")
                )
            )
        ).one()
        if row[0] is not None:
            return row[0], row[1]
    return None


async def _run() -> None:
    engine = create_engine(get_settings())
    try:
        async with httpx.AsyncClient(timeout=60, follow_redirects=True) as client:
            source = SourceClient(client, min_interval=1)
            stores: list[dict[str, Any]] = []
            for chain, file in CHAINS.items():
                found = parse_stores(chain, await source.get(f"{SOURCE}/{file}.geojson"))
                if len(found) < MIN_STORES:
                    raise SourceError(f"Only {len(found)} stores for {chain}. Nothing was changed")
                print(f"{chain}: {len(found)} stores")
                stores += found
        await replace_stores(engine, stores)
    finally:
        await engine.dispose()


def main() -> None:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    try:
        asyncio.run(_run())
    except SourceError as error:
        raise SystemExit(str(error)) from error
