---
name: weekly-skill
description: 按 task.md 与原始 output_contract 完成完整引言、仅相关工作、改写或贡献核对；先提取并阅读真实 PDF/稿件，直接写任务指定的成品，再用轻量来源锚点审计引用、比较、缺口和实际结果。
---

# 写作08｜任务优先的引言与相关工作写作

## 触发与最高优先级

用于写引言、整理相关工作、改写段落、补引用、核对研究空白或贡献。**任务原文和原始 `output_contract` 高于本技能的默认结构。** 示例与 fixtures 均为 synthetic，不得当作真实案例事实。

先判断一种模式：

- `full_introduction`：任务明确要求完整引言/引言及相关工作；默认四部分，但不设固定字数。
- `related_work_only`：只写相关工作；不要补研究背景、研究缺口或贡献来凑结构。
- `rewrite`：改写、润色或格式转换；保留原意，记录修改，不擅自新增贡献或文献结论。
- `contribution_check`：核对贡献与实际方法、图表和结果；交付核对结果，不改写成完整引言。

任务指定的文件名、格式、语言、受众、篇幅、引用风格和栏目优先；只有未指定主产物文件名时才用 `intro.md`。只有完整引言默认依次使用 `Research background / Related work / Research gap / Contributions`（或对应中文）。任务明确另定结构时服从任务。

## 正常流程（最多 4 条命令）

### 1. 读取真实任务与合同

```bash
python /skills/weekly-skill/resources/harbor_case.py inspect --case /input/case.json --task /input/task.md --out /app/work/case-context.json
```

阅读 `/input/task.md`、实际 `case.json` 和上下文。`task_mode`、`primary_output` 与 `output_contract_fields` 是提示；仍须阅读原文，不能靠文件名或领域标签猜内容。

### 2. 提取 PDF 并索引文本

```bash
python /skills/weekly-skill/resources/extract_sources.py --case /input/case.json --out-dir /app/work/sources
```

随后直接阅读提取文本的真实全文/摘要、原稿和所需文献记录。PDF 文本带 `PAGE: n` 标记；TXT/MD/TeX 直接读原文件。没有 `pdftotext`、提取失败或扫描件无文字层时，index 会如实记录；不要声称已读，改用其他真实材料并保存 partial。不要安装依赖。

### 3. 模型直接完成成品，再做轻量写后检查

先写任务指定的完整可编辑成品和 `/app/output/result.json`，再运行：

```bash
python /skills/weekly-skill/resources/check_intro.py --case /input/case.json --task /input/task.md --source-index /app/work/sources/source-index.json --output-dir /app/output
```

正文必须由模型依据实际材料直接撰写，脚本不代写。写前只读 `/skills/weekly-skill/resources/result_schema.md` 的精简接口；不要为了映射而先做大矩阵。`claims` 只选成稿中的关键论断，`reference_evidence` 每个实际引用来源只写一次，锚点可复用。PDF 锚点引用原 PDF 的相对路径、正页码和短原句；检查器用真实提取页核对。

### 4. 动态绑定官方合同并交付

```bash
python /skills/weekly-skill/resources/harbor_case.py finalize --case /input/case.json --task /input/task.md --output-dir /app/output
```

保留主成品、`result.json`、`audit.json` 和任务要求的其他真实产物。未解决字段保持 `null`，已有 `fail` 不得改成 `partial`；不填造未知值。

## 正文质量：把预算用于成品

### 完整引言

背景从真实研究脉络进入具体问题和技术约束；相关工作按问题、方法路线、数据或评价维度组织；缺口由紧邻的已引证据推出；贡献逐项对应本文真实方法、章节、图表或结果。四部分应自然承接，不写提纲或检查清单。

### 仅相关工作

集中比较与任务有关的工作，不强行添加引言其余三部分。两篇以上文献有可比证据时，在同一段落按共同维度综合比较，而非逐篇摘要或按年份排队。单篇、不可比或证据不足时可直接说明，不制造分组。

### 改写与贡献核对

改写保留事实、数字、引用和语气边界，列清实质修改。贡献核对区分“稿件实际展示”“稿件声称但未展示”“材料不足无法判断”，每条对应真实结果；没有图表就写 `no_artifact_reason`，不创造编号。

## 来源与引用边界

- 引用落在具体论断后，默认 `[@key]`，但任务指定的引用样式优先；键必须来自真实输入。只有元数据时，不转述方法、结果或局限。
- 保留原文的条件、数据、比较方向和适用范围。“未报告”不等于“不存在”，库中未收录不等于学界空白；不凭空宣称首次或普遍最优。
- 冲突材料并列呈现并写入 `uncertainty`。没有足够文献时设 `source_status=insufficient`，但可使用已有且能核验的来源，不必删除真实引用。
- 近期覆盖只在任务要求，或作者为完整引言明确设置近期审计时检查。只审与论证有关的候选，不穷举无关库条目。
- 分组映射记录主题、正文 claim、引用和共同维度即可，不再为每个比较单元复制元数据。缺口保留来源推导，贡献保留实际结果对应。

## 检查与停止规则

检查器验证任务模式、显式篇幅、文件、引用键、来源原句/PDF 页码和轻量映射闭合；**不能替代语义审查**。交付前人工对照关键转述、数字、缺口和贡献。只修复可操作错误；已诚实披露的未决项、非阻断 warning 或合理短稿不要反复扩写消耗预算。

服务失败、材料缺失、无法判断分别记录。尽早保存可用成品；partial 必须说明限制，不虚构测试、分数或软件状态。
