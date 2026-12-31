# Generated figure prompt schema

Write one self-contained request for each figure. Keep exact scientific content separate from style instructions.

## Required files

Keep `figure_brief.md`, [content_ledger.json](content-provenance.md), `ordered_inputs.json` and `prompt_vN.txt` together for image generation. For a prompt-only review keep the ledger, its local sources and the prompt. Describe attachments only if they will actually be used.

## Compose the request

Use the shortest wording that still rules out a plausible wrong reading. Preserve the approved aesthetic, focal subject and attachment roles on revisions. Omit unused lines from this template. Adapt the language to the task. Distinguish text to display from instructions to draw.

```text
Show [subject and main relationship] for [reader and format].
Across [views], keep [invariants and matching cues]. Allow [changes] under [condition].
Connect [source] → [required intermediate] → [destination] when [condition]. Otherwise [outcome]. Exclude [specific misleading shortcut].
Display [exact labels, defining expression, conditions, units or legend] with [the object they describe].
Use [approved visual direction and actual attachment roles]. Choose the clearest composition.
```

## Adapt to the science

- **Repeated objects.** Specify which views show the same set, a subset or a detail. Give a compact correspondence rule and distinguish identity from changing state. Include counts when meaningful and any permitted additions, losses, splits or merges. For a schematic, choose a small traceable set if needed. Choose markers freely unless specified, then reuse them consistently. Define the shared key once. Keep identity cues distinct from changing values or emphasis.
- **Mechanisms and workflows.** For a directed interaction give the sender, receiver and any weight's index convention from the source. Distinguish within-state interaction from progression across states. Attach a defining formula to its variables with the correct signs, indices and domain. Name each decision, optional route, failure outcome, return target or supervision target that affects interpretation. Specify the required stops along a path. Exclude only plausible false routes.
- **Classification and comparison.** Replace the path line with parent, eligible members, overlap or exclusion and comparison basis. Distinguish membership from sequence.
- **Charts and maps.** Specify the value-to-mark or feature-to-layer mapping. Keep necessary units, denominators, scales, extents, registration and legend meanings. State which dimension varies. Distinguish missing data from absence. Use verified geometry for measured positions.

## Before review

1. Reconstruct the path or comparison from the request alone and check each [ledger span](content-provenance.md) against the source. Preserve who or what the condition applies to. A check on each item need not gate the whole batch. Keep optional changes optional.
2. Cut repeated explanations where a formula, arrow or legend already carries the distinction. Keep size, language, legibility and approved style. Drop instructions fixing positions, columns, shapes, colors or routing unless they carry meaning or the user requested them. Leave the remaining composition to the model.

## Reference roles

Use explicit role labels in the prompt and input manifest.

- `structure` guides panel arrangement or how to show relationships verified for this task
- `style` controls palette, line weight, spacing, and typography
- `asset` supplies a task-specific object, plot component, sample or local validation rule
- `content` supplies exact wording or formulas
- put prohibited transfers in each item’s `exclude` field. Do not attach rejected files

Keep excerpts, long derivations, local IDs, audit questions and repair plans outside the prompt. Revalidate any reused instruction against the current evidence. State when a reference image affects style only.
