#!/usr/bin/env python3
"""Extract real PDF text with an existing pdftotext; index plain-text inputs.

No packages are installed. PDF pages are separated by form feeds from pdftotext
and written with explicit page markers. Markdown/text files are indexed in place.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

VERSION = "writing08-source-extract-1"
TEXT_SUFFIXES = {".md", ".markdown", ".txt", ".tex"}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def decode(data: bytes) -> str:
    return data.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")


def pdf_version(executable: str) -> str:
    try:
        done = subprocess.run([executable, "-v"], stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, check=False, timeout=20)
        return decode(done.stderr or done.stdout).splitlines()[0].strip()
    except (OSError, subprocess.SubprocessError):
        return "version unavailable"


def extract_pdf(executable: str, source: Path) -> tuple[list[str], str]:
    done = subprocess.run([executable, "-enc", "UTF-8", str(source), "-"],
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          check=False, timeout=120)
    if done.returncode != 0:
        raise RuntimeError(decode(done.stderr).strip() or f"pdftotext exited {done.returncode}")
    pages = decode(done.stdout).split("\f")
    if pages and not pages[-1].strip():
        pages.pop()
    return pages, decode(done.stderr).strip()


def run(root: Path, out_dir: Path, executable_option: str | None) -> dict[str, Any]:
    root = root.resolve()
    out_dir = out_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    executable = executable_option or shutil.which("pdftotext")
    if executable and not Path(executable).is_file():
        found = shutil.which(executable)
        executable = found
    available = bool(executable)
    records: list[dict[str, Any]] = []
    for path in sorted(p for p in root.rglob("*") if p.is_file() and not p.is_symlink()):
        resolved = path.resolve()
        if resolved == out_dir or out_dir in resolved.parents:
            continue
        suffix = path.suffix.lower()
        if suffix != ".pdf" and suffix not in TEXT_SUFFIXES:
            continue
        relative = path.relative_to(root).as_posix()
        record: dict[str, Any] = {"source": relative, "sha256": sha256(path),
                                  "kind": "pdf" if suffix == ".pdf" else "text"}
        if suffix in TEXT_SUFFIXES:
            try:
                text = path.read_text(encoding="utf-8-sig")
                record.update(status="indexed", line_count=len(text.splitlines()),
                              read_instruction="Read the original UTF-8 file; anchors may use its line numbers.")
            except (OSError, UnicodeDecodeError) as exc:
                record.update(status="failed", error=str(exc))
            records.append(record)
            continue
        if not available:
            record.update(status="unavailable",
                          error="pdftotext was not found; no PDF text was extracted. Install nothing on its behalf; disclose this limit.")
            records.append(record)
            continue
        try:
            pages, stderr = extract_pdf(str(executable), path)
            digest = hashlib.sha256(relative.encode("utf-8")).hexdigest()[:12]
            text_name = f"{path.stem}-{digest}.txt"
            blocks = []
            page_records = []
            line_number = 1
            for number, page in enumerate(pages, 1):
                marker = f"===== SOURCE: {relative} | PAGE: {number} ====="
                body = page.strip("\n")
                blocks.append(marker + "\n" + body + "\n")
                lines = body.splitlines()
                page_records.append({"page": number, "text_line_start": line_number + 1,
                                     "text_line_end": line_number + max(1, len(lines)),
                                     "characters": len(page)})
                line_number += len(lines) + 2
            if not pages:
                blocks.append(f"===== SOURCE: {relative} | PAGE: 1 =====\n\n")
                page_records = [{"page": 1, "text_line_start": 2, "text_line_end": 2, "characters": 0}]
            (out_dir / text_name).write_text("\n".join(blocks), encoding="utf-8", newline="\n")
            record.update(status="extracted", text_path=text_name, page_count=len(page_records),
                          pages=page_records, extractor="pdftotext",
                          warning=stderr or None)
            if not any(page.strip() for page in pages):
                record["warning"] = ((stderr + "; ") if stderr else "") + "No text extracted; the PDF may be scanned or image-only."
        except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
            record.update(status="failed", error=str(exc))
        records.append(record)
    manifest = {
        "version": VERSION,
        "input_dir": str(root),
        "pdftotext": {"available": available, "path": executable if available else None,
                      "version": pdf_version(str(executable)) if available else None},
        "records": records,
        "limits": ["Extraction preserves page order, not scientific meaning or visual layout.",
                   "Scanned/image-only PDFs require an available OCR workflow; none is installed here.",
                   "TXT/MD/TeX files are indexed, not copied."],
    }
    (out_dir / "source-index.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--case", type=Path, help="Actual case.json; its parent is indexed")
    group.add_argument("--input-dir", type=Path)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--pdftotext", help="Existing pdftotext executable; never installed")
    args = parser.parse_args(argv)
    root = args.case.parent if args.case else args.input_dir
    if not root.is_dir():
        print(f"ERROR: input directory not found: {root}", file=sys.stderr)
        return 2
    try:
        manifest = run(root, args.out_dir, args.pdftotext)
    except OSError as exc:
        print(f"ERROR: source extraction failed: {exc}", file=sys.stderr)
        return 2
    counts: dict[str, int] = {}
    for record in manifest["records"]:
        counts[record["status"]] = counts.get(record["status"], 0) + 1
    print(json.dumps({"status": "indexed", "pdftotext_available": manifest["pdftotext"]["available"],
                      "records": counts, "index": str(args.out_dir / "source-index.json")},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
