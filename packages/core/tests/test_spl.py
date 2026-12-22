from datetime import date
from pathlib import Path
from uuid import UUID

import pytest

from rxassist_core.sources.spl import ParsedLabel, ParsedSection, SplParseError, parse_label

EXAMPLE = (Path(__file__).parent / "fixtures" / "example_label.xml").read_bytes()


@pytest.fixture(scope="module")
def label() -> ParsedLabel:
    return parse_label(EXAMPLE)


def section(label: ParsedLabel, title: str) -> ParsedSection:
    return next(section for section in label.sections if section.title == title)


def test_reads_the_document_identity(label: ParsedLabel) -> None:
    assert label.set_id == UUID("11111111-2222-3333-4444-555555555555")
    assert label.version == 3
    assert label.effective_date == date(2026, 3, 4)
    assert label.manufacturer == "Example Labs, Inc."
    assert label.title == "Examplex, Examplex Oral"


def test_keeps_products_with_different_forms_apart(label: ParsedLabel) -> None:
    tablet, solution = label.products

    assert (tablet.ndc, tablet.dosage_form, tablet.routes) == ("00000-101", "TABLET", ("ORAL",))
    assert tablet.strength == "20 mg / 12.5 mg"
    assert [(item.unii, item.moiety_uniis) for item in tablet.active_ingredients] == [
        ("SALT000001", ("UNII000001",)),
        (None, ("UNII000002",)),
    ]
    assert (solution.dosage_form, solution.strength) == ("SOLUTION", "250 mg per 5 mL")
    assert solution.generic_name is None


def test_section_text_keeps_lists_and_qualifiers(label: ParsedLabel) -> None:
    contraindications = section(label, "CONTRAINDICATIONS")

    assert contraindications.number == "4"
    assert contraindications.loinc_code == "34070-3"
    assert contraindications.text == (
        "Do not use in patients with:\n\n"
        "• eGFR below 30 mL/min/1.73 m² [see Warnings (5.1)].\n"
        "• Allergy to EXAMPLEX."
    )


def test_tables_keep_their_rows(label: ParsedLabel) -> None:
    assert section(label, "How Supplied").text == (
        "Table 1: Packages\nStrength | Bottle\n20 mg | 30 tablets"
    )


def test_a_nested_table_is_rendered_once() -> None:
    nested = b"<td><table><tbody><tr><td>inner</td></tr></tbody></table></td>"
    label = parse_label(EXAMPLE.replace(b"<td>30<br/>tablets</td>", nested))
    assert section(label, "How Supplied").text.endswith("20 mg | inner")


def test_line_breaks_are_kept_and_images_dropped(label: ParsedLabel) -> None:
    assert section(label, "Storage").text == "Store at 20°C.\nKeep dry."


def test_subsections_point_to_their_parent(label: ParsedLabel) -> None:
    parent = section(label, "HOW SUPPLIED/STORAGE AND HANDLING")
    storage = section(label, "Storage")

    assert parent.text == ""
    assert (storage.number, storage.depth) == ("16.2", 1)
    assert storage.parent_position == parent.position


def test_labels_without_section_numbers_are_supported(label: ParsedLabel) -> None:
    patients = section(label, "Information for Patients")
    assert (patients.number, patients.loinc_code) == (None, "34076-0")


def test_product_listing_is_not_a_section(label: ParsedLabel) -> None:
    assert [item.position for item in label.sections] == [1, 2, 3, 4, 5]
    assert "48780-1" not in {item.loinc_code for item in label.sections}


def test_dates_without_a_day_use_the_first_of_the_month() -> None:
    label = parse_label(EXAMPLE.replace(b'value="20260304"', b'value="202603"'))
    assert label.effective_date == date(2026, 3, 1)


@pytest.mark.parametrize(
    ("xml", "message"),
    [
        (b"<document", "Invalid XML"),
        (EXAMPLE.replace(b"Keep dry.", b"<content>" * 5000 + b"</content>" * 5000), "too deeply"),
        (b"<html/>", "Not an SPL document"),
        (EXAMPLE.replace(b"<setId", b"<other"), "Missing setId"),
        (EXAMPLE.replace(b'<versionNumber value="3"/>', b'<versionNumber value="x"/>'), "header"),
        (EXAMPLE.replace(b"structuredBody", b"nonXMLBody"), "Missing sections"),
        (
            b'<!DOCTYPE d [<!ENTITY a "aaaa">]><document xmlns="urn:hl7-org:v3">&a;</document>',
            "Invalid XML: DTDForbidden",
        ),
    ],
    ids=[
        "broken",
        "deep nesting",
        "other document",
        "no set ID",
        "bad version",
        "no content",
        "entity attack",
    ],
)
def test_unreadable_documents_are_rejected_with_a_reason(xml: bytes, message: str) -> None:
    with pytest.raises(SplParseError, match=message):
        parse_label(xml)


def test_over_the_counter_labels_are_recognized_and_other_documents_refused() -> None:
    assert parse_label(EXAMPLE).category == "prescription"
    assert parse_label(EXAMPLE.replace(b"34391-3", b"34390-5")).category == "otc"
    # For example a veterinary label.
    with pytest.raises(SplParseError, match="50578-4"):
        parse_label(EXAMPLE.replace(b"34391-3", b"50578-4"))


def test_a_typed_bullet_in_a_bullet_list_is_not_doubled() -> None:
    label = parse_label(EXAMPLE.replace(b"Allergy to", "• Allergy to".encode()))
    assert "\n• Allergy to" in section(label, "CONTRAINDICATIONS").text


def test_the_suffix_of_a_product_name_is_a_separate_word() -> None:
    def title(name: bytes) -> str:
        return parse_label(EXAMPLE.replace(b"<name>Examplex</name>", name)).title

    assert title(b"<name>Examplex<suffix>A-D</suffix></name>") == "Examplex A-D, Examplex Oral"
    assert title(b"<name>Examplex<suffix>-D</suffix></name>") == "Examplex-D, Examplex Oral"
