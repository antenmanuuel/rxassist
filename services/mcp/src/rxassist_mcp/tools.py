"""The tools an assistant can call. All of them only read."""

from collections.abc import Awaitable, Callable
from typing import Annotated, Any, Literal
from uuid import UUID

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import AfterValidator, Field, StringConstraints

from rxassist_core import catalog
from rxassist_core.quotes import MIN_QUOTE_CHARACTERS
from rxassist_core.retrieval.search import SearchMethod
from rxassist_mcp import labels
from rxassist_mcp.context import App, app_from
from rxassist_mcp.guard import Guard
from rxassist_mcp.labels import Topic
from rxassist_mcp.results import (
    CitationCheck,
    LabelComparison,
    LabelHistory,
    LabelOutline,
    LabelSection,
    MedicationMatches,
    PassageItem,
    ResolvedIngredient,
    ResolvedMedication,
    SearchResults,
    SourceMetadata,
)

# Largest value PostgreSQL accepts for these columns.
MAX_INTEGER = 2**31 - 1


def _without_null_characters(value: str) -> str:
    # PostgreSQL text cannot hold them.
    return value.replace("\x00", " ")


def _text(min_length: int, max_length: int) -> Any:
    return StringConstraints(strip_whitespace=True, min_length=min_length, max_length=max_length)


CLEAN = AfterValidator(_without_null_characters)

SetId = Annotated[UUID, Field(description="Set ID of a label, from search_medications")]
Version = Annotated[
    int | None, Field(ge=1, le=MAX_INTEGER, description="Defaults to the newest stored version")
]


async def search_medications(
    context: Context[App],
    name: Annotated[
        str, _text(1, 100), CLEAN, Field(description="All or part of a brand or generic name")
    ],
    limit: Annotated[int, Field(ge=1, le=25)] = 10,
) -> MedicationMatches:
    """Find stored medications by name, with the set IDs of their current labels.

    Only knows medications stored in RxAssist. For a name that is not found, such as another
    brand, resolve_medication gives the ingredient to search for instead.
    """
    async with app_from(context).session() as session:
        return await labels.find_medications(session, name, limit)


async def resolve_medication(
    context: Context[App],
    identifier: Annotated[
        str, _text(1, 100), CLEAN, Field(description="A name, NDC or RxNorm code")
    ],
    kind: Annotated[
        Literal["name", "ndc", "rxcui"], Field(description="What the identifier is")
    ] = "name",
) -> ResolvedMedication:
    """Find the active ingredients behind a brand name, generic name, NDC or RxNorm code.

    Asks the public RxNorm service of the US National Library of Medicine, so the identifier
    leaves this computer. Does not search labels.
    """
    app = app_from(context)
    ingredients = await app.rxnorm.find_ingredients(identifier, kind)
    async with app.session() as session:
        return ResolvedMedication(
            ingredients=[
                ResolvedIngredient(
                    rxcui=item.rxcui,
                    name=item.name,
                    has_labels=await catalog.get_medication(session, item.rxcui) is not None,
                )
                for item in ingredients
            ],
            source_url="https://www.nlm.nih.gov/research/umls/rxnorm/",
        )


async def get_drug_label(
    context: Context[App], set_id: SetId, version: Version = None
) -> LabelOutline:
    """Get a label's products, source and table of contents.

    Does not return the text, which can be very long. get_label_section reads one section.
    """
    async with app_from(context).session() as session:
        return await labels.outline(session, set_id, version)


async def search_drug_documentation(
    context: Context[App],
    question: Annotated[
        str, _text(1, 300), CLEAN, Field(description="A question in plain words, or key terms")
    ],
    set_id: Annotated[UUID | None, Field(description="Search one label only")] = None,
    limit: Annotated[int, Field(ge=1, le=10)] = 5,
) -> SearchResults:
    """Find the label passages closest to a question, by meaning and by words.

    Searches current label versions only. If the question names a stored medication, only its
    labels are searched. Always returns the closest passages, even when none is an answer.
    """
    app = app_from(context)
    async with app.session() as session:
        outcome = await app.searcher.search(
            session, question, method=SearchMethod.RERANKED, set_id=set_id, limit=limit
        )
    return SearchResults(
        items=[
            PassageItem(
                source_id=labels.source_id(passage.set_id, passage.version),
                set_id=passage.set_id,
                version=passage.version,
                label_title=passage.label_title,
                manufacturer=passage.manufacturer,
                section_position=passage.section_position,
                headings=passage.headings,
                text=passage.text,
                start_offset=passage.start_offset,
                end_offset=passage.end_offset,
            )
            for passage in outcome.passages
        ],
        medications=outcome.medications,
        complete=outcome.complete,
    )


async def get_label_section(
    context: Context[App],
    set_id: SetId,
    position: Annotated[
        int, Field(ge=1, le=MAX_INTEGER, description="Position from get_drug_label or a search")
    ],
    version: Version = None,
    start: Annotated[
        int, Field(ge=0, le=MAX_INTEGER, description="Where to continue a section that was cut")
    ] = 0,
) -> LabelSection:
    """Read the exact text of one label section and its subsections."""
    async with app_from(context).session() as session:
        return await labels.read_section(session, set_id, position, version, start)


async def compare_drug_labels(
    context: Context[App],
    set_ids: Annotated[
        list[UUID], Field(min_length=2, max_length=4, description="Set IDs of the labels")
    ],
    topic: Annotated[Topic, Field(description="The part of the labels to compare")],
) -> LabelComparison:
    """Get the same part of two to four current labels side by side.

    Returns the text of each label. Does not judge the differences or which product is better.
    """
    async with app_from(context).session() as session:
        return await labels.compare(session, set_ids, topic)


async def get_label_history(context: Context[App], set_id: SetId) -> LabelHistory:
    """List the stored versions of a label with their dates, newest first."""
    async with app_from(context).session() as session:
        return await labels.history(session, set_id)


async def verify_citation(
    context: Context[App],
    set_id: SetId,
    version: Annotated[int, Field(ge=1, le=MAX_INTEGER, description="The version cited")],
    quote: Annotated[
        str,
        _text(MIN_QUOTE_CHARACTERS, 2000),
        CLEAN,
        Field(description="Words copied from the label, without changes or '...'"),
    ],
    position: Annotated[
        int | None, Field(ge=1, le=MAX_INTEGER, description="Check one section only")
    ] = None,
) -> CitationCheck:
    """Check that a quote is in one version of a label, and where.

    Only spacing, quotation marks and dashes may differ. Does not judge whether the quote
    supports a claim.
    """
    async with app_from(context).session() as session:
        return await labels.check_quote(session, set_id, version, quote, position)


async def get_source_metadata(
    context: Context[App], set_id: SetId, version: Version = None
) -> SourceMetadata:
    """Get where a label came from: address, manufacturer, version, dates and checksum."""
    async with app_from(context).session() as session:
        found = await labels.find_version(session, set_id, version)
        return await labels.describe_source(session, found)


TOOLS: dict[str, Callable[..., Awaitable[Any]]] = {
    "Search medications": search_medications,
    "Resolve a medication name": resolve_medication,
    "Get a drug label": get_drug_label,
    "Search drug documentation": search_drug_documentation,
    "Read a label section": get_label_section,
    "Compare drug labels": compare_drug_labels,
    "Get label history": get_label_history,
    "Verify a citation": verify_citation,
    "Get source metadata": get_source_metadata,
}


def add_tools(server: MCPServer[App], guard: Guard) -> None:
    for title, tool in TOOLS.items():
        annotations = ToolAnnotations(
            title=title,
            read_only_hint=True,
            destructive_hint=False,
            idempotent_hint=True,
            # Only this one reaches beyond the stored labels.
            open_world_hint=tool is resolve_medication,
        )
        server.tool(title=title, annotations=annotations)(guard.protect(tool, ToolError))
