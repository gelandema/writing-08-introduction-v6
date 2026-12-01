#!/usr/bin/env python3
"""Task-first post-write audit; stdlib only, never generates prose."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PART_ALIASES = {
    "research_background": {"research background", "研究背景"},
    "grouped_related_work": {"related work", "相关工作"},
    "evidence_derived_gap": {"research gap", "research gaps", "研究缺口", "研究空白"},
    "contributions": {"contribution", "contributions", "贡献", "研究贡献"},
}
MODES = {"full_introduction", "related_work_only", "rewrite", "contribution_check"}
GAP_BASES = {"common_limitation", "uncovered_scenario", "conflicting_conclusions"}
TEXT_SUFFIXES = {".md", ".markdown", ".txt", ".tex", ".latex", ".bib", ".bibtex", ".ris", ".json", ".csv", ".html", ".xml"}
CHECKER_VERSION = "writing08-task-first-2"


def norm(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def strings(value: Any) -> list[str]:
    return value if isinstance(value, list) and all(isinstance(x, str) and x.strip() for x in value) else []


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def detect_mode(task: str) -> str:
    text = norm(task).lower()
    if re.search(r"(?:only|just|exclusively).{0,60}related[- ]work|related[- ]work.{0,30}(?:only|exclusively)", text) or re.search(r"(?:仅|只)(?:写|撰写|整理|输出|完成)?(?:了)?相关工作", text):
        return "related_work_only"
    if re.search(r"(?:check|audit|verify|assess).{0,50}contributions?|contributions?.{0,30}(?:check|audit|verification)", text) or re.search(r"(?:核对|核查|检查|审计).{0,12}(?:研究)?贡献|贡献.{0,8}(?:核对|核查|检查)", text):
        return "contribution_check"
    if re.search(r"\b(?:rewrite|revise|revision|paraphrase|polish)\b|改写|重写|润色|修改稿", text) and not re.search(r"complete (?:introduction|intro)|完整引言", text):
        return "rewrite"
    if re.search(r"related[- ]work", text) or "相关工作" in text:
        not_full = re.search(r"(?:not|without|do not|don't).{0,30}(?:complete|full|entire).{0,20}(?:introduction|intro)|(?:不写|不要|无需|不须).{0,12}(?:完整)?引言", text)
        if not_full or not re.search(r"(?:complete|full|entire).{0,40}(?:introduction|intro)|(?:introduction|intro).{0,30}and.{0,20}related[- ]work|完整引言|引言与相关工作|引言及相关工作", text):
            return "related_work_only"
    return "full_introduction"


def primary_filename(task: str) -> str:
    candidates = []
    excluded = {"task.md", "case.json", "result.json", "audit.json", "source-index.json", "case-context.json"}
    for match in re.finditer(r"`([^`\n]+\.(?:md|markdown|tex|txt))`", task, re.I):
        raw = match.group(1).strip().replace("\\", "/")
        name = raw.rsplit("/", 1)[-1]
        if name.lower() in excluded or name in {".", ".."}:
            continue
        context = task[max(0, match.start() - 100):match.end() + 30].lower()
        score = 0
        if re.search(r"save|write|output|deliver|produce|create|return|保存|写入|输出|交付|生成|命名为", context):
            score += 2
        if re.search(r"read|input|source|provided|读取|输入|来源|原稿", context):
            score -= 1
        candidates.append((score, match.start(), name))
    if not candidates:
        return "intro.md"
    candidates.sort(key=lambda item: (item[0], item[1]))
    return candidates[-1][2]


def length_bounds(task: str) -> tuple[int | None, int | None, str | None]:
    patterns_min = [
        r"(?:at least|minimum of|no fewer than)\s+(\d+)\s+(words|characters)",
        r"(?:不少于|至少)\s*(\d+)\s*(字|词|单词|字符)",
        r"(\d+)\s*[-–—]\s*(\d+)\s+(words|characters)",
        r"(\d+)\s*[-–—]\s*(\d+)\s*(字|词|单词|字符)",
    ]
    minimum = maximum = None
    unit = None
    for index, pattern in enumerate(patterns_min):
        match = re.search(pattern, task, re.I)
        if not match:
            continue
        if index < 2:
            minimum = int(match.group(1)); unit = match.group(2).lower()
        else:
            minimum = int(match.group(1)); maximum = int(match.group(2)); unit = match.group(3).lower()
        break
    max_match = re.search(r"(?:no more than|at most|maximum of)\s+(\d+)\s+(words|characters)|(?:不超过|至多|最多)\s*(\d+)\s*(字|词|单词|字符)", task, re.I)
    if max_match:
        maximum = int(max_match.group(1) or max_match.group(3)); unit = (max_match.group(2) or max_match.group(4)).lower()
    return minimum, maximum, unit


def length_value(text: str, unit: str | None) -> int:
    if unit and ("字" in unit or "字符" in unit or "character" in unit):
        return len(re.sub(r"\s+", "", re.sub(r"<!--.*?-->", "", text, flags=re.S)))
    return len(re.findall(r"[A-Za-z0-9]+(?:[-'][A-Za-z0-9]+)*|[\u3400-\u9fff]", text))


@dataclass
class Reference:
    key: str
    title: str = ""
    authors: str = ""
    year: int | None = None
    venue: str = ""
    abstract: str = ""
    note: str = ""
    doi: str = ""
    url: str = ""
    entry_type: str = "article"
    source: str = ""
    line_start: int = 1
    line_end: int = 1

    def metadata(self) -> dict[str, Any]:
        return {"key": self.key, "title": self.title, "authors": self.authors,
                "year": self.year, "venue": self.venue, "doi": self.doi,
                "url": self.url, "source": self.source, "source_format": self.entry_type,
                "has_evidence_text": bool(self.abstract or self.note)}


def parse_year(value: Any) -> int | None:
    match = re.search(r"(?:18|19|20|21)\d{2}", str(value or ""))
    return int(match.group()) if match else None


def clean_bib(value: str) -> str:
    return norm(value.replace(r"\{", "{").replace(r"\}", "}").replace("{", "").replace("}", ""))


def balanced_end(text: str, start: int, opener: str, closer: str) -> int:
    depth = brace_depth = 0
    quoted = escaped = False
    for i in range(start, len(text)):
        char = text[i]
        if escaped:
            escaped = False; continue
        if char == "\\":
            escaped = True; continue
        if char == '"':
            quoted = not quoted; continue
        if opener == "(":
            if char == "{": brace_depth += 1
            elif char == "}": brace_depth = max(0, brace_depth - 1)
            elif not quoted and brace_depth == 0 and char == opener: depth += 1
            elif not quoted and brace_depth == 0 and char == closer:
                depth -= 1
                if depth == 0: return i
        else:
            if char == opener: depth += 1
            elif char == closer:
                depth -= 1
                if depth == 0: return i
    raise ValueError("BibTeX entry has an unclosed delimiter")


def bib_value(text: str, pos: int) -> tuple[str, int]:
    pieces: list[str] = []
    while True:
        while pos < len(text) and (text[pos].isspace() or text[pos] == "#"): pos += 1
        if pos >= len(text): raise ValueError("BibTeX field has no value")
        if text[pos] == "{":
            end = balanced_end(text, pos, "{", "}")
            pieces.append(text[pos + 1:end]); pos = end + 1
        elif text[pos] == '"':
            pos += 1; chars: list[str] = []; escaped = False
            while pos < len(text):
                char = text[pos]
                if char == '"' and not escaped:
                    pos += 1; break
                chars.append(char)
                escaped = char == "\\" and not escaped
                if char != "\\": escaped = False
                pos += 1
            else: raise ValueError("BibTeX string has an unclosed quote")
            pieces.append("".join(chars))
        else:
            start = pos
            while pos < len(text) and text[pos] not in ",#": pos += 1
            pieces.append(text[start:pos].strip())
        saved = pos
        while pos < len(text) and text[pos].isspace(): pos += 1
        if pos < len(text) and text[pos] == "#": pos += 1; continue
        pos = saved; break
    return clean_bib("".join(pieces)), pos


def bib_fields(body: str) -> dict[str, str]:
    fields: dict[str, str] = {}; pos = 0
    while pos < len(body):
        while pos < len(body) and (body[pos].isspace() or body[pos] == ","): pos += 1
        if pos >= len(body): break
        match = re.match(r"[A-Za-z][A-Za-z0-9_.:-]*", body[pos:])
        if not match: raise ValueError(f"Cannot parse BibTeX field near {body[pos:pos+25]!r}")
        name = match.group().lower(); pos += len(match.group())
        while pos < len(body) and body[pos].isspace(): pos += 1
        if pos >= len(body) or body[pos] != "=": raise ValueError(f"BibTeX field {name} lacks =")
        value, pos = bib_value(body, pos + 1); fields[name] = value
        while pos < len(body) and body[pos].isspace(): pos += 1
        if pos < len(body) and body[pos] != ",": raise ValueError(f"BibTeX field {name} lacks a trailing comma")
    return fields


def parse_bibtex(text: str, source: str) -> list[Reference]:
    refs: list[Reference] = []; pos = 0
    pattern = re.compile(r"@\s*([A-Za-z]+)\s*([({])", re.M)
    while match := pattern.search(text, pos):
        entry_type = match.group(1).lower(); opener = match.group(2)
        end = balanced_end(text, match.end() - 1, opener, "}" if opener == "{" else ")")
        content = text[match.end():end]; pos = end + 1
        if entry_type in {"comment", "preamble", "string"}: continue
        comma = content.find(",")
        if comma <= 0: raise ValueError(f"BibTeX @{entry_type} entry lacks a citation key")
        key = content[:comma].strip(); fields = bib_fields(content[comma + 1:])
        refs.append(Reference(key=key, title=fields.get("title", ""),
            authors=fields.get("author", fields.get("editor", "")),
            year=parse_year(fields.get("year", fields.get("date", ""))),
            venue=fields.get("journal", fields.get("booktitle", fields.get("publisher", ""))),
            abstract=fields.get("abstract", ""), note=fields.get("note", fields.get("annote", "")),
            doi=fields.get("doi", ""), url=fields.get("url", ""), entry_type=entry_type,
            source=source, line_start=text.count("\n", 0, match.start()) + 1,
            line_end=text.count("\n", 0, end) + 1))
    return refs


def parse_ris(text: str, source: str) -> list[Reference]:
    records: list[dict[str, list[str]]] = []; current = None; last = ""
    for line_no, line in enumerate(text.splitlines(), 1):
        match = re.match(r"^([A-Z0-9]{2})\s{2}-\s?(.*)$", line)
        if match:
            tag, value = match.group(1), match.group(2).strip()
            if tag == "TY":
                if current is not None: raise ValueError("RIS record lacks ER ending")
                current = {"__LINE__": [str(line_no)]}
            if current is None: raise ValueError(f"RIS tag {tag} occurs before TY")
            current.setdefault(tag, []).append(value); last = tag
            if tag == "ER":
                current["__END__"] = [str(line_no)]; records.append(current); current = None; last = ""
        elif current is not None and line.strip() and last:
            current[last][-1] += " " + line.strip()
    if current is not None: raise ValueError("RIS file ends with an unterminated record")
    def first(record: dict[str, list[str]], *tags: str) -> str:
        for tag in tags:
            if record.get(tag): return norm(" ".join(record[tag]))
        return ""
    refs = []
    for index, record in enumerate(records, 1):
        ty = first(record, "TY").lower()
        refs.append(Reference(key=first(record, "ID") or f"ris_{index}",
            title=first(record, "TI", "T1"), authors=" and ".join(record.get("AU", record.get("A1", []))),
            year=parse_year(first(record, "PY", "Y1", "DA")), venue=first(record, "JO", "JF", "T2", "PB"),
            abstract=first(record, "AB", "N2"), note=first(record, "N1"), doi=first(record, "DO"),
            url=first(record, "UR"), entry_type={"jour":"article", "conf":"inproceedings", "book":"book"}.get(ty, "misc"),
            source=source, line_start=int(first(record, "__LINE__") or "1"),
            line_end=int(first(record, "__END__") or "1")))
    return refs


def json_authors(value: Any) -> str:
    if isinstance(value, str): return norm(value)
    if not isinstance(value, list): return ""
    names = []
    for author in value:
        if isinstance(author, str): names.append(norm(author))
        elif isinstance(author, dict):
            name = author.get("literal") or norm(f"{author.get('given', '')} {author.get('family', '')}")
            if name: names.append(name)
    return " and ".join(names)


def looks_like_json_library(data: Any) -> bool:
    if isinstance(data, list):
        return not data or any(isinstance(x, dict) and ("title" in x or "citationKey" in x) for x in data)
    if not isinstance(data, dict): return False
    if isinstance(data.get("references"), list) or isinstance(data.get("entries"), list): return True
    values = [x for x in data.values() if isinstance(x, dict)]
    return bool(values) and all("title" in x or "author" in x or "authors" in x for x in values)


def parse_json_refs(text: str, source: str) -> list[Reference]:
    data = json.loads(text)
    if isinstance(data, dict) and isinstance(data.get("references"), list): items = data["references"]
    elif isinstance(data, dict) and isinstance(data.get("entries"), list): items = data["entries"]
    elif isinstance(data, list): items = data
    elif isinstance(data, dict):
        items = []
        for key, value in data.items():
            if isinstance(value, dict):
                item = dict(value); item.setdefault("id", key); items.append(item)
    else: raise ValueError("JSON bibliography must be a list or an object of records")
    refs = []
    for index, item in enumerate(items, 1):
        if not isinstance(item, dict): raise ValueError(f"JSON reference {index} is not an object")
        key = norm(item.get("id", item.get("key", item.get("citationKey", "")))) or f"json_{index}"
        issued = item.get("issued", {}); year_value = item.get("year", item.get("published", ""))
        if isinstance(issued, dict) and issued.get("date-parts"):
            parts = issued["date-parts"]
            if parts and isinstance(parts[0], list) and parts[0]: year_value = parts[0][0]
        refs.append(Reference(key=key, title=norm(item.get("title", "")), authors=json_authors(item.get("author", item.get("authors", ""))),
            year=parse_year(year_value), venue=norm(item.get("container-title", item.get("journal", item.get("venue", "")))),
            abstract=norm(item.get("abstract", item.get("abstractNote", ""))), note=norm(item.get("note", "")),
            doi=norm(item.get("DOI", item.get("doi", ""))), url=norm(item.get("URL", item.get("url", ""))),
            entry_type=norm(item.get("type", "article")) or "article", source=source))
    return refs


class Audit:
    def __init__(self, case_id: str, root: Path, output: Path, source_index: Path | None):
        self.case_id, self.root, self.output = case_id, root.resolve(), output.resolve()
        self.errors: list[str] = []; self.warnings: list[str] = []; self.checks: list[str] = []
        self.refs: dict[str, Reference] = {}; self.anchors: dict[str, dict[str, Any]] = {}
        self.source_cache: dict[str, str] = {}; self.unverified_pdf = False
        self.index_path = source_index.resolve() if source_index else None
        self.index_records: dict[str, dict[str, Any]] = {}; self.page_cache: dict[str, dict[int, str]] = {}
        self.load_source_index()

    def require(self, condition: bool, message: str) -> bool:
        if not condition: self.errors.append(message)
        return condition

    def warn(self, message: str) -> None:
        if message not in self.warnings: self.warnings.append(message)

    def passed(self, name: str) -> None:
        if name not in self.checks: self.checks.append(name)

    def relative(self, path: Path) -> str:
        return path.relative_to(self.root).as_posix()

    def safe_path(self, value: Any) -> Path | None:
        if not isinstance(value, str) or not value.strip() or Path(value).is_absolute():
            self.errors.append(f"Evidence source must be a relative nonempty path: {value!r}"); return None
        path = (self.root / value).resolve()
        try: path.relative_to(self.root)
        except ValueError:
            self.errors.append(f"Evidence source escapes input directory: {value}"); return None
        if not self.require(path.is_file() and not path.is_symlink(), f"Evidence source does not exist: {value}"): return None
        return path

    def source_text(self, shown: str) -> str | None:
        if shown in self.source_cache: return self.source_cache[shown]
        path = self.safe_path(shown)
        if path is None: return None
        try: text = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as exc:
            self.errors.append(f"Source is not readable UTF-8: {shown}: {exc}"); return None
        self.source_cache[shown] = text; return text

    def load_source_index(self) -> None:
        if not self.index_path:
            return
        try:
            data = json.loads(self.index_path.read_text(encoding="utf-8-sig"))
            records = data["records"]
            if not isinstance(records, list): raise ValueError("records is not a list")
            shown_root = Path(data.get("input_dir", "")).resolve()
            if shown_root != self.root:
                self.errors.append("Source index belongs to a different input directory"); return
            for record in records:
                if isinstance(record, dict) and isinstance(record.get("source"), str):
                    self.index_records[record["source"]] = record
            self.passed("actual_source_extraction_index")
        except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
            self.errors.append(f"Cannot read source index: {exc}")

    def pdf_pages(self, shown: str) -> dict[int, str] | None:
        if shown in self.page_cache: return self.page_cache[shown]
        record = self.index_records.get(shown)
        if not record or record.get("status") != "extracted": return None
        path = self.safe_path(shown)
        if path is None: return None
        if record.get("sha256") != sha256(path.read_bytes()):
            self.errors.append(f"PDF changed after extraction: {shown}"); return None
        text_path = (self.index_path.parent / str(record.get("text_path", ""))).resolve() if self.index_path else Path()
        try: text_path.relative_to(self.index_path.parent.resolve())
        except (ValueError, AttributeError):
            self.errors.append(f"Extracted text escapes index directory: {shown}"); return None
        try: text = text_path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as exc:
            self.errors.append(f"Cannot read extracted PDF text: {shown}: {exc}"); return None
        pages: dict[int, str] = {}; current = None; lines: list[str] = []
        for line in text.splitlines():
            marker = re.match(r"^===== SOURCE: .* \| PAGE: (\d+) =====$", line)
            if marker:
                if current is not None: pages[current] = "\n".join(lines)
                current = int(marker.group(1)); lines = []
            elif current is not None:
                lines.append(line)
        if current is not None: pages[current] = "\n".join(lines)
        self.page_cache[shown] = pages
        return pages

    def discover_references(self, case_path: Path | None) -> None:
        files = sorted(p for p in self.root.rglob("*") if p.is_file() and not p.is_symlink())
        library_files: list[Path] = []
        for path in files:
            if case_path and path.resolve() == case_path.resolve(): continue
            resolved = path.resolve()
            if resolved == self.output or self.output in resolved.parents: continue
            suffix = path.suffix.lower()
            if suffix in {".bib", ".bibtex", ".ris"}: library_files.append(path)
            elif suffix == ".json":
                try: data = json.loads(path.read_text(encoding="utf-8-sig"))
                except (OSError, UnicodeDecodeError, json.JSONDecodeError): continue
                if looks_like_json_library(data): library_files.append(path)
        for path in library_files:
            shown = self.relative(path)
            try: text = path.read_text(encoding="utf-8-sig")
            except (OSError, UnicodeDecodeError) as exc:
                self.errors.append(f"Cannot read bibliography {shown}: {exc}"); continue
            try:
                if path.suffix.lower() in {".bib", ".bibtex"}: parsed = parse_bibtex(text, shown)
                elif path.suffix.lower() == ".ris": parsed = parse_ris(text, shown)
                else: parsed = parse_json_refs(text, shown)
            except (ValueError, TypeError, json.JSONDecodeError) as exc:
                self.errors.append(f"Cannot parse bibliography {shown}: {exc}"); continue
            if not parsed: self.warn(f"Bibliography contains no records: {shown}")
            for ref in parsed:
                if not self.require(bool(ref.key) and bool(ref.title), f"Reference lacks key or title: {shown}"): continue
                if ref.key in self.refs:
                    old = self.refs[ref.key]
                    same = (old.title, old.authors, old.year, old.doi) == (ref.title, ref.authors, ref.year, ref.doi)
                    if same:
                        self.warn(f"Duplicate identical reference key retained once: {ref.key}"); continue
                    self.errors.append(f"Conflicting duplicate reference key: {ref.key}"); continue
                self.refs[ref.key] = ref
        self.passed("bibtex_ris_json_discovery")

    def build_anchors(self, result: dict[str, Any]) -> None:
        for key, ref in self.refs.items():
            self.anchors["ref:" + key] = {"id": "ref:" + key, "kind": "reference", "reference": key,
                "source": ref.source, "quote": norm(ref.abstract or ref.note or ref.title),
                "metadata_only": not bool(ref.abstract or ref.note)}
        records = result.get("evidence_anchors")
        if not self.require(isinstance(records, list), "result.evidence_anchors must be a list"): return
        for index, record in enumerate(records):
            if not self.require(isinstance(record, dict), f"evidence_anchors[{index}] must be an object"): continue
            anchor_id = norm(record.get("id"))
            if not self.require(bool(anchor_id) and anchor_id not in self.anchors, f"Evidence anchor missing/duplicate: {anchor_id!r}"): continue
            kind = norm(record.get("kind", "material"))
            if not self.require(kind in {"manuscript", "material", "section", "figure", "table", "result", "reference"}, f"Invalid evidence kind: {anchor_id}/{kind}"): continue
            quote = norm(record.get("quote")); source = record.get("source")
            if not self.require(bool(quote), f"Evidence quote is empty: {anchor_id}"): continue
            path = self.safe_path(source)
            if path is None: continue
            suffix = path.suffix.lower(); page_text = None
            if suffix in TEXT_SUFFIXES:
                text = self.source_text(source)
                if text is None: continue
                haystack = norm(text)
                if isinstance(record.get("line_start"), int) and isinstance(record.get("line_end"), int):
                    lines = text.splitlines(); start, end = record["line_start"], record["line_end"]
                    if self.require(1 <= start <= end <= len(lines), f"Invalid evidence line range: {anchor_id}"):
                        haystack = norm("\n".join(lines[start - 1:end]))
                self.require(quote in haystack, f"Evidence quote not found in source/range: {anchor_id}")
                record["text_verified"] = True
            elif suffix == ".pdf":
                page = record.get("page")
                if not self.require(isinstance(page, int) and not isinstance(page, bool) and page > 0, f"PDF evidence requires a positive page: {anchor_id}"): continue
                pages = self.pdf_pages(source)
                if pages is not None and page in pages:
                    page_text = pages[page]
                    self.require(quote in norm(page_text), f"PDF quote not found on extracted page {page}: {anchor_id}")
                    record["text_verified"] = True
                else:
                    record["text_verified"] = False; self.unverified_pdf = True
                    self.warn(f"PDF quote/page is unverified because actual extraction is unavailable or lacks this page: {anchor_id}")
            else:
                self.errors.append(f"Unsupported evidence source type: {anchor_id}/{suffix}"); continue
            if kind == "reference":
                key = norm(record.get("reference"))
                self.require(key in self.refs, f"Reference evidence has unknown reference field: {anchor_id}/{key}")
            if kind in {"figure", "table"}:
                label = norm(record.get("label"))
                self.require(bool(label), f"Figure/table evidence requires its visible label: {anchor_id}")
                target = norm(page_text) if page_text is not None else norm(self.source_cache.get(source, ""))
                if target: self.require(norm(label) in target, f"Figure/table label absent from source/page: {anchor_id}/{label}")
            self.anchors[anchor_id] = record
        self.passed("source_quotes_lines_and_real_pdf_pages")

    def anchor_supports_ref(self, ids: list[str], key: str) -> bool:
        return any(a in self.anchors and (a == "ref:" + key or self.anchors[a].get("reference") == key) for a in ids)


def sections(intro: str) -> tuple[dict[str, str], list[str]]:
    headings = list(re.finditer(r"^##\s+(.+?)\s*$", intro, re.M))
    found: dict[str, tuple[int, int]] = {}; errors = []
    for index, match in enumerate(headings):
        title = re.sub(r"^(?:\d+[.、)]?\s*)", "", match.group(1)).strip().strip("#* ").lower()
        part = next((p for p, aliases in PART_ALIASES.items() if title in aliases), None)
        if part:
            if part in found: errors.append(f"Duplicate required section: {part}"); continue
            end = headings[index + 1].start() if index + 1 < len(headings) else len(intro)
            found[part] = (match.end(), end)
    ordered = [p for p in PART_ALIASES if p in found]
    if ordered != list(PART_ALIASES): errors.append("Complete-introduction sections must appear once, in background/related/gap/contributions order")
    bodies = {}
    for part, (start, end) in found.items():
        body = re.sub(r"<!--.*?-->", "", intro[start:end], flags=re.S)
        body = re.sub(r"^#{3,6}\s+.*$", "", body, flags=re.M)
        bodies[part] = norm(body)
        if not bodies[part]: errors.append(f"Required section is empty: {part}")
    return bodies, errors


def citations(text: str) -> set[str]:
    keys: set[str] = set()
    for group in re.findall(r"\[([^\]]*@[A-Za-z0-9_.:-]+[^\]]*)\]", text):
        keys.update(re.findall(r"@([A-Za-z0-9_.:-]+)", group))
    for group in re.findall(r"\\cite[a-zA-Z*]*\s*(?:\[[^\]]*\]\s*)*\{([^}]+)\}", text):
        keys.update(x.strip() for x in group.split(",") if x.strip())
    return keys


def validate(audit: Audit, result: dict[str, Any], text: str, task: str, mode: str, primary: str) -> tuple[str, list[str]]:
    audit.require(result.get("case_id") == audit.case_id, "result.case_id does not match case.json/--case-id")
    if result.get("task_mode") is not None:
        audit.require(result.get("task_mode") == mode, f"result.task_mode conflicts with task-derived mode: {mode}")
    if result.get("primary_output") is not None:
        audit.require(result.get("primary_output") == primary, f"result.primary_output must be task-selected filename: {primary}")
    visible = norm(re.sub(r"<!--.*?-->", "", text, flags=re.S))
    audit.require(bool(visible), "Primary output is empty")
    no_headings = bool(re.search(r"\b(?:no|without)\s+(?:section\s+)?headings\b|不要使用?标题|不要分节", task, re.I))
    if mode == "full_introduction" and not no_headings:
        _, section_errors = sections(text); audit.errors.extend(section_errors)
        audit.passed("complete_introduction_four_sections_only_when_requested")
    else:
        audit.passed("task_mode_without_fixed_four_sections")
    minimum, maximum, unit = length_bounds(task)
    measured = length_value(text, unit)
    if minimum is not None: audit.require(measured >= minimum, f"Task explicit minimum length not met: {measured} < {minimum} {unit or 'words'}")
    if maximum is not None: audit.require(measured <= maximum, f"Task explicit maximum length exceeded: {measured} > {maximum} {unit or 'words'}")
    audit.passed("no_fixed_1000_character_threshold")
    audit.require(not re.search(r"\b(?:TODO|TBD|lorem ipsum)\b|待补|占位符", visible, re.I), "Primary output contains an unresolved placeholder")

    used = citations(text); unknown = used - set(audit.refs)
    audit.require(not unknown, f"Unknown citation keys in primary output: {sorted(unknown)}")
    source_status = result.get("source_status")
    audit.require(source_status in {"sufficient", "insufficient"}, "source_status must be sufficient or insufficient")
    insufficient = source_status == "insufficient"
    source_limitations = result.get("source_limitations")
    audit.require(isinstance(source_limitations, list), "source_limitations must be a list")
    if insufficient:
        audit.require(bool(strings(source_limitations)), "Insufficient-source mode requires explicit source_limitations")
        audit.require(isinstance(result.get("uncertainty"), list) and bool(result["uncertainty"]), "Insufficient-source mode requires uncertainty")
    if not audit.refs and mode in {"full_introduction", "related_work_only"}:
        audit.require(insufficient, "No parsed references for literature writing: use source_status=insufficient and state the evidence gap")
    audit.passed("citation_keys_and_honest_source_boundary")

    claims = result.get("claims"); claims_by_id: dict[str, dict[str, Any]] = {}
    if audit.require(isinstance(claims, list) and bool(claims), "claims must map at least one key visible statement"):
        for claim in claims:
            if not audit.require(isinstance(claim, dict), "Every claim must be an object"): continue
            cid = norm(claim.get("id"))
            if not audit.require(bool(cid) and cid not in claims_by_id, f"Claim id missing/duplicate: {cid!r}"): continue
            claims_by_id[cid] = claim
            audit.require(bool(norm(claim.get("text"))) and norm(claim.get("text")) in visible, f"Claim {cid} must be exact visible text in the primary output")
            keys = strings(claim.get("citations")); anchors = strings(claim.get("evidence_anchors"))
            audit.require(isinstance(claim.get("citations"), list) and len(keys) == len(claim["citations"]), f"Invalid citations list: {cid}")
            audit.require(isinstance(claim.get("evidence_anchors"), list) and len(anchors) == len(claim["evidence_anchors"]), f"Invalid evidence list: {cid}")
            audit.require(bool(keys or anchors or norm(claim.get("author_judgment"))), f"Claim has no citation, evidence, or marked judgment: {cid}")
            for key in keys: audit.require(key in audit.refs and key in used, f"Claim citation unknown/not visible: {cid}/{key}")
            for anchor in anchors: audit.require(anchor in audit.anchors, f"Claim uses unknown evidence anchor: {cid}/{anchor}")
    audit.passed("lightweight_visible_claim_mapping")

    evidence_records = result.get("reference_evidence", []); evidence_by_ref: dict[str, dict[str, Any]] = {}
    audit.require(isinstance(evidence_records, list), "reference_evidence must be a list")
    if isinstance(evidence_records, list):
        for item in evidence_records:
            if not audit.require(isinstance(item, dict), "reference_evidence entries must be objects"): continue
            key = norm(item.get("reference"))
            if not audit.require(bool(key) and key not in evidence_by_ref, f"Reference evidence missing/duplicate: {key!r}"): continue
            evidence_by_ref[key] = item
            audit.require(key in used and key in audit.refs, f"Reference evidence is unknown/not cited: {key}")
            for field in ("finding", "conditions", "limitations"):
                audit.require(bool(norm(item.get(field))), f"Reference evidence lacks {field}: {key}")
            anchors = strings(item.get("evidence_anchors"))
            audit.require(bool(anchors) and audit.anchor_supports_ref(anchors, key), f"Reference evidence lacks same-source anchor: {key}")
            for anchor in anchors: audit.require(anchor in audit.anchors, f"Reference evidence uses unknown anchor: {key}/{anchor}")
            if "ref:" + key in anchors and key in audit.refs and not (audit.refs[key].abstract or audit.refs[key].note):
                if not re.search(r"metadata only|not reported|仅.{0,4}元数据|未报告", norm(item.get("finding")), re.I):
                    audit.errors.append(f"Title/metadata alone cannot support a substantive attribution: {key}")
        audit.require(set(evidence_by_ref) == used, f"reference_evidence must cover each cited source once, without unrelated entries: missing={sorted(used-set(evidence_by_ref))}, extra={sorted(set(evidence_by_ref)-used)}")
    audit.passed("one_reusable_evidence_record_per_source")

    groups = result.get("related_work_groups", [])
    audit.require(isinstance(groups, list), "related_work_groups must be a list")
    comparative_group = False
    if isinstance(groups, list):
        for group in groups:
            if not audit.require(isinstance(group, dict), "Related-work group must be an object"): continue
            gid = norm(group.get("id")); keys = strings(group.get("citations")); dims = strings(group.get("shared_dimensions"))
            audit.require(bool(gid) and bool(norm(group.get("theme"))), "Group requires id and theme")
            audit.require(bool(keys) and len(set(keys)) == len(keys), f"Group needs distinct cited references: {gid}")
            audit.require(bool(dims) and len(set(dims)) == len(dims), f"Group needs actual shared dimensions: {gid}")
            comparative_group = comparative_group or (len(keys) >= 2 and len(dims) >= 2)
            for key in keys: audit.require(key in used and key in audit.refs, f"Group reference unknown/not cited: {gid}/{key}")
            group_claims = strings(group.get("claim_ids"))
            audit.require(bool(group_claims), f"Group needs claim_ids tying comparisons to visible prose: {gid}")
            for cid in group_claims: audit.require(cid in claims_by_id, f"Group uses unknown claim: {gid}/{cid}")
    if mode in {"full_introduction", "related_work_only"} and not insufficient and len(used) >= 2:
        audit.require(comparative_group, "Literature prose with two or more cited works needs one actual two-work/two-dimension group or an explicit insufficiency")
    audit.passed("grouped_comparison_without_repeated_comparison_cells")

    gaps = result.get("gaps", []); contributions = result.get("contributions", [])
    audit.require(isinstance(gaps, list), "gaps must be a list")
    audit.require(isinstance(contributions, list), "contributions must be a list")
    if mode == "full_introduction": audit.require(bool(gaps), "Complete introduction needs gap evidence or an explicit insufficient-evidence gap")
    if mode in {"full_introduction", "contribution_check"}: audit.require(bool(contributions), "This task mode needs contribution/result correspondence")
    gaps_by_id: dict[str, dict[str, Any]] = {}; contributions_by_id: dict[str, dict[str, Any]] = {}
    if isinstance(gaps, list):
        for gap in gaps:
            if not audit.require(isinstance(gap, dict), "Gap must be an object"): continue
            gid = norm(gap.get("id"))
            if not audit.require(bool(gid) and gid not in gaps_by_id, f"Gap id missing/duplicate: {gid!r}"): continue
            gaps_by_id[gid] = gap
            audit.require(norm(gap.get("statement")) in visible and bool(norm(gap.get("statement"))), f"Gap {gid} must be exact visible text")
            basis = norm(gap.get("basis")); derived = strings(gap.get("derived_from")); anchors = strings(gap.get("evidence_anchors"))
            if basis == "insufficient_evidence":
                audit.require(insufficient and not derived and not anchors and not gap.get("filled_by"), f"Evidence-gap record is only for insufficient sources and is not a research gap: {gid}"); continue
            audit.require(not insufficient and basis in GAP_BASES, f"Invalid research-gap basis: {gid}/{basis}")
            audit.require(bool(derived) and bool(anchors), f"Research gap needs derived_from and evidence_anchors: {gid}")
            for key in derived:
                audit.require(key in used and key in audit.refs, f"Gap derived from unknown/uncited work: {gid}/{key}")
                audit.require(audit.anchor_supports_ref(anchors, key), f"Gap evidence misses derived reference: {gid}/{key}")
            for anchor in anchors: audit.require(anchor in audit.anchors, f"Gap uses unknown evidence anchor: {gid}/{anchor}")
            if basis in {"common_limitation", "conflicting_conclusions"}: audit.require(len(derived) >= 2, f"Gap basis needs at least two references: {gid}")
            if basis == "common_limitation": audit.require(bool(norm(gap.get("shared_limitation"))), f"Common-limitation gap needs shared_limitation: {gid}")
            if basis == "conflicting_conclusions": audit.require(bool(norm(gap.get("conflict_dimension"))), f"Conflict gap needs conflict_dimension: {gid}")
            if basis == "uncovered_scenario": audit.require(bool(norm(gap.get("scenario"))), f"Uncovered-scenario gap needs scenario: {gid}")
    if isinstance(contributions, list):
        for contribution in contributions:
            if not audit.require(isinstance(contribution, dict), "Contribution must be an object"): continue
            cid = norm(contribution.get("id"))
            if not audit.require(bool(cid) and cid not in contributions_by_id, f"Contribution id missing/duplicate: {cid!r}"): continue
            contributions_by_id[cid] = contribution
            audit.require(norm(contribution.get("statement")) in visible and bool(norm(contribution.get("statement"))), f"Contribution {cid} must be exact visible text")
            addressed = strings(contribution.get("addresses_gaps"))
            for gid in addressed: audit.require(gid in gaps_by_id and gaps_by_id[gid].get("basis") != "insufficient_evidence", f"Contribution addresses unknown gap: {cid}/{gid}")
            anchors = strings(contribution.get("evidence_anchors"))
            audit.require(bool(anchors), f"Contribution needs manuscript/material evidence anchors: {cid}")
            kinds = set()
            for anchor in anchors:
                audit.require(anchor in audit.anchors, f"Contribution uses unknown anchor: {cid}/{anchor}")
                if anchor in audit.anchors:
                    kind = audit.anchors[anchor].get("kind"); kinds.add(kind)
                    audit.require(kind != "reference", f"Contribution cannot be supported only by others' work: {cid}/{anchor}")
            if not kinds.intersection({"figure", "table", "result"}):
                audit.require(bool(norm(contribution.get("no_artifact_reason"))), f"Contribution lacks figure/table/result anchor; provide no_artifact_reason: {cid}")
    for gid, gap in gaps_by_id.items():
        if gap.get("basis") == "insufficient_evidence": continue
        filled = set(strings(gap.get("filled_by")))
        audit.require(all(cid in contributions_by_id for cid in filled), f"Gap filled_by contains unknown contribution: {gid}")
        actual = {cid for cid, item in contributions_by_id.items() if gid in strings(item.get("addresses_gaps"))}
        audit.require(filled == actual, f"Gap/contribution links are not bidirectional: {gid}")
    audit.passed("gap_evidence_and_contribution_actual_result_correspondence")

    coverage = result.get("coverage", {})
    audit.require(isinstance(coverage, dict), "coverage must be an object when present")
    recent_requested = bool(re.search(r"\b(?:recent|latest|state[- ]of[- ]the[- ]art)\b|近期|最新|近年", task, re.I))
    if isinstance(coverage, dict):
        audit_recent = recent_requested or coverage.get("audit_recent") is True
        for category in ("key", "representative", "recent"):
            if category not in coverage: continue
            keys = strings(coverage.get(category))
            audit.require(isinstance(coverage.get(category), list) and len(keys) == len(coverage[category]), f"coverage.{category} must be a string list")
            for key in keys:
                audit.require(key in used and key in audit.refs, f"coverage.{category} contains unknown/uncited key: {key}")
                if category == "recent" and key in audit.refs:
                    since = coverage.get("recent_since"); year = audit.refs[key].year
                    audit.require(isinstance(since, int) and year is not None and year >= since, f"Recent-coverage year is invalid: {key}/{year}")
        if audit_recent:
            since = coverage.get("recent_since")
            audit.require(isinstance(since, int) and not isinstance(since, bool) and 1800 <= since <= 2200, "Requested recent audit needs coverage.recent_since")
            exclusions = coverage.get("recent_exclusions", {})
            audit.require(isinstance(exclusions, dict), "Requested recent audit needs recent_exclusions for reviewed candidates only")
            if isinstance(exclusions, dict):
                for key, reason in exclusions.items():
                    audit.require(key in audit.refs and bool(norm(reason)), f"Invalid recent exclusion/reason: {key}")
                    audit.require(key not in strings(coverage.get("recent")), f"Recent key cannot be covered and excluded: {key}")
            audit.require(bool(norm(coverage.get("note"))), "Requested recent audit needs a scoped coverage.note")
            audit.require(bool(strings(coverage.get("recent")) or exclusions), "Requested recent audit needs relevant recent citations or explicit reviewed-candidate exclusions")
        audit.passed("recent_only_when_requested_or_scoped")
    for field in ("uncertainty", "changes", "limitations"):
        audit.require(isinstance(result.get(field), list), f"result.{field} must be a list")
    if mode == "rewrite": audit.require(bool(strings(result.get("changes"))), "Rewrite mode requires a nonempty change record")
    status = "partial" if insufficient or audit.unverified_pdf or result.get("status") == "partial" else "pass"
    return status, sorted(used)


def input_inventory(root: Path, output: Path) -> list[dict[str, Any]]:
    records = []
    for path in sorted(p for p in root.rglob("*") if p.is_file() and not p.is_symlink()):
        try:
            resolved = path.resolve()
            if resolved == output or output in resolved.parents: continue
            data = path.read_bytes()
            records.append({"path": path.relative_to(root).as_posix(), "bytes": len(data), "sha256": sha256(data)})
        except OSError as exc: records.append({"path": path.name, "error": str(exc)})
    return records


def run(case_id: str, root: Path, output: Path, case_path: Path | None,
        task_path: Path | None, source_index: Path | None) -> tuple[dict[str, Any], int]:
    task = ""
    if task_path:
        try: task = task_path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeDecodeError) as exc:
            print(f"ERROR: cannot read task.md: {exc}", file=sys.stderr); return {"status": "fail", "errors": [str(exc)]}, 2
    mode = detect_mode(task); primary = primary_filename(task)
    audit = Audit(case_id, root, output, source_index)
    result_path = output / "result.json"; main_path = output / primary
    result: dict[str, Any] = {"case_id": case_id, "status": "fail"}; text = ""
    try:
        result_data = json.loads(result_path.read_text(encoding="utf-8-sig"))
        if isinstance(result_data, dict): result = result_data
        else: audit.errors.append("result.json top level must be an object")
    except FileNotFoundError: audit.errors.append("Missing result.json: write the complete deliverable before checking")
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc: audit.errors.append(f"Cannot read result.json: {exc}")
    try: text = main_path.read_text(encoding="utf-8-sig")
    except FileNotFoundError: audit.errors.append(f"Missing task-selected primary output: {primary}; checker does not generate prose")
    except (OSError, UnicodeDecodeError) as exc: audit.errors.append(f"Cannot read {primary}: {exc}")
    audit.discover_references(case_path)
    if isinstance(result, dict) and text:
        audit.build_anchors(result)
        status, used = validate(audit, result, text, task, mode, primary)
    else: status, used = "fail", []
    if audit.errors: status = "fail"
    result["case_id"] = case_id; result["status"] = status; result["task_mode"] = mode
    result["primary_output"] = primary; result["intro_md"] = primary; result["references_used"] = used
    result["reference_metadata"] = [audit.refs[key].metadata() for key in sorted(used) if key in audit.refs]
    result["sources"] = input_inventory(audit.root, audit.output)
    result["validation"] = {"checker": CHECKER_VERSION, "status": status, "task_mode": mode,
                            "primary_output": primary, "semantic_review_required": True,
                            "checks": audit.checks, "errors": audit.errors, "warnings": audit.warnings}
    limitations = result.get("limitations")
    if not isinstance(limitations, list): limitations = []
    semantic = "Automated checks verify task structure, citations, and extracted source strings, not semantic fidelity; review paraphrases, conditions, gaps, numbers, and contributions against originals."
    if semantic not in limitations: limitations.append(semantic)
    result["limitations"] = limitations
    uncertainty = result.get("uncertainty")
    if not isinstance(uncertainty, list): uncertainty = []
    if audit.unverified_pdf:
        note = "At least one PDF evidence anchor could not be checked against actual extracted page text."
        if note not in uncertainty: uncertainty.append(note)
        result["uncertainty"] = uncertainty
    output.mkdir(parents=True, exist_ok=True)
    result_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    report = {"case_id": case_id, "status": status, "task_mode": mode, "primary_output": primary,
              "semantic_review_required": True, "checks": audit.checks, "errors": audit.errors,
              "warnings": audit.warnings, "references_used": used, "reference_count": len(audit.refs)}
    (output / "audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    return report, (2 if status == "fail" else 0)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", type=Path, help="Actual case.json; its parent is the input directory")
    parser.add_argument("--input-dir", type=Path, help="Standalone input directory (with --case-id)")
    parser.add_argument("--case-id")
    parser.add_argument("--task", type=Path, help="Actual task.md; defaults to INPUT/task.md when present")
    parser.add_argument("--source-index", type=Path, help="source-index.json from extract_sources.py")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    if bool(args.case) == bool(args.input_dir): parser.error("use exactly one of --case or --input-dir")
    if args.case:
        try: case = json.loads(args.case.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
            print(f"ERROR: cannot read case.json: {exc}", file=sys.stderr); return 2
        case_id = str(case.get("case_id", case.get("id", "")))
        if not case_id: print("ERROR: case.json needs case_id or id", file=sys.stderr); return 2
        root = args.case.parent
    else:
        if not args.case_id: parser.error("--case-id is required with --input-dir")
        case_id = args.case_id; root = args.input_dir
    if not root.is_dir(): print(f"ERROR: input directory not found: {root}", file=sys.stderr); return 2
    task_path = args.task
    if task_path is None and (root / "task.md").is_file(): task_path = root / "task.md"
    try: report, code = run(case_id, root, args.output_dir, args.case, task_path, args.source_index)
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        print(json.dumps({"status": "fail", "errors": [f"Checker exception: {exc}"]}, ensure_ascii=False, indent=2)); return 2
    print(json.dumps(report, ensure_ascii=False, indent=2)); return code


if __name__ == "__main__":
    raise SystemExit(main())
