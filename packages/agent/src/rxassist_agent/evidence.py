"""Collect the label text that the tools returned, so that quotes can be checked against it."""

from collections.abc import Iterable
from typing import Any
from uuid import UUID

from rxassist_core.generation.answers import Citation, Statement
from rxassist_core.models import LabelCategory
from rxassist_core.quotes import find_quote
from rxassist_core.retrieval.search import Passage


def passages_from(tool: str, data: dict[str, Any]) -> list[Passage]:
    """Read the label text in one tool result."""
    match tool:
        case "search_drug_documentation":
            return [
                _passage(
                    item, item["label_title"], item["headings"], item["section_position"], item
                )
                for item in data["items"]
            ]
        case "get_label_section":
            return _sections(data)
        case "compare_drug_labels":
            return [passage for label in data["labels"] for passage in _sections(label)]
        case _:
            return []


def _sections(data: dict[str, Any]) -> list[Passage]:
    source = data["source"]
    return [
        _passage(
            source,
            source["title"],
            " ".join(filter(None, [section["number"], section["title"]])),
            section["position"],
            section,
        )
        for section in data["sections"]
    ]


def _passage(
    source: dict[str, Any], title: str, headings: str, position: int, text: dict[str, Any]
) -> Passage:
    return Passage(
        set_id=UUID(source["set_id"]),
        version=source["version"],
        category=LabelCategory(source["category"]),
        label_title=title,
        manufacturer=source["manufacturer"],
        section_position=position,
        context=f"{title} ({source['manufacturer']}) > {headings}",
        text=text["text"],
        start_offset=text["start_offset"],
        end_offset=text["end_offset"],
        score=0,
    )


def locate(
    statements: Iterable[tuple[str, list[tuple[str, str]]]], passages: list[Passage]
) -> list[Statement]:
    """Turn quotes with a label ID into quotes with a passage number, which `check` expects."""
    return [
        Statement(
            text=text,
            citations=[
                Citation(quote=quote, source=_find(quote, set_id, passages))
                for quote, set_id in citations
            ],
        )
        for text, citations in statements
    ]


def _find(quote: str, set_id: str, passages: list[Passage]) -> int:
    """The passage with the quote, any passage of that label, or 0 for an unknown label."""
    same_label = [
        (number, passage)
        for number, passage in enumerate(passages, start=1)
        if str(passage.set_id) == set_id.strip().lower()
    ]
    for number, passage in same_label:
        if find_quote(quote, passage.text):
            return number
    return same_label[0][0] if same_label else 0
