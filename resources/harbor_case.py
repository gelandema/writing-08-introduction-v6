#!/usr/bin/env python3
"""Harbor adapter: inspect task preferences and bind original output_contract fields.

Stdlib only. It never generates topic content. Missing contract fields remain null;
real task-selected artifacts are bound dynamically instead of assuming intro.md.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import tempfile
from pathlib import Path


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def contract_fields(contract):
    if contract is None:
        return []
    if isinstance(contract, str):
        return [contract]
    if isinstance(contract, list):
        return [item if isinstance(item, str) else item.get("name") for item in contract
                if isinstance(item, str) or isinstance(item, dict) and item.get("name")]
    if not isinstance(contract, dict):
        return []
    for key in ("fields", "properties", "outputs"):
        if key in contract:
            return contract_fields(contract[key])
    for key in ("required", "required_fields"):
        if isinstance(contract.get(key), list):
            return contract_fields(contract[key])
    metadata = {"title", "description", "type", "version", "$schema", "additionalProperties"}
    return [key for key in contract if key not in metadata]


def task_mode(task):
    text = re.sub(r"\s+", " ", task).lower()
    if re.search(r"(?:only|just|exclusively).{0,60}related[- ]work|related[- ]work.{0,30}(?:only|exclusively)", text) or re.search(r"(?:仅|只)(?:写|撰写|整理|输出|完成)?(?:了)?相关工作", text):
        return "related_work_only"
    if re.search(r"(?:check|audit|verify|assess).{0,50}contributions?|contributions?.{0,30}(?:check|audit|verification)", text) or re.search(r"(?:核对|核查|检查|审计).{0,12}(?:研究)?贡献|贡献.{0,8}(?:核对|核查|检查)", text):
        return "contribution_check"
    if re.search(r"\b(?:rewrite|revise|revision|paraphrase|polish)\b|改写|重写|润色|修改稿", text) and not re.search(r"complete (?:introduction|intro)|完整引言", text):
        return "rewrite"
    if ("related-work" in text or "related work" in text or "相关工作" in text):
        not_full = re.search(r"(?:not|without|do not|don't).{0,30}(?:complete|full|entire).{0,20}(?:introduction|intro)|(?:不写|不要|无需|不须).{0,12}(?:完整)?引言", text)
        if not_full or not re.search(r"(?:complete|full|entire).{0,40}(?:introduction|intro)|(?:introduction|intro).{0,30}and.{0,20}related[- ]work|完整引言|引言与相关工作|引言及相关工作", text):
            return "related_work_only"
    return "full_introduction"


def primary_filename(task):
    candidates = []
    excluded = {"task.md", "case.json", "result.json", "audit.json", "source-index.json", "case-context.json"}
    for match in re.finditer(r"`([^`\n]+\.(?:md|markdown|tex|txt))`", task, re.I):
        name = match.group(1).strip().replace("\\", "/").rsplit("/", 1)[-1]
        if name.lower() in excluded:
            continue
        context = task[max(0, match.start() - 100):match.end() + 30].lower()
        score = 2 if re.search(r"save|write|output|deliver|produce|create|return|保存|写入|输出|交付|生成|命名为", context) else 0
        if re.search(r"read|input|source|provided|读取|输入|来源|原稿", context):
            score -= 1
        candidates.append((score, match.start(), name))
    return max(candidates, key=lambda item: (item[0], item[1]))[2] if candidates else "intro.md"


def inventory(input_dir):
    root = Path(input_dir)
    records = []
    if not root.is_dir():
        return records
    for path in sorted(p for p in root.rglob("*") if p.is_file() and not p.is_symlink()):
        try:
            raw = path.read_bytes()
        except OSError:
            continue
        records.append({"path": str(path), "relative_path": path.relative_to(root).as_posix(),
                        "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()})
    return records


def inspect(case_path, task_path, output_path):
    case = load_json(case_path)
    task = Path(task_path).read_text(encoding="utf-8-sig")
    context = {
        "case": case,
        "case_id": str(case.get("case_id", case.get("id", ""))),
        "task_text": task,
        "task_mode": task_mode(task),
        "primary_output": primary_filename(task),
        "output_contract_fields": contract_fields(case.get("output_contract")),
        "input_files": inventory(Path(case_path).parent),
        "case_sha256": sha256(case_path),
        "task_sha256": sha256(task_path),
        "instruction": "Read actual task and extracted source text, produce the requested artifact first, then add lightweight post-write evidence mapping.",
    }
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_path).write_text(json.dumps(context, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"case_id": context["case_id"], "task_mode": context["task_mode"],
                      "primary_output": context["primary_output"],
                      "contract_fields": context["output_contract_fields"],
                      "input_count": len(context["input_files"])}, ensure_ascii=False))


def artifact_link(result, name, output_dir):
    artifacts = result.get("artifacts")
    if isinstance(artifacts, dict) and name in artifacts:
        value = artifacts[name]
        if isinstance(value, str):
            return value
        if isinstance(value, dict):
            for key in ("path", "file", "relative_path"):
                if isinstance(value.get(key), str):
                    return value[key]
    stems = [name]
    for suffix in ("_path", "_file", "_output", "_artifact"):
        if name.endswith(suffix):
            stems.append(name[:-len(suffix)])
    extensions = (".md", ".markdown", ".tex", ".txt", ".json", ".jsonl", ".csv",
                  ".bib", ".pdf", ".docx", ".pptx", ".png", ".log")
    for stem in stems:
        for ext in extensions:
            candidate = output_dir / (stem + ext)
            if candidate.is_file() and candidate.name != "result.json":
                return candidate.name
    primary = result.get("primary_output") or result.get("intro_md")
    stem = stems[-1].lower()
    main_roles = ("intro", "introduction", "related", "rewrite", "revised", "contribution", "report",
                  "draft", "document", "manuscript", "output", "answer", "main")
    if isinstance(primary, str) and (output_dir / primary).is_file() and any(role in stem for role in main_roles):
        return primary
    return None


def finalize(case_path, task_path, output_dir):
    output_dir = Path(output_dir)
    case = load_json(case_path)
    case_id = str(case.get("case_id", case.get("id", "")))
    if not case_id:
        raise ValueError("case.json requires case_id or id")
    result_path = output_dir / "result.json"
    result = load_json(result_path)
    if result.get("case_id") is not None and str(result["case_id"]) != case_id:
        raise ValueError("case_id mismatch between result.json and case.json")
    result["case_id"] = case_id
    result["task_mode"] = task_mode(Path(task_path).read_text(encoding="utf-8-sig"))
    fields = contract_fields(case.get("output_contract"))
    unresolved = []
    for name in fields:
        if result.get(name) is None:
            value = artifact_link(result, name, output_dir)
            if value is not None:
                result[name] = value
            else:
                result[name] = None
                unresolved.append(name)
    files = sorted(p for p in output_dir.rglob("*") if p.is_file() and not p.is_symlink())
    result["artifacts"] = [{"path": p.relative_to(output_dir).as_posix(), "bytes": p.stat().st_size,
                            "sha256": sha256(p)} for p in files if p.name != "result.json"]
    result["output_contract_fields"] = fields
    result["unresolved_contract_fields"] = unresolved
    result["contract_complete"] = not unresolved
    result["input_provenance"] = {"case_sha256": sha256(case_path), "task_sha256": sha256(task_path),
                                  "inputs": inventory(Path(case_path).parent)}
    if unresolved:
        if str(result.get("status", "")).lower() not in {"fail", "failed", "error"}:
            result["status"] = "partial"
        result["pipeline_status"] = result.get("pipeline_status", "topic workflow completed with unresolved official contract fields")
        note = "Unresolved official output_contract fields: " + ", ".join(unresolved)
        uncertainty = result.get("uncertainty")
        if not isinstance(uncertainty, list):
            uncertainty = [] if uncertainty is None else [str(uncertainty)]
        if note not in uncertainty:
            uncertainty.append(note)
        result["uncertainty"] = uncertainty
    result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"case_id": case_id, "contract_complete": not unresolved,
                      "unresolved": unresolved, "artifact_count": len(result["artifacts"])}, ensure_ascii=False))
    return 0 if not unresolved else 1


def selftest():
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        case = root / "case.json"
        task = root / "task.md"
        case.write_text(json.dumps({"case_id": "synthetic", "output_contract": {
            "type": "object", "properties": {"report_path": {"type": "string"}, "missing_field": {"type": "string"}}
        }}), encoding="utf-8")
        task.write_text("Write only the related work and save it as `custom.md`. SYNTHETIC.", encoding="utf-8")
        inspect(case, task, root / "context.json")
        context = load_json(root / "context.json")
        assert context["task_mode"] == "related_work_only" and context["primary_output"] == "custom.md"
        assert context["output_contract_fields"] == ["report_path", "missing_field"]
        (root / "custom.md").write_text("synthetic report", encoding="utf-8")
        (root / "result.json").write_text(json.dumps({"case_id": "synthetic", "status": "pass", "primary_output": "custom.md"}), encoding="utf-8")
        assert finalize(case, task, root) == 1
        result = load_json(root / "result.json")
        assert result["report_path"] == "custom.md"
        assert result["missing_field"] is None and result["status"] == "partial"
        (root / "result.json").write_text(json.dumps({"case_id": "synthetic", "status": "fail"}), encoding="utf-8")
        assert finalize(case, task, root) == 1 and load_json(root / "result.json")["status"] == "fail"
        (root / "result.json").write_text(json.dumps({"case_id": "wrong"}), encoding="utf-8")
        try:
            finalize(case, task, root)
        except ValueError:
            pass
        else:
            raise AssertionError("case_id mismatch was accepted")
    print("HARBOR CASE SELFTEST PASS: 5 checks (schema fields, task mode/file, dynamic binding, null/partial/fail, mismatch rejection)")


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("inspect"); p.add_argument("--case", required=True); p.add_argument("--task", required=True); p.add_argument("--out", required=True)
    p = sub.add_parser("finalize"); p.add_argument("--case", required=True); p.add_argument("--task", required=True); p.add_argument("--output-dir", required=True)
    sub.add_parser("selftest")
    args = parser.parse_args()
    if args.command == "inspect":
        inspect(args.case, args.task, args.out)
    elif args.command == "finalize":
        raise SystemExit(finalize(args.case, args.task, args.output_dir))
    else:
        selftest()


if __name__ == "__main__":
    main()
