# paper-figure-workflow

This is the default Codex skill for scientific figure generation. Use it first for paper diagrams, method and framework figures, workflow diagrams, conceptual research illustrations, and publication-ready scientific visuals.


A reusable Codex skill for planning, generating, auditing, and revising publication-style scientific method figures.

The default overview uses a generated airy layout with generic scientific-figure objects. Domain-specific paper references can guide visual language, while the final skill overview remains generic. Check labels, formulas and arrows against source evidence. The audited generated image is the default main figure. Keep editable repairs separate unless the user requests them as the main output.

## Default overview

![Default scientific figure workflow](https://raw.githubusercontent.com/24kchengYe/paper-figure-workflow/main/references/workflow-overview-generic-generated-v6.png)

The generated PNG is the default visual overview. The SVG and HTML files under `sources/` are precision-layout backups for exact text, formulas, and arrows.

## Skill installation

Copy this directory to the Codex skills directory as `paper-figure-workflow`.

```powershell
Copy-Item -Recurse -Force . "$HOME/.codex/skills/paper-figure-workflow"
```

The main skill specification is [SKILL.md](SKILL.md).

## Included artifacts

- `SKILL.md` with the executable workflow
- `references/workflow-overview-generic-generated-v6.png` as the default overview embedded by the skill
- `references/skill_workflow_gpt_image_2_6_personal2_generic_airy_v6.png` as the full generated output
- `prompts/skill_workflow_prompt_v6_generic_generated.txt`
- `records/skill_workflow_generation_generic_airy_v6.json`
- `audits/skill_workflow_audit_generic_generated_v6.md`
- `sources/paper_figure_workflow_generic_airy_v6.svg`
- `sources/paper_figure_workflow_generic_airy_v6.html`
- figure-corpus, source-provenance, exact-rendering, prompt, wireframe, audit, and workflow-record references
- helper scripts for corpus construction, figure extraction, classification, asset manifests, and asset-board cleaning

## Workflow summary

```text
research task
  → domain figure corpus
  → task-specific asset board
  → source-locked content ledger
  → ordered references and prompt
  → generated visual draft
  → visual audit and targeted repairs as needed
  → generated main figure + asset manifest + audit record
```

## Scope and provenance

The default image, prompt, generation record, and audit record are versioned together. The repository contains workflow assets and source templates. It does not contain the private paper corpus used during local experiments, API keys, or private gateway configuration.



## Personal API profiles

See [the gateway guide](references/gateway-call.md) for setup, read-only checks and authorized failover. Check all approved profiles with the exact requested model. A profile can work without a generic API key.

```powershell
python scripts/figure_routes.py --profiles personal personal2 personal3 --model gpt-image-2.6-sunburst
```

The [image runner](scripts/generate_figure.py) defaults to a catalog check. An authorized run with `--execute` stops at the first successful PNG or an ambiguous submission. The judge uses one selected profile per batch.

## Public-benchmark audit runner

Withhold evaluation targets from the generator unless the protocol calls for them. Label reference-assisted runs separately. Show the official image, generated drafts and any local scoring reference side by side.


The default workflow now includes `scripts/vlm_judge_runner_v2.py` and `scripts/summarize_vlm_jsonl.py`. They preserve FigureBench-style referenced scores, MatPlotBench-style 0–100 scores, randomized blind pairwise order, SHA-256 lineage, model/version metadata, and raw JSONL responses. See `references/VLM_JUDGE_RUNNER.md` for the manifest and safety contract.
