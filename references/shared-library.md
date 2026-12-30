# 跨会话检索和增量入库

每台设备用一个独立的本地库。任务目录只保留当前任务的检索记录、选材清单、原始证据、提示词、决策与输出。可复用的论文、参考图、图元按内容保存一份。原文件保留，相同文件可以追加出处。

## 1. 先分清范围

普通任务按 `--root`（仅本次命令）、`PAPER_FIGURE_LIBRARY`、`~/.config/paper-figure-workflow/library.json` 的 `root` 字段、`~/paper-figure-library` 的顺序定位。路径须为绝对路径。跨会话优先配置用户目录或环境变量。准备和生成脚本使用相同环境，无需单独的路径参数。不要在仓库内存库。

```powershell
python scripts/figure_library.py status
```

首次部署确认本机没有旧库时，在空目录运行 `python scripts/start_field_library.py --root "$root"`，再将 `PAPER_FIGURE_LIBRARY` 或用户配置指向该目录。初始化脚本不会更改默认路径。旧命令 `init` 仅创建共享文件库。已有路径失效先查配置和磁盘，不另建空库。若有需要保护的旧文件，初始化前将 `policy.json` 放入库根，包含数组 `excluded_roots`（绝对路径）、`blocked_sha256`、`blocked_titles`（用脚本的 normalized 规范化）、`blocked_sources`（来源标识）。初始化绑定该文件的哈希。更换策略时从保留的来源清单建立新版本，核对后再切换配置。此机制防止误用，不能替代访问控制。

**评测任务直接跳到第 4 节。** 先读取该实验的协议及冻结检索入口。禁止通过共享库、公开检索、历史工作区、其他题或模型旧稿补题。

## 2. 查缺口再确认方向

先按[领域判断和首次确认](field-review.md)核对主问题、现有定义及相邻领域。首次确认包含归属和补充方向，跨领域借鉴不改变文件归属。

### 本机领域索引

在技能目录执行 `python scripts/figure_library.py status`。返回的 `root` 是资料库位置。若有 `local`，先查本机。首页 `library.html`、库根的 `search_library.py`、下列命令共用同一份领域、图号、图型及文件记录。

```powershell
python scripts/figure_library.py search --kind field --limit 10000
python scripts/figure_library.py search --metadata-only --field "城市韧性"
python scripts/figure_library.py search --metadata-only --field "大模型后训练"
python scripts/figure_library.py search --metadata-only --field "城市韧性" --family "空间分布图"
python scripts/figure_library.py search --metadata-only --kind paper --field "城市韧性" --pdf
python scripts/figure_library.py search --metadata-only --kind asset --field "大模型后训练"
python scripts/figure_library.py search --metadata-only --kind figure --series "大模型后训练" --family "方法图"
python scripts/figure_library.py search --metadata-only --kind figure --query "历史建筑"
```

- 初筛加 `--metadata-only`，只读本机索引，`--pdf` 此时仅检查附件登记。选定材料后去掉该选项核对文件和哈希。共享检索另用 `--approved-only`。
- `--field` 选论文或素材的主领域，`--series` 追溯最初收集的专题。来源相同的论文可能分属不同领域。
- 默认查完整参考图，每张只留主版本。`--family` 按图型筛选。查论文用 `--kind paper`，查素材用 `--kind asset`。素材按自身用途归类。一个领域可以有论文和图，暂时没有素材。
- `--query` 的多个关键词需全部命中。查某个领域的全部记录优先用 `--field`。结果中 `matched` 是符合条件的总数，`returned` 是本次返回数。默认返回前 15 条，用 `--limit` 调整。
- 需要核对出处时，`--state checked` 查逐张核对，`--state matched` 查模型匹配，`--state reviewed` 查原文核验，`--state offline` 查本机比对原页通过的图。缺图再用 `--state candidate` 看待查文件或 `--state example` 看示例。候选可能是局部、重复版本或提取错误。
- 核实命中图的论文、版本、图号、页码及图注。若 `snapshot_stale` 为真，核对共享资料和 Zotero 的变化。隔离文献只显示书目。保留 `scope=local` 的检索记录在本机，禁止外发或用于评测。

### 共享文件及检索回执

检索本机后，分别核对共享库中可用的图、论文和素材。先设置 `$job` 为已有任务目录。没有领域索引的设备省略 `--field`，用 `--collection` 或 `--query` 缩小范围。

```powershell
python scripts/figure_library.py search --approved-only --kind figure --field "大模型后训练" --save "$job/search.json"
python scripts/figure_library.py search --approved-only --kind paper --query "evaluation"
python scripts/figure_library.py search --approved-only --kind asset --field "大模型后训练" --save "$job/asset-search.json"
```

`--approved-only` 和 `--scope shared` 都查共享文件。原来的 `--collection`、`--domain`、`--topic`、`--general` 同样使用共享库。`status` 中 `local` 对应领域页，`counts` 统计共享库内的原始文件，`approved` 统计筛选后可用的文件。共享库中的主图按当前完整图和文件哈希取交集。旧版候选、局部、隔离项和本机专用文件不能充当正式参考。来源相同的不同版本需重新核对。方向文件绑定 `scope=shared` 的检索回执和校验值。

只使用经过授权、哈希一致的共享副本。Zotero 私有书目、附件、提取图和本机索引留在本地。先报告已有资料和缺口，确认方向后再补齐。第二次确认展示实际参考图、素材和提示词。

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

### 共享文件按来源归档

`collection` 记录收集来源，`field` 记录主领域。按来源确定 `collection`，名称直接写研究主题或实物名称。各资料集并列，互不包含。每个名称只写一个概念，避免并列拼接。例子如下。

| 来源 | 归档规则 |
|---|---|
| 大模型后训练 | 后训练研究收集的论文、相关评测文献、综述配图。随论文提取的图始终跟随原文 |
| 图表自动生成 | 研究如何生成、还原或评估图表的论文及其配图 |
| 数据可视化 | 图表设计教材、绘图教程中的示例，按内容收录在参考库 |
| 生成素材 | 由模型生成、核验后可复用的图元，记入素材库 |
| 代码素材 | 自行编写、核对用途和边界的可复用图元 |
| 外部素材 | 从外部资源取得的图元，记录来源、许可及用途 |

参考图按内容归档，缺少全文也不另设类别。素材库保存实际可复用的图标、代码或组件。“图例”专指图中解释颜色、符号含义的部分。用 `--query` 查跨集关键词，用 `--family` 查图型。学科、研究问题、方法、应用场景放在 tags。图型用 method、taxonomy、quantitative、spatial、mixed 或 unclassified。旧版 domain、topic 和 reuse 只作搜索线索。

新研究项目优先沿用现有来源，确有独立来源时才增加并列资料集。不得按任务文件夹或“研究大类／子方向”拆出多重归属。相同哈希已有归属时，沿用该名称登记新出处。旧库缺少归属的文件会显示为“未分配”，可核对出处后按已有哈希补登。核对各组文件数之和等于全库总数，任意两组的哈希交集为空。

在 direction.json 写入 `scope="shared"`、`library_search`（主检索记录，路径相对方向文件）、`search_checksum`（该 JSON 中的 checksum）和 `library_gaps`（已有、待补、补足标准）。其他检索记录随任务保存。首次确认只报告覆盖和计划，获准后再筛图、取全文、提取或生成素材。保存文件使用新版本名。没有缺口时直接复用，仍须展示真实输入和提示词。

## 3. 只新增值得复用的文件

先核对题名、版本、图号、图注和许可。优先作者原图，再完整嵌入对象，最后用核准裁剪。网页、摘要、整页截图、失配文件、敏感数据、评测相关内容及其派生物留在相应隔离区。新来源放入同一库的 `intake/<批次>`，清单逐条批准。不要扫描整个磁盘或自动导入任务输出。图型相关的脚本只作文本材料，不执行来源代码。

### 主库与网页同步

先用 `status` 确认 `local.index` 是 `domain_v5` 且 `snapshot_stale` 为假。遇到过时索引，先核对来源并修复。旧版领域库可继续检索，新增共享记录须另行并入领域页。

按[清单示例](intake.example.json)只保留本批需要的条目。路径相对清单或使用绝对路径。文件放在库根的 `intake/<批次>/`，每次用新文件名，登记前核实来源、版本、用途及授权。用 `(Get-FileHash -Algorithm SHA256 -LiteralPath $file).Hash.ToLowerInvariant()` 填入真实值。

- 每项填写 `scope=shared`、文件、哈希、标题、来源、来源集 `collection` 和主领域 `field`。使用现有领域名。新增分类从已批准的 `field_plan` 读取所属大领域和定义。登记时必须传入[首次确认记录](field-review.md)。已有领域不得通过入库清单修改归属或定义。同一文件只保留一次。
- 论文用 `kind=paper` 和 `level=pdf`，固定 `paper` 编号。核对首页全名和版本。同篇记录已有全文时沿用原编号。
- 完整参考图用 `kind=figure`。先查同篇同号图，关联共享 PDF，再核实 `page` 是 PDF 的实际页序，补齐 `figure`、`caption`、中文图型 `category`，确认完整后写 `reviewed=true`。提取方式选 original_source、arxiv_source、pdf_embedded、tight_crop 或 curated。单图 PDF 限一页。原论文可随图同批登记。
- 素材用 `kind=asset`，层级选 transparent_icon、component 或 code。写明来源类型 `group`、适用图型 `family`、用途 `role`、标签。素材领域由自身用途确定。
- 评测原图、同篇变体、专用图元和板、未审图、私有附件、本机专用材料均不得放入共享清单。签名或哈希只能识别相同文件，仍须核对来源。

### 别的会话能否搜到

保留第一次检索记录。只对经过审核、允许复用的缺口执行一次登记。下例用于已有领域。目录和关键词换成当前任务。

```powershell
python scripts/figure_library.py status
python scripts/figure_library.py search --kind asset --field "$field" --query "$term"
python scripts/figure_library.py add --manifest "$batch/approved.json"
python scripts/figure_library.py status
python scripts/figure_library.py search --kind asset --field "$field" --query "$term"
python scripts/figure_library.py search --approved-only --kind asset --field "$field" --query "$term" --save "$job/asset-after.json"
```

以新进程重查原检索条件，核对 ID、哈希、用途、来源。刷新 `library.html`，确认同一领域能打开该项。论文、图和素材分别按 kind 核对，核对原图时再查图号、图注和 PDF 页。记录新旧查询、登记批次及实际命中。共享回执用于后续选材，外发还需本次授权。首次确认方向和第二次确认实际输入仍然保留。

v5 的 `add` 会更新共享库、领域索引、网页数据和共享预览，历史版本留在 `runs/domain_v5/search/updates/`。原清单重复执行不增加同一文件。若提示已提交但发布中断，先执行 `python scripts/figure_library.py resume`，再查 `status` 和实际命中。不要手改校验值。新增索引无需再次执行 export。可用 `audit` 检查共享文件。

## 4. 独立评测

按协议使用冻结的只读检索工具。方向文件改为 `scope="benchmark"`，填写 `allowlist`（参考清单 JSONL）和 `allowlist_sha256`（协议中冻结的清单哈希）。每行须含 `role="reference"`、小写 sha256，不能带 case 字段。不要把待评原图、同论文图、标签、测试输入或答案变体加入白名单。所有实际附件及本地参考文件都须在许可范围内。任务正文、图注等只从协议指定的生成侧输入读取。若协议没有白名单或不允许视觉输入，使用该实验专门的运行程序，不切换到共享库。

场景隔离由协议、检索入口和文件校验共同完成。脚本能拒绝越界文件与变更的清单，不能仅靠字节校验认出重新绘制、改写或换格式的答案。冻结时另查论文身份、题目来源和近重复。盲评材料始终放在生成侧不可用的范围内。
