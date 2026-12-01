#!/usr/bin/env python3
"""End-to-end regression tests for task-first writing and real PDF extraction."""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable

RESOURCES = Path(__file__).resolve().parent
ROOT = RESOURCES.parent
FIXTURES = RESOURCES / "fixtures"
EXAMPLE = ROOT / "examples" / "synthetic"
CHECKER = RESOURCES / "check_intro.py"
HARBOR = RESOURCES / "harbor_case.py"
EXTRACTOR = RESOURCES / "extract_sources.py"


def cli(arguments: list[str]) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy(); env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run([sys.executable, *arguments], cwd=ROOT, env=env, text=True,
                          encoding="utf-8", errors="replace", capture_output=True, check=False)


def write_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def make_input(root: Path, suffix: str | None, task: str | None = None) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    for name in ("case.json", "task.md", "manuscript.md", "notes.md"):
        shutil.copyfile(FIXTURES / name, root / name)
    if suffix:
        shutil.copyfile(FIXTURES / f"library.{suffix}", root / f"library.{suffix}")
    if task is not None:
        (root / "task.md").write_text(task, encoding="utf-8", newline="\n")
    return root


def base_output(root: Path) -> tuple[dict[str, Any], str]:
    root.mkdir(parents=True, exist_ok=True)
    text = (EXAMPLE / "intro.md").read_text(encoding="utf-8")
    result = json.loads((EXAMPLE / "result.json").read_text(encoding="utf-8"))
    (root / "intro.md").write_text(text, encoding="utf-8", newline="\n")
    write_json(root / "result.json", result)
    return result, text


def save_case(root: Path, result: dict[str, Any], text: str, name: str = "intro.md") -> None:
    root.mkdir(parents=True, exist_ok=True)
    (root / name).write_text(text, encoding="utf-8", newline="\n")
    write_json(root / "result.json", result)


def minimal_result(mode: str, primary: str, claims: list[dict[str, Any]], anchors: list[dict[str, Any]],
                   refs: list[dict[str, Any]] | None = None, groups: list[dict[str, Any]] | None = None,
                   gaps: list[dict[str, Any]] | None = None,
                   contributions: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    return {"case_id": "synthetic-writing08", "status": "pass", "task_mode": mode,
            "primary_output": primary, "source_status": "sufficient", "source_limitations": [],
            "evidence_anchors": anchors, "claims": claims, "reference_evidence": refs or [],
            "related_work_groups": groups or [], "gaps": gaps or [], "contributions": contributions or [],
            "coverage": {"audit_recent": False, "note": "No recent audit requested."},
            "uncertainty": [], "changes": ["Synthetic direct writing test."],
            "limitations": ["Synthetic semantic review remains required."]}


def related_output(output: Path) -> None:
    first = "AlphaCal uses 100 labels per class with clean reference data on English benchmarks \\cite{alpha2021}."
    second = "BetaRetrieve instead evaluates five labels per class with clean retrieval on English datasets \\cite{beta2022}."
    comparison = "Compared on the shared dimensions of label budget and retrieval condition, BetaRetrieve supplies few-label evidence while AlphaCal supplies neither few-label nor noisy-retrieval evidence \\cite{alpha2021,beta2022}."
    text = "\\section{Related work}\n\n" + first + " " + second + "\n\n" + comparison + "\n"
    claims = [
        {"id": "C-a", "text": first, "citations": ["alpha2021"], "evidence_anchors": ["ref:alpha2021"]},
        {"id": "C-b", "text": second, "citations": ["beta2022"], "evidence_anchors": ["ref:beta2022"]},
        {"id": "C-compare", "text": comparison, "citations": ["alpha2021", "beta2022"], "evidence_anchors": ["ref:alpha2021", "ref:beta2022"]},
    ]
    refs = [
        {"reference": "alpha2021", "finding": "Improves calibration on English benchmarks.", "conditions": "100 labels per class and clean reference data.", "limitations": "No five-label or noisy-retrieval evaluation is reported.", "evidence_anchors": ["ref:alpha2021"]},
        {"reference": "beta2022", "finding": "Studies few-label calibration with retrieval.", "conditions": "Five labels per class, clean retrieval, English datasets.", "limitations": "No noisy-retrieval or cross-lingual evaluation is reported.", "evidence_anchors": ["ref:beta2022"]},
    ]
    groups = [{"id": "W", "theme": "Supervision and retrieval constraints", "claim_ids": ["C-compare"],
               "citations": ["alpha2021", "beta2022"], "shared_dimensions": ["label budget", "retrieval condition"]}]
    save_case(output, minimal_result("related_work_only", "related.tex", claims, [], refs, groups), text, "related.tex")


def rewrite_output(output: Path) -> None:
    sentence = "CrossNoise combines language-agnostic representation alignment with noise-weighted retrieval."
    text = "SYNTHETIC revised passage\n\n" + sentence + "\n"
    anchors = [{"id": "M", "kind": "section", "source": "manuscript.md", "line_start": 7, "line_end": 7,
                "quote": "We introduce CrossNoise, a calibration method that combines language-agnostic representation alignment with noise-weighted retrieval."}]
    claims = [{"id": "C", "text": sentence, "citations": [], "evidence_anchors": ["M"]}]
    save_case(output, minimal_result("rewrite", "revised.txt", claims, anchors), text, "revised.txt")


def contribution_output(output: Path) -> None:
    sentence = "The reported six-language-pair evaluation is supported by Table 1."
    anchors = [{"id": "T", "kind": "table", "label": "Table 1", "source": "manuscript.md", "line_start": 15, "line_end": 15,
                "quote": "Table 1. Cross-lingual calibration results on six language pairs; mean expected calibration error is 0.121 for CrossNoise and 0.184 for the strongest baseline."}]
    claims = [{"id": "C", "text": sentence, "citations": [], "evidence_anchors": ["T"]}]
    contributions = [{"id": "K", "statement": sentence, "addresses_gaps": [], "evidence_anchors": ["T"]}]
    save_case(output, minimal_result("contribution_check", "contribution-check.md", claims, anchors, contributions=contributions), sentence + "\n", "contribution-check.md")


def no_source_case(output: Path) -> None:
    background = "The manuscript defines a five-label calibration problem with noisy retrieval and cross-lingual evaluation."
    related = "No usable bibliography was supplied, so a comparative account of prior work cannot be established from the current inputs."
    gap = "The literature basis and a scientific research gap cannot be established because no usable reference evidence was supplied."
    contribution = "We introduce CrossNoise with language-agnostic alignment and noise-weighted retrieval for the manuscript's five-label noisy-retrieval setting, as shown in Figure 1."
    text = ("# SYNTHETIC missing-source example\n\n## Research background\n\n" + background +
            "\n\n## Related work\n\n" + related + "\n\n## Research gap\n\n" + gap +
            "\n\n## Contributions\n\n" + contribution + "\n")
    anchors = [
        {"id": "M", "kind": "section", "source": "manuscript.md", "quote": "We introduce CrossNoise, a calibration method that combines language-agnostic representation alignment with noise-weighted retrieval."},
        {"id": "F", "kind": "figure", "label": "Figure 1", "source": "manuscript.md", "quote": "Figure 1. The CrossNoise pipeline aligns representations, scores retrieval agreement, and estimates calibrated confidence."}
    ]
    claims = [
        {"id": "C-bg", "text": background, "citations": [], "evidence_anchors": ["M"]},
        {"id": "C-related", "text": related, "citations": [], "evidence_anchors": [], "author_judgment": "Source-availability statement only."},
        {"id": "C-gap", "text": gap, "citations": [], "evidence_anchors": [], "author_judgment": "Evidence limit, not scientific novelty."},
        {"id": "C-own", "text": contribution, "citations": [], "evidence_anchors": ["M", "F"]}
    ]
    result = minimal_result("full_introduction", "intro.md", claims, anchors,
                            gaps=[{"id": "G", "statement": gap, "basis": "insufficient_evidence", "derived_from": [], "evidence_anchors": [], "filled_by": []}],
                            contributions=[{"id": "K", "statement": contribution, "addresses_gaps": [], "evidence_anchors": ["M", "F"]}])
    result.update(status="partial", source_status="insufficient",
                  source_limitations=["No usable bibliography or literature notes were supplied."],
                  uncertainty=["Literature coverage and a scientific research gap require sources."])
    save_case(output, result, text)


def make_pdf(path: Path) -> None:
    """Create a two-page synthetic PDF using only bytes and standard objects."""
    page_texts = [
        "BT /F1 12 Tf 72 720 Td (Synthetic page one evidence: Alpha PDF uses five labels.) Tj ET",
        "BT /F1 12 Tf 72 720 Td (Synthetic page two result: error decreases from 0.2 to 0.1.) Tj ET",
    ]
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R 5 0 R] /Count 2 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 7 0 R >> >> /Contents 4 0 R >>",
        f"<< /Length {len(page_texts[0].encode('ascii'))} >>\nstream\n{page_texts[0]}\nendstream".encode("ascii"),
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 7 0 R >> >> /Contents 6 0 R >>",
        f"<< /Length {len(page_texts[1].encode('ascii'))} >>\nstream\n{page_texts[1]}\nendstream".encode("ascii"),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    data = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"); offsets = [0]
    for number, obj in enumerate(objects, 1):
        offsets.append(len(data)); data.extend(f"{number} 0 obj\n".encode("ascii")); data.extend(obj); data.extend(b"\nendobj\n")
    xref = len(data); data.extend(f"xref\n0 {len(objects)+1}\n".encode("ascii")); data.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]: data.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    data.extend(f"trailer\n<< /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode("ascii"))
    path.write_bytes(data)


def pdf_output(output: Path, page: int = 1) -> None:
    sentence = "Alpha PDF uses five labels in its synthetic setting [@alpha2021]."
    text = "## Related work\n\n" + sentence + "\n"
    anchors = [{"id": "P-alpha", "kind": "reference", "reference": "alpha2021", "source": "alpha.pdf",
                "page": page, "quote": "Synthetic page one evidence: Alpha PDF uses five labels."}]
    claims = [{"id": "C", "text": sentence, "citations": ["alpha2021"], "evidence_anchors": ["P-alpha"]}]
    refs = [{"reference": "alpha2021", "finding": "Uses five labels in the synthetic setting.",
             "conditions": "Synthetic PDF page one.", "limitations": "not reported in supplied source",
             "evidence_anchors": ["P-alpha"]}]
    save_case(output, minimal_result("related_work_only", "pdf-related.md", claims, anchors, refs), text, "pdf-related.md")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-dir", type=Path, default=ROOT / ".selftest-work")
    parser.add_argument("--report", type=Path, default=ROOT / "selftest-report.json")
    args = parser.parse_args(argv)
    root = ROOT.resolve(); work = args.work_dir.resolve(); report_path = args.report.resolve()
    if root != work.parent and root not in work.parents: return 2
    if root != report_path.parent and root not in report_path.parents: return 2
    work.mkdir(parents=True, exist_ok=True); records = []
    def clean_detail(value: Any) -> Any:
        if isinstance(value, str):
            cleaned = value.replace(str(root), "<workspace>").replace(str(work), "<work>")
            cleaned = cleaned.replace(str(root).replace("\\", "\\\\"), "<workspace>")
            return cleaned.replace(str(work).replace("\\", "\\\\"), "<work>")
        if isinstance(value, list):
            return [clean_detail(item) for item in value]
        if isinstance(value, dict):
            return {key: clean_detail(item) for key, item in value.items()}
        return value
    def record(name: str, ok: bool, detail: Any) -> None:
        records.append({"name": name, "status": "pass" if ok else "fail", "detail": clean_detail(detail)})
    def skip(name: str, detail: str) -> None:
        records.append({"name": name, "status": "skip", "detail": detail})
    def check(inputs: Path, output: Path, index: Path | None = None) -> subprocess.CompletedProcess[str]:
        command = [str(CHECKER), "--case", str(inputs / "case.json"), "--task", str(inputs / "task.md"), "--output-dir", str(output)]
        if index: command.extend(["--source-index", str(index)])
        return cli(command)
    with tempfile.TemporaryDirectory(prefix="task-first-", dir=work) as temporary:
        tmp = Path(temporary)
        for suffix in ("bib", "ris", "json"):
            inputs = make_input(tmp / f"input-{suffix}", suffix); output = tmp / f"output-{suffix}"; base_output(output)
            done = check(inputs, output)
            try: payload = json.loads(done.stdout)
            except json.JSONDecodeError: payload = {"raw": done.stdout, "stderr": done.stderr}
            ok = done.returncode == 0 and payload.get("status") == "pass" and payload.get("reference_count") == 3
            record(f"full_introduction_{suffix}_without_heavy_matrix_or_recent_audit", ok, payload)
            again = check(inputs, output)
            record(f"repeat_{suffix}", again.returncode == 0 and json.loads(again.stdout).get("status") == "pass", again.stdout.strip())
            finalized = cli([str(HARBOR), "finalize", "--case", str(inputs / "case.json"), "--task", str(inputs / "task.md"), "--output-dir", str(output)])
            final_result = json.loads((output / "result.json").read_text(encoding="utf-8"))
            record(f"harbor_contract_{suffix}", finalized.returncode == 0 and final_result.get("contract_complete") is True and final_result.get("intro_path") == "intro.md", finalized.stdout.strip() or finalized.stderr.strip())

        related_task = "Write the related-work section, not a full introduction. Save it as `related.tex` using LaTeX citations. Use at least 20 words. SYNTHETIC."
        inputs = make_input(tmp / "input-related", "bib", related_task); output = tmp / "output-related"; related_output(output)
        done = check(inputs, output); payload = json.loads(done.stdout)
        record("related_only_short_tex_task_format_and_no_1000_threshold", done.returncode == 0 and payload.get("task_mode") == "related_work_only" and payload.get("primary_output") == "related.tex", payload)
        (inputs / "task.md").write_text("Write only related work to `related.tex` using at least 500 words.", encoding="utf-8")
        done = check(inputs, output)
        record("enforce_only_explicit_task_length", done.returncode != 0 and "explicit minimum length" in done.stdout, done.stdout.strip())

        inputs = make_input(tmp / "input-rewrite", None, "Rewrite the supplied passage and save as `revised.txt`. SYNTHETIC.")
        output = tmp / "output-rewrite"; rewrite_output(output); done = check(inputs, output); payload = json.loads(done.stdout)
        record("rewrite_mode_short_without_introduction_structure", done.returncode == 0 and payload.get("task_mode") == "rewrite" and payload.get("primary_output") == "revised.txt", payload)
        result = json.loads((output / "result.json").read_text(encoding="utf-8")); result["changes"] = []; write_json(output / "result.json", result)
        done = check(inputs, output)
        record("rewrite_requires_actual_change_record", done.returncode != 0 and "change record" in done.stdout, done.stdout.strip())

        inputs = make_input(tmp / "input-contributions", None, "Check contributions against actual results. Save as `contribution-check.md`. SYNTHETIC.")
        output = tmp / "output-contributions"; contribution_output(output); done = check(inputs, output); payload = json.loads(done.stdout)
        record("contribution_check_actual_result_mode", done.returncode == 0 and payload.get("task_mode") == "contribution_check", payload)

        negatives: list[tuple[str, Callable[[dict[str, Any], str], tuple[dict[str, Any], str]], str]] = []
        def unknown(result: dict[str, Any], text: str): return result, text.replace("[@alpha2021].", "[@alpha2021; @unknown2026].", 1)
        negatives.append(("reject_unknown_citation", unknown, "Unknown citation keys"))
        def bad_quote(result: dict[str, Any], text: str): result["evidence_anchors"][0]["quote"] = "Absent source sentence."; return result, text
        negatives.append(("reject_fabricated_evidence_quote", bad_quote, "Evidence quote not found"))
        def bad_figure(result: dict[str, Any], text: str): result["evidence_anchors"][1]["label"] = "Figure 99"; return result, text
        negatives.append(("reject_nonexistent_figure", bad_figure, "Figure/table label absent"))
        def empty_part(result: dict[str, Any], text: str): return result, re.sub(r"(## Research background\s*\n).*?(\n## Related work)", r"\1\n\2", text, flags=re.S)
        negatives.append(("reject_empty_full_introduction_part", empty_part, "Required section is empty"))
        def no_group(result: dict[str, Any], text: str): result["related_work_groups"] = []; return result, text
        negatives.append(("reject_missing_actual_group_comparison", no_group, "two-work/two-dimension group"))
        def broken(result: dict[str, Any], text: str): result["gaps"][0]["filled_by"] = ["K-cost"]; return result, text
        negatives.append(("reject_broken_gap_contribution_link", broken, "not bidirectional"))
        def no_limit(result: dict[str, Any], text: str): result["reference_evidence"][0]["limitations"] = ""; return result, text
        negatives.append(("reject_missing_source_limitation", no_limit, "lacks limitations"))
        def invisible(result: dict[str, Any], text: str): result["claims"][0]["text"] = "This claim is not visible."; return result, text
        negatives.append(("reject_invisible_claim_mapping", invisible, "exact visible text"))
        for name, tamper, expected in negatives:
            inputs = make_input(tmp / f"input-{name}", "bib"); output = tmp / f"output-{name}"
            result, text = base_output(output); result, text = tamper(result, text); save_case(output, result, text)
            done = check(inputs, output); combined = done.stdout + "\n" + done.stderr
            record(name, done.returncode != 0 and expected in combined, combined.strip() if done.returncode == 0 or expected not in combined else f"Rejected: {expected}")

        inputs = make_input(tmp / "input-metadata-only", "bib"); output = tmp / "output-metadata-only"; base_output(output)
        library = inputs / "library.bib"; library.write_text(re.sub(r",\n\s*abstract = \{[^}]*\}", "", library.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
        done = check(inputs, output)
        record("reject_metadata_only_attribution", done.returncode != 0 and "Title/metadata alone" in done.stdout, done.stdout.strip())

        inputs = make_input(tmp / "input-no-sources", None); output = tmp / "output-no-sources"; no_source_case(output); done = check(inputs, output); payload = json.loads(done.stdout)
        record("missing_sources_honest_short_partial", done.returncode == 0 and payload.get("status") == "partial" and payload.get("reference_count") == 0, payload)

        inputs = make_input(tmp / "input-recent", "bib", "Write a complete introduction and related work with the four required headings. Cover recent literature. SYNTHETIC.")
        output = tmp / "output-recent"; base_output(output); done = check(inputs, output)
        record("recent_audit_only_when_task_requires", done.returncode != 0 and "Requested recent audit" in done.stdout, done.stdout.strip())
        result, text = base_output(output); result["coverage"] = {"audit_recent": True, "recent_since": 2023, "recent": ["gamma2024"], "recent_exclusions": {}, "note": "Only the argument-relevant recent synthetic candidate was reviewed."}; save_case(output, result, text)
        done = check(inputs, output)
        record("scoped_recent_audit_without_library_exhaustion", done.returncode == 0 and json.loads(done.stdout).get("status") == "pass", done.stdout.strip())

        if shutil.which("pdftotext"):
            inputs = make_input(tmp / "input-pdf", None, "Write only related work and save as `pdf-related.md`. SYNTHETIC.")
            make_pdf(inputs / "alpha.pdf")
            (inputs / "library.bib").write_text("@article{alpha2021, title={Alpha PDF}, author={Synthetic Author}, year={2024}}\n", encoding="utf-8")
            extracted = tmp / "pdf-extracted"; done = cli([str(EXTRACTOR), "--case", str(inputs / "case.json"), "--out-dir", str(extracted)])
            index_path = extracted / "source-index.json"; index = json.loads(index_path.read_text(encoding="utf-8"))
            pdf_record = next(r for r in index["records"] if r["source"] == "alpha.pdf")
            extracted_text = (extracted / pdf_record.get("text_path", "missing")).read_text(encoding="utf-8") if pdf_record.get("text_path") else ""
            record("real_pdftotext_two_page_extraction", done.returncode == 0 and pdf_record.get("status") == "extracted" and pdf_record.get("page_count") == 2 and "PAGE: 1" in extracted_text and "PAGE: 2" in extracted_text and "Alpha PDF uses five labels" in extracted_text, {"stdout": done.stdout, "record": pdf_record})
            text_record = next(r for r in index["records"] if r["source"] == "manuscript.md")
            record("markdown_directly_indexed_not_rewritten", text_record.get("status") == "indexed" and "text_path" not in text_record and text_record.get("line_count") == 23, text_record)
            output = tmp / "output-pdf"; pdf_output(output); done = check(inputs, output, index_path); payload = json.loads(done.stdout)
            result = json.loads((output / "result.json").read_text(encoding="utf-8"))
            record("pdf_quote_verified_on_actual_page", done.returncode == 0 and payload.get("status") == "pass" and result["evidence_anchors"][0].get("text_verified") is True, payload)
            output = tmp / "output-pdf-wrong-page"; pdf_output(output, page=2); done = check(inputs, output, index_path)
            record("reject_pdf_quote_on_wrong_page", done.returncode != 0 and "PDF quote not found on extracted page 2" in done.stdout, done.stdout.strip())
        else:
            for name in ("real_pdftotext_two_page_extraction", "markdown_directly_indexed_not_rewritten", "pdf_quote_verified_on_actual_page", "reject_pdf_quote_on_wrong_page"):
                skip(name, "pdftotext is unavailable; real PDF extraction tests were not run")
        no_tool_input = tmp / "input-no-pdf-tool"; no_tool_input.mkdir()
        make_pdf(no_tool_input / "scan.pdf")
        unavailable_dir = tmp / "pdf-unavailable-index"
        done = cli([str(EXTRACTOR), "--input-dir", str(no_tool_input), "--out-dir", str(unavailable_dir), "--pdftotext", "definitely-no-such-pdftotext"])
        unavailable = json.loads((unavailable_dir / "source-index.json").read_text(encoding="utf-8"))
        unavailable_record = unavailable["records"][0]
        record("no_pdftotext_is_honest_and_noninstalling", done.returncode == 0 and unavailable["pdftotext"]["available"] is False and unavailable_record.get("status") == "unavailable" and not (unavailable_dir / "scan.txt").exists(), {"stdout": done.stdout.strip(), "record": unavailable_record})

        harbor_test = cli([str(HARBOR), "selftest"])
        record("harbor_adapter_internal_selftest", harbor_test.returncode == 0 and "SELFTEST PASS" in harbor_test.stdout, harbor_test.stdout.strip() or harbor_test.stderr.strip())

    failed = [r for r in records if r["status"] == "fail"]; skipped = [r for r in records if r["status"] == "skip"]
    summary = {"status": "pass" if not failed else "fail", "tests_passed": len(records)-len(failed)-len(skipped),
               "tests_failed": len(failed), "tests_skipped": len(skipped), "tests_total": len(records),
               "workflow": "task.md/output_contract first; real source extraction; direct complete deliverable; lightweight post-write audit",
               "semantic_limit": "These are software regression tests, not scientific semantic validation or an official score.",
               "records": records, "temporary_cases_cleaned": True}
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"status": summary["status"], "tests_passed": summary["tests_passed"],
                      "tests_failed": summary["tests_failed"], "tests_skipped": summary["tests_skipped"],
                      "failures": [r["name"] for r in failed]}, ensure_ascii=False, indent=2))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
