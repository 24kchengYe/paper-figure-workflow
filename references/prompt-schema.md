# Generated figure prompt schema

Write one self-contained request for each figure. Keep exact scientific content separate from style instructions.

## Required files

Keep `figure_brief.md`, `ordered_inputs.json`, and `prompt_vN.txt` together. The prompt is incomplete when the input order and roles are missing.

## Required sections

1. **Purpose**
   - exact title
   - one-sentence message
   - intended reader

2. **Canvas and style**
   - aspect ratio and target dimensions
   - background and margin rule
   - palette and line treatment
   - typography and language
   - forbidden decoration

3. **Structure by figure family**
   - use only applicable fields. For classification specify grouping and levels. For plots specify value-to-mark mapping, units, denominators, scales and annotation coordinates. For maps specify extent, alignment, layers and legend. For processes include
   - reading direction
   - panels and their order
   - each node label
   - each arrow written as `origin -> action -> destination`
   - parallel, selected, frozen, optional, and evaluation-only regions

4. **Exact content**
   - formulas, units, symbols, counts, and capitalization
   - text that must be typeset after generation

5. **Negative constraints**
   - unsupported paths
   - invented numbers or claims
   - duplicated nodes
   - clipping, watermark, shadow, gradient, and stray text

6. **Post-processing**
   - which elements need verification or a separate optional precision repair
   - output filenames and formats

## Reference roles

Use explicit role labels in the prompt and input manifest.

- `structure` controls topology or panel arrangement
- `style` controls palette, line weight, spacing, and typography
- `asset` supplies a task-specific object, plot component, sample or local validation rule
- `content` supplies exact wording or formulas
- put prohibited transfers in each item’s `exclude` field. Do not attach rejected files

## Prompt hygiene

Use short labels and explicit endpoints. Do not hide a topology correction inside a style adjective. Do not paste a historical prompt unless every node and edge has been revalidated against the new source. State when a reference image affects style only.
