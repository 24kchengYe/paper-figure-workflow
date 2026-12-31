# Generated figure prompt schema

Write one self-contained request for each figure. Keep exact scientific content separate from style instructions.

## Required files

Keep `figure_brief.md`, [content_ledger.json](content-provenance.md), `ordered_inputs.json` and `prompt_vN.txt` together for image generation. For a prompt-only review keep the ledger, its local sources and the prompt. Describe attachments only if they will actually be used.

## Compose the request

Write for the image model. Keep evidence excerpts, long derivations, audit questions and local tracking metadata in the working files. A detailed brief can yield a short prompt. Preserve the approved aesthetic language and reference roles during revisions. State the main visual focus, exact expressions and reader-critical relationships. Allow the model to choose among valid layouts.

## Checklist for the author

1. **Purpose**
   - exact title when required
   - one-sentence message
   - intended reader

2. **Canvas and style**
   - aspect ratio and target dimensions
   - background and margin rule
   - palette and line treatment
   - typography and language
   - exclude only distracting or prohibited decoration. Keep useful reference icons available

3. **Structure by figure family**
   - use only applicable fields. For classification specify grouping and levels. For plots specify value-to-mark mapping, units, denominators, scales and annotation coordinates. For maps specify extent, alignment, layers and legend. For processes include
   - specify order only where it matters to the reader
   - give short node labels and make each critical endpoint unambiguous
   - reserve geometry for relationships that depend on it. A bypass must avoid the write operation. It may run on either side
   - parallel, selected, frozen, optional, and evaluation-only regions

4. **Exact content**
   - formulas, units, symbols, counts, and capitalization
   - include the concise prompt span of each required item. Keep the exact symbols and conditions intact
   - specify visible text, geometric constraints and facts to omit separately
   - check signs, indices, scope, units, denominators, failure paths and optional branches as appropriate
   - keep provenance, derivations used only for verification and local IDs in the ledger

5. **Negative constraints**
   - unsupported paths
   - invented numbers or claims
   - duplicated nodes
   - clipping, watermark, shadow, gradient, and stray text

6. **Post-processing**
   - which elements need verification or a separate optional precision repair
   - keep filenames and operational checks in the local record

## Reference roles

Use explicit role labels in the prompt and input manifest.

- `structure` controls topology or panel arrangement
- `style` controls palette, line weight, spacing, and typography
- `asset` supplies a task-specific object, plot component, sample or local validation rule
- `content` supplies exact wording or formulas
- put prohibited transfers in each item’s `exclude` field. Do not attach rejected files

## Prompt hygiene

Use short labels and explicit endpoints. Do not hide a topology correction inside a style adjective. Do not paste a historical prompt unless every node and edge has been revalidated against the new source. State when a reference image affects style only.
