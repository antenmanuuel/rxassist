"""The tools an assistant can call. All of them only read."""

import inspect
from collections.abc import Awaitable, Callable
from functools import wraps
from typing import Annotated, Any, Literal
from uuid import UUID

from mcp.server.mcpserver import Context, MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import CallToolResult, TextContent, ToolAnnotations
from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from rxassist_core import catalog
from rxassist_core.quotes import MIN_QUOTE_CHARACTERS
from rxassist_core.retrieval.search import SearchMethod
from rxassist_core.stores import find_postal_code, nearest_stores
from rxassist_core.symptoms import Need, suggest
from rxassist_mcp import labels
from rxassist_mcp.context import App, app_from
from rxassist_mcp.guard import Guard
from rxassist_mcp.labels import Topic
from rxassist_mcp.render import render
from rxassist_mcp.results import (
    CitationCheck,
    LabelComparison,
    LabelHistory,
    LabelOutline,
    LabelSection,
    MedicationMatches,
    NearbyStores,
    OtcOptions,
    PassageItem,
    ResolvedIngredient,
    ResolvedMedication,
    SearchResults,
    SourceMetadata,
    StoreItem,
)

GUIDANCE = {
    Need.EMERGENCY: (
        "This may be an emergency. Tell the person to call 911 now, or Poison Control at "
        "1-800-222-1222 if someone took too much of something. Do not discuss products."
    ),
    Need.CRISIS: (
        "Tell the person that they can call or text 988 now, day and night, or 911 if they are in "
        "danger. Do not discuss products."
    ),
    Need.ASK_FIRST: (
        "Common products may not be safe for a child, during pregnancy, with other medicines or "
        "with some health conditions, so none are listed. Tell the person to ask a pharmacist or "
        "doctor first."
    ),
    Need.OPTIONS: (
        "Tell the person to talk to a doctor or pharmacist before taking any of these, and to see "
        "a doctor first with any of the danger signs. Do not choose a product or give a dose."
    ),
    Need.WHICH_MEDICINE: (
        "The question asks how much or how often to take something, without naming a medicine we "
        "have a label for. Ask the person for the name on the package. Do not give any amount."
    ),
    Need.NOTHING: (
        "No known symptom, no product for it, or the question names a medication. Use "
        "search_drug_documentation instead."
    ),
}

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
    limit: Annotated[int, Field(ge=1, le=25, description="How many results, at most")] = 10,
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
    if app.rxnorm is None:
        raise labels.NotStoredError("This server does not send names to RxNorm.")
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
    limit: Annotated[int, Field(ge=1, le=10, description="How many results, at most")] = 5,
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
                category=passage.category,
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


async def find_otc_options(
    context: Context[App],
    question: Annotated[
        str, _text(1, 300), CLEAN, Field(description="A symptom, in the person's own words")
    ],
) -> OtcOptions:
    """List products sold without a prescription whose own label names a symptom.

    Use this first when someone describes a symptom or asks what to buy for it. Pass on their own
    words, including age, pregnancy, conditions and how bad it is, because fixed rules look for
    signs that they need help instead of a product. Follow the guidance in the result.
    """
    async with app_from(context).session() as session:
        found = await suggest(session, question)
    return OtcOptions.model_validate(
        {
            "need": found.need,
            "guidance": GUIDANCE[found.need],
            "symptoms": found.symptoms,
            "danger_signs": found.danger_signs,
            "options": found.options,
        }
    )


async def find_nearby_stores(
    context: Context[App],
    postal_code: Annotated[
        str, StringConstraints(pattern=r"^[0-9]{5}$"), Field(description="US ZIP code, 5 digits")
    ],
    pharmacies_only: Annotated[
        bool, Field(description="Set this for a prescription or a question for a pharmacist")
    ] = False,
) -> NearbyStores:
    """Find the closest CVS, Walgreens and Walmart stores to a ZIP code.

    Ask the person for their ZIP code, and do not guess it. Does not know what is in stock.
    """
    async with app_from(context).session() as session:
        place = await find_postal_code(session, postal_code)
        if place is None:
            raise labels.NotStoredError(f"No stores are known near ZIP code {postal_code}")
        stores = await nearest_stores(session, *place, per_chain=2, within=50)
    return NearbyStores(
        stores=[
            StoreItem.model_validate(store)
            for store in stores
            # The source does not say which Walmart stores have a pharmacy.
            if not (pharmacies_only and store.chain == "Walmart")
        ],
        note="Stock is unknown and the list can be out of date. Suggest calling or checking the "
        "store's website first.",
    )


TOOLS: dict[str, Callable[..., Awaitable[Any]]] = {
    "Find products for a symptom": find_otc_options,
    "Find nearby stores": find_nearby_stores,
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


def readable[**P](
    tool: Callable[P, Awaitable[BaseModel]],
) -> Callable[P, Awaitable[CallToolResult]]:
    """Send the result as readable text, and as structured data that follows the same schema."""
    signature = inspect.signature(tool, eval_str=True)

    @wraps(tool)
    async def call(*args: P.args, **kwargs: P.kwargs) -> CallToolResult:
        result = await tool(*args, **kwargs)
        return CallToolResult(
            content=[TextContent(type="text", text=render(result))],
            structured_content=result.model_dump(mode="json"),
        )

    # The SDK reads the schema of the structured data from this annotation.
    call.__signature__ = signature.replace(  # type: ignore[attr-defined]
        return_annotation=Annotated[CallToolResult, signature.return_annotation]
    )
    return call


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
        server.tool(title=title, annotations=annotations)(guard.protect(readable(tool), ToolError))
