#!/usr/bin/env python3
"""Isolated Clean-Room LaTeX Builder & Gate-5 Log Auditor (V2.0).

Compiles any LaTeX manuscript (.tex or Overleaf .zip) in an isolated temporary
directory so zero auxiliary build debris (.aux/.log/.bbl/.blg/.out/.synctex.gz)
ever touches the source tree.
Parses pdflatex and bibtex/biber logs deterministically for:
  - Exit codes across all passes (pdflatex -> bibtex/biber -> pdflatex -> pdflatex)
  - Zero LaTeX errors, zero LaTeX warnings (incl. LaTeX Font Warning!)
  - Comment-stripped \\bibliography{} / \\addbibresource{} detection
  - --overleaf-zip unpack-and-verify mode (1 root .tex, 0 aux debris, clean build)
  - Multi-suffix debris detection ("".join(p.suffixes).lower() for .synctex.gz)
  - Exact page count (--max-pages / --exact-pages)
  - Atomic --copy-pdf strictly gated on ok == True
  - Optional per-page PNG rendering (--png-dir)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Optional, Tuple
import zipfile


AUX_DEBRIS_EXTS = frozenset({
    ".aux", ".log", ".bbl", ".blg", ".out", ".toc", ".lof", ".lot",
    ".fls", ".fdb_latexmk", ".synctex.gz", ".nav", ".snm", ".vrb",
    ".loa", ".spl", ".dvi", ".ps", ".bcf", ".run.xml",
})

BENIGN_CLASS_WARNING_RES = (
    re.compile(r"Package caption Warning: Unknown document class.*quantumarticle", re.IGNORECASE),
    re.compile(r"Package nameref Warning: The definition of \\label has changed", re.IGNORECASE),
)

RAW_WARNING_RE = re.compile(
    r"^(?:LaTeX(?:\s+[A-Za-z0-9_-]+)?|Package\s+[A-Za-z0-9_-]+|Class\s+[A-Za-z0-9_-]+)\s+Warning:.*$",
    re.MULTILINE,
)


def write_json_atomic(path: Path, payload: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(payload, encoding="utf-8", errors="replace")
    os.replace(tmp, path)


def is_aux_debris(path: Path) -> bool:
    suffix_chain = "".join(path.suffixes).lower()
    if path.suffix.lower() in AUX_DEBRIS_EXTS:
        return True
    return any(suffix_chain.endswith(ext) for ext in AUX_DEBRIS_EXTS if ext.count(".") > 1)


def strip_tex_comments(tex_content: str) -> str:
    return "\n".join(re.sub(r"(?<!\\)%.*$", "", line) for line in tex_content.splitlines())


def detect_bib_engine(tex_content: str, no_bibtex: bool) -> Tuple[bool, Optional[str]]:
    """Detect whether comment-stripped TeX invokes BibTeX or Biber."""
    if no_bibtex:
        return False, None
    clean = strip_tex_comments(tex_content)
    if re.search(r"\\addbibresource(?:\[[^\]]*\])?\{[^}]+\}", clean):
        return True, "biber"
    if re.search(r"\\bibliography\{[^}]+\}", clean):
        return True, "bibtex"
    return False, None


def find_tex_bin(explicit_bin: Optional[str]) -> Optional[Path]:
    if explicit_bin:
        p = Path(explicit_bin)
        if p.is_dir():
            return p
    if shutil.which("pdflatex"):
        return Path(shutil.which("pdflatex") or "").parent
    candidates = [
        Path.home() / "AppData" / "Roaming" / "TinyTeX" / "bin" / "windows",
        Path.home() / "AppData" / "Roaming" / "TinyTeX" / "bin" / "win32",
    ]
    for c in candidates:
        if (c / "pdflatex.exe").is_file() or (c / "pdflatex").is_file():
            return c
    return None


def run_step(cmd: List[str], cwd: Path, env: Dict[str, str]) -> Dict[str, Any]:
    proc = subprocess.run(cmd, cwd=str(cwd), env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return {"cmd": cmd, "returncode": proc.returncode, "stdout_tail": proc.stdout[-1500:], "stderr_tail": proc.stderr[-800:]}


def count_pdf_pages_and_render(pdf_path: Path, log_text: str, png_dir: Optional[Path], scale: float) -> Dict[str, Any]:
    pages = 0
    pngs: List[str] = []
    undef_pdf_hits = 0
    render_error: Optional[str] = None
    undef_re = re.compile(r"(?:\?\?|\[\s*\?\s*\])")
    try:
        import pypdfium2 as pdfium  # type: ignore

        doc = pdfium.PdfDocument(str(pdf_path))
        pages = len(doc)
        if png_dir is not None:
            png_dir.mkdir(parents=True, exist_ok=True)
        for i in range(pages):
            txt = doc[i].get_textpage().get_text_range() or ""
            undef_pdf_hits += len(undef_re.findall(txt))
            if png_dir is not None:
                out = png_dir / f"page_{i+1:02d}.png"
                doc[i].render(scale=scale).to_pil().save(out)
                pngs.append(str(out))
        doc.close()
    except ImportError:
        try:
            import fitz  # type: ignore

            doc = fitz.open(str(pdf_path))
            pages = len(doc)
            if png_dir is not None:
                png_dir.mkdir(parents=True, exist_ok=True)
            for i in range(pages):
                txt = doc[i].get_text("text") or ""
                undef_pdf_hits += len(undef_re.findall(txt))
                if png_dir is not None:
                    out = png_dir / f"page_{i+1:02d}.png"
                    doc[i].get_pixmap(matrix=fitz.Matrix(scale, scale)).save(str(out))
                    pngs.append(str(out))
            doc.close()
        except ImportError:
            if png_dir is not None:
                render_error = "PNG rendering requested via --png-dir requires 'pypdfium2' or 'pymupdf' (fitz)."
            try:
                import pypdf  # type: ignore

                reader = pypdf.PdfReader(str(pdf_path))
                pages = len(reader.pages)
                for page in reader.pages:
                    txt = page.extract_text() or ""
                    undef_pdf_hits += len(undef_re.findall(txt))
            except ImportError:
                pass
    if pages == 0 and log_text:
        m = re.search(r"Output written on [^\n]+\((\d+)\s+pages?", log_text)
        if m:
            pages = int(m.group(1))
    return {"pages": pages, "undef_pdf_hits": undef_pdf_hits, "rendered_pngs": pngs, "render_error": render_error}


def parse_logs(log_text: str, blg_text: str, allow_benign_class_notices: bool) -> Dict[str, Any]:
    latex_errors = re.findall(r"^! .*$", log_text, re.MULTILINE)
    raw_warnings = RAW_WARNING_RE.findall(log_text)
    benign_filtered: List[str] = []
    warnings: List[str] = []
    for w in raw_warnings:
        if allow_benign_class_notices and any(p.search(w) for p in BENIGN_CLASS_WARNING_RES):
            benign_filtered.append(w)
        else:
            warnings.append(w)
    overfull_hbox = re.findall(r"^Overfull \\hbox.*$", log_text, re.MULTILINE)
    overfull_vbox = re.findall(r"^Overfull \\vbox.*$", log_text, re.MULTILINE)
    stuck_floats = re.findall(r"A float is stuck", log_text, re.IGNORECASE)
    undef_refs = re.findall(r"(?:Reference|Citation) `[^']+' .* undefined", log_text)
    bib_errors = re.findall(r"(?:error message|^ERROR - )", blg_text, re.IGNORECASE | re.MULTILINE)
    bib_warnings = re.findall(r"^(?:Warning--|WARN - ).*$", blg_text, re.MULTILINE)
    return {
        "latex_errors": latex_errors,
        "latex_warnings": warnings,
        "benign_class_notices": benign_filtered,
        "overfull_hbox": overfull_hbox,
        "overfull_vbox": overfull_vbox,
        "stuck_floats": len(stuck_floats),
        "undefined_refs": undef_refs,
        "bibtex_errors": bib_errors,
        "bibtex_warnings": bib_warnings,
    }


def safe_extract_zip(zip_path: Path, dst_dir: Path) -> List[str]:
    """Extract ZIP entries into dst_dir rejecting ZipSlip traversal or absolute paths."""
    extracted: List[str] = []
    dst_resolved = dst_dir.resolve()
    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            name = info.filename
            if name.endswith("/"):
                continue
            parts = Path(name).parts
            if Path(name).is_absolute() or ".." in parts:
                raise ValueError(f"Unsafe ZIP entry path rejected (ZipSlip): {name}")
            target = (dst_dir / name).resolve()
            if not str(target).startswith(str(dst_resolved)):
                raise ValueError(f"ZIP entry escapes extraction root: {name}")
            target.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, "r") as src_f, target.open("wb") as dst_f:
                shutil.copyfileobj(src_f, dst_f)
            extracted.append(name)
    return extracted


def copy_clean_tree(src_dir: Path, tmp_dir: Path) -> None:
    """Copy src_dir into tmp_dir omitting aux debris and __pycache__ recursively."""
    for p in sorted(src_dir.rglob("*")):
        rel = p.relative_to(src_dir)
        if "__pycache__" in rel.parts:
            continue
        if p.is_file():
            if is_aux_debris(p) or p.suffix.lower() == ".pyc":
                continue
            dst = tmp_dir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dst)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Clean-room isolated LaTeX compiler and Gate-5 log auditor (V2.0).")
    ap.add_argument("tex_file_or_zip", type=Path, help="Path to target .tex manuscript or Overleaf .zip archive.")
    ap.add_argument("--overleaf-zip", action="store_true", help="Unpack Overleaf ZIP into clean temp dir, check 1 root .tex + 0 aux debris, and build.")
    ap.add_argument("--tex-bin", type=str, default=None, help="Optional TeX binary directory containing pdflatex/bibtex.")
    ap.add_argument("--no-bibtex", action="store_true", help="Skip bibtex/biber pass (2 pdflatex passes only).")
    ap.add_argument("--max-pages", type=int, default=None, help="Fail if built PDF exceeds this page count.")
    ap.add_argument("--exact-pages", type=int, default=None, help="Fail if built PDF page count != exact-pages.")
    ap.add_argument("--allow-benign-class-notices", action="store_true")
    ap.add_argument("--allow-bibtex-warnings", action="store_true")
    ap.add_argument("--copy-pdf", action="store_true", help="Atomically copy freshly built PDF beside source (only if ok==True).")
    ap.add_argument("--png-dir", type=Path, default=None, help="Optional scratch dir to render every page as PNG.")
    ap.add_argument("--scale", type=float, default=2.0, help="PNG render scale (default 2.0).")
    ap.add_argument("--out", type=Path, default=None, help="Optional JSON audit output path.")
    args = ap.parse_args(argv)

    target = args.tex_file_or_zip.resolve()
    if not target.is_file():
        print(json.dumps({"ok": False, "error": f"File not found: {target}"}), file=sys.stderr)
        return 2

    is_zip_mode = args.overleaf_zip or (target.suffix.lower() == ".zip")

    tex_bin = find_tex_bin(args.tex_bin)
    if tex_bin is None:
        print(json.dumps({"ok": False, "error": "pdflatex not found on PATH or standard TinyTeX paths."}), file=sys.stderr)
        return 2

    env = os.environ.copy()
    env["PATH"] = str(tex_bin) + os.pathsep + env.get("PATH", "")

    zip_audit: Optional[Dict[str, Any]] = None

    with tempfile.TemporaryDirectory(prefix="foundry_cleanroom_") as tmp_str:
        tmp_dir = Path(tmp_str)

        if is_zip_mode:
            try:
                extracted = safe_extract_zip(target, tmp_dir)
            except (zipfile.BadZipFile, ValueError, OSError) as exc:
                print(json.dumps({"ok": False, "error": f"Invalid Overleaf ZIP: {exc}"}), file=sys.stderr)
                return 2

            debris = sorted(
                str(p.relative_to(tmp_dir).as_posix())
                for p in tmp_dir.rglob("*")
                if p.is_file() and (is_aux_debris(p) or "__MACOSX" in p.parts or p.suffix.lower() == ".pyc")
            )
            root_tex_files = sorted(p.name for p in tmp_dir.iterdir() if p.is_file() and p.suffix.lower() == ".tex")
            zip_audit = {
                "zip_file": str(target),
                "extracted_file_count": len(extracted),
                "root_tex_files": root_tex_files,
                "root_tex_count_ok": len(root_tex_files) == 1,
                "zip_aux_debris": debris,
            }
            if len(root_tex_files) != 1:
                report = {
                    "ok": False,
                    "tex_file": str(target),
                    "overleaf_zip_mode": True,
                    "zip_audit": zip_audit,
                    "error": f"Overleaf ZIP must contain exactly 1 root .tex file; found {len(root_tex_files)}: {root_tex_files}",
                    "uses_bibtex": False,
                    "pass_exit_codes": [],
                    "source_dir_aux_debris": debris,
                    "pdf": {"pages": 0, "undef_pdf_hits": 0, "rendered_pngs": [], "render_error": None, "sha256": None, "bytes": 0},
                    "copied_pdf": False,
                    "page_gate_ok": False,
                    "render_gate_ok": False,
                    "diagnostics": {},
                }
                payload = json.dumps(report, indent=2)
                if args.out:
                    write_json_atomic(args.out, payload)
                print(payload)
                return 1
            active_tex = tmp_dir / root_tex_files[0]
            copy_dst_dir = target.parent
        else:
            src_dir = target.parent
            debris = sorted(
                str(p.relative_to(src_dir).as_posix())
                for p in src_dir.rglob("*")
                if p.is_file() and is_aux_debris(p)
            )
            copy_clean_tree(src_dir, tmp_dir)
            active_tex = tmp_dir / target.name
            copy_dst_dir = src_dir

        tex_content = active_tex.read_text(encoding="utf-8", errors="replace")
        uses_bib, bib_engine = detect_bib_engine(tex_content, args.no_bibtex)

        stem = active_tex.stem
        passes: List[Dict[str, Any]] = []
        pdflatex_cmd = ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", active_tex.name]
        passes.append(run_step(pdflatex_cmd, tmp_dir, env))
        if uses_bib and bib_engine and passes[-1]["returncode"] == 0:
            passes.append(run_step([bib_engine, stem], tmp_dir, env))
            passes.append(run_step(pdflatex_cmd, tmp_dir, env))
            passes.append(run_step(pdflatex_cmd, tmp_dir, env))
        elif passes[-1]["returncode"] == 0:
            passes.append(run_step(pdflatex_cmd, tmp_dir, env))

        log_path = tmp_dir / f"{stem}.log"
        blg_path = tmp_dir / f"{stem}.blg"
        pdf_path = tmp_dir / f"{stem}.pdf"

        log_text = log_path.read_text(encoding="utf-8", errors="replace") if log_path.is_file() else ""
        blg_text = blg_path.read_text(encoding="utf-8", errors="replace") if blg_path.is_file() else ""
        parsed = parse_logs(log_text, blg_text, args.allow_benign_class_notices)

        pdf_info: Dict[str, Any] = {"pages": 0, "undef_pdf_hits": 0, "rendered_pngs": [], "render_error": None, "sha256": None, "bytes": 0}
        raw_pdf: Optional[bytes] = None
        if pdf_path.is_file():
            raw_pdf = pdf_path.read_bytes()
            pdf_info = count_pdf_pages_and_render(pdf_path, log_text, args.png_dir.resolve() if args.png_dir else None, args.scale)
            pdf_info["sha256"] = hashlib.sha256(raw_pdf).hexdigest()
            pdf_info["bytes"] = len(raw_pdf)

        page_ok = pdf_info["pages"] > 0
        if args.max_pages is not None and (pdf_info["pages"] <= 0 or pdf_info["pages"] > args.max_pages):
            page_ok = False
        if args.exact_pages is not None and pdf_info["pages"] != args.exact_pages:
            page_ok = False
        render_ok = (args.png_dir is None) or (
            pdf_info.get("render_error") is None and len(pdf_info["rendered_pngs"]) == pdf_info["pages"] > 0
        )

        bib_ok = len(parsed["bibtex_errors"]) == 0 and (args.allow_bibtex_warnings or len(parsed["bibtex_warnings"]) == 0)
        zip_ok = True if zip_audit is None else (zip_audit["root_tex_count_ok"] and len(zip_audit["zip_aux_debris"]) == 0)
        ok = (
            all(p["returncode"] == 0 for p in passes)
            and pdf_info["bytes"] > 0
            and len(parsed["latex_errors"]) == 0
            and len(parsed["latex_warnings"]) == 0
            and len(parsed["overfull_hbox"]) == 0
            and len(parsed["overfull_vbox"]) == 0
            and parsed["stuck_floats"] == 0
            and len(parsed["undefined_refs"]) == 0
            and pdf_info["undef_pdf_hits"] == 0
            and bib_ok
            and len(debris) == 0
            and page_ok
            and render_ok
            and zip_ok
        )

        copied_pdf = False
        if args.copy_pdf and ok and raw_pdf is not None:
            dst_pdf = copy_dst_dir / pdf_path.name
            tmp_dst = dst_pdf.with_suffix(".pdf.tmp")
            tmp_dst.write_bytes(raw_pdf)
            os.replace(tmp_dst, dst_pdf)
            copied_pdf = True

    report = {
        "ok": ok,
        "tex_file": str(target),
        "overleaf_zip_mode": is_zip_mode,
        "zip_audit": zip_audit,
        "uses_bibtex": uses_bib,
        "bib_engine": bib_engine,
        "pass_exit_codes": [p["returncode"] for p in passes],
        "source_dir_aux_debris": debris,
        "pdf": pdf_info,
        "copied_pdf": copied_pdf,
        "page_gate_ok": page_ok,
        "render_gate_ok": render_ok,
        "diagnostics": parsed,
    }
    payload = json.dumps(report, indent=2)
    if args.out:
        write_json_atomic(args.out, payload)
    print(payload)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
