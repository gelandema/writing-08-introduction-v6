# 轻量 `result.json`：成稿后的证据映射

先完成 `task.md` 指定的主产物，再写此文件。它不是计划，也不要求逐句、逐比较单元复制元数据。默认主产物是 `intro.md`；任务指定其他文件名时，`primary_output` 必须使用那个文件名。

## 最小形状

```json
{
  "case_id": "actual case id",
  "status": "pass",
  "task_mode": "full_introduction",
  "primary_output": "intro.md",
  "source_status": "sufficient",
  "source_limitations": [],
  "evidence_anchors": [
    {"id": "M-method", "kind": "section", "source": "manuscript.md", "quote": "Exact manuscript excerpt"},
    {"id": "P-alpha", "kind": "reference", "reference": "alpha2024", "source": "papers/alpha.pdf", "page": 3, "quote": "Short exact extracted excerpt"}
  ],
  "claims": [
    {"id": "C-1", "text": "An exact key sentence visible in the primary output [@alpha2024].", "citations": ["alpha2024"], "evidence_anchors": ["P-alpha"]},
    {"id": "C-own", "text": "An exact own-work sentence visible in the primary output.", "citations": [], "evidence_anchors": ["M-method"]}
  ],
  "reference_evidence": [
    {"reference": "alpha2024", "finding": "What this source actually reports", "conditions": "Actual scope or not reported in supplied source", "limitations": "Actual limit or not reported in supplied source", "evidence_anchors": ["P-alpha"]}
  ],
  "related_work_groups": [
    {"id": "W-1", "theme": "Shared problem or method route", "claim_ids": ["C-1"], "citations": ["alpha2024", "beta2025"], "shared_dimensions": ["problem setting", "evaluation"]}
  ],
  "gaps": [
    {"id": "G-1", "statement": "Exact gap sentence from the output.", "basis": "uncovered_scenario", "scenario": "The uncovered setting", "derived_from": ["alpha2024"], "evidence_anchors": ["P-alpha"], "filled_by": ["K-1"]}
  ],
  "contributions": [
    {"id": "K-1", "statement": "Exact contribution sentence from the output.", "addresses_gaps": ["G-1"], "evidence_anchors": ["M-method"], "no_artifact_reason": "No figure or table was supplied."}
  ],
  "coverage": {"audit_recent": false, "note": "Only argument-relevant coverage is claimed."},
  "uncertainty": [],
  "changes": ["Initial task-conformant draft from supplied materials."],
  "limitations": ["Only supplied sources were used; semantic review remains necessary."]
}
```

检查器补充 `references_used`、仅实际使用的 `reference_metadata`、输入哈希、`validation`，并写出 `audit.json`。`intro_md` 可作为默认文件兼容别名，但 `primary_output` 是通用字段。

## 字段与模式

- `task_mode`：`full_introduction`、`related_work_only`、`rewrite` 或 `contribution_check`。检查器以任务原文判定；此字段用于透明记录。
- `claims`：只映射关键论断。`text` 必须在主产物中逐字出现（空白可规范化）；可用 `citations`、自有稿件锚点或显式 `author_judgment` 支撑。无需 `part`，也无需每条都重复来源元数据。
- `reference_evidence`：每个正文实际引用的 key 恰好一条。`finding/conditions/limitations` 均必填；未知写 `not reported in supplied source`。同一来源由多个论断复用同一锚点。
- `ref:<key>`：库中存在 key 时自动可用，原句来自摘要或 note。题名/元数据不能支撑实质发现。全文或笔记证据用自定义 `kind=reference` 和 `reference=key`。
- `evidence_anchors`：路径相对于真实输入目录。文本可附 `line_start/line_end`；PDF 必须有正整数 `page`。检查器从 `extract_sources.py` 的实际页文本核对 quote；未提取的 PDF 不会被标成已验证。图表锚点附真实 `label`。
- `related_work_groups`：只记录实际出现的分组。`claim_ids` 指向可见比较段落；`shared_dimensions` 是正文真正采用的共同维度，不再有 comparisons 大矩阵。完整引言/仅相关工作在有至少两篇可比较引用时，至少一个组应含两篇文献和两个共同维度。
- `gaps`：`basis` 为 `common_limitation`、`uncovered_scenario`、`conflicting_conclusions`；分别可附 `shared_limitation`、`scenario`、`conflict_dimension`。`derived_from` 与证据锚点对应。共同限制或冲突至少需要两篇来源。完整引言需要缺口；其他模式只有实际写了才映射。
- `contributions`：对应真实稿件/材料锚点，优先 figure/table/result；没有则如实写 `no_artifact_reason`。完整引言和贡献核对模式需要此列表。`filled_by` 与 `addresses_gaps` 只要使用就必须双向一致。
- `coverage`：完全可选。只有任务要求近期覆盖，或完整引言确有需要并设 `audit_recent=true` 时，才要求 `recent_since/recent/recent_exclusions/note`。`recent` 是实际引用的近期相关文献；`recent_exclusions` 只说明已审的相关候选为何不采用，不枚举无关库条目。
- `rewrite` 模式的 `changes` 必须非空；所有模式都保留 `uncertainty/changes/limitations` 列表。

## 来源不足与官方合同

来源不足时设 `source_status=insufficient` 和 `status=partial`，写明 `source_limitations` 与 `uncertainty`。可以使用仍然真实可核验的引用；不要伪造比较、缺口或贡献。若某处只能声明证据缺口，可用 `basis=insufficient_evidence`，但不把它当作科学新颖性证明。

保留原始 `output_contract` 的每个字段。文件字段绑定实际产物；未知值留 `null`，由 finalize 标为 unresolved/partial。结构检查通过不表示语义、因果或新颖性已经得到证明。
