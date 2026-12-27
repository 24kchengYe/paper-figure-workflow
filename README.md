# paper-figure-workflow

This is the default Codex skill for scientific figure generation. Use it first for paper diagrams, method and framework figures, workflow diagrams, conceptual research illustrations, and publication-ready scientific visuals.


A reusable Codex skill for planning, generating, auditing, and revising publication-style scientific method figures.

The default overview uses a generated airy layout with generic scientific-figure objects. Domain-specific paper references can guide visual language, while the final skill overview remains generic. Exact content now passes through a source-evidence ledger before prompting, and exact labels, formulas, and arrows pass through a deterministic SVG/HTML render before the final audit.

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
  → deterministic SVG/HTML exact render
  → visual audit
  → editable figure + asset manifest + audit record
```

## Scope and provenance

The default image, prompt, generation record, and audit record are versioned together. The repository contains workflow assets and source templates. It does not contain the private paper corpus used during local experiments, API keys, or private gateway configuration.



## Public-benchmark audit runner

The default workflow now includes `scripts/vlm_judge_runner_v2.py` and `scripts/summarize_vlm_jsonl.py`. They preserve FigureBench-style referenced scores, MatPlotBench-style 0–100 scores, randomized blind pairwise order, SHA-256 lineage, model/version metadata, and raw JSONL responses. See `references/VLM_JUDGE_RUNNER.md` for the manifest and safety contract.
