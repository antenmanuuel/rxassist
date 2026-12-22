import asyncio
import gzip
import io
import json
import zipfile
from collections.abc import Awaitable, Callable
from uuid import UUID

import httpx
import pytest

from rxassist_core.sources import dailymed, http
from rxassist_core.sources.dailymed import DailyMed
from rxassist_core.sources.http import SourceClient, SourceError, SourceNotFoundError
from rxassist_core.sources.rxnorm import Ingredient, RxNorm

SET_ID = UUID("11111111-2222-3333-4444-555555555555")

Handler = Callable[[httpx.Request], httpx.Response]


def run[T](
    handler: Handler,
    use: Callable[[SourceClient], Awaitable[T]],
    waits: list[float] | None = None,
    min_interval: float = 0,
) -> T:
    async def sleep(seconds: float) -> None:
        if waits is not None:
            waits.append(seconds)

    async def main() -> T:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await use(SourceClient(client, min_interval=min_interval, sleep=sleep))

    return asyncio.run(main())


def answers(*responses: httpx.Response | Exception) -> tuple[Handler, list[httpx.Request]]:
    remaining = list(responses)
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        response = remaining.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    return handler, requests


def test_temporary_failures_are_retried_with_growing_waits() -> None:
    handler, requests = answers(
        httpx.Response(503), httpx.ConnectTimeout("slow"), httpx.Response(200, content=b"ok")
    )
    waits: list[float] = []

    assert run(handler, lambda c: c.get("https://example.test/a"), waits) == b"ok"
    assert len(requests) == 3
    assert 1 <= waits[0] <= 2 <= waits[1] <= 4


def test_the_server_can_ask_for_a_longer_wait() -> None:
    handler, _ = answers(httpx.Response(429, headers={"retry-after": "7"}), httpx.Response(200))
    waits: list[float] = []

    run(handler, lambda c: c.get("https://example.test/a"), waits)
    assert waits == [7]


def test_gives_up_after_a_fixed_number_of_attempts() -> None:
    handler, requests = answers(*[httpx.Response(500) for _ in range(10)])

    with pytest.raises(SourceError, match=r"HTTP 500 .* after 4 attempts"):
        run(handler, lambda c: c.get("https://example.test/a"))
    assert len(requests) == 4


@pytest.mark.parametrize(("status", "error"), [(404, SourceNotFoundError), (415, SourceError)])
def test_permanent_failures_are_not_retried(status: int, error: type[Exception]) -> None:
    handler, requests = answers(httpx.Response(status))

    with pytest.raises(error):
        run(handler, lambda c: c.get("https://example.test/a"))
    assert len(requests) == 1


def test_requests_are_spaced_out_even_when_made_together() -> None:
    handler, _ = answers(*[httpx.Response(200) for _ in range(3)])
    waits: list[float] = []

    async def burst(client: SourceClient) -> None:
        await asyncio.gather(*[client.get("https://example.test/a") for _ in range(3)])

    run(handler, burst, waits, min_interval=10)
    assert waits == [pytest.approx(10, abs=0.5), pytest.approx(20, abs=0.5)]


def test_oversized_responses_are_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(http, "MAX_RESPONSE_BYTES", 10)
    handler, _ = answers(httpx.Response(200, content=b"x" * 11))

    with pytest.raises(SourceError, match="too large"):
        run(handler, lambda c: c.get("https://example.test/a"))


def test_compressed_responses_are_refused() -> None:
    body = gzip.compress(b"x" * 1000)
    handler, requests = answers(
        httpx.Response(200, headers={"content-encoding": "gzip"}, stream=httpx.ByteStream(body))
    )

    with pytest.raises(SourceError, match="Unexpected compression"):
        run(handler, lambda c: c.get("https://example.test/a"))
    assert requests[0].headers["accept-encoding"] == "identity"


def zipped(**files: bytes) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, content in files.items():
            archive.writestr(name.replace("_", "."), content)
    return buffer.getvalue()


def test_an_older_version_is_read_from_its_archive() -> None:
    handler, requests = answers(
        httpx.Response(200, content=zipped(label_xml=b"<document/>", photo_jpg=b"image"))
    )

    label = run(handler, lambda c: DailyMed(c).label_version(SET_ID, 2))

    assert label == b"<document/>"
    assert dict(requests[0].url.params) == {"type": "zip", "setid": str(SET_ID), "version": "2"}


@pytest.mark.parametrize("body", [b"<html>Not found</html>", zipped(photo_jpg=b"image")])
def test_unusable_archives_are_reported(body: bytes) -> None:
    handler, _ = answers(httpx.Response(200, content=body))

    with pytest.raises(SourceError):
        run(handler, lambda c: DailyMed(c).label_version(SET_ID, 2))


def test_large_or_unusual_archives_are_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(dailymed, "MAX_LABEL_BYTES", 10)
    unusual = io.BytesIO()
    with zipfile.ZipFile(unusual, "w", zipfile.ZIP_LZMA) as archive:
        archive.writestr("label.xml", b"x")

    for body, message in [
        (zipped(label_xml=b"x" * 11), "too large"),
        (unusual.getvalue(), "Unsupported compression"),
    ]:
        handler, _ = answers(httpx.Response(200, content=body))
        with pytest.raises(SourceError, match=message):
            run(handler, lambda c: DailyMed(c).label_version(SET_ID, 2))


def test_versions_are_listed_newest_first() -> None:
    history = {"data": {"history": [{"spl_version": 15}, {"spl_version": 18}]}}
    handler, _ = answers(httpx.Response(200, content=json.dumps(history).encode()))

    assert run(handler, lambda c: DailyMed(c).versions(SET_ID)) == [18, 15]


def rxnorm_answers(*ingredients: str) -> tuple[Handler, list[httpx.Request]]:
    concepts = [{"rxcui": str(i), "name": n, "tty": "IN"} for i, n in enumerate(ingredients, 1)]
    return answers(
        httpx.Response(200, json={"idGroup": {"rxnormId": ["99"]}}),
        httpx.Response(
            200, json={"relatedGroup": {"conceptGroup": [{"conceptProperties": concepts}]}}
        ),
    )


def brands(*names: str) -> httpx.Response:
    concepts = [{"rxcui": "7", "name": name, "tty": "SBD"} for name in names]
    return httpx.Response(
        200, json={"relatedGroup": {"conceptGroup": [{"conceptProperties": concepts}]}}
    )


def test_a_substance_code_maps_to_its_ingredient_and_is_remembered() -> None:
    handler, requests = answers(
        httpx.Response(200, json={"idGroup": {"rxnormId": ["99"]}}),
        httpx.Response(
            200,
            json={
                "relatedGroup": {
                    "conceptGroup": [
                        {"conceptProperties": [{"rxcui": "1", "name": "lisinopril", "tty": "IN"}]}
                    ]
                }
            },
        ),
        brands(
            "lisinopril 10 MG Oral Tablet [Zestril]",
            "lisinopril 20 MG Oral Tablet [Zestril]",
            "hydrochlorothiazide 12.5 MG / lisinopril 10 MG Oral Tablet [Zestoretic]",
        ),
    )

    async def twice(client: SourceClient) -> list[Ingredient | None]:
        rxnorm = RxNorm(client)
        return [await rxnorm.ingredient_for_unii("ABC") for _ in range(2)]

    # Zestoretic has a second ingredient, so it is not a brand of lisinopril.
    assert run(handler, twice) == [Ingredient("1", "lisinopril", ("Zestril",))] * 2
    assert len(requests) == 3


def test_unknown_and_ambiguous_substances_are_not_guessed() -> None:
    unknown, _ = answers(httpx.Response(200, json={"idGroup": {}}))
    ambiguous, _ = rxnorm_answers("one", "two")

    for handler in (unknown, ambiguous):
        assert run(handler, lambda c: RxNorm(c).ingredient_for_unii("ABC")) is None


def test_a_brand_name_resolves_to_every_ingredient() -> None:
    handler, requests = rxnorm_answers("hydrochlorothiazide", "lisinopril")

    found = run(handler, lambda c: RxNorm(c).find_ingredients("Zestoretic", "name"))

    assert [item.name for item in found] == ["hydrochlorothiazide", "lisinopril"]
    assert requests[0].url.params["name"] == "Zestoretic"


def test_an_unknown_name_resolves_to_nothing() -> None:
    handler, _ = answers(httpx.Response(200, json={"idGroup": {}}))

    assert run(handler, lambda c: RxNorm(c).find_ingredients("nothing", "name")) == []


def test_a_code_that_is_not_a_number_is_never_sent() -> None:
    handler, requests = answers()

    assert run(handler, lambda c: RxNorm(c).find_ingredients("../drugs", "rxcui")) == []
    assert requests == []


def test_retries_do_not_log_what_was_asked(caplog: pytest.LogCaptureFixture) -> None:
    handler, _ = answers(
        httpx.Response(503), httpx.Response(200, json={"relatedGroup": {"conceptGroup": []}})
    )

    run(handler, lambda c: RxNorm(c).find_ingredients("6809", "rxcui"))

    assert "rxnav.nlm.nih.gov" in caplog.text
    assert "6809" not in caplog.text
