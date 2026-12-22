from typing import Annotated, Self

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from rxassist_api.dependencies import SessionDependency
from rxassist_core.stores import find_postal_code, nearest_stores

router = APIRouter(prefix="/api/v1", tags=["stores"])

PER_CHAIN = 3
WITHIN_MILES = 50


class Location(BaseModel):
    """A place from the browser, or a ZIP code for readers who do not share one."""

    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    postal_code: Annotated[str, StringConstraints(pattern=r"^[0-9]{5}$")] | None = None

    @model_validator(mode="after")
    def one_kind(self) -> Self:
        coordinates = [self.latitude, self.longitude]
        has_place = None not in coordinates
        if coordinates.count(None) == 1 or has_place == (self.postal_code is not None):
            raise ValueError("Send a latitude and longitude, or a five-digit ZIP code")
        return self


class StoreItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    chain: str
    name: str
    address: str
    phone: str | None
    website: str | None
    miles: float = Field(description="In a straight line")


class StoreList(BaseModel):
    items: list[StoreItem]


# POST keeps the location out of addresses and logs. It is used once and not stored.
@router.post("/stores/nearby", summary="The closest stores of each chain")
async def nearby(location: Location, session: SessionDependency) -> StoreList:
    if location.latitude is not None and location.longitude is not None:
        place = (location.latitude, location.longitude)
    else:
        assert location.postal_code is not None  # noqa: S101 - checked by Location
        found = await find_postal_code(session, location.postal_code)
        if found is None:
            raise HTTPException(404, "No stores are known in or near this ZIP code")
        place = found
    latitude, longitude = place
    stores = await nearest_stores(
        session,
        latitude,
        longitude,
        per_chain=PER_CHAIN,
        within=WITHIN_MILES,
    )
    return StoreList(items=[StoreItem.model_validate(store) for store in stores])
