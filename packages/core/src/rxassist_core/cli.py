"""Load the labels named in a file: `rxassist-ingest packages/core/seed-labels.txt`"""

import argparse
import asyncio
import logging
from pathlib import Path
from uuid import UUID

import httpx

from rxassist_core.config import get_settings
from rxassist_core.database import create_engine
from rxassist_core.ingestion import IngestionResult, LabelIngestor
from rxassist_core.sources import dailymed, rxnorm
from rxassist_core.sources.http import SourceClient

REQUEST_TIMEOUT_SECONDS = 30


def read_set_ids(path: Path) -> list[UUID]:
    """Read one set ID per line. Text after a # is a comment."""
    lines = (line.partition("#")[0].strip() for line in path.read_text().splitlines())
    return list(dict.fromkeys(UUID(line) for line in lines if line))


async def ingest(set_ids: list[UUID], previous: int) -> list[IngestionResult]:
    engine = create_engine(get_settings())
    results = []
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT_SECONDS) as client:
            ingestor = LabelIngestor(
                engine,
                dailymed.DailyMed(SourceClient(client, min_interval=dailymed.MIN_INTERVAL_SECONDS)),
                rxnorm.RxNorm(SourceClient(client, min_interval=rxnorm.MIN_INTERVAL_SECONDS)),
            )
            for set_id in set_ids:
                for result in await ingestor.ingest_label(set_id, previous=previous):
                    version = f"v{result.version}" if result.version else "-"
                    print(result.set_id, version, result.status, result.error or "")
                    results.append(result)
    finally:
        await engine.dispose()
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Load drug labels from DailyMed.")
    parser.add_argument("file", type=Path, help="file with one DailyMed set ID per line")
    parser.add_argument(
        "--previous", type=int, default=0, help="also load this many older versions of each"
    )
    arguments = parser.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")

    results = asyncio.run(ingest(read_set_ids(arguments.file), arguments.previous))
    if any(result.status == "failed" for result in results):
        raise SystemExit(1)
