# MCP tools

Nine tools, all read-only. Every result names the label and version it came from.

| Tool | Input | Returns |
|---|---|---|
| `search_medications` | `name`, `limit` up to 25 | Stored medications with the IDs of their labels |
| `resolve_medication` | `identifier`, `kind`: name, ndc or rxcui | Active ingredients, from RxNorm |
| `search_drug_documentation` | `question`, `set_id`?, `limit` up to 10 | Closest passages |
| `get_drug_label` | `set_id`, `version`? | Products, source and table of contents |
| `get_label_section` | `set_id`, `position`, `version`?, `start`? | Exact text, with subsections |
| `compare_drug_labels` | 2 to 4 `set_ids`, `topic` | The same part of each current label |
| `get_label_history` | `set_id` | Stored versions, newest first |
| `verify_citation` | `set_id`, `version`, `quote`, `position`? | Whether the quote is there, and where |
| `get_source_metadata` | `set_id`, `version`? | Address, manufacturer, dates and checksum |

A question mark means optional. Text is limited to about 20,000 characters in one result. A
section that was cut says so, and can be continued with `start`.

`search_safety_communications` from the plan does not exist, because no FDA safety
communications are stored. We only offer tools that work.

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
`explain_label_changes`, `review_safety_warnings` and `find_supporting_evidence`. Each one asks
for exact quotes that were checked with `verify_citation`.
