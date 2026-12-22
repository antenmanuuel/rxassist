"""Record real calls to the MCP server for the connect page.

Needs the loaded labels and stores. Run: uv run python scripts/capture_mcp_examples.py
A test compares the result with the server, so the page cannot drift from it.
"""

import asyncio
import json
from pathlib import Path
from typing import Any

from mcp import Client, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import TextContent

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "frontend/src/lib/mcp-reference.json"

# What each tool is for, in the words of the page, and which group it belongs to.
TOOLS = {
    "find_otc_options": ("symptoms", "Products sold without a prescription for a symptom"),
    "find_nearby_stores": ("symptoms", "The closest CVS, Walgreens and Walmart to a ZIP code"),
    "search_medications": ("find", "A stored medication and the IDs of its labels"),
    "resolve_medication": ("find", "The ingredient behind a brand name, from RxNorm"),
    "search_drug_documentation": ("find", "The label passages closest to a question"),
    "get_drug_label": ("read", "A label's products, source and sections, without the text"),
    "get_label_section": ("read", "The exact text of one section"),
    "compare_drug_labels": ("read", "The same part of two to four labels, side by side"),
    "get_label_history": ("check", "The stored versions of a label, newest first"),
    "verify_citation": ("check", "Whether a quote is really in the label, and where"),
    "get_source_metadata": ("check", "Where a label came from, its dates and checksum"),
}
PROMPT_EXAMPLES = {
    "summarize_drug_label": "metformin",
    "compare_medication_documentation": "warfarin lisinopril",
    "explain_label_changes": "metformin",
    "review_safety_warnings": "atorvastatin",
    # A claim has spaces, so the assistant asks for it instead.
    "find_supporting_evidence": "",
    "find_options_for_a_symptom": "heartburn 60603",
}
METFORMIN = "6d6ee6f8-9650-ff4f-e053-2991aa0acf19"
WARFARIN = "19a69a72-ac5d-45d5-a94d-a5aaecbe4730"
LISINOPRIL = "43e2c8d1-3704-4323-bcaf-f582572b81f7"
QUOTE = "Do not drink a lot of alcoholic drinks while taking metformin"
CALLS: list[tuple[str, dict[str, Any]]] = [
    ("find_otc_options", {"question": "What can I buy for heartburn?"}),
    ("find_nearby_stores", {"postal_code": "60603", "pharmacies_only": True}),
    ("search_medications", {"name": "metformin", "limit": 1}),
    ("resolve_medication", {"identifier": "Glucophage"}),
    ("search_drug_documentation", {"question": "metformin and alcohol", "limit": 1}),
    ("get_drug_label", {"set_id": METFORMIN}),
    ("get_label_section", {"set_id": METFORMIN, "position": 18}),
    ("compare_drug_labels", {"set_ids": [WARFARIN, LISINOPRIL], "topic": "contraindications"}),
    ("get_label_history", {"set_id": METFORMIN}),
    ("verify_citation", {"set_id": METFORMIN, "version": 21, "quote": QUOTE}),
    ("get_source_metadata", {"set_id": METFORMIN}),
    ("search_medications", {"name": "warfarin", "limit": 1}),
    ("search_medications", {"name": "lisinopril", "limit": 1}),
]
# A few steps that an assistant could take for one request.
SCENARIOS: list[dict[str, Any]] = [
    {
        "title": "Heartburn, and where to buy",
        "ask": "Use RxAssist: what can I buy for heartburn? My ZIP code is 60603.",
        "steps": [0, 1],
    },
    {
        "title": "Check a quote",
        "ask": "Use RxAssist: does the metformin label really say not to drink a lot of alcohol?",
        "steps": [2, 9],
    },
    {
        "title": "Compare two labels",
        "ask": "Use RxAssist to compare who should not take warfarin and lisinopril.",
        "steps": [11, 12, 7],
    },
]


def describe_inputs(schema: dict[str, Any]) -> list[dict[str, Any]]:
    """What the page needs to explain each input and to make a form field for it."""
    inputs = []
    for name, field in schema["properties"].items():
        # An optional input is "this type or nothing", and shared types are kept apart.
        kinds = [item for item in field.get("anyOf", [field]) if item.get("type") != "null"]
        kind = kinds[0]
        if "$ref" in kind:
            kind = schema["$defs"][kind["$ref"].rsplit("/", 1)[-1]]
        about = {
            "name": name,
            "required": name in schema.get("required", []),
            "about": field.get("description", ""),
            "type": "choice" if "enum" in kind else kind["type"],
            "choices": kind.get("enum"),
            "minimum": kind.get("minimum"),
            "maximum": kind.get("maximum"),
            "longest": kind.get("maxLength"),
            "pattern": kind.get("pattern"),
        }
        inputs.append({key: value for key, value in about.items() if value is not None})
    return inputs


def trim(value: Any, depth: int = 0) -> Any:
    """Keep the shape of a result, and enough of it to read."""
    if isinstance(value, dict):
        return {key: trim(item, depth + 1) for key, item in value.items()}
    if isinstance(value, list):
        kept = [trim(item, depth + 1) for item in value[:2]]
        return [*kept, f"… {len(value) - 2} more"] if len(value) > 2 else kept
    if isinstance(value, str) and len(value) > 240:
        return value[:240].rstrip() + "…"
    if isinstance(value, float):
        return round(value, 2)
    return value


def shorten(text: str) -> str:
    """The text an assistant sees, cut to a length that fits the page."""
    return text if len(text) <= 1500 else text[:1500].rstrip() + "\n[…]"


async def main() -> None:
    server = StdioServerParameters(command="uv", args=["run", "rxassist-mcp"], cwd=str(ROOT))
    async with Client(stdio_client(server)) as client:
        tools = (await client.list_tools()).tools
        prompts = (await client.list_prompts()).prompts
        templates = (await client.list_resource_templates()).resource_templates
        results = []
        for name, arguments in CALLS:
            result = await client.call_tool(name, arguments)
            if result.is_error:
                raise SystemExit(f"{name} failed. Are the labels and stores loaded?")
            results.append(
                {
                    "tool": name,
                    "arguments": arguments,
                    "result": result.structured_content,
                    "text": "".join(
                        item.text for item in result.content if isinstance(item, TextContent)
                    ),
                }
            )
    reference = {
        "tools": [
            {
                "name": tool.name,
                "title": tool.title,
                "group": TOOLS[tool.name][0],
                "summary": TOOLS[tool.name][1],
                "outside": bool(tool.annotations and tool.annotations.open_world_hint),
                "inputs": describe_inputs(tool.input_schema),
                "example": next(
                    {
                        "arguments": call["arguments"],
                        "result": trim(call["result"]),
                        "text": shorten(call["text"]),
                    }
                    for call in results
                    if call["tool"] == tool.name
                ),
            }
            for tool in tools
        ],
        "prompts": [
            {
                "name": prompt.name,
                "title": prompt.title,
                "about": prompt.description,
                "arguments": [item.name for item in prompt.arguments or []],
                "command": f"/mcp__rxassist__{prompt.name} {PROMPT_EXAMPLES[prompt.name]}".strip(),
            }
            for prompt in prompts
        ],
        "resources": [{"address": item.uri_template, "title": item.title} for item in templates],
        "scenarios": [
            {
                "title": scenario["title"],
                "ask": scenario["ask"],
                "steps": [
                    {
                        "tool": results[index]["tool"],
                        "arguments": results[index]["arguments"],
                        "result": trim(results[index]["result"]),
                        "text": shorten(results[index]["text"]),
                    }
                    for index in scenario["steps"]
                ],
            }
            for scenario in SCENARIOS
        ],
    }
    OUTPUT.write_text(json.dumps(reference, indent=2, ensure_ascii=False) + "\n")
    print(f"Wrote {OUTPUT.relative_to(ROOT)}")


if __name__ == "__main__":
    asyncio.run(main())
