"""Measure how long the API takes to answer while several people use it at once.

Only for an API on this computer. It makes no paid calls. Example:

    uv run python scripts/benchmark_api.py --url http://127.0.0.1:8001 --output before.json
"""

import argparse
import asyncio
import itertools
import json
import random
import statistics
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx

QUESTIONS = ("evaluation/questions-dev.json", "evaluation/questions-validation.json")
SYMPTOMS = (
    "a headache",
    "allergies",
    "heartburn",
    "a cough",
    "an upset stomach",
    "trouble sleeping",
)
JANTOVEN = "19a69a72-ac5d-45d5-a94d-a5aaecbe4730"
SEED = 7
# The same questions, each with a number added, so that no cache has seen them.
NEW_SEARCHES = "new searches"
numbers = itertools.count(time.time_ns() // 1_000_000)

Call = tuple[str, str, dict[str, Any] | None]


def workloads() -> dict[str, list[Call]]:
    questions = [
        item["question"]
        for path in QUESTIONS
        for item in json.loads(Path(path).read_text())["questions"]
    ]
    searches: list[Call] = [("POST", "/api/v1/search", {"question": text}) for text in questions]
    return {
        "search": searches,
        NEW_SEARCHES: searches,
        "symptom products": [
            ("POST", "/api/v1/suggestions", {"question": f"What can I buy for {symptom}?"})
            for symptom in SYMPTOMS
        ],
        "nearby stores": [
            ("POST", "/api/v1/stores/nearby", {"latitude": 41.88 + step / 100, "longitude": -87.63})
            for step in range(10)
        ],
        "medication list": [("GET", "/api/v1/medications?limit=50", None)],
        "label sections": [("GET", f"/api/v1/labels/{JANTOVEN}/sections", None)],
    }


async def measure(
    client: httpx.AsyncClient, calls: list[Call], people: int, seconds: float, *, new: bool
) -> dict[str, float | int]:
    """Each person sends the next request as soon as the last one is answered."""
    times: list[float] = []
    failed = 0
    started = time.perf_counter()

    async def person(number: int) -> None:
        nonlocal failed
        chooser = random.Random(SEED * 1000 + number)  # noqa: S311 - not for secrets
        while time.perf_counter() - started < seconds:
            method, path, body = chooser.choice(calls)
            if new and body:
                body = {"question": f"{body['question']} {next(numbers)}"}
            sent = time.perf_counter()
            try:
                response = await client.request(method, path, json=body)
                failed += response.status_code != 200
            except httpx.HTTPError:
                failed += 1
            times.append((time.perf_counter() - sent) * 1000)

    await asyncio.gather(*(person(number) for number in range(people)))
    elapsed = time.perf_counter() - started
    cuts = statistics.quantiles(times, n=100, method="inclusive")
    return {
        "people": people,
        "requests": len(times),
        "failed": failed,
        "per_second": round(len(times) / elapsed, 1),
        "p50_ms": round(cuts[49], 1),
        "p95_ms": round(cuts[94], 1),
        "p99_ms": round(cuts[98], 1),
    }


async def run(
    url: str, people: list[int], seconds: float, only: list[str] | None
) -> dict[str, Any]:
    results: dict[str, list[dict[str, float | int]]] = {}
    limits = httpx.Limits(max_connections=max(people))
    async with httpx.AsyncClient(base_url=url, timeout=60, limits=limits) as client:
        for name, calls in workloads().items():
            if only and name not in only:
                continue
            # Loads the models and opens connections before anything is timed.
            for method, path, body in calls[:3]:
                (await client.request(method, path, json=body)).raise_for_status()
            results[name] = []
            for count in people:
                result = await measure(client, calls, count, seconds, new=name == NEW_SEARCHES)
                results[name].append(result)
                print(f"{name:18}", *(f"{key}={value}" for key, value in result.items()))
    return {
        "measured_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "seconds_each": seconds,
        "different_requests": {name: len(calls) for name, calls in workloads().items()},
        "results": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8001")
    parser.add_argument("--people", type=int, nargs="+", default=[1, 5, 20])
    parser.add_argument("--seconds", type=float, default=5)
    parser.add_argument("--only", nargs="+", choices=list(workloads()))
    parser.add_argument("--output", type=Path)
    options = parser.parse_args()
    if urlsplit(options.url).hostname not in ("127.0.0.1", "localhost"):
        parser.error("Only measure an API on this computer")
    report = asyncio.run(run(options.url, options.people, options.seconds, options.only))
    if options.output:
        options.output.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
