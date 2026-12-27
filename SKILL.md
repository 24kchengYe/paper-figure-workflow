---
name: paper-figure-workflow
description: Default scientific figure-generation skill for paper diagrams, method and framework figures, workflow diagrams, conceptual research illustrations, and publication-ready scientific visuals. Use this skill first for scientific or paper-related image requests. It builds a domain figure corpus, task-specific asset board, ordered reference inputs, detailed prompt, generated or deterministic render, and traceable visual audit. Also use the API routing section for image requests that mention multiple personal API profiles or ai-api-gateway, including 生图时尝试多个已授权个人 API. For ordinary images use only that section and the requested image workflow.
metadata:
  short-description: Default scientific figure generation, audit, and editable-source workflow
---

# Paper figure workflow

Use this skill when a research idea needs to become a trustworthy technical figure. The core pipeline is

**source evidence ledger → domain figure corpus → task-specific asset board → ordered reference inputs → detailed prompt → generated figure → visual audit → targeted repair if needed → approved main figure**

A single text prompt is not a complete run. The reference packet and asset roles are part of the figure specification.

## API route selection

For an authorized personal API request, read [the gateway guide](references/gateway-call.md) first. Check all eligible named profiles even if the generic `OPENAI_API_KEY` is empty. Never ask for pasted keys. For a single named provider, respect that scope.

```powershell
python scripts/figure_routes.py --profiles personal personal2 personal3 --model gpt-image-2.6-sunburst --model gpt-5.4
```

Check the requested operation and data permissions, then prefer higher known API credit among compatible routes. Rank ties and unknowns by recent health, cost and latency. A catalog listing cannot establish remaining funds or edit support. Use `scripts/generate_figure.py` for a frozen request. It checks catalogs by default. Add `--execute` only for authorized inference. Try the next eligible profile on a clear route-specific rejection and stop after one success. Pause on ambiguous execution or policy errors. Log only sanitized outcomes. Keep the VLM judge profile fixed within each audit batch.

## Workflow overview

![Domain-directed scientific figure generation workflow](references/workflow-overview-generic-generated-v6.png)

The overview figure is itself produced with this workflow. Its layout and visual rhythm follow the supplied airy workflow reference, and its final visual overview uses a generated image with a cleaned generic asset board. Its nodes use generic scientific-figure objects such as corpus, figure, assets, prompt, draft, repair, audit, and deliverables. Domain-specific papers remain reference material and are not copied into the generic overview. The formula chips define the task brief, corpus and asset mapping, draft generation, and audit repair loop. The arrows follow an explicit contract with three stage-to-stage arrows, one local audit feedback arrow, and an independent-deliverables output rail. Use the generated overview as the default skill image. Keep the editable SVG/HTML source only as a backup for exact text, formula, and arrow typesetting. Do not use the manual redraw as the default overview. The image is a visual overview. Use the text stages below as the executable specification.

## Operating principles

- Treat the paper or method description as the source of facts. Treat reference figures as evidence about visual grammar, not as a source for new claims.
- Separate research meaning, figure structure, visual style, and rendering implementation.
- Keep proposed, implemented, illustrative, and measured elements distinguishable.
- Verify exact text, equations, counts and connections against the ledger. Keep any editable companion separate.
- Do not mechanically reuse a prior example's number of panels, branches, matrix shape, or labels. Reuse only the abstraction that remains true for the new material.
- Never invent a result, metric, arrow, feedback loop, data value, or citation to make a composition look complete.
- Do not paste API keys from chat into commands or files. Use protected local configuration and record only the selected route and sanitized status.

## Inputs and first pass

Accept any combination of the following

- a paper PDF, title, DOI, arXiv identifier, or local paper folder
- a method section, research note, or user-provided draft
- an existing figure that needs correction or reconstruction
- target venue, page size, language, output format, and editable-source requirements
- reference figures or a visual style request

Read the source before choosing a diagram type. Extract the research question, actors, objects, states, inputs, outputs, comparisons, feedback loops, exceptions, and quantities that must remain exact. Record where each non-obvious item came from.

## Stage 1. Build a domain figure corpus

When the task is a new method figure or the user expects a style close to a research subfield, build a corpus before writing the final prompt.

1. Gather relevant local PDFs first. Add public papers only when the user authorizes external retrieval or the local collection is insufficient.
2. Index pages containing Figure, Fig., or equivalent caption markers. Keep paper id, version, PDF page, figure label, source path, and a short caption snippet.
3. Resolve the highest-fidelity figure source before rendering. Use this order
   - the paper's original figure file from the arXiv source bundle, repository, or author supplement
   - the embedded figure object extracted from the PDF without rasterizing the surrounding page
   - a verified tight crop from a rendered PDF page
   - a full-page render only as an index and audit artifact
   Record which level was used and keep the source checksum when possible.
4. Render candidate pages and create a contact sheet for human screening. A full page is an index artifact. Never pass an entire page to the image model as a figure reference when an original figure, embedded extraction, or tight crop is available.
5. If extraction is unavailable, crop the actual figure region with its visible edges and panel boundaries. Preserve the original page alongside the extracted image or crop so it can be checked against its caption and neighboring text.
5. Classify each candidate by structural role. Useful classes include method pipeline, parallel comparison, trajectory or state transition, rubric or checklist, reward matrix, evidence chain, scorecard, icon sheet, and typography or color reference.
6. Shortlist a small, diverse packet. Use structure references for topology, style references for visual grammar, and asset references for reusable objects. Record what each item contributes and what must be excluded.

A good packet usually contains three to eight structural references and four to twelve task-relevant assets. It should be large enough to anchor the design and small enough that each input has a clear role.

Use [references/figure-corpus.md](references/figure-corpus.md) for the manifest and screening rules. The helper [scripts/build_figure_corpus.py](scripts/build_figure_corpus.py) can index local PDFs, render candidate pages, and build a contact sheet without deleting source files. Run [scripts/extract_figure_assets.py](scripts/extract_figure_assets.py) before cropping so original source files and PDF-embedded image objects are inventoried first.

## Stage 2. Make a task-specific asset board

Do not ask the image model to invent every icon in the final figure. Build a compact reusable board for the current task.

- collect generic objects such as corpus, paper, figure, asset board, prompt, draft, code, audit, checklist, manifest, and deliverable symbols. Add domain-specific objects only when the target figure requires them
- use one visual language for repeated objects across panels
- keep whole-cell references and tight crops distinct
- mark each asset as `structure`, `style`, `icon`, `content`, or `do-not-copy`
- write one line for every asset with its id, source, intended role, borrowed property, excluded property, and input order
- generate a generic asset board when the domain lacks suitable assets, then crop the board into task inputs
- clean generated boards before reuse. Remove low-alpha halos, repair boundary clipping, tight-crop each primitive, preserve transparent padding, and write a manifest with hashes. Use [scripts/clean_generated_asset_board.py](scripts/clean_generated_asset_board.py) when its grid assumptions match the board.
- use code or typesetting for exact formulas, arrows, numbers, and labels

The asset board is a reusable intermediate artifact. It is separate from the final figure and should not contain unsupported claims.

## Stage 3. Plan the figure

Create a compact figure brief before rendering. It should contain

- one-sentence message
- intended reader and delivery size
- reading direction
- main objects and their roles
- every arrow with its origin, action, and destination
- conditions that are parallel, selected, frozen, optional, or evaluated independently
- labels and formulas that must be exact
- elements that are forbidden because they imply an unsupported relationship
- the proposed source format and final export format

Choose the smallest diagram family that answers the reader's question. Common choices include a method pipeline, parallel comparison, controlled evaluation, mechanism diagram, state transition, matrix, or scorecard. Split a crowded figure into panels only when each panel has a clear job.

Read [references/wireframe-template.md](references/wireframe-template.md) before choosing a diagram family. A brief is incomplete until the parallel alternatives and forbidden serial connections are explicit.

## Stage 3A. Lock exact content to source evidence

Before writing the final prompt, build a source-locked content ledger for every formula, number, unit, dataset name, count, title, and claim that must be exact. Record the verbatim transcription, normalized display form, source path, source locator, source checksum, and verification status. Read [references/content-provenance.md](references/content-provenance.md) for the ledger fields.

Do not infer a formula, value, metric, or causal claim from a reference image. A reference image supplies visual grammar and object vocabulary. It does not supply scientific content for the new figure. Mark unresolved items as `needs_review` or `missing`, leave them out, show a placeholder, or request the source. Link each exact item in the figure brief and prompt to its ledger id.

## Stage 4. Write the ordered prompt package

Create three linked files

1. `figure_brief.md` for claims, topology, exact content, and forbidden paths
2. `ordered_inputs.json` for every reference and asset in the exact order sent to the image tool
3. `prompt_vN.txt` for the self-contained generation request

For every input in `ordered_inputs.json`, record

- `order`
- `id`
- `path`
- `role`
- `borrow`
- `exclude`
- `sha256`

The prompt must include

- exact title and language
- canvas ratio, background, palette, line treatment, and typography
- panel layout and reading order
- node labels and arrow directions
- exact formulas and symbols
- the role of every supplied reference and asset
- prohibited paths, invented metrics, decorative text, shadows, gradients, watermarks, and clipping
- the editable or post-processing step that will correct generated text if needed

Split the prompt into semantic, topology, visual, exact-content, negative-constraint, and post-processing sections. Coordinates, endpoint rules, relative sizes, line widths, and layer order should be explicit for difficult diagrams.

Keep the prompt tied to the figure brief. Do not paste a historical request as a default.

## Stage 5. Choose a renderer and route

Use a hybrid route by default for scientific method diagrams

- use the image generation tool for the visual draft, overall composition, style exploration, and rough icon language
- keep the generated, audited composition as the default final main figure unless the user explicitly requests an editable or deterministic deliverable
- use HTML/CSS, SVG, Mermaid, LaTeX, or Python as a separate exact-source or repair artifact when exact text, formulas, arrows, matrices, axes, or geometry require it
- preserve the generated composition when making an exact-source companion. Do not silently replace the main figure with a manually rearranged layout

## Stage 5A. Optional deterministic exact-source pass

Create an editable SVG/HTML/Python source only when the task needs exact typography, formulas, arrowheads, axes, or later editing. Replace exact labels, formulas, numbers, units, titles, and arrows from the content ledger. Keep the generated main figure and the exact-source render as separate named artifacts. The exact-source render is a companion or local repair candidate. It becomes the delivered main figure only when the user asks for editable output or approves deterministic replacement. Read [references/exact-rendering.md](references/exact-rendering.md) for the pass and stop rule.

If a topology or text defect survives two generated drafts, move that element into the deterministic source instead of adding more prompt wording. Do not re-layout the whole figure solely to make it editable. Source evidence still controls scientific validity.

## Stage 6. Visual audit and revision

Inspect the actual rendered image at its delivery size. A text-only review is insufficient. First describe what a reader would infer from the image without consulting the prompt. Then compare that reading with the figure brief and source evidence.

Check these failure classes

- topology and arrow direction
- unintended sequential reading between parallel alternatives
- a selector or update shown outside its allowed branch
- leakage of hidden or post-hoc information into a blind stage
- formulas, units, symbols, and label spelling against the source-locked content ledger
- whether the style matches the selected reference packet rather than a generic template
- panel alignment, whitespace, contrast, and legibility
- crop, clipping, duplicate nodes, stray lines, and unsupported visual claims

For each defect, record location, actual reading, required reading, minimal repair, and whether the repair changes the prompt, source, asset, or layout. If the same topology error survives two generated drafts, move that relationship into a deterministic editable source instead of relying on more prompt wording.

Stop when the figure brief passes at the target size and every remaining uncertainty is clearly marked. Do not claim pixel identity with a reference image or scientific validation from visual polish.



Use [references/audit-checklist.md](references/audit-checklist.md) as a bench-aligned scorecard. Record content fidelity, topology, communication effectiveness, visual design, delivery correctness, and the task-family checks separately. For method figures, report label coverage and edge precision/recall/F1. For statistical charts, report code execution, chart structure, data semantics, and rendering checks. If a VLM or human judge is used, preserve the prompt, score range, judge version, reference inputs, randomized pair order, and agreement or correlation evidence. Never hide a hard content or topology failure inside one averaged score.

## Deliverables and record

Return the items that the user asked for and keep the following when this is a research or handoff task

- domain corpus manifest and screened reference shortlist
- task-specific asset board and asset manifest
- figure brief and claim-to-evidence map
- ordered input list with roles and hashes
- versioned prompt or source file
- reviewed generated main figure, with an optional exact-source companion for targeted repairs or requested edits
- source-locked content ledger and render manifest for any separately rendered files
- visual audit with pass, defect, and repair entries
- a short handoff note describing assumptions, unresolved items, route selection, and how to rerun the workflow

Store the record next to the figure when possible. Include tool and model names, timestamps, source paths, output paths, and whether the image was visually inspected. Do not delete earlier drafts or source material without explicit user confirmation.

## Supporting references

Read [references/figure-corpus.md](references/figure-corpus.md) for corpus construction and screening. Read [references/wireframe-template.md](references/wireframe-template.md) before choosing a layout. Read [references/prompt-schema.md](references/prompt-schema.md) when composing a generated-image request. Read [references/audit-checklist.md](references/audit-checklist.md) when reviewing a rendered figure. Read [references/workflow-record.md](references/workflow-record.md) when a repeatable handoff or experiment record is needed. Read [references/content-provenance.md](references/content-provenance.md) for exact-content extraction and [references/exact-rendering.md](references/exact-rendering.md) for optional precision repairs.

## Public-benchmark audit runner

Separate generation inputs from scoring references. In a benchmark that withholds the target, exclude the exact target and its derivatives from all generation inputs. Record any reference-assisted condition and any local substitute explicitly. Before freezing required edges, verify that the source actually describes a flow, hierarchy, comparison or other selected structure. A domain icon must never dictate the figure type.

For a visual comparison, show the actual official picture and each unmodified output side by side by task ID. Include local scoring proxies as a distinct panel. Attach scores only to their original comparisons. Recover blind winners from the displayed order and file hashes. Record judge disagreements separately from visual defects.

For benchmark-aligned audits, use `scripts/vlm_judge_runner_v2.py` with a frozen JSONL manifest and preserve the raw output JSONL. Use `scripts/summarize_vlm_jsonl.py` to keep FigureBench's 0–10 rubric separate from MatPlotBench's 0–100 score. The runner randomizes blind A/B order and records the seed and mapping without writing keys or image base64. See `references/VLM_JUDGE_RUNNER.md`.
