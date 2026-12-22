# MCP tools

Eleven tools, all read-only. Every result names the label and version it came from.

| Tool | Input | Returns |
|---|---|---|
| `find_otc_options` | `question`, in the person's own words | Products without a prescription for a symptom, with warnings, danger signs and guidance |
| `find_nearby_stores` | `postal_code`, `pharmacies_only`? | Closest CVS, Walgreens and Walmart |
| `search_medications` | `name`, `limit` up to 25 | Stored medications with the IDs of their labels |
| `resolve_medication` | `identifier`, `kind`: name, ndc or rxcui | Active ingredients, from RxNorm |
| `search_drug_documentation` | `question`, `set_id`?, `limit` up to 10 | Closest passages |
| `get_drug_label` | `set_id`, `version`? | Products, source and table of contents |
| `get_label_section` | `set_id`, `position`, `version`?, `start`? | Exact text, with subsections |
| `compare_drug_labels` | 2 to 4 `set_ids`, `topic` | The same part of each current label |
| `get_label_history` | `set_id` | Stored versions, newest first |
| `verify_citation` | `set_id`, `version`, `quote`, `position`? | Whether the quote is there, and where |
| `get_source_metadata` | `set_id`, `version`? | Address, manufacturer, dates and checksum |

Medications, passages and labels say whether a product is sold over the counter or needs a
prescription. The topic `stop_use` exists on over-the-counter labels only.

Every result comes twice: as readable text, which is what people and assistants see when the
tool runs, and as structured data in `structuredContent` for programs. The text keeps every ID and
position that the next call needs.

A question mark means optional. Text is limited to about 20,000 characters in one result. A
section that was cut says so, and can be continued with `start`.

`search_safety_communications` from the plan does not exist, because no FDA safety
communications are stored. We only offer tools that work.

`find_otc_options` uses the same rules as the website. For an emergency, a crisis, a child or a
pregnancy it returns no products, and `guidance` says what to tell the person. The assistant decides
whether to follow it.

`find_nearby_stores` takes a ZIP code because an assistant does not know where a person is, and a ZIP
code says less than an exact location. Distances start from the middle of the stores in that ZIP
code. If it has none, they start from the wider area with the same first three digits.

## Example

```json
{
  "name": "verify_citation",
  "arguments": {
    "set_id": "6d6ee6f8-9650-ff4f-e053-2991aa0acf19",
    "version": 21,
    "quote": "Do not drink a lot of alcoholic drinks while taking metformin"
  }
}
```

```json
{
  "found": true,
  "source": {
    "source_id": "6d6ee6f8-9650-ff4f-e053-2991aa0acf19.21",
    "set_id": "6d6ee6f8-9650-ff4f-e053-2991aa0acf19",
    "version": 21,
    "is_current": true,
    "title": "Metformin",
    "manufacturer": "Granules Pharmaceuticals Inc.",
    "effective_date": "2026-12-10",
    "retrieved_at": "2026-12-21T17:12:24.597393Z",
    "source_url": "https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=6d6ee6f8-9650-ff4f-e053-2991aa0acf19&version=21",
    "content_hash": "1d0f5b081648e3daa0f5952983b0eb8f27936e5e3a0b98f8d1f43247de02e72f"
  },
  "locations": [
    {
      "section_position": 40,
      "section_title": "SPL PATIENT PACKAGE INSERT",
      "start_offset": 9018,
      "end_offset": 9079,
      "text": "Do not drink a lot of alcoholic drinks while taking metformin"
    }
  ]
}
```

For a quote that is not there, `found` is false and `locations` is empty. That is a result, not
an error.

## Resources

Documents that a person can attach to a conversation, as JSON.

| Address | Content |
|---|---|
| `rxassist://medications/{rxcui}` | A medication and its labels |
| `rxassist://labels/{set_id}` | Outline of the current label |
| `rxassist://labels/{set_id}/sections/{position}` | A section of the current label |
| `rxassist://labels/{set_id}/versions/{version}` | Outline of one version |
| `rxassist://sources/{set_id}.{version}` | Where a version came from |

## Prompts

Tasks that a person can start: `summarize_drug_label`, `compare_medication_documentation`,
`explain_label_changes`, `review_safety_warnings`, `find_supporting_evidence` and
`find_options_for_a_symptom`. Each one asks
for exact quotes that were checked with `verify_citation`.
