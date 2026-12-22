"""Stop one of three copies of the API while people search, and count what fails.

It starts and stops its own copies. The database, OpenSearch, Redis and the balancer must run:

    docker compose --profile copies up -d
    uv run python scripts/crash_test.py --output crash.json
"""

import argparse
import asyncio
import itertools
import json
import os
import signal
import statistics
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

PORTS = (8001, 8002, 8003)
BALANCER = "http://127.0.0.1:8080"
PEOPLE = 6
CRASH_AT, RESTART_AT, END_AT = 6, 12, 24
# Every question is new, so the cache cannot hide a failure.
numbers = itertools.count(time.time_ns() // 1_000_000)


def start(port: int) -> subprocess.Popen[bytes]:
    command = [sys.executable, "-m", "uvicorn", "rxassist_api.main:create_app", "--factory"]
    return subprocess.Popen(  # noqa: S603 - fixed arguments
        [*command, "--port", str(port), "--log-level", "error"],
        env=os.environ | {"RXASSIST_WAIT_FOR_MODELS": "true"},
        stderr=subprocess.DEVNULL,
    )


async def wait_until_ready(client: httpx.AsyncClient, port: int) -> None:
    async with asyncio.timeout(60):
        while True:
            try:
                # A search also loads the models.
                url = f"http://127.0.0.1:{port}/api/v1/search"
                body = {"question": f"Can metformin cause a rash? {next(numbers)}"}
                if (await client.post(url, json=body)).status_code == 200:
                    return
            except httpx.HTTPError:
                pass
            await asyncio.sleep(0.3)


async def run() -> dict[str, object]:
    copies = {port: start(port) for port in PORTS}
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            await asyncio.gather(*(wait_until_ready(client, port) for port in PORTS))
            began = time.perf_counter()
            calls: list[tuple[float, float, int]] = []

            async def person() -> None:
                while (sent := time.perf_counter() - began) < END_AT:
                    body = {"question": f"Can metformin cause a rash? {next(numbers)}"}
                    try:
                        response = await client.post(f"{BALANCER}/api/v1/search", json=body)
                        status = response.status_code
                    except httpx.HTTPError:
                        status = 0
                    calls.append((sent, time.perf_counter() - began - sent, status))

            async def crash() -> float:
                await asyncio.sleep(CRASH_AT)
                # Like a crash or a power cut: no time to finish anything.
                os.kill(copies[PORTS[0]].pid, signal.SIGKILL)
                copies[PORTS[0]].wait()
                await asyncio.sleep(RESTART_AT - CRASH_AT)
                restarted = time.perf_counter()
                copies[PORTS[0]] = start(PORTS[0])
                await wait_until_ready(client, PORTS[0])
                return time.perf_counter() - restarted

            crashing = asyncio.create_task(crash())
            await asyncio.gather(*(person() for _ in range(PEOPLE)))
            restart_seconds = await crashing
    finally:
        for copy in copies.values():
            copy.terminate()
        for copy in copies.values():
            copy.wait(timeout=15)

    def part(begin: float, end: float) -> dict[str, float | int]:
        inside = [call for call in calls if begin <= call[0] < end]
        times = [seconds * 1000 for _, seconds, _ in inside]
        return {
            "searches": len(inside),
            "failed": sum(status != 200 for *_, status in inside),
            "median_ms": round(statistics.median(times)),
            "slowest_ms": round(max(times)),
        }

    return {
        "measured_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "copies": len(PORTS),
        "people": PEOPLE,
        "before_crash": part(0, CRASH_AT - 0.5),
        # Includes searches that were running when the copy stopped.
        "after_crash": part(CRASH_AT - 0.5, RESTART_AT),
        "after_restart": part(RESTART_AT, END_AT),
        "restart_seconds": round(restart_seconds, 1),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    options = parser.parse_args()
    report = asyncio.run(run())
    print(json.dumps(report, indent=2))
    if options.output:
        options.output.write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
