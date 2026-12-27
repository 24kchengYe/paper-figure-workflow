# Source-locked content extraction

Use this reference whenever a figure contains formulas, numerical values, named datasets, counts, units, or claims that must be exact.

## Required ledger

Create `content_ledger.json` or an equivalent table with one row per exact item. Record `item_id`, `item_type`, `verbatim_text`, `normalized_text`, `source_path`, `source_locator`, `source_sha256`, and `status`.

- `verified` means the item was transcribed from the source and checked against the source a second time.
- `needs_review` means the source is ambiguous, incomplete, or the OCR/transcription is uncertain.
- `missing` means the source does not provide the item.

Keep formulas in their source notation before any display normalization. Keep units and decimal precision. For labels, distinguish a required label from a stylistic paraphrase.

## Hard boundary

Never infer a formula, number, metric, dataset, or causal claim from a reference image's visual appearance. Reference figures can supply visual grammar and object vocabulary. They cannot supply new scientific content. If an exact item is `needs_review` or `missing`, use a visible placeholder, leave it out, or ask for the source. Do not silently complete it.

The figure brief and prompt should link every exact item to its ledger id. The visual audit should report unresolved items separately from rendering defects.
