"""RxNorm API: https://lhncbc.nlm.nih.gov/RxNav/APIs/RxNormAPIs.html"""

from dataclasses import dataclass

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

    async def _look_up(self, unii: str) -> Ingredient | None:
        try:
            body = await self._http.get(f"{API}/rxcui.json", {"idtype": "UNII_CODE", "id": unii})
            ids = _IdResponse.model_validate_json(body).id_group.rxnorm_ids
            if not ids:
                return None
            body = await self._http.get(f"{API}/rxcui/{ids[0]}/related.json", {"tty": "IN"})
            groups = _RelatedResponse.model_validate_json(body).related.groups
        except ValidationError as error:
            raise SourceError(f"Unexpected RxNorm response for {unii}") from error
        ingredients = [concept for group in groups for concept in group.concepts]
        if len(ingredients) != 1:
            return None
        return Ingredient(rxcui=ingredients[0].rxcui, name=ingredients[0].name)
