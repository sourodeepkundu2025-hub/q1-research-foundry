#!/usr/bin/env python3
"""BibTeX Version-of-Record (VoR) & Venue Hygiene Auditor for Q1 Research Foundry (V2.0).

Pure Python 3 stdlib at import time (lazy fitz/pypdfium2/pypdf only when --corpus-dir
is supplied, failing closed if no PDF backend is installed):
  - Robust .bib parser ignoring @string / @comment / @preamble
  - 100% citation usage cross-check against --tex (resolving \\input/\\include)
  - Flags placeholder/broken DOIs (*.2020.DOI, TBD, unverified, malformed DOI)
  - Flags missing required fields per entry type and duplicate keys / duplicate DOIs
  - Inventories @misc / arXiv / bioRxiv / medRxiv preprints needing live venue
    verification (fails under --forbid-preprints)
  - Optional --corpus-dir extracts page-1 PDF DOIs/years to catch VoR metadata
    mismatches AND publisher template placeholder DOIs (e.g. 10.1109/TQE.2020.DOI)
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import re
import sys
from typing import Any, Dict, List, Optional, Set, Tuple


IGNORED_BIB_TYPES = frozenset({"string", "preamble", "comment"})

REQUIRED_FIELDS: Dict[str, Tuple[str, ...]] = {
    "article": ("author", "title", "journal", "year"),
    "inproceedings": ("author", "title", "booktitle", "year"),
    "conference": ("author", "title", "booktitle", "year"),
    "proceedings": ("title", "year"),
    "book": ("title", "publisher", "year"),
    "incollection": ("author", "title", "booktitle", "year"),
    "inbook": ("title", "publisher", "year"),
    "misc": ("author", "title", "year"),
    "unpublished": ("author", "title", "year"),
    "techreport": ("author", "title", "year"),
    "phdthesis": ("author", "title", "year"),
    "mastersthesis": ("author", "title", "year"),
}

PLACEHOLDER_DOI_RE = re.compile(
    r"(?:\.DOI\b|\.20\d\d\.DOI\b|XXXX|TBD|TODO|FIXME|UNVERIFIED|PLACEHOLDER|PENDING)",
    re.IGNORECASE,
)
VALID_DOI_RE = re.compile(r"^10\.\d{4,9}/\S+$")
PDF_DOI_RE = re.compile(r"\b(10\.\d{4,9}/[^\s,;)\]>\"'\\]+)")
ARXIV_RE = re.compile(r"(?:arxiv[:\s/]*(\d{4}\.\d{4,5}(?:v\d+)?)|10\.48550/arXiv\.(\d{4}\.\d{4,5}))", re.IGNORECASE)
PREPRINT_HINT_RE = re.compile(r"\b(?:arxiv|biorxiv|medrxiv|ssrn|preprint|chemrxiv|techrxiv)\b", re.IGNORECASE)
UNVERIFIED_FIELD_RE = re.compile(r"\b(?:unverified\s+locally|TBD|TODO|FIXME|PLACEHOLDER)\b", re.IGNORECASE)
YEAR_4D_RE = re.compile(r"\b((?:19|20)\d{2})\b")
PDF_VOR_YEAR_LINE_RE = re.compile(
    r"(?:©|Copyright|Published(?:\s+online)?|Vol\.|Volume|Issue|IEEE\s+Transactions|Nature|Frontiers|Quantum\s+\d)\b[^\n]{0,80}\b((?:19|20)\d{2})\b",
    re.IGNORECASE,
)


def write_json_atomic(path: Path, payload: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(payload, encoding="utf-8", errors="replace")
    os.replace(tmp, path)


def normalize_doi(raw: str) -> str:
    s = raw.strip()
    s = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", s, flags=re.IGNORECASE)
    s = s.rstrip(".,;)>]}")
    return s.strip()


def parse_bibtex(bib_text: str) -> List[Dict[str, Any]]:
    """Pure-stdlib balanced-delimiter BibTeX parser ignoring @string/@comment/@preamble."""
    entries: List[Dict[str, Any]] = []
    n = len(bib_text)
    i = 0
    while i < n:
        at = bib_text.find("@", i)
        if at == -1:
            break
        m = re.match(r"@([A-Za-z]+)\s*([\{\(])", bib_text[at:])
        if not m:
            i = at + 1
            continue
        etype = m.group(1).lower()
        open_ch = m.group(2)
        close_ch = "}" if open_ch == "{" else ")"
        start_body = at + m.end()
        line_no = bib_text[:at].count("\n") + 1

        # Scan to matching closing delimiter
        depth = 1
        j = start_body
        in_quotes = False
        while j < n and depth > 0:
            ch = bib_text[j]
            if ch == "\\" and j + 1 < n:
                j += 2
                continue
            if ch == '"' and depth == 1:
                in_quotes = not in_quotes
            elif not in_quotes:
                if ch == open_ch:
                    depth += 1
                elif ch == close_ch:
                    depth -= 1
            j += 1
        body = bib_text[start_body : j - 1]
        i = j

        if etype in IGNORED_BIB_TYPES:
            continue

        comma_idx = body.find(",")
        if comma_idx == -1:
            continue
        key = body[:comma_idx].strip()
        fields_raw = body[comma_idx + 1 :]
        fields = parse_bib_fields(fields_raw)
        entries.append({
            "type": etype,
            "key": key,
            "line": line_no,
            "fields": fields,
        })
    return entries


def parse_bib_fields(fields_raw: str) -> Dict[str, str]:
    fields: Dict[str, str] = {}
    n = len(fields_raw)
    i = 0
    while i < n:
        while i < n and fields_raw[i] in " \t\r\n,":
            i += 1
        if i >= n:
            break
        m = re.match(r"([A-Za-z0-9_:-]+)\s*=\s*", fields_raw[i:])
        if not m:
            i += 1
            continue
        fname = m.group(1).lower()
        i += m.end()
        if i >= n:
            break

        # Parse field value (may concatenate with #)
        val_parts: List[str] = []
        while i < n:
            while i < n and fields_raw[i] in " \t\r\n":
                i += 1
            if i >= n:
                break
            ch = fields_raw[i]
            if ch == "{":
                depth = 1
                i += 1
                start = i
                while i < n and depth > 0:
                    if fields_raw[i] == "\\" and i + 1 < n:
                        i += 2
                        continue
                    if fields_raw[i] == "{":
                        depth += 1
                    elif fields_raw[i] == "}":
                        depth -= 1
                    i += 1
                val_parts.append(fields_raw[start : i - 1])
            elif ch == '"':
                i += 1
                start = i
                depth = 0
                while i < n:
                    if fields_raw[i] == "\\" and i + 1 < n:
                        i += 2
                        continue
                    if fields_raw[i] == "{":
                        depth += 1
                    elif fields_raw[i] == "}" and depth > 0:
                        depth -= 1
                    elif fields_raw[i] == '"' and depth == 0:
                        break
                    i += 1
                val_parts.append(fields_raw[start:i])
                if i < n and fields_raw[i] == '"':
                    i += 1
            else:
                start = i
                while i < n and fields_raw[i] not in ",#\r\n}":
                    i += 1
                val_parts.append(fields_raw[start:i].strip())

            while i < n and fields_raw[i] in " \t\r\n":
                i += 1
            if i < n and fields_raw[i] == "#":
                i += 1
                continue
            if i < n and fields_raw[i] == ",":
                i += 1
            break

        raw_val = " ".join(p.strip() for p in val_parts if p.strip())
        fields[fname] = re.sub(r"\s+", " ", raw_val).strip()
    return fields


def strip_tex_comments(tex: str) -> str:
    return "\n".join(re.sub(r"(?<!\\)%.*$", "", line) for line in tex.splitlines())


def collect_tex_citations(tex_path: Path, root_dir: Optional[Path] = None, stack: Optional[Set[Path]] = None) -> Set[str]:
    resolved = tex_path.resolve()
    base_root = root_dir or resolved.parent
    active = set(stack) if stack else set()
    if resolved in active:
        return set()
    active.add(resolved)

    clean = strip_tex_comments(resolved.read_text(encoding="utf-8", errors="replace"))
    cited: Set[str] = set()
    for m in re.finditer(r"\\(?:cite[a-zA-Z]*|nocite)(?:\[[^\]]*\])*\{([^}]+)\}", clean):
        for k in m.group(1).split(","):
            ks = k.strip()
            if ks and ks != "*":
                cited.add(ks)

    for m in re.finditer(r"\\(?:input|include)\{([^}]+)\}", clean):
        target_str = m.group(1).strip()
        for cand in (
            resolved.parent / target_str,
            resolved.parent / f"{target_str}.tex",
            base_root / target_str,
            base_root / f"{target_str}.tex",
        ):
            if cand.is_file():
                cited.update(collect_tex_citations(cand, base_root, active))
                break
    return cited


def extract_pdf_page1(pdf_path: Path) -> str:
    try:
        import fitz  # type: ignore

        doc = fitz.open(str(pdf_path))
        txt = doc[0].get_text("text") or "" if len(doc) > 0 else ""
        doc.close()
        return txt
    except ImportError:
        pass
    try:
        import pypdfium2 as pdfium  # type: ignore

        doc = pdfium.PdfDocument(str(pdf_path))
        txt = doc[0].get_textpage().get_text_range() or "" if len(doc) > 0 else ""
        doc.close()
        return txt
    except ImportError:
        pass
    try:
        import pypdf  # type: ignore

        reader = pypdf.PdfReader(str(pdf_path))
        return reader.pages[0].extract_text() or "" if len(reader.pages) > 0 else ""
    except ImportError as exc:
        raise RuntimeError(
            "--corpus-dir requires 'pymupdf' (fitz), 'pypdfium2', or 'pypdf' to inspect PDF page 1 (fail-closed)."
        ) from exc


def title_tokens(title: str) -> Set[str]:
    clean = re.sub(r"[{}]", "", title).lower()
    return {w for w in re.findall(r"[a-z0-9]{4,}", clean) if w not in {"with", "from", "that", "this", "using", "based", "quantum"}}


def audit_corpus_pdfs(corpus_dir: Path, entries: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    pdfs = sorted(corpus_dir.rglob("*.pdf"))
    pdf_reports: List[Dict[str, Any]] = []
    defects: List[Dict[str, Any]] = []

    doi_to_entry: Dict[str, Dict[str, Any]] = {}
    entry_title_toks: List[Tuple[Dict[str, Any], Set[str]]] = []
    for e in entries:
        doi = normalize_doi(e["fields"].get("doi", ""))
        if doi and not PLACEHOLDER_DOI_RE.search(doi):
            doi_to_entry[doi.lower()] = e
        tt = title_tokens(e["fields"].get("title", ""))
        if tt:
            entry_title_toks.append((e, tt))

    for pdf in pdfs:
        p1 = extract_pdf_page1(pdf)
        raw_dois = [normalize_doi(m.group(1)) for m in PDF_DOI_RE.finditer(p1)]
        raw_dois = list(dict.fromkeys(raw_dois))
        placeholder_dois = [d for d in raw_dois if PLACEHOLDER_DOI_RE.search(d)]
        real_dois = [d for d in raw_dois if not PLACEHOLDER_DOI_RE.search(d)]

        for pd in placeholder_dois:
            defects.append({
                "severity": "warning",
                "code": "PDF_TEMPLATE_PLACEHOLDER_DOI",
                "location": pdf.name,
                "detail": f"Publisher template placeholder DOI printed on PDF page 1: '{pd}' (real DOIs: {real_dois}).",
            })

        vor_years = sorted({int(m.group(1)) for m in PDF_VOR_YEAR_LINE_RE.finditer(p1) if 1950 <= int(m.group(1)) <= 2035})
        all_p1_years = sorted({int(y) for y in YEAR_4D_RE.findall(p1) if 1950 <= int(y) <= 2035})

        # Match PDF to a .bib entry (prefer real DOI match, fallback to title Jaccard)
        matched_entry: Optional[Dict[str, Any]] = None
        match_method = "none"
        for rd in real_dois:
            if rd.lower() in doi_to_entry:
                matched_entry = doi_to_entry[rd.lower()]
                match_method = "doi"
                break

        if matched_entry is None:
            p1_toks = title_tokens(p1[:1500])
            best_score = 0.0
            best_e: Optional[Dict[str, Any]] = None
            for e, tt in entry_title_toks:
                if not tt:
                    continue
                overlap = len(tt & p1_toks) / len(tt)
                if overlap >= 0.70 and overlap > best_score:
                    best_score = overlap
                    best_e = e
            if best_e is not None:
                matched_entry = best_e
                match_method = f"title({best_score:.2f})"

        vor_mismatches: List[str] = []
        if matched_entry is not None:
            mkey = matched_entry["key"]
            bib_doi = normalize_doi(matched_entry["fields"].get("doi", ""))
            bib_year_str = matched_entry["fields"].get("year", "")
            bib_year_m = YEAR_4D_RE.search(bib_year_str)
            bib_year = int(bib_year_m.group(1)) if bib_year_m else None

            if real_dois and bib_doi and not PLACEHOLDER_DOI_RE.search(bib_doi):
                if bib_doi.lower() not in {d.lower() for d in real_dois}:
                    msg = f"Bib key '{mkey}' DOI '{bib_doi}' != PDF page-1 VoR DOI(s) {real_dois}"
                    vor_mismatches.append(msg)
                    defects.append({
                        "severity": "error",
                        "code": "VOR_DOI_MISMATCH",
                        "location": f"{mkey} <-> {pdf.name}",
                        "detail": msg,
                    })

            if bib_year is not None and vor_years and bib_year not in vor_years and bib_year not in all_p1_years:
                msg = f"Bib key '{mkey}' year {bib_year} not in PDF page-1 VoR year(s) {vor_years}"
                vor_mismatches.append(msg)
                defects.append({
                    "severity": "error",
                    "code": "VOR_YEAR_MISMATCH",
                    "location": f"{mkey} <-> {pdf.name}",
                    "detail": msg,
                })

        pdf_reports.append({
            "pdf": pdf.name,
            "real_dois": real_dois,
            "placeholder_dois": placeholder_dois,
            "vor_years": vor_years,
            "matched_bib_key": matched_entry["key"] if matched_entry else None,
            "match_method": match_method,
            "vor_mismatches": vor_mismatches,
        })

    return pdf_reports, defects


def audit_bib(
    bib_path: Path,
    tex_path: Optional[Path],
    corpus_dir: Optional[Path],
    forbid_preprints: bool,
) -> Dict[str, Any]:
    bib_text = bib_path.read_text(encoding="utf-8", errors="replace")
    entries = parse_bibtex(bib_text)

    defects: List[Dict[str, Any]] = []
    seen_keys: Dict[str, int] = {}
    doi_owners: Dict[str, List[str]] = defaultdict(list)
    preprints_inventory: List[Dict[str, Any]] = []

    for e in entries:
        key = e["key"]
        k_low = key.lower()
        ln = e["line"]
        etype = e["type"]
        fields = e["fields"]

        # Duplicate key check
        if k_low in seen_keys:
            defects.append({
                "severity": "error",
                "code": "DUPLICATE_BIB_KEY",
                "location": f"L{ln}",
                "detail": f"Duplicate BibTeX key '{key}' (first seen at L{seen_keys[k_low]}).",
            })
        else:
            seen_keys[k_low] = ln

        # Required fields check
        req = REQUIRED_FIELDS.get(etype, ("title", "year"))
        for rf in req:
            if not fields.get(rf, "").strip():
                # Allow editor in place of author for book/inbook
                if rf == "author" and etype in ("book", "inbook") and fields.get("editor", "").strip():
                    continue
                defects.append({
                    "severity": "error",
                    "code": "MISSING_REQUIRED_FIELD",
                    "location": f"{key} (L{ln})",
                    "detail": f"@{etype} missing required field '{rf}'.",
                })

        # Placeholder / broken DOI check
        doi_raw = fields.get("doi", "").strip()
        doi_norm = normalize_doi(doi_raw) if doi_raw else ""
        if doi_raw:
            if PLACEHOLDER_DOI_RE.search(doi_raw) or not VALID_DOI_RE.match(doi_norm):
                defects.append({
                    "severity": "error",
                    "code": "PLACEHOLDER_OR_BROKEN_DOI",
                    "location": f"{key} (L{ln})",
                    "detail": f"Invalid or placeholder DOI: '{doi_raw}'",
                })
            else:
                doi_owners[doi_norm.lower()].append(key)

        # Unverified / placeholder markers in other metadata fields
        for fname in ("note", "pages", "journal", "booktitle", "howpublished", "url"):
            fval = fields.get(fname, "")
            if fval and (UNVERIFIED_FIELD_RE.search(fval) or PLACEHOLDER_DOI_RE.search(fval)):
                defects.append({
                    "severity": "error",
                    "code": "PLACEHOLDER_METADATA",
                    "location": f"{key}.{fname} (L{ln})",
                    "detail": f"Unverified/placeholder metadata in '{fname}': '{fval[:80]}'",
                })

        # Preprint inventory
        blob = " ".join(fields.get(f, "") for f in ("journal", "booktitle", "howpublished", "eprint", "doi", "url", "note"))
        arxiv_m = ARXIV_RE.search(blob)
        is_preprint = (etype == "misc") or bool(arxiv_m) or bool(PREPRINT_HINT_RE.search(blob))
        if is_preprint:
            arxiv_id = (arxiv_m.group(1) or arxiv_m.group(2)) if arxiv_m else None
            preprints_inventory.append({
                "key": key,
                "type": etype,
                "year": fields.get("year", ""),
                "title": fields.get("title", "")[:100],
                "arxiv_id": arxiv_id,
                "doi": doi_norm or None,
                "needs_live_venue_verification": True,
            })
            if forbid_preprints:
                defects.append({
                    "severity": "error",
                    "code": "FORBIDDEN_PREPRINT",
                    "location": f"{key} (L{ln})",
                    "detail": f"Preprint entry '@{etype}{{{key}}}' disallowed under --forbid-preprints.",
                })

    # Duplicate DOI check
    for doi_l, keys in doi_owners.items():
        if len(keys) > 1:
            defects.append({
                "severity": "error",
                "code": "DUPLICATE_DOI",
                "location": ", ".join(keys),
                "detail": f"Duplicate DOI '{doi_l}' shared across entries: {keys}",
            })

    # Cross-check against --tex
    tex_summary: Optional[Dict[str, Any]] = None
    if tex_path is not None:
        cited = collect_tex_citations(tex_path)
        bib_key_list = [e["key"] for e in entries]
        bib_key_set = set(bib_key_list)
        uncited = [k for k in bib_key_list if k not in cited]
        missing_in_bib = sorted(k for k in cited if k not in bib_key_set)
        tex_summary = {
            "tex_file": str(tex_path),
            "bib_entries": len(bib_key_list),
            "cited_entries": len(bib_key_set & cited),
            "uncited": uncited,
            "missing_in_bib": missing_in_bib,
        }
        for k in uncited:
            defects.append({
                "severity": "error",
                "code": "UNCITED_BIB_KEY",
                "location": bib_path.name,
                "detail": f"BibTeX key '{k}' is never cited in {tex_path.name}.",
            })
        for k in missing_in_bib:
            defects.append({
                "severity": "error",
                "code": "MISSING_BIB_KEY",
                "location": tex_path.name,
                "detail": f"Cited key '{k}' is missing from {bib_path.name}.",
            })

    # Optional --corpus-dir PDF page-1 VoR audit
    corpus_reports: Optional[List[Dict[str, Any]]] = None
    if corpus_dir is not None:
        corpus_reports, corpus_defects = audit_corpus_pdfs(corpus_dir, entries)
        defects.extend(corpus_defects)

    errors = [d for d in defects if d["severity"] == "error"]
    warnings = [d for d in defects if d["severity"] == "warning"]

    return {
        "ok": len(errors) == 0,
        "bib_file": str(bib_path),
        "entry_count": len(entries),
        "preprint_count": len(preprints_inventory),
        "preprints_inventory": preprints_inventory,
        "tex_cross_check": tex_summary,
        "corpus_vor_audit": corpus_reports,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "defects": defects,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Audit BibTeX hygiene, citation utilization, preprint inventory, and PDF page-1 VoR parity.")
    ap.add_argument("bib_file", type=Path, help="Path to target .bib file.")
    ap.add_argument("--tex", type=Path, default=None, help="Optional .tex file to verify 100%% citation usage.")
    ap.add_argument("--corpus-dir", type=Path, default=None, help="Optional directory of corpus PDFs for page-1 VoR DOI/year verification.")
    ap.add_argument("--forbid-preprints", action="store_true", help="Fail if any @misc/arXiv preprint entries exist.")
    ap.add_argument("--out", type=Path, default=None, help="Optional JSON report path.")
    args = ap.parse_args(argv)

    if not args.bib_file.is_file():
        print(json.dumps({"ok": False, "error": f"BibTeX file not found: {args.bib_file}"}), file=sys.stderr)
        return 2
    if args.tex is not None and not args.tex.is_file():
        print(json.dumps({"ok": False, "error": f"TeX file not found: {args.tex}"}), file=sys.stderr)
        return 2
    if args.corpus_dir is not None and not args.corpus_dir.is_dir():
        print(json.dumps({"ok": False, "error": f"Corpus directory not found: {args.corpus_dir}"}), file=sys.stderr)
        return 2

    try:
        report = audit_bib(
            args.bib_file.resolve(),
            tex_path=args.tex.resolve() if args.tex else None,
            corpus_dir=args.corpus_dir.resolve() if args.corpus_dir else None,
            forbid_preprints=args.forbid_preprints,
        )
    except (RuntimeError, OSError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 2

    payload = json.dumps(report, indent=2)
    if args.out:
        write_json_atomic(args.out, payload)
    print(payload)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
