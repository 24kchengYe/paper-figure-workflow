# 先选领域，再补资料

普通任务只读检索即可开始。遇到评测任务，直接使用协议指定的冻结输入，跳过本文流程。

## 读当前目录

在技能根目录执行以下命令。使用会话已有库，避免在项目里另建一套。

```powershell
python scripts/figure_library.py status
python scripts/figure_library.py search --kind field --limit 10000
python scripts/figure_library.py search --kind field --query "$term"
python scripts/figure_library.py search --metadata-only --kind paper --query "$term"
python scripts/figure_library.py search --metadata-only --kind figure --query "$term"
python scripts/figure_library.py search --metadata-only --kind asset --query "$term"
```

本机初筛使用 `--metadata-only`，只读目录和索引，不打开附件。命中数量按索引统计，文件是否可读留到选材时核对。共享检索单独执行，不能用初筛结果当作共享文件回执。

先检查库位置、版本和快照状态，再读每个领域的上级、定义及各类数量。用主题词、近义词、英文名查相邻领域和全库内容。目录搜索只匹配文字，结合研究问题判断定义是否覆盖。分别统计整图、论文、可复用组件，再查 `--approved-only`。只有素材的历史条目会标为 `asset_only`。不要把它当作已有的研究领域。没有领域索引的旧库仍按来源和关键词查询，不能直接创建目录。

## 判断归属

| 情况 | 做法 |
|---|---|
| 已有领域，资料够用 | 沿用原名和原位置，说明复用依据 |
| 已有领域，所需图型或素材缺失 | 在原领域补齐，列明检索缺口 |
| 现有定义覆盖，任务用词不同 | 使用已有领域，细分方向写入标签 |
| 现有定义都不覆盖，但有合适大领域 | 提议在该大领域下新增一个研究领域，给出定义、最近的已有领域及区分标准 |
| 没有合适的大领域 | 同时提议新大领域和第一个研究领域，说明为何现有上级不合适 |
| 跨领域任务 | 按读者要理解的主要结论选择一个主领域，其他领域只参与检索和借鉴 |

大领域用于导航，研究领域负责归档。研究对象、数据、地点、场景和工具通常是标签。图型用 `family`，采集来源用 `collection`。参考图跟随论文，素材按自身用途归档。借用其他领域的版式、配色或图元时保留原归属。名称使用单个明确概念，避免以“与”“和”拼接并列类别。先检查同义、交叉、上下位重复。一次检索结果为零不能证明目录缺类。

材料不足以判断主问题时，列出最接近的归属和分歧，先听取用户意见。新增、合并、拆分、改名、迁移、改变已有定义都要明确确认。合并等调整需说明影响范围和旧记录去向，另拟迁移方案。`add` 只支持沿用或新增。

## 第一次确认

把归属并入已有的方向确认。简短说明大领域 → 研究领域、沿用或新增的理由、检索到的可用材料、所缺资料、跨领域借鉴及计划。已确认同一范围时沿用原决定。不要要求用户抄编号、写 JSON 或逐个核准检索词。仅查询和咨询可以直接返回结果。

有新分类时，确认问题必须写明“新增”、完整位置和定义。若用户只同意补材料，保留任务文件，不写入新分类。范围变化只重问受影响部分。确认后才收集或制作资料，生图前仍需第二次核准实际选图、素材、提示词及外发范围。

## 记录与校验

在 `direction.json` 中记录 `scope=shared` 和 `field_plan`。纯整理可以只写这两项。画图任务使用[完整方向模板](direction-template.json)，另按[准备步骤](preparation.md)绑定检索回执。字段取自当次目录和检索。

| 字段 | 取值 |
|---|---|
| action | 沿用 existing，已有大领域下新增 new_field，同时新建两级 new_group |
| field_group / field | 大领域和研究领域各写一个名称 |
| field_description | 新领域写出边界，已有领域省略或照录完整定义 |
| reason | 主问题、相邻定义是否覆盖、标签为何足够或不足 |
| searched_fields | 实际查过的研究领域名数组。沿用时须含主领域，空库用空数组 |
| tags / borrow_fields | 细分关键词数组、需借鉴的其他已有领域名数组。没有则用空数组 |

```powershell
python scripts/figure_library.py review-field --plan "$job/direction.json"
```

该命令只读，核对位置和目录冲突，返回 `field_plan_id`、相邻定义及可用数量。已有领域按普通清单登记，无须再确认分类。提出新领域时先保存核对结果。收到明确批准后，助手在任务目录写入 `field-approval.json`，保留原对话的可追溯记录。

```json
{
  "decision": "approved",
  "plan": "direction.json",
  "field_plan_id": "<本库本次方案返回的编号>",
  "confirmation": "<用户实际确认的分类范围及回复位置>"
}
```

编号绑定资料库和本次领域方案，仅用于检查版本。程序无法判断回复是否来自用户。不得以自动生成的编号或示例代替授权。方案改动后需重新核对和确认。

```powershell
python scripts/figure_library.py add --manifest "$batch/approved.json" --field-approval "$job/field-approval.json"
```

一份新增批准对应一个研究领域。第一批合规文件通过时，程序一并登记分类。没有合规文件时不写空目录。同批若提供所属大领域或定义，必须与批准内容一致。已有领域的补充文件分开登记。换一个进程重查领域、原关键词、文件哈希和归属，刷新网页检查原有领域没有被改动。将结果保留在任务目录。
