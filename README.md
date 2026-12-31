# paper-figure-workflow

普通任务先查参考库中的论文、配图，再查素材库中的可复用单体。已接入 Zotero 时，可按原收藏夹查本机书目。每份文件只归入一个资料集，保留全部出处。只补缺少的材料。第一次确认补充方向，第二次查看实际选图、素材和提示词。主图使用已授权的图像 API。两次都由用户在对话中决定。助手处理版本校验。详见[操作步骤](references/preparation.md)和[按图型建库提示词](references/figure-family-prompts.md)。

Each project selects from one shared local catalogue. Benchmarks retrieve only from their own frozen allowlists. Confirm the direction before collection, then review actual materials before API generation. Preserve the audited generated main image and use SVG/HTML as an optional precision backup.

## 一张图必须保留什么

先写出读者看图后应能回答的问题。同一对象跨阶段出现时，分别核对数量、身份、角色和图例，说明允许改变的属性。若有新增、消失、拆分或合并，要能追踪前后对应。画流程时，沿每条路径查条件、必经步骤和最终去向。画统计图或地图时，核对分母、刻度、范围和数据位置。用[内容清单](references/content-provenance.md)区分精确保留、保留含义、可省略和画法选择。

提交前，先用原文检查清单有没有漏项，再用[本地检查器](scripts/check_content.py)核对来源、摘录和必留指令。看图后再查实际渲染。旧图不受影响。旧请求再次提交须另存新版，按[两次确认](references/preparation.md)补齐清单。只写提示词时可单独检查，全程离线。

## 如何保留构图自由

用[简短提示词](references/prompt-schema.md)说清关系、条件和必要的公式或图例。箭头的起点和终点要与公式中的下标含义一致。只在承载科学含义或用户有要求时才限定配色、位置和图标。修订时沿用已经认可的视觉风格。详细例子留在图注或正文，除非读者必须在图上看到它们。

[内容清单](references/content-provenance.md)保存完整依据。`prompt_span` 指向实际发送的短句，`readback` 记录只看成图就能回答的问题。出图后按问题读图，再放大核对符号和连线。旧清单仍可校验。

## 领域归属

先查大领域、研究领域及定义。已有领域优先复用，缺材料就补库。研究方向更细时用标签。借用其他领域的图和素材，保留原归属。

[第一次确认](references/field-review.md)同时说明领域归属和补充方向。新分类要先核对拟放位置、定义和相邻领域，明确获准后随首批材料登记。合并、拆分、改名和迁移另行确认。评测只使用当次冻结清单。

## 跨会话资料库

普通任务在技能目录先运行 `status`。已有本机领域库时，`library.html` 和技能查询同一份领域记录。每份文件有一个主领域，关键词可跨领域查找。可选的 `zotero.html` 保留只读书目。配置、论文、图元、检索记录和评测数据均保存在本机。

```powershell
python scripts/figure_library.py status
python scripts/figure_library.py search --kind field --limit 10000
python scripts/figure_library.py search --metadata-only --field "城市韧性"
python scripts/figure_library.py search --metadata-only --kind asset --field "大模型后训练"
```

首次部署可用 `python scripts/start_field_library.py --root "$root"` 在新的绝对路径建库，按[配置说明](references/shared-library.md)设置默认位置。Python 3.10+，PDF 处理使用 PyMuPDF。已有库先核对路径及版本。

已有领域使用 v5 [增量清单](references/intake.example.json)登记核准文件。一次 `add` 同步更新领域索引和浏览页。在新进程中重查、核对哈希，刷新网页。旧版领域库可检索，新增共享文件仍需单独并入领域索引。评测只读取当次冻结的许可清单。

```powershell
python scripts/figure_library.py add --manifest "$batch/approved.json"
python scripts/figure_library.py search --kind asset --field "$field" --query "$term"
python scripts/figure_library.py search --approved-only --kind asset --field "$field" --query "$term"
```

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
  → select required content from task evidence by reader question
  → reuse relevant references and assets, fill approved gaps
  → ordered references, complete prompt and local content check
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
