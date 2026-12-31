---
name: paper-figure-workflow
description: Default skill for scientific figure generation, paper diagrams, framework and method figures, statistical and spatial illustrations, and research figure revisions. Use for 科研绘图、论文配图、方法图、框架图、统计图生图 and requests to draw via personal image APIs. For ordinary tasks read the live hierarchy, confirm placement and gaps together, then verify additions in a new process. Use only the frozen allowlist for benchmarks. Confirm the direction, then the real inputs. Submit the main figure to the authorized image API only after both decisions. Skip generation for advice, prompt-only work and audits.
metadata:
  short-description: Search shared materials, fill gaps, confirm twice, then generate via API
---

# Paper figure workflow

**普通任务先查领域目录和已有材料，第一次一起确认领域归属与补库方向。只补缺口，再确认实物与提示词，最后通过已授权的图像 API 生成主图。评测任务只查本次冻结白名单。** Codex coordinates retrieval, prompting, checks and delivery. Do not use built-in image generation, hand drawing, a local render or an unreviewed SDK call as a shortcut. Use the [image API runner](scripts/generate_figure.py) for the main image. Only separately authorized standalone assets may be prepared by API between the two reviews. If the API is unavailable, report the blocker and preserve the prepared files.

For questions, reviews, gathering sources or writing prompts only, deliver the requested part. Do not launch generation or ask for unrelated approvals. Honor an explicit request for data plotting code, a particular renderer or an exact existing artifact. For a generated research figure the following process applies even if the user provides a detailed prompt, a favorite reference or a previous output.

## Workflow overview

![Generated workflow overview](references/workflow-overview-generic-generated-v6.png)

The approved generated overview illustrates the creative process. The two user reviews and API requirements above govern execution. Keep the SVG/HTML overview as a precision backup.

## 0 · Select the retrieval scope

Follow [shared-library.md](references/shared-library.md) before planning. For benchmarks use only the protocol’s frozen reference allowlist and generator inputs. Skip every local or shared catalogue, including Zotero.

For ordinary work run [figure_library.py](scripts/figure_library.py) `status` and follow [领域判断和首次确认](references/field-review.md). When a local field index exists, run `search --kind field --limit 10000` and read the parents, definitions and coverage. Compare the closest fields by the research question. Use one primary field. Keep narrower topics, locations and techniques as tags. Preserve the original field of borrowed material. A retrieval miss alone never justifies creating a field.

Check whole figures, papers and assets separately in the closest fields, plus keywords across the catalogue. For initial local lookups pass `--metadata-only` to avoid opening PDFs, images and assets. Verify selected files separately. Private results stay local. For proposed fields search by keywords and adjacent existing fields until registration. Check approved shared copies separately as described in [shared-library.md](references/shared-library.md). Resolve an unavailable configured library before starting another.

## 1 · Confirm the direction and gaps

Read the supplied task and its authorized evidence. Before looking at examples, fix the question each panel must answer at publication size. Keep this scope when retrieval finds more detail. If a revision asks to retain a preferred look, recover its actual style instructions, visual focus and asset roles. Reuse them where compatible with the evidence. Apply [content selection by figure family](references/content-provenance.md) even for a prompt-only task. Decide what has to remain exact, what can be paraphrased, what can be omitted and what is a design choice. Use the [family prompts](references/figure-family-prompts.md) to **propose** an appropriate family for each panel. Do not let familiar icons turn a taxonomy into a process or a comparison into a sequence. At this point use metadata only. Wait before screening, acquiring or creating materials.

- Include the primary group, field, closest alternatives, gaps and cross-field borrowing in the first review. Save `field_plan` and run `review-field --plan <direction.json>` before proposing any new field or parent. Wait for explicit approval of placement and scope for additions, merges, splits, renames or moves. Existing fields need no extra classification round. Read-only questions require no approval.
- Prepare [direction.json](references/direction-template.json) in the task folder. Bind the lookup and describe coverage and gaps. State the message, evidence or data, proposed figure family, search strategy, asset plan, what would be enough, and intended API scope. If the API scope is still open, propose it in plain language and finalize the direction file after the user responds. Offer alternatives only if they change the interpretation or preparation. Leave room for other directions.
- Follow [the two review steps](references/preparation.md). Present a short recommendation and ask the user to confirm or revise. **Wait for a real answer.** A request to draw, elapsed time, a prior unrelated example, a model listing and a script ID do not count as confirmation.
- Apply revisions to the proposed direction. After confirmation, record that decision against its direction ID. Reuse an actual approval for the same direction within the authorized scope. Do not assume it extends to a new topic.

## 2 · Reuse, fill gaps and screen references and assets

Before looking at example images, build [content_ledger.json](references/content-provenance.md) from the task and full relevant sources. Keep requested details and whatever distinguishes two plausible readings. For a mechanism, keep the defining expressions, conditions, scope and direction. For an overview, keep the relationships. Recompute chart positions separately from printed labels. Keep derivations and secondary examples local or in the caption where appropriate. A caption cannot replace a required visual. Identify unsupported facts. A missing mandatory fact blocks submission.

When an object recurs, establish what stays fixed, what may change and when. Track identity, count, role and legend separately. Record any supported split, merge, appearance or disappearance. For directed relations, bind each arrow and its indices to the actual sender and receiver. Trace every required path through its conditions to its outcome, including optional branches. Rule out misleading shortcuts.

Use the approved direction and [retrieval and asset prompts](references/figure-family-prompts.md). Reuse verified material and collect only gaps. Each file has one source collection and one primary field. Preserve Zotero's folders and the provenance of borrowed materials. Keep task-only data private. Record selected IDs, verified paths and exclusions.

Register eligible additions via [the intake schema](references/shared-library.md). For new fields pass the recorded `--field-approval` from the first review. Do not alter existing definitions via intake. Verify field, IDs, hashes, refreshed browser and shared receipts in a fresh process. Stop when the evidence covers the intended relationships, encodings and difficult details.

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
- Create [ordered_inputs.json](references/ordered-inputs-template.json) and a self-contained `prompt_vN.txt` using [prompt-schema.md](references/prompt-schema.md). Express each distinction once with a short relation, condition, formula or legend. Remove unrequested placement, shape and routing instructions when changing them would preserve meaning and approved style. Name each real attachment in order and limit its influence. Keep restricted data and local checks out of uploads. A local-only asset must actually inform the prompt or a check.
- Check the task against the ledger first. Give each required fact a short, traceable prompt span and an independent visual check. Use `prompt_span` plus `readback` as described in [the content ledger](references/content-provenance.md). Multiple facts may share a sentence if it carries all of them. Preserve exact values. Check the meaning of the shorter wording against each source, including negation and scope. Existing entries without a span still require their complete instruction. Use [check_content.py](scripts/check_content.py) for the local source and transfer check. A clean result cannot detect an unlisted omission or a contradictory instruction. On prompt-only requests stop here. Do not assemble a generation request.
- Use [prepare_figure.py](scripts/prepare_figure.py) to build the **second review**. Show what is mandatory, omitted or unresolved, the actual shortlist and asset previews with provenance, roles, gaps, exclusions, planned uploads, prompt link and API scope. Explain why these are sufficient. Give the user room to replace, add or remove material. **Wait for confirmation of this selection before submitting any main-image request.**
- Never treat the first decision as the second. If the direction changes, revisit the affected steps. If just the actual selection or prompt changes, refresh only the second review. A confirmed series can use one direction and one review that identifies the complete batch and cost scope. Honor explicit instructions changing which decisions the user delegates. Preparation still applies.

## 4 · Generate via API

Read [gateway-call.md](references/gateway-call.md) and follow [the checked commands](references/preparation.md). Use the approved image model, endpoints and operation. Check all authorized personal profiles when fallback is allowed. A missing generic key does not imply that named profiles are unavailable. Prefer compatible routes with higher known API credit. Never use credentials from chat. Avoid logging keys, raw environment values, endpoints and image payloads.

When resuming in another session, find the actual decisions and their scope in the conversation or [workflow record](references/workflow-record.md). Confirm only missing decisions. IDs bind versions and cannot show that the user agreed. The runner checks direction, packet and current file bytes. Use the reviewed packet, approved review ID and `--execute` only after the second decision and within authorization. Advance only after definite route-level rejection. Stop at first success, uncertain execution or policy failure. Preserve receipts and reconcile ambiguity before any resubmission. No silent tool or model changes.

## 5 · Read, audit and deliver

Open the actual image at delivery size. Hide the prompt and caption, identify the focal object and answer each recorded readback question from the image alone. Zoom in separately to inspect exact symbols and endpoints. A correct sentence in the request cannot excuse a missing connection in the image. First describe what it communicates without relying on the prompt. Compare with evidence and record each required ID as correct, missing, wrong, unreadable or unverifiable. Trace each problem to source selection, prompt transfer or rendering. Match repeated objects across views, retrace complete paths and check for extra connections. Check labels, units, formulas, axes, alignment, alternatives, contrast and cropping. Use the [audit checklist](references/audit-checklist.md). Separate correctness, completeness, clarity and visual preference. For a revision compare the main visual focus, use of assets and legibility against the approved visual direction, even when all facts survived. Reject substantive errors before selecting by appearance. Record the location, reading, requirement, smallest repair and outcome.

The reviewed API image is the default main figure. Keep [precision SVG/HTML or code](references/exact-rendering.md) separate for local repair or requested editing. Preserve the composition. If a defect survives two attempts, isolate that element for correction and recheck the result. Never replace the main image with a manual redraw by default.

Deliver the requested figure, preview, caption and unresolved items. Retain the [workflow record](references/workflow-record.md), decisions, prompt, reference and asset manifests, input hashes, model and operation, audit and versioned outputs. Keep earlier files.

## Benchmark audits

Use benchmark scope from the start. Never fall back to shared search, unrestricted browsing or previous runs. Follow the actual protocol. Reserve held-out targets, derivatives and answer-bearing substitutes for scoring. Identify any intentionally reference-assisted run. Preserve repeated attempts, per-task scores, random order and judge settings. Show unmodified original and drafts side by side and label any local scoring proxy separately. Use [the VLM runner guide](references/VLM_JUDGE_RUNNER.md) and keep a fixed judge profile per batch. Keep FigureBench and MatPlotBench on separate scales.
