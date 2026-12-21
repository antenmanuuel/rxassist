"""Parse Structured Product Labeling (SPL), the XML format of DailyMed labels."""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from itertools import count
from uuid import UUID
from xml.etree.ElementTree import Element, ParseError

from defusedxml import DefusedXmlException
from defusedxml.ElementTree import fromstring

NS = "{urn:hl7-org:v3}"
UNII_CODE_SYSTEM = "2.16.840.1.113883.4.9"

# Real labels stay under 20 levels. The limit keeps the recursive code below safe.
MAX_DEPTH = 100

SECTION_NUMBER = re.compile(r"^(\d+(?:\.\d+)*)\.?\s+(\S.*)$")
SUPERSCRIPTS = str.maketrans("0123456789+-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻")
SUBSCRIPTS = str.maketrans("0123456789+-", "₀₁₂₃₄₅₆₇₈₉₊₋")

# Marks a <br/> until whitespace has been cleaned up. It cannot occur in XML.
LINE_BREAK = "\x00"


class SplParseError(Exception):
    """The document is not a label we can read."""


@dataclass(frozen=True)
class ParsedSection:
    position: int
    parent_position: int | None
    depth: int
    loinc_code: str | None
    number: str | None
    title: str | None
    text: str


@dataclass(frozen=True)
class ActiveMoiety:
    unii: str
    name: str


@dataclass(frozen=True)
class ParsedProduct:
    ndc: str | None
    name: str
    generic_name: str | None
    dosage_form: str | None
    strength: str | None
    routes: tuple[str, ...]
    active_moieties: tuple[ActiveMoiety, ...]


@dataclass(frozen=True)
class ParsedLabel:
    set_id: UUID
    version: int
    title: str
    manufacturer: str
    effective_date: date
    products: tuple[ParsedProduct, ...]
    sections: tuple[ParsedSection, ...]


def parse_label(xml: bytes) -> ParsedLabel:
    try:
        root = fromstring(xml, forbid_dtd=True)
    except (ParseError, DefusedXmlException) as error:
        raise SplParseError(f"Invalid XML: {type(error).__name__}") from error
    if root.tag != f"{NS}document":
        raise SplParseError("Not an SPL document")
    _check_depth(root)

    try:
        set_id = UUID(_required(root, "setId", "root"))
        version = int(_required(root, "versionNumber", "value"))
        effective_date = _parse_date(_required(root, "effectiveTime", "value"))
    except ValueError as error:
        raise SplParseError(f"Invalid document header: {error}") from error

    manufacturer = _text_at(root, "author", "assignedEntity", "representedOrganization", "name")
    products = tuple(_parse_products(root))
    sections = tuple(_parse_sections(root))
    if not manufacturer:
        raise SplParseError("Missing manufacturer")
    if not products:
        raise SplParseError("Missing products")
    if not sections:
        raise SplParseError("Missing sections")

    return ParsedLabel(
        set_id=set_id,
        version=version,
        # The document title is often a paragraph of boilerplate, so name the products.
        title=", ".join(dict.fromkeys(product.name for product in products)),
        manufacturer=manufacturer,
        effective_date=effective_date,
        products=products,
        sections=sections,
    )


def _check_depth(root: Element) -> None:
    level = [root]
    for _ in range(MAX_DEPTH):
        level = [child for element in level for child in element]
        if not level:
            return
    raise SplParseError("Elements are nested too deeply")


def _path(*names: str) -> str:
    return "/".join(NS + name for name in names)


def _tag(element: Element) -> str:
    return element.tag.removeprefix(NS)


def _collapse(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _required(root: Element, tag: str, attribute: str) -> str:
    element = root.find(NS + tag)
    value = element.get(attribute) if element is not None else None
    if not value:
        raise SplParseError(f"Missing {tag}")
    return value


def _text_at(element: Element, *names: str) -> str | None:
    found = element.find(_path(*names))
    if found is None:
        return None
    return _collapse("".join(found.itertext())) or None


def _parse_date(value: str) -> date:
    # Dates may carry a time, or only a year and month.
    digits = value[:8]
    return date.fromisoformat(f"{digits}01" if len(digits) == 6 else digits)


def _parse_products(root: Element) -> Iterator[ParsedProduct]:
    for outer in root.iter(f"{NS}manufacturedProduct"):
        product = outer.find(f"{NS}manufacturedProduct")
        if product is None:
            continue
        routes = tuple(
            dict.fromkeys(
                name for route in outer.iter(f"{NS}routeCode") if (name := route.get("displayName"))
            )
        )
        # A kit lists its contents as parts, each with its own ingredients.
        for item in list(product.iter(f"{NS}partProduct")) or [product]:
            name = _text_at(item, "name") or _text_at(product, "name")
            if name:
                yield _parse_product(item, name, routes)


def _parse_product(item: Element, name: str, routes: tuple[str, ...]) -> ParsedProduct:
    code = item.find(f"{NS}code")
    form = item.find(f"{NS}formCode")
    active = [
        ingredient
        for ingredient in item.findall(f"{NS}ingredient")
        # ACTIB, ACTIM and ACTIR differ only in how the strength is expressed.
        if (ingredient.get("classCode") or "").startswith("ACTI")
    ]
    return ParsedProduct(
        ndc=code.get("code") if code is not None else None,
        name=name,
        generic_name=_text_at(item, "asEntityWithGeneric", "genericMedicine", "name"),
        dosage_form=form.get("displayName") if form is not None else None,
        strength=" / ".join(filter(None, map(_strength, active))) or None,
        routes=routes,
        active_moieties=tuple(
            dict.fromkeys(moiety for item in active for moiety in _active_moieties(item))
        ),
    )


def _strength(ingredient: Element) -> str | None:
    numerator = ingredient.find(_path("quantity", "numerator"))
    denominator = ingredient.find(_path("quantity", "denominator"))
    if numerator is None or not numerator.get("value"):
        return None
    strength = f"{numerator.get('value')} {numerator.get('unit', '')}".strip()
    # A unit of "1" means per item, such as per tablet.
    if denominator is not None and denominator.get("unit", "1") != "1":
        amount = denominator.get("value", "1")
        strength += f" per {'' if amount == '1' else f'{amount} '}{denominator.get('unit')}"
    return strength


def _active_moieties(ingredient: Element) -> Iterator[ActiveMoiety]:
    path = _path("ingredientSubstance", "activeMoiety", "activeMoiety")
    for moiety in ingredient.findall(path):
        code = moiety.find(f"{NS}code")
        name = _text_at(moiety, "name")
        if name and code is not None and code.get("codeSystem") == UNII_CODE_SYSTEM:
            yield ActiveMoiety(unii=code.get("code", ""), name=name)


def _parse_sections(root: Element) -> Iterator[ParsedSection]:
    positions = count(1)

    def walk(element: Element, parent: int | None, depth: int) -> Iterator[ParsedSection]:
        for section in element.findall(_path("component", "section")):
            title = _text_at(section, "title")
            body = section.find(f"{NS}text")
            text = "\n\n".join(_blocks(body)) if body is not None else ""
            if not title and not text:
                # Wrappers such as the product listing have no content of their own.
                yield from walk(section, parent, depth)
                continue
            match = SECTION_NUMBER.match(title) if title else None
            code = section.find(f"{NS}code")
            position = next(positions)
            yield ParsedSection(
                position=position,
                parent_position=parent,
                depth=depth,
                loinc_code=code.get("code") if code is not None else None,
                number=match[1] if match else None,
                title=match[2] if match else title,
                text=text,
            )
            yield from walk(section, position, depth + 1)

    for body in root.findall(_path("component", "structuredBody")):
        yield from walk(body, None, 0)


def _blocks(element: Element) -> Iterator[str]:
    """Yield the paragraphs, lists and tables of an element in document order."""
    inline = element.text or ""
    for child in element:
        render = {"paragraph": _paragraph, "list": _list, "table": _table}.get(_tag(child))
        if render is None:
            inline += _inline(child) + (child.tail or "")
            continue
        yield from filter(None, (_clean_lines(inline), render(child)))
        inline = child.tail or ""
    if text := _clean_lines(inline):
        yield text


def _inline(element: Element) -> str:
    match _tag(element):
        case "br":
            return LINE_BREAK
        case "renderMultiMedia" | "footnoteRef":
            return ""
        case tag:
            text = (element.text or "") + "".join(
                _inline(child) + (child.tail or "") for child in element
            )
            if tag == "sup":
                return text.translate(SUPERSCRIPTS)
            return text.translate(SUBSCRIPTS) if tag == "sub" else text


def _clean_lines(text: str) -> str:
    return "\n".join(filter(None, map(_collapse, text.split(LINE_BREAK))))


def _single_line(element: Element) -> str:
    return _collapse(" ".join(_blocks(element)))


def _paragraph(element: Element) -> str:
    return "\n\n".join(_blocks(element))


def _list(element: Element) -> str:
    lines = [_single_line(caption) for caption in element.findall(f"{NS}caption")]
    ordered = element.get("listType") == "ordered"
    for index, item in enumerate(element.findall(f"{NS}item"), start=1):
        if content := "\n".join(_blocks(item)):
            marker = f"{index}." if ordered else "•"
            lines.append(f"{marker} " + content.replace("\n", "\n  "))
    return "\n".join(filter(None, lines))


def _table(element: Element) -> str:
    lines = [_single_line(caption) for caption in element.findall(f"{NS}caption")]
    # Only this table's rows: a nested table is rendered with the cell that holds it.
    groups = [element, *(child for child in element if _tag(child) in {"thead", "tbody", "tfoot"})]
    for row in (row for group in groups for row in group.findall(f"{NS}tr")):
        cells = [_single_line(cell) for cell in row if _tag(cell) in {"td", "th"}]
        if any(cells):
            lines.append(" | ".join(cells))
    return "\n".join(filter(None, lines))
