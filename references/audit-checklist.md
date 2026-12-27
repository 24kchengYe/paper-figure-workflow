# Visual audit checklist

Inspect the rendered image at the target delivery size and record evidence for each check.

## Semantic checks

- The title matches the brief.
- The main question can be answered from the image alone.
- Every input, output, state, and comparison has the intended role.
- Parallel alternatives do not read as sequential stages.
- Selectors, updates, and optional paths stay inside their allowed branch.
- Hidden, post-hoc, or evaluation-only information does not leak into an earlier stage.
- No metric, result, citation, or causal claim was added without evidence.

## Geometry and typography checks

- Arrowheads point to the intended endpoint.
- No edge crosses a node or silently terminates in whitespace.
- Labels, formulas, units, and symbols are legible at target size.
- Panels align and have consistent spacing.
- White space separates unrelated regions.
- No text, icon, line, or border is clipped.
- Color has a semantic role and remains readable in grayscale when required.

## Process checks

- The source file and prompt correspond to the rendered version.
- The ordered input list and asset hashes are recorded.
- The output was visually inspected rather than inferred from source text.
- Earlier drafts remain available.
- Unresolved facts and assumptions are visible in the handoff note.

## Defect record

For every failed check record the location, what a reader would infer, what the source requires, the smallest repair, and whether the next version changed the prompt, asset, source, or layout.
