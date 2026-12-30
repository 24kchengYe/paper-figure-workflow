---
name: paper-figure-workflow
description: Default skill for scientific figure generation, paper diagrams, framework and method figures, statistical and spatial illustrations, and research figure revisions. Use for 科研绘图、论文配图、方法图、框架图、统计图生图 and requests to draw via personal image APIs. For ordinary tasks, search by field first. Register eligible additions, then repeat the search from a new process and verify the approved shared copies. Use only the frozen allowlist for benchmarks. Confirm the direction, then the real inputs. Submit the main figure to the authorized image API only after both decisions. Skip generation for advice, prompt-only work and audits.
metadata:
  short-description: Search shared materials, fill gaps, confirm twice, then generate via API
---

# Paper figure workflow

**普通任务先查本机共享库，向用户确认已有材料和补充方向。只补缺口，再确认实物与提示词，最后通过已授权的图像 API 生成主图。评测任务只查本次冻结白名单。** Codex coordinates retrieval, prompting, checks and delivery. Do not use built-in image generation, hand drawing, a local render or an unreviewed SDK call as a shortcut. Use the [image API runner](scripts/generate_figure.py) for the main image. Only separately authorized standalone assets may be prepared by API between the two reviews. If the API is unavailable, report the blocker and preserve the prepared files.

For questions, reviews, gathering sources or writing prompts only, deliver the requested part. Do not launch generation or ask for unrelated approvals. Honor an explicit request for data plotting code, a particular renderer or an exact existing artifact. For a generated research figure the following process applies even if the user provides a detailed prompt, a favorite reference or a previous output.

## Workflow overview

![Generated workflow overview](references/workflow-overview-generic-generated-v6.png)

The approved generated overview illustrates the creative process. The two user reviews and API requirements above govern execution. Keep the SVG/HTML overview as a precision backup.

## 0 · Select the retrieval scope

Follow [shared-library.md](references/shared-library.md) before planning. For benchmarks use only the protocol’s frozen reference allowlist and generator inputs. Skip every local or shared catalogue, including Zotero.

For ordinary work run [figure_library.py](scripts/figure_library.py) `status`. When `local` is present, search the same index as `library.html` first. Run `search --kind field --limit 100`, then `search --field "<primary field>"` for whole figures, `--kind paper` for sources and `--kind asset` for components. Use `--family` for figure type. Inspect the cited page and caption. Use `--state candidate` or `--state example` only to inspect gaps. Use `--state offline` for locally matched source pages. Search the local Zotero snapshot for additional leads if needed. Keep private results, paths, records, attachments and extracted files on this machine. Never pass a local result to an external model.

Use `search --approved-only --kind figure --field "<primary field>" --save "<job>/search.json"` for the separate shared receipt. Search approved assets separately. Only a verified shared copy with the same SHA-256 can be reused from the local results. Record gaps and collect missing material after direction approval. If the device has no field index, use the shared catalogue without `--field`. Resolve a missing configured library before starting another.

## 1 · Confirm the direction and gaps

Read the supplied task and sources. Identify what the reader should learn and what must stay exact. Use the [family prompts](references/figure-family-prompts.md) to **propose** an appropriate family for each panel. Do not let familiar icons turn a taxonomy into a process or a comparison into a sequence. At this point use metadata only. Wait before screening, acquiring or creating materials.

- Prepare [direction.json](references/direction-template.json) in the task folder. Bind the lookup and describe coverage and gaps. State the message, evidence or data, proposed figure family, search strategy, asset plan, what would be enough, and intended API scope. If the API scope is still open, propose it in plain language and finalize the direction file after the user responds. Offer alternatives only if they change the interpretation or preparation. Leave room for other directions.
- Follow [the two review steps](references/preparation.md). Present a short recommendation and ask the user to confirm or revise. **Wait for a real answer.** A request to draw, elapsed time, a prior unrelated example, a model listing and a script ID do not count as confirmation.
- Apply revisions to the proposed direction. After confirmation, record that decision against its direction ID. Reuse an actual approval for the same direction within the authorized scope. Do not assume it extends to a new topic.

## 2 · Reuse, fill gaps and screen references and assets

Use the approved direction and the applicable [retrieval and asset prompts](references/figure-family-prompts.md). Reuse verified material first. Collect only missing items. Register reviewed, shareable additions in the same library with source and hash. Assign exactly one `collection` to each file by provenance. Paper figures inherit the paper’s collection. Give each collection one concrete name. Assign separately sourced examples to their subject, regardless of whether a PDF is present. Only reusable components belong in the asset library. Preserve Zotero's own folder structure in its read-only view. Record what each example illustrates. Reserve “legend” for a chart’s key. Preserve the existing collection when adding provenance for a known hash. Keep disciplines and methods in search tags and figure type in `family`. Do not create parent or child collections. Record the selected IDs and verified paths in the task packet. On a domain_v5 catalogue use [the intake schema](references/shared-library.md#3-只新增值得复用的文件) and run `python scripts/figure_library.py add --manifest "<batch>/approved.json"`. Each record needs one primary field. Require a page, number, caption and a verified paper for whole figures, a role and figure type for assets. In a fresh process repeat the original field and keyword queries. Match the SHA-256 in the shared result, verify the live catalogue after refresh and save a new receipt. If interrupted after commit, run `resume` before rechecking. Older installations without a v5 field index require separate field integration. Keep task-only data local. Track candidates, exclusions and gaps. Stop when the required relationships, encodings and tricky details are covered. Count meaningful alternatives, not copies. There is no fixed quota.

**Reference library.** Search local resources first. Use external research when needed and permitted. Prefer original figure files, then complete embedded objects, then verified tight crops. Use whole pages only for screening. Open each selected figure and check it against its caption. Log source, version, figure or panel, extraction level, what to borrow and what to exclude. A keyword hit is a lead. Read [figure-corpus.md](references/figure-corpus.md) for the [indexer](scripts/build_figure_corpus.py), [source recovery](scripts/extract_figure_assets.py) and [provisional tags](scripts/classify_figure_corpus.py).

**Asset library.** Derive reusable components from this task. Create an [asset manifest](scripts/create_asset_manifest.py) and add semantic roles. Keep the library separate from the selected inputs. When suitable, isolate transparent icons, inspect halos, clipping and padding, and use the [board cleaner](scripts/clean_generated_asset_board.py) only on a compatible grid. A board of unrelated icons adds no coverage. When generating missing components through an API, agree their scope and cost in the first step. Show the resulting assets before main generation. Never use a draft of the main figure as an asset to skip review.

| Family | References to look for | Assets to prepare and check |
|---|---|---|
| Method or mechanism | matching branches, dependencies or feedback | task-specific objects, arrow endpoints, formulas |
| Taxonomy or comparison | grouping, nesting or aligned contrasts | level labels, connectors, category definitions |
| Quantitative | same comparison, statistical encoding, scale and layout | axis specimens, marks, interval conventions, legends, annotation anchors, reusable code |
| Map or remote sensing | matched spatial units, layout and temporal comparison | verified layers, masks, extents, common legend and alignment checks |
| Mixed | panel-specific references plus cross-panel arrangement | stable IDs, shared units, labels and cross-panel links |

**Evidence stays separate.** Derive claims, values, units, distributions, geometry and causal relationships from task sources. For real data, verify plotted positions, labels and units against the data or reproducible plotting code. Never pass a visually plausible approximation off as a measured plot. For measured plots and maps, derive the data layer from verified code or source geometry at the outset. Use the API for composition. Check the final data layer against that source before delivery. Flag unverifiable images as illustrative and keep them out of measured results. Explain any proposed switch to a separate code render and get the user’s choice before substituting it.

## 3 · Prepare the real inputs and confirm them

- Write `figure_brief.md` using the [wireframe template](references/wireframe-template.md) and [source ledger](references/content-provenance.md). Include evidence locations, the message, reader, delivery size, exact labels, calculations, required and forbidden relationships, uncertainties and validation criteria.
- Create [ordered_inputs.json](references/ordered-inputs-template.json) and a self-contained `prompt_vN.txt` using [prompt-schema.md](references/prompt-schema.md). Name each real attachment in order and limit its influence. Keep restricted data and local checks out of uploads. A local-only asset must actually inform the prompt or a check.
- Use [prepare_figure.py](scripts/prepare_figure.py) to build the **second review**. Show the actual shortlist and asset previews with provenance, roles, gaps, exclusions, planned uploads, prompt link and API scope. Explain why these are sufficient. Give the user room to replace, add or remove material. **Wait for confirmation of this selection before submitting any main-image request.**
- Never treat the first decision as the second. If the direction changes, revisit the affected steps. If just the actual selection or prompt changes, refresh only the second review. A confirmed series can use one direction and one review that identifies the complete batch and cost scope. Honor explicit instructions changing which decisions the user delegates. Preparation still applies.

## 4 · Generate via API

Read [gateway-call.md](references/gateway-call.md) and follow [the checked commands](references/preparation.md). Use the approved image model, endpoints and operation. Check all authorized personal profiles when fallback is allowed. A missing generic key does not imply that named profiles are unavailable. Prefer compatible routes with higher known API credit. Never use credentials from chat. Avoid logging keys, raw environment values, endpoints and image payloads.

When resuming in another session, find the actual decisions and their scope in the conversation or [workflow record](references/workflow-record.md). Confirm only missing decisions. IDs bind versions and cannot show that the user agreed. The runner checks direction, packet and current file bytes. Use the reviewed packet, approved review ID and `--execute` only after the second decision and within authorization. Advance only after definite route-level rejection. Stop at first success, uncertain execution or policy failure. Preserve receipts and reconcile ambiguity before any resubmission. No silent tool or model changes.

## 5 · Read, audit and deliver

Open the actual image at delivery size. First describe what it communicates without relying on the prompt. Compare with evidence. Check counts, labels, units, formulas, axes, paths, panel alignment, independent alternatives, contrast and cropping. Use the [audit checklist](references/audit-checklist.md). Separate correctness, completeness, clarity and visual preference. Reject substantive errors before selecting by appearance. Record the location, reading, requirement, smallest repair and outcome.

The reviewed API image is the default main figure. Keep [precision SVG/HTML or code](references/exact-rendering.md) separate for local repair or requested editing. Preserve the composition. If a defect survives two attempts, isolate that element for correction and recheck the result. Never replace the main image with a manual redraw by default.

Deliver the requested figure, preview, caption and unresolved items. Retain the [workflow record](references/workflow-record.md), decisions, prompt, reference and asset manifests, input hashes, model and operation, audit and versioned outputs. Keep earlier files.

## Benchmark audits

Use benchmark scope from the start. Never fall back to shared search, unrestricted browsing or previous runs. Follow the actual protocol. Reserve held-out targets, derivatives and answer-bearing substitutes for scoring. Identify any intentionally reference-assisted run. Preserve repeated attempts, per-task scores, random order and judge settings. Show unmodified original and drafts side by side and label any local scoring proxy separately. Use [the VLM runner guide](references/VLM_JUDGE_RUNNER.md) and keep a fixed judge profile per batch. Keep FigureBench and MatPlotBench on separate scales.
