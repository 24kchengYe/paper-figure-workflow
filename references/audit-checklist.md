# Bench-aligned visual audit checklist

Inspect the rendered image at the target delivery size and record evidence for every check. Keep scores from different task families separate. A method diagram, a statistical chart, and a chart-to-code task do not share one automatic metric.

## Audit record header

Record these fields before judging

- `artifact_id`, `task_id`, benchmark family, and condition
- source-locked ledger path and checksum
- generated figure path and any optional companion path
- delivery size, file format, model or renderer, and prompt/source version
- judge type: deterministic check, VLM judge, human judge, or pairwise panel
- whether the output was inspected at target size

## First read at publication width

Hide the caption, prompt and version. State the main scientific question the image appears to answer. Identify the visual focus. Answer the ledger’s readback questions and point to specific marks, labels or paths. If the evidence exists only in the prompt or caption, mark it missing from the image. Trace every branch from its source, inspect mathematical signs at full size and recheck the smaller rendering. For revisions state what became harder to read or disappeared. Preserve the original comparison criteria.

## 1. Content fidelity

Before generation, read from the task to the [ledger](content-provenance.md) and from the ledger to the prompt. Check missing entries, incompatible statements and unsupported additions even when the local checker passes. For each rendered panel, use the same IDs and record correct, missing, wrong, unreadable or unverifiable. Identify whether the omission began in selection, writing or image generation. Keep visual preference separate.

Use the source ledger as the authority. Report both a numerator and denominator.

- required label coverage = exact required labels present / required labels
- formula and symbol accuracy = exact source-locked items correct / source-locked items shown
- number, unit, dataset, title, legend, and caption accuracy
- no invented metric, result, citation, dataset, formula, or causal claim
- missing source items are omitted, marked `missing` or `needs_review`, or requested from the user

For a generated draft, record unsupported-content flags even when the rest of the figure looks polished. For a deterministic render, verify the rendered text against the ledger after rasterization.

## 2. Topology and structural relations

List the required and forbidden relations before inspection. Use checks that match the task.

- **Across views.** Count the depicted objects in each view, separating insets and subsets. Match individual identities, then check each role and legend meaning. Equal totals cannot establish identity. Compare actual changes with allowed changes. Trace each addition, loss, split or merge to its condition and participants. Mark an ambiguous match as unverifiable.
- **Directed edges.** Read the tail, arrowhead and label together. Compare the sender and receiver to the source's index convention, including time or stage. Verify the target of any supervision, update or feedback. Check both missing and extra arrows.
- **Complete routes.** Follow each branch from entry through every required stop to its exit or return point. Test the condition both ways where applicable. Look for an extra route that bypasses a gate, joins independent alternatives, or turns optional or evaluation-only work into a required stage. A correct main path can coexist with a false shortcut.
- **Other relations.** For hierarchies, verify parentage, eligible subsets and overlaps. For comparisons, check shared scales, keys and scope. On spatial figures compare registered features, extent and missing coverage with the source geometry.

Record node coverage, edge precision/recall/F1 and path checks where applicable. For figures without graph edges mark edge checks `not_applicable`. Use Section 6 for charts. Follow the frozen protocol for scored benchmarks and keep any additional observations separate.

## 3. Communication effectiveness

Use the figure brief and a blind first reading.

- a reader can identify the main question without the prompt
- reading order is clear and matches the brief
- hierarchy, grouping, panel titles, and comparison framing are clear
- information density is manageable at delivery size
- the visual explanation does not rely on hidden prose

A human or VLM judge may rate this dimension on a fixed 1–5 scale. Keep the rubric text and judge version with the result.

## 4. Visual design

Judge the visual language independently of scientific correctness.

- aesthetic quality and visual expressiveness
- professional polish and consistency of repeated icons
- panel alignment, spacing, whitespace, contrast, and color semantics
- typography hierarchy and legibility at target size
- grayscale or accessibility check when required

Do not let visual polish compensate for a failed content or topology check. Report sub-scores before any average.

## 5. Delivery and optional precision rendering

- no text, formula, icon, edge, or border is clipped or overlapped
- any supplied SVG/HTML/LaTeX/Python source renders without errors at the requested size
- exact labels, formulas, arrows, axes, legends, and matrices survive rasterization
- any editable companion matches its own rendered version and remains separate from the default generated main image
- output hashes, render manifest, and source hashes are recorded
- earlier drafts and source inputs remain available

For code-based charts also record execution success, warnings, random seed, and whether the rendered chart reproduces the declared data and layout.

## 6. Task-family checks

### Method and framework figures

Record content fidelity, edge precision/recall/F1, reachability, communication, visual design, and delivery separately.

### Statistical charts

Record code execution, chart type, series or panel count, titles, axis labels and units, legend, scales, data semantics, random seed, and visual formatting. Compare the rendered chart with the ground-truth chart only after checking data correctness.

### Chart-to-code tasks

Record execution rate, code-level similarity where the benchmark defines it, and rendered-chart similarity. Keep low-level text/layout/type/color scores separate from high-level visual-judge scores.

## 7. Human and pairwise evaluation

When a public benchmark or project report uses a VLM judge, reproduce its protocol only when the judge, prompt, reference inputs, and score range are fixed. Add a human check for a sample of outputs.

- referenced scoring: provide the source text, reference figure, and candidate figure
- blind pairwise: randomize A/B order and include a tie option
- report per-dimension scores, overall average, win rate, tie rate, and judge version
- for human ratings, record annotator count, rubric, agreement statistic, and confidence interval when available
- run swapped-order or repeated judgments to detect position and judge instability

Do not report a single overall score when a hard content or topology failure remains hidden inside the average.

## Defect record

For every failed check record the dimension, location, actual reading, required reading, evidence source, smallest repair, and whether the next version changed the prompt, asset, deterministic source, or layout. Record the post-repair score again instead of replacing the original.
