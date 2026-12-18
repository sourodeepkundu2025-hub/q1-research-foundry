#!/usr/bin/env python3
"""Anti-Scoop IP Protection & Venue-Leak Scanner for Executive Professor Pitches (V2.0).

Scans 2-page professor outreach pitch TeX/MD/TXT files and companion compiled PDFs
to guarantee IP safety before sharing pre-publication research externally:
  - Generalized anti-scoop equation/weight/optimization/pseudocode/proof/source-ref
    regexes (.py, .cu, .rs, .cpp, src/, scripts/, zero project hardcoding)
  - Custom --forbid-identifier and --forbid-regex banlists
  - Full PDF text extraction across EVERY page (1..N) checking ALL leaks AND
    verifying explicit confidentiality/embargo notice on EVERY page (fail-closed
    when --pdf is supplied with no PDF text backend)
  - Exact page count check (default 2 pages)
  - Synced credentials/CRNs/secrets/paths and promotional hype word scan
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import sys
from typing import Any, Dict, List, Optional, Tuple


ANTI_SCOOP_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("algorithm_env", re.compile(r"\\begin\{(?:algorithm|algorithmic|algorithm2e)\b")),
    ("proof_env", re.compile(r"\\begin\{proof\}")),
    ("display_equation_env", re.compile(r"\\begin\{(?:equation|align|gather|eqnarray)\*?\}")),
    (
        "optimization_or_scoring_formula",
        re.compile(
            r"(?:\\arg\s*(?:min|max)\b|\\(?:min|max)_\{[^}]+\}|"
            r"\b(?:score|cost|loss|objective|penalty|utility|priority)\s*(?:\([^)]*\))?\s*=|"
            r"(?:\\mathcal\{[A-Z]\}|[JLS])_\{?[A-Za-z0-9_]+\}?\s*=[^.\n]{2,}[+\-*/])",
            re.IGNORECASE,
        ),
    ),
    (
        "tuned_weight_or_threshold",
        re.compile(
            r"(?:\b[wW]_\{?\d+\}?\s*=\s*0?\.\d+|"
            r"\b0\.\d+\s*(?:\\times|\\cdot|\*|\s+)?(?:\\bar\{|\\hat\{|\\tilde\{|[A-Za-z]_\{?[A-Za-z0-9]+\}?)\s*[+\-]\s*0\.\d+|"
            r"\\(?:alpha|beta|gamma|lambda|tau)(?:_\{?[A-Za-z0-9]+\}?)?\s*=\s*-?\d+(?:\.\d+)?)"
        ),
    ),
    (
        "source_code_ref",
        re.compile(
            r"(?:\b(?:src|scripts|lib|pkg|core|compiler|engine)/[A-Za-z0-9_./-]+\b|"
            r"\b[A-Za-z0-9][A-Za-z0-9_.-]*\.(?:py|cu|cuh|rs|cpp|cc|cxx|hpp|h|go|jl|ts|js|sh|ps1)\b)"
        ),
    ),
    ("code_definition", re.compile(r"\b(?:def|class|fn|struct|impl)\s+[A-Za-z_][A-Za-z0-9_]*\s*[\(\{:]")),
)

HYPE_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("flagship", re.compile(r"\bflagship\b", re.IGNORECASE)),
    ("unanimous_dominance", re.compile(r"\bunanimous\s+dominance\b", re.IGNORECASE)),
    ("sweeps_competitor", re.compile(r"\bsweeps\s+(?:every|all)\b", re.IGNORECASE)),
    ("decisive_findings", re.compile(r"\bdecisive\s+findings?\b", re.IGNORECASE)),
    ("slashes", re.compile(r"\bslash(?:es|ed|ing)?\b", re.IGNORECASE)),
    ("resolves_regime_boundary", re.compile(r"\bresolves\s+the\s+regime\s+boundary\b", re.IGNORECASE)),
    ("physics_grounded", re.compile(r"\bphysics[- ]grounded\b", re.IGNORECASE)),
    ("first_of_its_kind", re.compile(r"\bfirst[- ]of[- ]its[- ]kind\b", re.IGNORECASE)),
)

SECRET_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("cloud_crn", re.compile(r"crn:v1:", re.IGNORECASE)),
    ("api_key", re.compile(r"api[_-]?key\s*[:=]", re.IGNORECASE)),
    (
        "runtime_job_id",
        re.compile(
            r'(?:"(?:runtime_)?job_id"\s*:\s*"|\b(?:runtime_)?job_id\s*[:=]\s*[\'"]?)'
            r"(?!REDACTED|SANITISED|SANITIZED|NONE)[A-Za-z0-9_-]{8,}",
            re.IGNORECASE,
        ),
    ),
    ("github_pat", re.compile(r"\b(?:ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("openai_key", re.compile(r"\bsk-[A-Za-z0-9]{24,}\b")),
    ("bearer_token", re.compile(r"\bBearer\s+[A-Za-z0-9._-]{16,}\b")),
    ("qiskit_cred_file", re.compile(r"qiskit-ibm\.json", re.IGNORECASE)),
    ("windows_user_path", re.compile(r"[A-Za-z]:(?:\\{1,2}|/)Users(?:\\{1,2}|/)", re.IGNORECASE)),
)

CONFIDENTIAL_RE = re.compile(
    r"\b(?:confidential|pre-publication|embargo(?:ed)?|do\s+not\s+distribute|under\s+preparation)\b",
    re.IGNORECASE,
)


def write_json_atomic(path: Path, payload: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(payload, encoding="utf-8", errors="replace")
    os.replace(tmp, path)


def extract_pdf_pages(pdf_path: Path) -> Optional[List[str]]:
    """Extract per-page text lazily using pypdfium2, fitz, or pypdf. Returns None if no backend installed."""
    try:
        import pypdfium2 as pdfium  # type: ignore

        doc = pdfium.PdfDocument(str(pdf_path))
        pages = [doc[i].get_textpage().get_text_range() or "" for i in range(len(doc))]
        doc.close()
        return pages
    except ImportError:
        pass
    try:
        import fitz  # type: ignore

        doc = fitz.open(str(pdf_path))
        pages = [page.get_text("text") or "" for page in doc]
        doc.close()
        return pages
    except ImportError:
        pass
    try:
        import pypdf  # type: ignore

        reader = pypdf.PdfReader(str(pdf_path))
        return [page.extract_text() or "" for page in reader.pages]
    except ImportError:
        return None


def scan_text_block(
    text: str,
    raw: str,
    extra_forbid: List[str],
    extra_regexes: List[Tuple[str, re.Pattern[str]]],
    location_prefix: str = "",
) -> List[Dict[str, Any]]:
    defects: List[Dict[str, Any]] = []

    def _loc(base_text: str, pos: int) -> Any:
        ln = base_text[:pos].count("\n") + 1
        return f"{location_prefix}L{ln}" if location_prefix else ln

    for name, pat in ANTI_SCOOP_PATTERNS:
        for m in pat.finditer(text):
            defects.append({"code": f"ANTISCOOP_{name.upper()}", "line": _loc(text, m.start()), "match": m.group(0)[:80]})

    for ident in extra_forbid:
        for m in re.finditer(re.escape(ident), text):
            defects.append({"code": "ANTISCOOP_CUSTOM_IDENTIFIER", "line": _loc(text, m.start()), "match": m.group(0)[:80]})

    for rname, pat in extra_regexes:
        for m in pat.finditer(text):
            defects.append({"code": "ANTISCOOP_CUSTOM_REGEX", "line": _loc(text, m.start()), "match": f"{rname}: {m.group(0)[:60]}"})

    for name, pat in HYPE_PATTERNS:
        for m in pat.finditer(text):
            defects.append({"code": f"HYPE_{name.upper()}", "line": _loc(text, m.start()), "match": m.group(0)[:80]})

    for name, pat in SECRET_PATTERNS:
        for m in pat.finditer(raw):
            defects.append({"code": f"SECRET_{name.upper()}", "line": _loc(raw, m.start()), "match": "redacted"})

    return defects


def scan_file(
    path: Path,
    require_confidential: bool,
    extra_forbid: List[str],
    extra_regexes: List[Tuple[str, re.Pattern[str]]],
) -> Dict[str, Any]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    text = "\n".join(re.sub(r"(?<!\\)%.*$", "", ln) for ln in raw.splitlines()) if path.suffix.lower() == ".tex" else raw

    defects = scan_text_block(text, raw, extra_forbid, extra_regexes)
    has_conf = bool(CONFIDENTIAL_RE.search(text))
    if require_confidential and not has_conf:
        defects.append({"code": "MISSING_CONFIDENTIALITY_NOTICE", "line": 1, "match": "none"})

    return {
        "file": str(path),
        "has_confidentiality_notice": has_conf,
        "defect_count": len(defects),
        "defects": defects,
        "ok": len(defects) == 0,
    }


def audit_pdf(
    pdf_path: Path,
    exact_pages: int,
    require_confidential: bool,
    extra_forbid: List[str],
    extra_regexes: List[Tuple[str, re.Pattern[str]]],
) -> Dict[str, Any]:
    if not pdf_path.is_file():
        return {"checked": True, "ok": False, "error": f"PDF not found: {pdf_path}"}
    pages_text = extract_pdf_pages(pdf_path)
    if pages_text is None:
        return {
            "checked": True,
            "pdf": str(pdf_path),
            "ok": False,
            "error": "PDF text/page audit requires 'pypdfium2', 'pymupdf' (fitz), or 'pypdf' (fail-closed).",
        }
    page_count = len(pages_text)
    pdf_defects: List[Dict[str, Any]] = []
    missing_conf_pages: List[int] = []

    for idx, ptxt in enumerate(pages_text, start=1):
        page_hits = scan_text_block(ptxt, ptxt, extra_forbid, extra_regexes, location_prefix=f"p{idx}:")
        for h in page_hits:
            h["page"] = idx
            pdf_defects.append(h)
        if require_confidential and not CONFIDENTIAL_RE.search(ptxt):
            missing_conf_pages.append(idx)
            pdf_defects.append({
                "code": "PDF_PAGE_MISSING_CONFIDENTIALITY",
                "page": idx,
                "line": f"p{idx}:L1",
                "match": f"No confidentiality/embargo notice on page {idx}",
            })

    pages_ok = (page_count == exact_pages)
    if not pages_ok:
        pdf_defects.append({
            "code": "PDF_PAGE_COUNT_MISMATCH",
            "page": 0,
            "line": "pdf",
            "match": f"pages={page_count} != expected={exact_pages}",
        })

    return {
        "checked": True,
        "pdf": str(pdf_path),
        "pages": page_count,
        "expected_pages": exact_pages,
        "pages_ok": pages_ok,
        "missing_confidentiality_pages": missing_conf_pages,
        "defect_count": len(pdf_defects),
        "defects": pdf_defects,
        "ok": pages_ok and len(pdf_defects) == 0,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Scan professor pitch files, outreach emails, and PDFs for IP/anti-scoop leaks (V2.0).")
    ap.add_argument("files", nargs="+", type=Path, help="Pitch .tex and/or outreach .md/.txt files to scan.")
    ap.add_argument("--pdf", type=Path, default=None, help="Optional compiled pitch PDF to verify page count, text leaks, and per-page confidentiality.")
    ap.add_argument("--exact-pages", type=int, default=2, help="Required page count for --pdf (default 2).")
    ap.add_argument("--forbid-identifier", nargs="*", default=[], help="Optional project-specific internal symbol names to block.")
    ap.add_argument("--forbid-regex", nargs="*", default=[], help="Optional custom regex patterns to block across files and PDF text.")
    ap.add_argument("--no-require-confidential", action="store_true")
    ap.add_argument("--out", type=Path, default=None, help="Optional JSON report path.")
    args = ap.parse_args(argv)

    compiled_regexes: List[Tuple[str, re.Pattern[str]]] = []
    for idx, pat_str in enumerate(args.forbid_regex, start=1):
        try:
            compiled_regexes.append((f"forbid_regex_{idx}", re.compile(pat_str, re.IGNORECASE)))
        except re.error as exc:
            print(json.dumps({"ok": False, "error": f"Invalid --forbid-regex '{pat_str}': {exc}"}), file=sys.stderr)
            return 2

    results = []
    for f in args.files:
        fp = f.resolve()
        if not fp.is_file():
            print(json.dumps({"ok": False, "error": f"File not found: {fp}"}), file=sys.stderr)
            return 2
        results.append(
            scan_file(
                fp,
                require_confidential=(not args.no_require_confidential and fp.suffix.lower() == ".tex"),
                extra_forbid=args.forbid_identifier,
                extra_regexes=compiled_regexes,
            )
        )

    pdf_check: Dict[str, Any] = {"checked": False, "ok": True}
    if args.pdf is not None:
        pdf_check = audit_pdf(
            args.pdf.resolve(),
            exact_pages=args.exact_pages,
            require_confidential=(not args.no_require_confidential),
            extra_forbid=args.forbid_identifier,
            extra_regexes=compiled_regexes,
        )

    ok = all(r["ok"] for r in results) and pdf_check["ok"]
    report = {"ok": ok, "files": results, "pdf_check": pdf_check}
    payload = json.dumps(report, indent=2)
    if args.out:
        write_json_atomic(args.out, payload)
    print(payload)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
