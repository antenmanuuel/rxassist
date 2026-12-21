"""Labels as documents that a person can attach to a conversation."""

from collections.abc import Awaitable, Callable
from uuid import UUID

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ResourceError
from pydantic import BaseModel

from rxassist_core import catalog
from rxassist_mcp import labels
from rxassist_mcp.context import App, app_from
from rxassist_mcp.guard import Guard
from rxassist_mcp.labels import NotStoredError
from rxassist_mcp.results import LabelReference, MedicationMatch


def _uuid(value: str) -> UUID:
    try:
        return UUID(value)
    except ValueError:
        raise NotStoredError("A set ID looks like 1a2b3c4d-1111-2222-3333-444455556666.") from None


def _positive(value: str) -> int:
    # Ten digits could be more than PostgreSQL accepts.
    if not (value.isascii() and value.isdecimal() and len(value) < 10 and int(value) > 0):
        raise NotStoredError("Versions and section positions are whole numbers from 1.")
    return int(value)


def _json(result: BaseModel) -> str:
    return result.model_dump_json(indent=2)


async def medication(context: Context[App], rxcui: str) -> str:
    """A medication and its current labels, by RxNorm code."""
    async with app_from(context).session() as session:
        found = await catalog.get_medication(session, rxcui) if rxcui.isdecimal() else None
        if found is None:
            raise NotStoredError("No such medication here.")
        versions = await catalog.current_labels(session, found)
        references = [LabelReference.from_version(version) for version in versions]
        return _json(
            MedicationMatch(
                rxcui=found.rxcui, name=found.name, label_count=len(references), labels=references
            )
        )


async def label(context: Context[App], set_id: str) -> str:
    """The products, source and table of contents of a current label."""
    async with app_from(context).session() as session:
        return _json(await labels.outline(session, _uuid(set_id), None))


async def section(context: Context[App], set_id: str, position: str) -> str:
    """The text of one section of a current label, with its subsections."""
    async with app_from(context).session() as session:
        found = await labels.read_section(session, _uuid(set_id), _positive(position), None)
        return _json(found)


async def label_version(context: Context[App], set_id: str, version: str) -> str:
    """The products, source and table of contents of one version of a label."""
    async with app_from(context).session() as session:
        return _json(await labels.outline(session, _uuid(set_id), _positive(version)))


async def source(context: Context[App], source_id: str) -> str:
    """Where one version of a label came from. The ID is a set ID, a dot and a version."""
    set_id, _, version = source_id.partition(".")
    async with app_from(context).session() as session:
        found = await labels.find_version(session, _uuid(set_id), _positive(version))
        return _json(await labels.describe_source(session, found))


RESOURCES: dict[str, tuple[str, Callable[..., Awaitable[str]]]] = {
    "rxassist://medications/{rxcui}": ("Medication", medication),
    "rxassist://labels/{set_id}": ("Drug label", label),
    "rxassist://labels/{set_id}/sections/{position}": ("Label section", section),
    "rxassist://labels/{set_id}/versions/{version}": ("Label version", label_version),
    "rxassist://sources/{source_id}": ("Source", source),
}


def add_resources(server: MCPServer[App], guard: Guard) -> None:
    for uri, (title, read) in RESOURCES.items():
        register = server.resource(uri, title=title, mime_type="application/json")
        register(guard.protect(read, ResourceError))
