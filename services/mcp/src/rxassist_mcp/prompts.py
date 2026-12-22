"""Tasks that a person can start by name. Each one leads to checked quotes."""

from collections.abc import Callable
from typing import Annotated

from mcp.server.mcpserver import MCPServer
from pydantic import Field

from rxassist_mcp.context import App
from rxassist_mcp.labels import Topic

RULES = """

Use only what the RxAssist tools return, not what you remember. Copy each quote exactly, check \
it with verify_citation, and name the label, version and section. If the labels do not say \
something, say so. Explain what the labels say in plain words, and leave personal decisions to \
a pharmacist or doctor."""

Name = Annotated[str, Field(max_length=100, description="Brand or generic name")]


def summarize_drug_label(medication: Name) -> str:
    """Summarize what a label says, with quotes."""
    return (
        f"Summarize the drug label of {medication}: what it is for, who should not take it, the "
        "main warnings and the common side effects. If there are several labels, say which one "
        "you used." + RULES
    )


def compare_medication_documentation(
    first: Name,
    second: Name,
    topic: Annotated[Topic, Field(description="The part of the labels to compare")] = (
        Topic.WARNINGS
    ),
) -> str:
    """Compare one part of the labels of two medications."""
    return (
        f"Compare what the labels of {first} and {second} say about {topic.replace('_', ' ')}. "
        "Find both labels, then use compare_drug_labels. Show what both say, what only one says, "
        "and what differs. Do not say which medication is better." + RULES
    )


def explain_label_changes(medication: Name) -> str:
    """Explain what changed between the two newest stored versions of a label."""
    return (
        f"Explain what changed in the label of {medication}. Use get_label_history to find the two "
        "newest stored versions, get the outline of both, and read the sections whose title or "
        "length differs. Quote the old and the new text. If only one version is stored, say that "
        "there is nothing to compare." + RULES
    )


def review_safety_warnings(medication: Name) -> str:
    """Go through the warnings of a label."""
    return (
        f"Review the safety information in the label of {medication}: any boxed warning first, "
        "then contraindications, warnings and interactions. For each, say who it concerns and "
        "what the label advises." + RULES
    )


def find_supporting_evidence(
    claim: Annotated[str, Field(max_length=300, description="A statement about a medication")],
) -> str:
    """Look for label text that supports or contradicts a claim."""
    return (
        "Check the claim below against the drug labels. Search for text that supports it and for "
        "text that contradicts it. Conclude with supported, contradicted, partly supported or not "
        f"covered.\n\nClaim: {claim}" + RULES
    )


def find_options_for_a_symptom(
    symptom: Annotated[str, Field(max_length=300, description="In your own words")],
    postal_code: Annotated[str, Field(max_length=10, description="ZIP code, to find stores")] = "",
) -> str:
    """See which products without a prescription are labeled for a symptom, and their warnings."""
    stores = (
        f" Then use find_nearby_stores for ZIP code {postal_code} and list the closest stores."
        if postal_code
        else ""
    )
    return (
        "Use find_otc_options for the symptom below and follow its guidance. If it lists products, "
        "show the danger signs first, then for each product who should not use it and who should "
        f"ask a doctor first. Do not recommend one or give a dose.{stores}"
        f"\n\nSymptom: {symptom}" + RULES
    )


PROMPTS: dict[str, Callable[..., str]] = {
    "Summarize a drug label": summarize_drug_label,
    "Compare two medications": compare_medication_documentation,
    "Explain label changes": explain_label_changes,
    "Review safety warnings": review_safety_warnings,
    "Find supporting evidence": find_supporting_evidence,
    "Find products for a symptom": find_options_for_a_symptom,
}


def add_prompts(server: MCPServer[App]) -> None:
    for title, prompt in PROMPTS.items():
        server.prompt(title=title)(prompt)
