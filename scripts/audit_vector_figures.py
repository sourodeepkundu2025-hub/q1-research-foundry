#!/usr/bin/env python3
"""Deterministic Vector Figure Auditor & 3x PNG Renderer for Q1 Research Foundry (V2.0).

Validates a directory (or single file) of vector figure PDFs:
  - PDF header/EOF integrity, exact 1-page check, point dimensions, SHA-256
  - Synced secret/CRN/PAT/token/job-ID/path & promotional-hype text leak scan
  - Embedded PDF text layer AND filename scan for tracker jargon / custom regexes
  - Optional minimum print font size check (--min-font-pt via PyMuPDF spans)
  - Optional panel-case enforcement (--check-panel-case upper|lower)
  - Fail-closed cross-paper color palette hex isolation (--forbid-hex REQUIRES a
    valid --source-dir), catching #RRGGBB, TikZ {HTML}{RRGGBB}/[HTML]{RRGGBB},
    and normalized RGB float tuples (r, g, b)
  - Optional high-DPI PNG rendering via pypdfium2 or PyMuPDF (fitz)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from typing import Any, Dict, List, Optional, Set, Tuple


LEAK_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("cloud_crn", re.compile(r"crn:v1:", re.IGNORECASE)),
    ("api_key", re.compile(r"api[_-]?key\s*[:=]", re.IGNORECASE)),
    ("github_pat", re.compile(r"\b(?:ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("openai_key", re.compile(r"\bsk-[A-Za-z0-9]{24,}\b")),
    ("bearer_token", re.compile(r"\bBearer\s+[A-Za-z0-9._-]{16,}\b")),
    (
        "runtime_job_id",
        re.compile(
            r'(?:"(?:runtime_)?job_id"\s*:\s*"|\b(?:runtime_)?job_id\s*[:=]\s*[\'"]?)'
            r"(?!REDACTED|SANITISED|SANITIZED|NONE)[A-Za-z0-9_-]{8,}",
            re.IGNORECASE,
        ),
    ),
    ("qiskit_cred_file", re.compile(r"qiskit-ibm\.json", re.IGNORECASE)),
    ("windows_user_path", re.compile(r"[A-Za-z]:(?:\\{1,2}|/)Users(?:\\{1,2}|/)", re.IGNORECASE)),
    ("hype_flagship", re.compile(r"\bflagship\b", re.IGNORECASE)),
    ("hype_dominance", re.compile(r"\bunanimous\s+dominance\b", re.IGNORECASE)),
    ("hype_sweeps", re.compile(r"\bsweeps\s+(?:every|all)\b", re.IGNORECASE)),
    ("hype_decisive", re.compile(r"\bdecisive\s+findings?\b", re.IGNORECASE)),
    ("hype_slashes", re.compile(r"\bslash(?:es|ed|ing)?\b", re.IGNORECASE)),
    ("hype_regime", re.compile(r"\bresolves\s+the\s+regime\s+boundary\b", re.IGNORECASE)),
    ("hype_physics_grounded", re.compile(r"\bphysics[- ]grounded\b", re.IGNORECASE)),
    ("hype_first_of_its_kind", re.compile(r"\bfirst[- ]of[- ]its[- ]kind\b", re.IGNORECASE)),
    ("todo_marker", re.compile(r"\b(?:TODO|FIXME|TBD)\b")),
)

TRACKER_JARGON_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("tracker_hypothesis", re.compile(r"(?<![A-Za-z0-9])H[0-9](?![A-Za-z0-9])")),
    ("tracker_eval_code", re.compile(r"(?<![A-Za-z0-9])EC[-_]\d+[a-z]?(?![A-Za-z0-9])")),
    ("tracker_claim_id", re.compile(r"(?<![A-Za-z0-9])C0[1-9](?![A-Za-z0-9])")),
    ("tracker_prefix", re.compile(r"(?<![A-Za-z0-9])(?:KILL|NEG|BAN|EXP|CCF|PIPE)[-_][A-Za-z0-9_-]+")),
    ("tracker_wave_gate", re.compile(r"(?<![A-Za-z0-9])(?:Wave[\s_]+\d+|Gate[\s_]+G-?\d+)(?![A-Za-z0-9])", re.IGNORECASE)),
    ("tracker_ephemeral_ver", re.compile(r"(?:^|[_\-\s])v[12](?:[_\-\s.]|$)", re.IGNORECASE)),
    ("tracker_schema_key", re.compile(r"\b(?:qpu_jobs_submitted|method_promoted|SamplerV2|frozen\s+baseline)\b")),
)

HEX_COLOR_RE = re.compile(r"#([0-9A-Fa-f]{6})\b")
TIKZ_HTML_HEX_RE = re.compile(r"(?:\{HTML\}|\[HTML\])\s*\{([0-9A-Fa-f]{6})\}", re.IGNORECASE)
RGB_TUPLE_RE = re.compile(
    r"\(\s*(0(?:\.\d+)?|1(?:\.0+)?)\s*,\s*(0(?:\.\d+)?|1(?:\.0+)?)\s*,\s*(0(?:\.\d+)?|1(?:\.0+)?)\s*\)"
)

STANDALONE_UPPER_PANEL_RE = re.compile(r"(?:^|[\s\n])\(([A-H])\)(?:$|[\s\n,.:])")
STANDALONE_LOWER_PANEL_RE = re.compile(r"(?:^|[\s\n])\(([a-h])\)(?:$|[\s\n,.:])")


def write_json_atomic(path: Path, payload: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(payload, encoding="utf-8", errors="replace")
    os.replace(tmp, path)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def inspect_pdf_and_render(
    pdf_path: Path,
    png_dir: Optional[Path],
    scale: float,
    forbid_tracker_jargon: bool,
    forbid_text_regexes: List[Tuple[str, re.Pattern[str]]],
    min_font_pt: Optional[float],
    check_panel_case: Optional[str],
) -> Dict[str, Any]:
    raw = pdf_path.read_bytes()
    valid_pdf = raw.startswith(b"%PDF-") and (b"%%EOF" in raw[-1024:])
    text = ""
    width_pt: Optional[float] = None
    height_pt: Optional[float] = None
    page_count = 0
    png_out: Optional[str] = None
    renderer = "none"

    text_extracted = False
    render_error: Optional[str] = None
    min_font_observed: Optional[float] = None
    small_font_spans: List[Dict[str, Any]] = []

    # Try pypdfium2 -> fitz -> pypdf for page count, size, text, and PNG rendering
    try:
        import pypdfium2 as pdfium  # type: ignore

        doc = pdfium.PdfDocument(str(pdf_path))
        page_count = len(doc)
        text_extracted = True
        if page_count > 0:
            w, h = doc[0].get_size()
            width_pt, height_pt = round(float(w), 1), round(float(h), 1)
            text = "\n".join(doc[i].get_textpage().get_text_range() or "" for i in range(page_count))
            if png_dir is not None:
                png_dir.mkdir(parents=True, exist_ok=True)
                img = doc[0].render(scale=scale).to_pil()
                out_file = png_dir / f"{pdf_path.stem}.png"
                img.save(out_file)
                png_out = str(out_file)
                renderer = "pypdfium2"
        doc.close()
    except ImportError:
        try:
            import fitz  # type: ignore

            doc = fitz.open(str(pdf_path))
            page_count = len(doc)
            text_extracted = True
            if page_count > 0:
                rect = doc[0].rect
                width_pt, height_pt = round(float(rect.width), 1), round(float(rect.height), 1)
                text = "\n".join(page.get_text("text") or "" for page in doc)
                if png_dir is not None:
                    png_dir.mkdir(parents=True, exist_ok=True)
                    pix = doc[0].get_pixmap(matrix=fitz.Matrix(scale, scale))
                    out_file = png_dir / f"{pdf_path.stem}.png"
                    pix.save(str(out_file))
                    png_out = str(out_file)
                    renderer = "pymupdf"
            doc.close()
        except ImportError:
            try:
                import pypdf  # type: ignore

                reader = pypdf.PdfReader(str(pdf_path))
                page_count = len(reader.pages)
                text_extracted = True
                if page_count > 0:
                    mb = reader.pages[0].mediabox
                    width_pt, height_pt = round(float(mb.width), 1), round(float(mb.height), 1)
                    text = "\n".join(p.extract_text() or "" for p in reader.pages)
                if png_dir is not None:
                    render_error = "PNG rendering requested via --png-dir requires 'pypdfium2' or 'pymupdf' (fitz)."
            except ImportError:
                render_error = (
                    "PDF text/page audit requires 'pypdfium2', 'pymupdf' (fitz), or 'pypdf' "
                    "(fail-closed: cannot certify leaks or page count without a PDF backend)."
                )

    # Optional --min-font-pt inspection via fitz spans (fail-closed if fitz missing)
    if min_font_pt is not None and valid_pdf and page_count > 0:
        try:
            import fitz  # type: ignore

            doc = fitz.open(str(pdf_path))
            for p_idx, page in enumerate(doc, start=1):
                pdict = page.get_text("dict")
                for blk in pdict.get("blocks", []):
                    for ln in blk.get("lines", []):
                        for sp in ln.get("spans", []):
                            stxt = (sp.get("text") or "").strip()
                            if not stxt:
                                continue
                            sz = round(float(sp.get("size", 0.0)), 2)
                            if min_font_observed is None or sz < min_font_observed:
                                min_font_observed = sz
                            if sz < min_font_pt:
                                small_font_spans.append({"page": p_idx, "size_pt": sz, "text": stxt[:40]})
            doc.close()
        except ImportError:
            render_error = (render_error + " " if render_error else "") + (
                "--min-font-pt requires 'pymupdf' (fitz) to inspect font span sizes (fail-closed)."
            )

    leaks: List[Dict[str, str]] = []
    # Scan embedded PDF text layer AND filename
    scan_targets = [("pdf_text", text), ("filename", pdf_path.name)]

    for source_kind, content in scan_targets:
        for name, pat in LEAK_PATTERNS:
            m = pat.search(content)
            if m:
                leaks.append({
                    "rule": name,
                    "source": source_kind,
                    "match": "redacted" if name in ("cloud_crn", "api_key", "github_pat", "openai_key", "bearer_token", "runtime_job_id") else m.group(0),
                })

        if forbid_tracker_jargon:
            for name, pat in TRACKER_JARGON_PATTERNS:
                m = pat.search(content)
                if m:
                    leaks.append({"rule": name, "source": source_kind, "match": m.group(0).strip()})

        for name, pat in forbid_text_regexes:
            m = pat.search(content)
            if m:
                leaks.append({"rule": name, "source": source_kind, "match": m.group(0)[:60]})

    if small_font_spans:
        leaks.append({
            "rule": "min_font_pt",
            "source": "pdf_font_spans",
            "match": f"min={min_font_observed}pt < floor={min_font_pt}pt ({len(small_font_spans)} spans)",
        })

    if check_panel_case == "upper":
        m = STANDALONE_LOWER_PANEL_RE.search(text)
        if m:
            leaks.append({"rule": "panel_case_mismatch", "source": "pdf_text", "match": f"expected upper, found ({m.group(1)})"})
    elif check_panel_case == "lower":
        m = STANDALONE_UPPER_PANEL_RE.search(text)
        if m:
            leaks.append({"rule": "panel_case_mismatch", "source": "pdf_text", "match": f"expected lower, found ({m.group(1)})"})

    render_ok = (png_dir is None) or (png_out is not None)
    return {
        "file": pdf_path.name,
        "path": str(pdf_path),
        "bytes": len(raw),
        "sha256": sha256_bytes(raw),
        "valid_pdf": valid_pdf,
        "text_extracted": text_extracted,
        "pages": page_count,
        "size_pt": [width_pt, height_pt],
        "min_font_pt_observed": min_font_observed,
        "small_font_spans": small_font_spans[:15],
        "leaks": leaks,
        "png_preview": png_out,
        "renderer": renderer,
        "error": render_error,
        "ok": valid_pdf and text_extracted and (page_count == 1) and len(leaks) == 0 and render_ok and (render_error is None),
    }


def hex_to_rgb_unit(hex6: str) -> Tuple[float, float, float]:
    return (
        int(hex6[0:2], 16) / 255.0,
        int(hex6[2:4], 16) / 255.0,
        int(hex6[4:6], 16) / 255.0,
    )


def check_palette_isolation(source_files: List[Path], forbidden_hex: Set[str]) -> List[Dict[str, Any]]:
    hits: List[Dict[str, Any]] = []
    if not forbidden_hex:
        return hits
    norm_forbid = {h.lstrip("#").upper() for h in forbidden_hex if re.fullmatch(r"#?[0-9A-Fa-f]{6}", h)}
    rgb_targets = {c: hex_to_rgb_unit(c) for c in norm_forbid}

    for sf in source_files:
        if not sf.is_file():
            continue
        txt = sf.read_text(encoding="utf-8", errors="replace")
        found: Set[str] = set()
        for m in HEX_COLOR_RE.finditer(txt):
            c = m.group(1).upper()
            if c in norm_forbid:
                found.add(c)
        for m in TIKZ_HTML_HEX_RE.finditer(txt):
            c = m.group(1).upper()
            if c in norm_forbid:
                found.add(c)
        for m in RGB_TUPLE_RE.finditer(txt):
            r, g, b = float(m.group(1)), float(m.group(2)), float(m.group(3))
            for c, (tr, tg, tb) in rgb_targets.items():
                if abs(r - tr) <= 0.004 and abs(g - tg) <= 0.004 and abs(b - tb) <= 0.004:
                    found.add(c)
        if found:
            hits.append({"file": str(sf), "forbidden_hex_hits": [f"#{c}" for c in sorted(found)]})
    return hits


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Audit vector figure PDFs, embedded text, palettes, and 3x PNG previews (V2.0).")
    ap.add_argument("target", type=Path, help="Figure PDF file or directory containing figure PDFs.")
    ap.add_argument("--png-dir", type=Path, default=None, help="Optional scratch directory for rendered PNG previews.")
    ap.add_argument("--scale", type=float, default=3.0, help="Render scale factor (default 3.0 = ~216 DPI).")
    ap.add_argument("--forbid-hex", nargs="*", default=[], help="Hex colors (e.g. #1F77B4) disallowed in --source-dir files.")
    ap.add_argument("--source-dir", type=Path, default=None, help="Source dir (.py/.tex/.sty/.tikz/.svg) required when --forbid-hex is set.")
    ap.add_argument("--forbid-tracker-jargon", action="store_true", help="Flag tracker IDs (H0..H9, EC-*, C0*, KILL-*, Wave *) in PDF text/filenames.")
    ap.add_argument("--forbid-text-regex", nargs="*", default=[], help="Custom regex(es) forbidden inside PDF embedded text or filenames.")
    ap.add_argument("--min-font-pt", type=float, default=None, help="Minimum allowed print font size in points (uses PyMuPDF spans).")
    ap.add_argument("--check-panel-case", choices=("upper", "lower"), default=None, help="Enforce (A)-(H) or (a)-(h) panel labels inside PDF text.")
    ap.add_argument("--out", type=Path, default=None, help="Optional JSON manifest output path.")
    args = ap.parse_args(argv)

    # Fail-closed check: --forbid-hex REQUIRES an existing --source-dir
    if args.forbid_hex:
        if args.source_dir is None or not args.source_dir.is_dir():
            err_report = {
                "ok": False,
                "error": "--forbid-hex requires a valid existing --source-dir directory (fail-closed).",
                "source_dir": str(args.source_dir) if args.source_dir else None,
            }
            payload = json.dumps(err_report, indent=2)
            if args.out:
                write_json_atomic(args.out, payload)
            print(payload)
            return 2

    compiled_text_regexes: List[Tuple[str, re.Pattern[str]]] = []
    for idx, pat_str in enumerate(args.forbid_text_regex, start=1):
        try:
            compiled_text_regexes.append((f"forbid_text_regex_{idx}", re.compile(pat_str, re.IGNORECASE)))
        except re.error as exc:
            print(json.dumps({"ok": False, "error": f"Invalid --forbid-text-regex '{pat_str}': {exc}"}), file=sys.stderr)
            return 2

    target = args.target.resolve()
    if target.is_file():
        pdfs = [target]
    elif target.is_dir():
        pdfs = sorted(target.glob("*.pdf"))
    else:
        print(json.dumps({"ok": False, "error": f"Target not found: {target}"}), file=sys.stderr)
        return 2

    records = [
        inspect_pdf_and_render(
            p,
            args.png_dir.resolve() if args.png_dir else None,
            args.scale,
            forbid_tracker_jargon=args.forbid_tracker_jargon,
            forbid_text_regexes=compiled_text_regexes,
            min_font_pt=args.min_font_pt,
            check_panel_case=args.check_panel_case,
        )
        for p in pdfs
    ]

    palette_hits: List[Dict[str, Any]] = []
    if args.forbid_hex and args.source_dir is not None:
        src_root = args.source_dir.resolve()
        src_files: List[Path] = []
        for ext in ("*.py", "*.tex", "*.sty", "*.tikz", "*.svg"):
            src_files.extend(src_root.rglob(ext))
        palette_hits = check_palette_isolation(sorted(set(src_files)), set(args.forbid_hex))

    all_ok = all(r["ok"] for r in records) and len(palette_hits) == 0 and len(records) > 0
    report = {
        "ok": all_ok,
        "figure_count": len(records),
        "failed_figures": [r["file"] for r in records if not r["ok"]],
        "palette_isolation_hits": palette_hits,
        "figures": records,
    }
    payload = json.dumps(report, indent=2)
    if args.out:
        write_json_atomic(args.out, payload)
    print(payload)
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
