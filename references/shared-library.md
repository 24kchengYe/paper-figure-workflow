# 跨会话检索和增量入库

每台设备用一个独立的本地库。任务目录只保留当前任务的检索记录、选材清单、原始证据、提示词、决策与输出。可复用的论文、参考图、图元按内容保存一份。原文件保留，来源和领域可追加。

## 1. 先分清范围

普通任务按 `--root`（仅本次命令）、`PAPER_FIGURE_LIBRARY`、`~/.config/paper-figure-workflow/library.json` 的 `root` 字段、`~/paper-figure-library` 的顺序定位。路径须为绝对路径。跨会话优先配置用户目录或环境变量。准备和生成脚本使用相同环境，无需单独的路径参数。不要在仓库内存库。

```powershell
python scripts/figure_library.py status
```

首次部署且确认本机还没有库时才运行 `python scripts/figure_library.py init`。已有路径失效先查配置和磁盘，不另建空库。若有需要保护的旧文件，初始化前将 `policy.json` 放入库根，包含数组 `excluded_roots`（绝对路径）、`blocked_sha256`、`blocked_titles`（用脚本的 normalized 规范化）、`blocked_sources`（来源标识）。初始化绑定该文件的哈希。更换策略时从保留的来源清单建立新版本，核对后再切换配置。此机制防止误用，不能替代访问控制。

**评测任务直接跳到第 4 节。** 先读取该实验的协议及冻结检索入口。禁止通过共享库、公开检索、历史工作区、其他题或模型旧稿补题。

## 2. 查缺口再确认方向

先做本机索引的只读检索。以图型、领域、构图关系、术语或论文编号组合查询。长串查询按空白分词并要求全部命中。先查关键关系，再分别查论文、图和独立素材。必要时用中英文同义词、短词、去掉图型过滤重试。图型标签可为推测值，不用一次空结果断言没有材料。

```powershell
python scripts/figure_library.py search --kind paper --query "evaluation"
python scripts/figure_library.py search --topic llm-training-eval --kind figure --family quantitative --limit 10 --save "$job/search.json"
python scripts/figure_library.py search --general --kind figure --family quantitative
python scripts/figure_library.py search --general --kind asset
python scripts/figure_library.py search --kind asset --query "axis" --save "$job/asset-search.json"
```

从技能根目录运行，先设置 `$job` 为已有任务目录。total 是全库总数，matched 是匹配项数，returned 是实际返回数。默认最多返回 15 条，--limit 可调到 500。先看 status 列出的领域和专题，用已有名称查找。可在库根的 index.html 检查实际文件。

| 维度 | 填写依据 | 检索示例 |
|---|---|---|
| 学科领域 domain | 论文研究的学科，如人工智能、教育测量、遥感 | `--domain ai` |
| 研究专题 topic | 围绕同一问题组织的整组资料，可跨学科。细分时同时登记上级和子专题 | `--topic llm-training-eval` |
| 图型 family | 读者从图中读取的关系，按实际图面判断 | `--family quantitative` |
| 通用资源 reuse | 与特定课题无关，可跨领域复用的范例或素材 | `--general --kind asset` |

先查完整专题，再查子专题、相关领域和图型。领域与专题同时指定时取交集。另查通用图表范例和图元，单独记录用途。领域检索不会自动混入通用资源。用 `--general` 时不传领域和专题。侧栏按文件去重显示各组总量，一份文件命中多个专题时，子项之和可能大于总量。

入库前核对论文题名、摘要和图注，在同一研究问题下沿用已有专题编号。新课题可添加自己的领域和专题。不要把任务目录、评测分组或图型写进领域。图型用 method、taxonomy、quantitative、spatial、mixed，未分类的候选用 unclassified。只有确认含多种编码时才标 mixed。无特定研究归属的图表范例和单体用 `"reuse": "general"`，省略 domain 和 topic。独立图元登记为 asset。

在 direction.json 写入 `scope="shared"`、`library_search`（主检索记录，路径相对方向文件）、`search_checksum`（该 JSON 中的 checksum）和 `library_gaps`（已有、待补、补足标准）。其他检索记录随任务保存。首次确认只报告覆盖和计划，获准后再筛图、取全文、提取或生成素材。保存文件使用新版本名。没有缺口时直接复用，仍须展示真实输入和提示词。

## 3. 只新增值得复用的文件

先核对题名、版本、图号、图注和许可。优先作者原图，再完整嵌入对象，最后用核准裁剪。网页、摘要、整页截图、失配文件、敏感数据、评测相关内容及其派生物留在相应隔离区。新来源放入同一库的 `intake/<批次>`，清单逐条批准。不要扫描整个磁盘或自动导入任务输出。图型相关的脚本只作文本材料，不执行来源代码。

```json
[
  {
    "scope": "shared",
    "kind": "figure",
    "path": "selected-figure.pdf",
    "sha256": "用文件实际 SHA-256 替换",
    "title": "Shared-axis comparison",
    "paper": "study-2026-01",
    "paper_title": "填写原论文完整题名",
    "source": "填写可核查的论文版本或来源链接",
    "page": 3,
    "figure": "Figure 2",
    "level": "original_source",
    "family": "quantitative",
    "tags": ["分面", "共享刻度"],
    "domain": "ai",
    "topic": ["llm-training-eval", "llm-posttraining"]
  }
]
```

路径相对清单，或用绝对路径。计算哈希可用 `(Get-FileHash -Algorithm SHA256 -LiteralPath $file).Hash.ToLowerInvariant()`。论文用 paper 和 pdf，title 为全文题名。脚本用 PyMuPDF 核对首页题名并逐页加载，需另核版本和页数。图可标 original_source、arxiv_source、pdf_embedded、tight_crop、curated、local_diagram。单体用 asset 和 transparent_icon、component 或 code。各来源共用同一个 paper 编号，只有论文关联信息可靠时才写。图注不确定时写 page_hint 并标为待筛。

```powershell
python scripts/figure_library.py add --manifest "$batch/approved.json"
python scripts/figure_library.py audit
python scripts/figure_library.py export
```

add 按 SHA-256 去重，保留多条来源，更新 SQLite 和离线浏览页。登记后再查一次，已选项使用库内绝对路径、稳定 ID、哈希和实际用途。用户私有的任务证据保留在原项目。失败后先核对入库结果，可用同一清单续做。历史文件、已确认清单及旧版本保持原样。第一次检索记录用于追溯原缺口，新增资料的再次检索单独保存。

## 4. 独立评测

按协议使用冻结的只读检索工具。方向文件改为 `scope="benchmark"`，填写 `allowlist`（参考清单 JSONL）和 `allowlist_sha256`（协议中冻结的清单哈希）。每行须含 `role="reference"`、小写 sha256，不能带 case 字段。不要把待评原图、同论文图、标签、测试输入或答案变体加入白名单。所有实际附件及本地参考文件都须在许可范围内。任务正文、图注等只从协议指定的生成侧输入读取。若协议没有白名单或不允许视觉输入，使用该实验专门的运行程序，不切换到共享库。

场景隔离由协议、检索入口和文件校验共同完成。脚本能拒绝越界文件与变更的清单，不能仅靠字节校验认出重新绘制、改写或换格式的答案。冻结时另查论文身份、题目来源和近重复。盲评材料始终放在生成侧不可用的范围内。
