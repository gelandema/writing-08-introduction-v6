# 写作08｜任务优先的引言与相关工作写作

这是一个“**真实提取 → 直接成品 → 轻量写后审计**”的 Skill。模型先读 `task.md`、原始 `output_contract`、实际稿件和文献，再直接写任务要求的完整产物；脚本不代写，也不要求用复杂计划或大型比较矩阵换取正文。

## 文件与职责

- `SKILL.md`：四种任务模式、最多四条正常命令、写作规则与停止规则。
- `resources/extract_sources.py`：调用环境已有的 `pdftotext` 提取真实 PDF，写出带页码文本和 `source-index.json`；TXT/MD/TeX 直接索引。
- `resources/result_schema.md`：成稿后的轻量来源映射接口，含模式、锚点、分组、缺口、贡献与近期覆盖规则。
- `resources/check_intro.py`：仅标准库的写后检查器；按任务检查文件、显式篇幅、引用、来源原句和真实 PDF 页码。
- `resources/harbor_case.py`：动态处理原始 `output_contract`、任务文件名、真实文件绑定、输入哈希和 unresolved/partial/fail。
- `resources/selftest.py`、`selftest-report.json`：真实 CLI 正负向回归测试及报告。
- `resources/fixtures/`、`examples/synthetic/`：全部为 **SYNTHETIC** 合成输入和示意输出，不是正式案例答案或真实科研事实。

## 环境与依赖

Python 3.10+；脚本仅使用 Python 标准库，不联网、不安装包、不需要 API key。PDF 提取只调用运行环境已经存在的 Poppler `pdftotext`。未找到该程序、PDF 提取失败或扫描件无文字层时，索引会明确记录 `unavailable/failed`，不会声称已读取 PDF。扫描件 OCR、视觉布局与科学语义不在自动提取能力内。

## Harbor 正常调用（最多 4 条命令）

```bash
python /skills/weekly-skill/resources/harbor_case.py inspect --case /input/case.json --task /input/task.md --out /app/work/case-context.json
python /skills/weekly-skill/resources/extract_sources.py --case /input/case.json --out-dir /app/work/sources
```

阅读实际任务、稿件、全文/摘要和 index 后，模型直接保存任务指定的主产物与 `/app/output/result.json`，然后执行：

```bash
python /skills/weekly-skill/resources/check_intro.py --case /input/case.json --task /input/task.md --source-index /app/work/sources/source-index.json --output-dir /app/output
python /skills/weekly-skill/resources/harbor_case.py finalize --case /input/case.json --task /input/task.md --output-dir /app/output
```

检查失败时只修复可操作的正文/映射问题并重跑第三条命令；非阻断 warning 和已披露的合理未决项不触发无意义扩写。finalize 因官方字段未解决而返回非零时，交付诚实的 `partial`；已有 `fail` 保持不变。

## 任务模式与格式优先

| 模式 | 任务意图 | 默认结构 |
|---|---|---|
| `full_introduction` | 完整引言/引言及相关工作 | 背景、相关工作、缺口、贡献四部分；无固定 1000 字门槛 |
| `related_work_only` | 仅写相关工作 | 不补其他三部分；按实际证据分组比较 |
| `rewrite` | 改写、润色、格式转换 | 服从目标段落，记录实质修改 |
| `contribution_check` | 核对贡献与结果 | 输出核对内容，逐项对应真实稿件证据 |

任务指定的主文件名、Markdown/TeX/文本格式、语言、受众、引用风格和显式篇幅始终优先；未指定主文件名才默认 `intro.md`。检查器只执行明确的最低/最高篇幅，不用通用长度替代任务要求，也不把结构通过当作语义审查。

## 输入与证据

| 输入 | 支持方式 |
|---|---|
| PDF | `pdftotext -enc UTF-8` 实际提取；按 form feed 分页并写 `PAGE: n` 标记；检查器逐页核对 quote |
| Markdown/TXT/TeX | 原文件 UTF-8 读取与行号索引，不复制成“答案层” |
| BibTeX | 常见条目，读取 key、题名、作者、年份、来源、摘要、note、DOI、URL |
| RIS | 常见 TY/ID/TI/AU/PY/JO/AB/DO/UR/ER 字段 |
| JSON | 数组、`references`/`entries` 或键到记录对象，支持常见 CSL 字段 |

引用默认 `[@key]`，也识别常见 TeX `\cite{key}`；任务样式优先。只有元数据而没有摘要、笔记或全文证据时，不作实质归因。冲突重复键、不可解析库、未知引用和伪造来源原句属于可操作错误。

## 轻量写后映射

`result.json` 仅记录实际成稿中的关键论断：

- `claims`：可见原句、引用和证据锚点；不强制逐句映射。
- `reference_evidence`：每个实际引用来源一条 finding/conditions/limitations，同一锚点反复复用。
- `related_work_groups`：主题、比较段落 claim、文献和共同维度；不再保存逐比较单元大矩阵。
- `gaps` 与 `contributions`：保留缺口证据和贡献—实际结果对应，使用真实的章节、图、表或结果。
- `coverage`：可选。仅任务要求近期覆盖或显式 `audit_recent=true` 时审计相关候选，不穷举无关库条目。
- `uncertainty/changes/limitations`：分别保留未知、修改和边界。

检查器只把实际使用的引用元数据写回结果，并补充输入 SHA-256 和 `audit.json`。所有锚点路径相对于真实输入目录；PDF 锚点使用原 PDF 相对路径、正页码和提取文本中的短原句。

## 输出与状态

- 主产物：任务指定文件名，未指定时为 `intro.md`；必须是可编辑成品而非计划。
- `result.json`：`case_id`、`task_mode`、`primary_output`、来源、状态、修改和原始合同字段。
- `audit.json`：任务模式、实际文件、checks/errors/warnings、引用及 `semantic_review_required=true`。
- 其他产物：只在任务或合同要求时创建并真实绑定。

`pass` 仅表示自动结构与来源字符串检查通过；`partial` 表示来源或合同存在诚实限制；`fail` 表示存在需修正错误。三者都不替代科研语义复核。

## 最小合成示例

`examples/synthetic/intro.md` 是完整引言示意，`examples/synthetic/result.json` 是轻量映射示意。将二者复制到自建的临时输出目录后，可运行：

```bash
python resources/check_intro.py --input-dir resources/fixtures --case-id synthetic-writing08 --output-dir path/to/synthetic-output
```

**SYNTHETIC 示意结果（非正式案例结果）：**

```json
{"status":"pass","task_mode":"full_introduction","primary_output":"intro.md","reference_count":3}
```

## 自测试与维护

```bash
python resources/selftest.py
python resources/harbor_case.py selftest
```

当前本地报告记录 **32 项通过、0 项失败、0 项跳过**，另实际运行 Harbor 内部 selftest。覆盖完整引言、仅相关工作、改写、贡献核对、三种文献格式、无固定 1000 字、任务 TeX 文件和显式篇幅、真实两页 PDF 提取与页内证据、错误页拒绝、无 `pdftotext` 诚实降级、轻量分组、近期覆盖按需、缺失来源 partial、动态合同及多类负例。临时测试案例自动清理。

这些是本地软件回归结果，不是官方成绩，也不预测分数。维护时同步更新技能、schema、检查器和 synthetic fixtures，再重跑全部测试；不得加入正式案例、隐藏白板或预写答案。

## 适用边界

适用于有真实稿件/研究材料的引言与相关工作起草、改写、补引用和贡献核对，不限学科。解析器不执行复杂 TeX 宏，不联网补全元数据，不自动判断未说明的期刊格式。PDF 提取不保证版面阅读顺序、图表语义或扫描件识别；所有转述、数字、因果、缺口和贡献仍须对照实际来源复核。
