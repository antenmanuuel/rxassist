"""Results as readable text, which is what people and assistants see when a tool runs.

The same result also goes out as structured data for programs. The text keeps every ID and
position an assistant needs for its next call.
"""

from functools import singledispatch

from pydantic import BaseModel

from rxassist_mcp.results import (
    CitationCheck,
    LabelComparison,
    LabelHistory,
    LabelOutline,
    LabelSection,
    MedicationMatches,
    NearbyStores,
    OtcOptions,
    ResolvedMedication,
    SearchResults,
    SourceMetadata,
)


@singledispatch
def render(result: BaseModel) -> str:
    raise TypeError(f"No text form for {type(result).__name__}")


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}{'' if number == 1 else 's'}"


def _end(text: str) -> str:
    """End with one period, also after a name such as "Example Inc."."""
    return text if text.endswith(".") else f"{text}."


def _category(category: str) -> str:
    return "Sold without a prescription" if category == "otc" else "Prescription"


def _source(source: SourceMetadata) -> str:
    age = "current version" if source.is_current else "an older version"
    return (
        f"**{source.title}** by {source.manufacturer}, version {source.version} ({age}), "
        f"effective {source.effective_date}. {_category(source.category)}.\n"
        f"set_id {source.set_id} · source_id {source.source_id}\n"
        f"Original: {source.source_url}"
    )


@render.register
def _(result: SourceMetadata) -> str:
    return (
        f"{_source(result)}\nRetrieved {result.retrieved_at:%Y-%m-%d %H:%M} UTC. "
        f"SHA-256 {result.content_hash}"
    )


@render.register
def _(result: MedicationMatches) -> str:
    if not result.items:
        return "No stored medication has that name. resolve_medication can find its ingredient."
    parts = [f"{len(result.items)} of {_count(result.total, 'matching medication')}."]
    for item in result.items:
        parts.append(f"## {item.name} (RxNorm {item.rxcui}), {_count(item.label_count, 'label')}")
        parts += [
            f"- {label.title}, {_end(label.manufacturer)} {_category(label.category)}. "
            f"set_id {label.set_id}, version {label.version}"
            for label in item.labels
        ]
    return "\n".join(parts)


@render.register
def _(result: ResolvedMedication) -> str:
    if not result.ingredients:
        return "RxNorm has no exact match for that identifier."
    lines = [
        f"- {item.name} (RxNorm {item.rxcui}): "
        + ("labels are stored here" if item.has_labels else "no label is stored here")
        for item in result.ingredients
    ]
    return "Active ingredients, from RxNorm:\n" + "\n".join(lines) + f"\n\n{result.source_url}"


@render.register
def _(result: LabelOutline) -> str:
    products = [
        f"- {item.name}"
        + "".join(f", {value}" for value in (item.strength, item.dosage_form) if value)
        + (f" (NDC {item.ndc})" if item.ndc else "")
        for item in result.products
    ]
    sections = [
        f"{'  ' * section.depth}- position {section.position}: "
        f"{' '.join(filter(None, (section.number, section.title))) or 'untitled'} "
        f"({section.characters} characters)"
        for section in result.sections
    ]
    return "\n\n".join(
        [
            _source(result.source),
            "## Products\n" + "\n".join(products),
            "## Sections (read one with get_label_section)\n" + "\n".join(sections),
        ]
    )


def _section_text(result: LabelSection, level: str = "##") -> str:
    parts = []
    for section in result.sections:
        title = " ".join(filter(None, (section.number, section.title))) or "Untitled"
        part = f"{level} {title} (position {section.position})\n\n{section.text}"
        if not section.is_complete:
            part += (
                f"\n\n[Cut at character {section.end_offset}. Continue with position "
                f"{section.position} and start {section.end_offset}.]"
            )
        parts.append(part)
    if result.not_included:
        positions = ", ".join(map(str, result.not_included))
        parts.append(f"[Subsections left out for length: positions {positions}.]")
    return "\n\n".join(parts)


@render.register
def _(result: LabelSection) -> str:
    return f"{_source(result.source)}\n\n{_section_text(result)}"


@render.register
def _(result: LabelComparison) -> str:
    parts = [f"# {result.topic.replace('_', ' ').capitalize()} in {len(result.labels)} labels"]
    for label in result.labels:
        text = _section_text(label, "###") or "This label has no section on this topic."
        parts.append(f"## {label.source.title}\n{_source(label.source)}\n\n{text}")
    return "\n\n".join(parts)


@render.register
def _(result: SearchResults) -> str:
    count = _count(len(result.items), "passage")
    parts = [f"{count}, closest first. They may not answer the question."]
    if result.medications:
        parts.append(f"Only the labels of {', '.join(result.medications)} were searched.")
    if not result.complete:
        parts.append("Word search was unavailable, so this is a search by meaning only.")
    for number, item in enumerate(result.items, start=1):
        parts.append(
            f"## {number}. {item.label_title} ({item.manufacturer}), "
            f"{item.headings or 'untitled'}\n"
            f"{_category(item.category)}. set_id {item.set_id}, version {item.version}, "
            f"position {item.section_position}, characters {item.start_offset} to "
            f"{item.end_offset}\n\n{item.text}"
        )
    return "\n\n".join(parts)


@render.register
def _(result: LabelHistory) -> str:
    lines = [
        f"- version {item.version}, effective {item.effective_date}, "
        f"source_id {item.source_id}\n  {item.source_url}"
        for item in result.versions
    ]
    return (
        f"Versions of {result.set_id} stored here, newest first. "
        "DailyMed may have more.\n" + "\n".join(lines)
    )


@render.register
def _(result: CitationCheck) -> str:
    if not result.found:
        return (
            f"Not found in this version. Copy the words exactly, without '...'.\n\n"
            f"{_source(result.source)}"
        )
    places = [
        f"- position {item.section_position} "
        f"({item.section_title or 'untitled'}), characters {item.start_offset} to "
        f'{item.end_offset}:\n  "{item.text}"'
        for item in result.locations
    ]
    return (
        "Found. The quote is in the label:\n" + "\n".join(places) + f"\n\n{_source(result.source)}"
    )


@render.register
def _(result: OtcOptions) -> str:
    parts = [f"**What to tell the person:** {result.guidance}"]
    if result.danger_signs:
        signs = [
            f"- {sign.text} ({sign.label_title}, set_id {sign.set_id}, version {sign.version}, "
            f"position {sign.section_position})"
            for sign in result.danger_signs
        ]
        parts.append("## See a doctor first with any of these\n" + "\n".join(signs))
    if result.options:
        parts.append(
            f"## Sold without a prescription for {', '.join(result.symptoms)}\n"
            "Simpler products first, then by name. The order is not a recommendation."
        )
    for number, option in enumerate(result.options, start=1):
        products = "\n".join(
            f"- {item.title}, {_end(item.manufacturer)} "
            f"set_id {item.set_id}, version {item.version}"
            for item in option.products
        )
        texts = [
            f"**{title}** (from {option.products[0].title}):\n{text}"
            for title, text in (
                ("Uses", option.uses),
                ("Warnings", option.warnings),
                ("Do not use", option.do_not_use),
                ("Ask a doctor before use", option.ask_before_use),
            )
            if text
        ]
        parts.append(
            f"### {number}. {', '.join(option.ingredients).capitalize()}\n{products}\n\n"
            + "\n\n".join(texts)
        )
    return "\n\n".join(parts)


@render.register
def _(result: NearbyStores) -> str:
    if not result.stores:
        return "No CVS, Walgreens or Walmart within 50 miles."
    stores = [
        f"## {store.name}, {store.miles:.1f} miles\n{store.address}"
        + (f"\nPhone: {store.phone}" if store.phone else "")
        + (f"\nHours and details: {store.website}" if store.website else "")
        for store in result.stores
    ]
    return "\n\n".join([*stores, result.note])
