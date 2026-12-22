"""RxNorm API: https://lhncbc.nlm.nih.gov/RxNav/APIs/RxNormAPIs.html"""

import re
from dataclasses import dataclass, replace
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from rxassist_core.sources.http import SourceClient, SourceError

API = "https://rxnav.nlm.nih.gov/REST"

# The terms allow 20 requests per second.
MIN_INTERVAL_SECONDS = 0.1


class _IdGroup(BaseModel):
    rxnorm_ids: list[str] = Field(default=[], alias="rxnormId")


class _IdResponse(BaseModel):
    id_group: _IdGroup = Field(alias="idGroup")


class _Concept(BaseModel):
    rxcui: str
    name: str
    tty: str


class _ConceptGroup(BaseModel):
    concepts: list[_Concept] = Field(default=[], alias="conceptProperties")


class _RelatedGroup(BaseModel):
    groups: list[_ConceptGroup] = Field(default=[], alias="conceptGroup")


class _RelatedResponse(BaseModel):
    related: _RelatedGroup = Field(alias="relatedGroup")


@dataclass(frozen=True)
class Ingredient:
    rxcui: str
    name: str
    # Set only by ingredient_for_unii.
    brand_names: tuple[str, ...] = ()


class RxNorm:
    def __init__(self, http: SourceClient) -> None:
        self._http = http
        self._cache: dict[str, Ingredient | None] = {}

    async def ingredient_for_unii(self, unii: str) -> Ingredient | None:
        """Find the ingredient for an FDA substance code, or None if RxNorm has none.

        Labels name ingredients inconsistently ("lisinopril anhydrous"). The code is
        exact, and RxNorm maps precise forms to one general ingredient.
        """
        if unii not in self._cache:
            self._cache[unii] = await self._look_up(unii)
        return self._cache[unii]

    async def find_ingredients(
        self, identifier: str, kind: Literal["name", "ndc", "rxcui"]
    ) -> list[Ingredient]:
        """Find the active ingredients behind a brand or generic name, NDC or RxNorm code.

        Combination products have several. The list is empty if RxNorm knows nothing exact.
        """
        try:
            if kind == "rxcui":
                # The code becomes part of the address, so only a number may pass.
                if not (identifier.isascii() and identifier.isdecimal()):
                    return []
                rxcui = identifier
            else:
                # 2 tries an exact match first, then ignores word order, case and salts.
                by_name = {"name": identifier, "search": "2"}
                by_ndc = {"idtype": "NDC", "id": identifier}
                ids = await self._ids(by_name if kind == "name" else by_ndc)
                if not ids:
                    return []
                rxcui = ids[0]
            return await self._ingredients(rxcui)
        except ValidationError as error:
            raise SourceError("Unexpected RxNorm response") from error

    async def _look_up(self, unii: str) -> Ingredient | None:
        try:
            ids = await self._ids({"idtype": "UNII_CODE", "id": unii})
            ingredients = await self._ingredients(ids[0]) if ids else []
            if len(ingredients) != 1:
                return None
            brand_names = await self._brand_names(ingredients[0].rxcui)
        except ValidationError as error:
            raise SourceError(f"Unexpected RxNorm response for {unii}") from error
        return replace(ingredients[0], brand_names=brand_names)

    async def _brand_names(self, rxcui: str) -> tuple[str, ...]:
        """Brands that contain this ingredient alone.

        Percocet also contains oxycodone. Someone who asks about it must not be shown a
        label for acetaminophen only.
        """
        drugs = await self._related(rxcui, "SBD")
        # Such as "sertraline 50 MG Oral Tablet [Zoloft]", with " / " between ingredients.
        found = {
            match[1]
            for drug in drugs
            if " / " not in drug.name and (match := re.search(r"\[([^\]]+)\]$", drug.name))
        }
        return tuple(sorted(found))

    async def _ids(self, params: dict[str, str]) -> list[str]:
        body = await self._http.get(f"{API}/rxcui.json", params)
        return _IdResponse.model_validate_json(body).id_group.rxnorm_ids

    async def _ingredients(self, rxcui: str) -> list[Ingredient]:
        return [Ingredient(item.rxcui, item.name) for item in await self._related(rxcui, "IN")]

    async def _related(self, rxcui: str, kind: str) -> list[_Concept]:
        body = await self._http.get(f"{API}/rxcui/{rxcui}/related.json", {"tty": kind})
        groups = _RelatedResponse.model_validate_json(body).related.groups
        return [item for group in groups for item in group.concepts]
