# 跨会话检索和增量入库

每台设备用一个独立的本地库。任务目录只保留当前任务的检索记录、选材清单、原始证据、提示词、决策与输出。可复用的论文、参考图、图元按内容保存一份。原文件保留，相同文件可以追加出处。

## 1. 先分清范围

普通任务按 `--root`（仅本次命令）、`PAPER_FIGURE_LIBRARY`、`~/.config/paper-figure-workflow/library.json` 的 `root` 字段、`~/paper-figure-library` 的顺序定位。路径须为绝对路径。跨会话优先配置用户目录或环境变量。准备和生成脚本使用相同环境，无需单独的路径参数。不要在仓库内存库。

```powershell
python scripts/figure_library.py status
```

首次部署且确认本机还没有库时才运行 `python scripts/figure_library.py init`。已有路径失效先查配置和磁盘，不另建空库。若有需要保护的旧文件，初始化前将 `policy.json` 放入库根，包含数组 `excluded_roots`（绝对路径）、`blocked_sha256`、`blocked_titles`（用脚本的 normalized 规范化）、`blocked_sources`（来源标识）。初始化绑定该文件的哈希。更换策略时从保留的来源清单建立新版本，核对后再切换配置。此机制防止误用，不能替代访问控制。

**评测任务直接跳到第 4 节。** 先读取该实验的协议及冻结检索入口。禁止通过共享库、公开检索、历史工作区、其他题或模型旧稿补题。

## 2. 查缺口再确认方向

先做本机索引的只读检索。参考库（index.html）收录论文、参考图。素材库（assets.html）收录可复用单体。两库共用一个文件校验索引，浏览与检索结果分开。每次更新都会分别导出两个页面。按资料集、图型、构图关系、术语或论文编号组合查询。长串查询按空白分词并要求全部命中。先查关键关系，再分别查论文、图和独立素材。必要时用中英文同义词、短词、去掉图型过滤重试。图型标签可为推测值，不用一次空结果断言没有材料。

```powershell
python scripts/figure_library.py search --kind paper --query "evaluation"
python scripts/figure_library.py search --collection "大模型后训练" --kind figure --family quantitative --limit 10 --save "$job/search.json"
python scripts/figure_library.py search --collection "数据可视化" --kind figure --family quantitative
python scripts/figure_library.py search --kind asset
python scripts/figure_library.py search --kind asset --query "axis" --save "$job/asset-search.json"
```

从技能根目录运行，先设置 `$job` 为已有任务目录。total 是当前检索库的文件数，matched 是匹配项数，returned 是实际返回数。默认最多返回 15 条，--limit 可调到 500。先看 status 列出的资料集名称，再把命令中的示例换成本库已有名称。省略 kind 时只查参考库。查素材时传 `--kind asset`。

### 可选的 Zotero 文献入口

普通任务如已接入 Zotero，先查本地快照。检索不触发扫描。用户要求接入或更新时再执行 refresh。该命令只读访问指定的个人主库，用它生成本机私有的 `zotero-index.json`、`zotero.html`，保留上一版。使用非默认数据目录时指定 `--data`，相对链接附件可另传 `--base`。不要上传索引或附件。

```powershell
python scripts/zotero_index.py refresh
python scripts/figure_library.py export
python scripts/zotero_index.py status
python scripts/zotero_index.py folders
python scripts/zotero_index.py search --query "resilience" --pdf
```

按收藏夹查找用 `--folder` 加原名或编号，包含下级。原始层级允许同一条目出现在多个文件夹，汇总时按 Zotero 条目号计算一次。书目、独立 PDF 分列。相同 DOI 供人工复核，缺标题不能据此合并。仅给出本地可读且通过 PDF 文件头、尾标记检查的附件链接。导出时不会整理或改写原库。原分类名称保留。

Zotero 私有索引提供找文献的线索。命中后核对题名、版本、附件及使用范围。实际选为参考图前做来源审查、隔离检查，按下节正式登记。方向文件仍绑定普通参考库的检索回执。评测任务不得调用本地 Zotero 或两库补题。

### 每份文件只有一个归属

按收集来源确定 `collection`，名称直接写研究主题或实物名称。各资料集并列，互不包含。每个名称只写一个概念，避免并列拼接。例子如下。

| 来源 | 归档规则 |
|---|---|
| 大模型后训练 | 后训练研究收集的论文、相关评测文献、综述配图。随论文提取的图始终跟随原文 |
| 图表自动生成 | 研究如何生成、还原或评估图表的论文及其配图 |
| 数据可视化 | 图表设计教材、绘图教程中的示例，按内容收录在参考库 |
| 生成素材 | 由模型生成、核验后可复用的图元，记入素材库 |
| 外部素材 | 从外部资源取得的图元，记录来源、许可及用途 |

参考图按内容归档，缺少全文也不另设类别。素材库保存实际可复用的图标、代码或组件。“图例”专指图中解释颜色、符号含义的部分。用 `--query` 查跨集关键词，用 `--family` 查图型。学科、研究问题、方法、应用场景放在 tags。图型用 method、taxonomy、quantitative、spatial、mixed 或 unclassified。旧版 domain、topic 和 reuse 只作搜索线索。

新研究项目优先沿用现有来源，确有独立来源时才增加并列资料集。不得按任务文件夹或“研究大类／子方向”拆出多重归属。相同哈希已有归属时，沿用该名称登记新出处。旧库缺少归属的文件会显示为“未分配”，可核对出处后按已有哈希补登。核对各组文件数之和等于全库总数，任意两组的哈希交集为空。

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
    "collection": "大模型后训练",
    "tags": ["分面", "共享刻度", "后训练方法"]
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
