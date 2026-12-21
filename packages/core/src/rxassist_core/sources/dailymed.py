"""DailyMed web services: https://dailymed.nlm.nih.gov/dailymed/app-support-web-services.cfm"""

import io
import zipfile
import zlib
from uuid import UUID

from pydantic import BaseModel, ValidationError

from rxassist_core.sources.http import SourceClient, SourceError

SITE = "https://dailymed.nlm.nih.gov/dailymed"
API = f"{SITE}/services/v2"

# DailyMed publishes no rate limit that we could find, so stay well below one that
# would be a burden.
MIN_INTERVAL_SECONDS = 0.5
MAX_LABEL_BYTES = 20 * 1024 * 1024


class _HistoryEntry(BaseModel):
    spl_version: int


class _HistoryData(BaseModel):
    history: list[_HistoryEntry]


class _History(BaseModel):
    data: _HistoryData


def label_url(set_id: UUID, version: int) -> str:
    """The public page for one version of a label."""
    return f"{SITE}/drugInfo.cfm?setid={set_id}&version={version}"


class DailyMed:
    def __init__(self, http: SourceClient) -> None:
        self._http = http

    async def current_label(self, set_id: UUID) -> bytes:
        return await self._http.get(f"{API}/spls/{set_id}.xml")

    async def versions(self, set_id: UUID) -> list[int]:
        """Published version numbers, newest first. Numbers can be missing."""
        body = await self._http.get(f"{API}/spls/{set_id}/history.json")
        try:
            history = _History.model_validate_json(body).data.history
        except ValidationError as error:
            raise SourceError(f"Unexpected version history for {set_id}") from error
        return sorted((entry.spl_version for entry in history), reverse=True)

    async def label_version(self, set_id: UUID, version: int) -> bytes:
        archive = await self._http.get(
            f"{SITE}/getFile.cfm",
            {"type": "zip", "setid": str(set_id), "version": str(version)},
        )
        return _read_label_from_zip(archive)


def _read_label_from_zip(archive: bytes) -> bytes:
    # Read in memory only. The archive also holds images, which are not needed.
    try:
        with zipfile.ZipFile(io.BytesIO(archive)) as files:
            members = [item for item in files.infolist() if item.filename.lower().endswith(".xml")]
            if len(members) != 1:
                raise SourceError(f"Expected one XML file in the archive, found {len(members)}")
            # Python limits how much it unpacks at a time only for these two methods.
            if members[0].compress_type not in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}:
                raise SourceError("Unsupported compression in the archive")
            # Limit the read itself, because the size stated in the archive can be false.
            with files.open(members[0]) as file:
                label = file.read(MAX_LABEL_BYTES + 1)
    except (zipfile.BadZipFile, zlib.error) as error:
        raise SourceError("Not a readable archive") from error
    if len(label) > MAX_LABEL_BYTES:
        raise SourceError("Label too large")
    return label
