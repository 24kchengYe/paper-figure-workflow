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

3. **Topology**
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
   - which elements will be replaced or checked in the editable source
   - output filenames and formats

## Reference roles

Use explicit role labels in the prompt and input manifest.

- `structure` controls topology or panel arrangement
- `style` controls palette, line weight, spacing, and typography
- `asset` supplies a reusable icon, card, or diagram object
- `content` supplies exact wording or formulas
- `do-not-copy` marks a visual or semantic feature that must remain excluded

## Prompt hygiene

Use short labels and explicit endpoints. Do not hide a topology correction inside a style adjective. Do not paste a historical prompt unless every node and edge has been revalidated against the new source. State when a reference image affects style only.

