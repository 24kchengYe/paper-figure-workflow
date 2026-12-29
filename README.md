# paper-figure-workflow

普通任务先查参考库中的论文、配图，再查素材库中的可复用单体。已接入 Zotero 时，可按原收藏夹查本机书目。每份文件只归入一个资料集，保留全部出处。只补缺少的材料。第一次确认补充方向，第二次查看实际选图、素材和提示词。主图使用已授权的图像 API。两次都由用户在对话中决定。助手处理版本校验。详见[操作步骤](references/preparation.md)和[按图型建库提示词](references/figure-family-prompts.md)。

Each project selects from one shared local catalogue. Benchmarks retrieve only from their own frozen allowlists. Confirm the direction before collection, then review actual materials before API generation. Preserve the audited generated main image and use SVG/HTML as an optional precision backup.

## 跨会话资料库

本机页面分别为 `index.html`（参考库）、`assets.html`（素材库）。可选的 `zotero.html` 提供只读书目索引。见[本地配置](references/shared-library.md)。从技能根目录运行。首次部署可用 `python scripts/figure_library.py init` 初始化。已有库先检查路径，避免重复建库。Python 3.10+，PDF 核验与预览需要 PyMuPDF。

```powershell
python scripts/figure_library.py status
python scripts/figure_library.py search --collection "大模型后训练" --kind figure --family method
python scripts/figure_library.py search --collection "数据可视化" --kind figure
python scripts/figure_library.py search --kind asset
```

同一文件可归属多个领域。库根的 `index.html` 可离线浏览。配置、论文、图元、索引和评测数据均留在本机。普通任务使用检索记录，评测任务使用独立许可清单。两种模式均在准备和调用前检查。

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
  → query the local catalogue or the dedicated benchmark allowlist
  → user confirms direction, gaps and sufficiency criteria
  → reuse relevant references and assets, fill approved gaps
  → source-locked content ledger
  → ordered references and prompt
  → user reviews and confirms the actual inputs
  → image API generation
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

The [image runner](scripts/generate_figure.py) defaults to a catalog check. Live requests require a reviewed packet, the confirmed review ID and `--execute`. Old standalone prompt calls no longer submit. No automatic switch to a built-in image tool. The judge uses one selected profile per batch.

## Public-benchmark audit runner

Withhold evaluation targets from the generator unless the protocol calls for them. Label reference-assisted runs separately. Show the official image, generated drafts and any local scoring reference side by side.


The default workflow now includes `scripts/vlm_judge_runner_v2.py` and `scripts/summarize_vlm_jsonl.py`. They preserve FigureBench-style referenced scores, MatPlotBench-style 0–100 scores, randomized blind pairwise order, SHA-256 lineage, model/version metadata, and raw JSONL responses. See `references/VLM_JUDGE_RUNNER.md` for the manifest and safety contract.
