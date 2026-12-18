#!/usr/bin/env python3
"""Portal Bundle, Overleaf Flat-Root ZIP, Forensic DOCX & Public Artifact Auditor (V2.0).

100% pure Python 3 stdlib (zipfile + xml.etree.ElementTree; ZERO python-docx dependency!):
  - package-overleaf tex_file --out-zip PATH [--inline-bbl PATH] [--verify-compile]
      Packages a flat-root Overleaf ZIP (optionally inlining .bbl), stripping aux debris
      and optionally round-trip verifying via cleanroom_latex_auditor.py --overleaf-zip.
  - audit-docx docx_file [--expected-min-tables N] [--check-citation-order] [--out PATH]
      Forensically inspects word/document.xml (+ headers/footers/footnotes) catching raw
      LaTeX table specs (@{}}, llcc), raw LaTeX commands (\\toprule, \\begin{), broken
      math braces ({ → }), PDF-to-Word ligature corruptions (shiŌ, idenƟcal, Pǻ), raw
      Markdown (**bold**, ###), secret/path leaks, table count floor, and citation-order shifts.
  - audit-portal-dir portal_dir [--out PATH]
      Audits a PORTAL_UPLOAD_READY/ submission directory for valid PDFs, clean ZIPs,
      clean DOCX files, zero aux/pycache debris, and zero secret/path/TODO leaks.
  - sanitize-public-artifact repo_dir [--allow-script NAME [NAME ...]] [--out PATH]
      Enforces results-only public archive hygiene: 0 compiler/proprietary source code
      outside allowlisted stdlib verifiers, 0 secrets/CRNs/raw job IDs/local paths,
      0 .pyc/__pycache__/credential files, and SHA256SUMS.txt integrity.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any, Dict, List, Optional, Set, Tuple
import xml.etree.ElementTree as ET
import zipfile


W_NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}

AUX_DEBRIS_EXTS = frozenset({
    ".aux", ".log", ".bbl", ".blg", ".out", ".toc", ".lof", ".lot",
    ".fls", ".fdb_latexmk", ".synctex.gz", ".nav", ".snm", ".vrb",
    ".loa", ".spl", ".dvi", ".ps", ".bcf", ".run.xml", ".pyc", ".pyo",
})

DISALLOWED_SOURCE_EXTS = frozenset({
    ".py", ".cu", ".cuh", ".rs", ".cpp", ".cc", ".cxx", ".c", ".h", ".hpp",
    ".go", ".jl", ".ipynb", ".java", ".kt", ".swift", ".ts", ".tsx",
})

DEFAULT_ALLOWLIST_SCRIPTS = frozenset({
    "verify_artifact_integrity.py",
    "reproduce_tables.py",
})

CREDENTIAL_FILENAMES = frozenset({
    ".env", "apikey.json", "qiskit-ibm.json", "credentials.json", "secrets.json", "id_rsa", "id_ed25519",
})

TEXT_SCAN_EXTS = frozenset({
    ".txt", ".md", ".tex", ".bib", ".json", ".jsonl", ".csv", ".tsv", ".yaml", ".yml",
    ".toml", ".py", ".cff", ".cfg", ".ini", ".sh", ".ps1", ".xml", ".html", ".rst",
})

SECRET_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("cloud_crn", re.compile(r"crn:v1:", re.IGNORECASE)),
    ("api_key", re.compile(r"api[_-]?key\s*[:=]", re.IGNORECASE)),
    ("token_field", re.compile(r'"(?:token|apikey|api_key|secret)"\s*:\s*"[^"]{8,}"', re.IGNORECASE)),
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
    ("local_windows_path", re.compile(r"[A-Za-z]:(?:\\{1,2}|/)Users(?:\\{1,2}|/)", re.IGNORECASE)),
)

DOCX_DEFECT_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("RAW_LATEX_TABLE_SPEC", re.compile(r"(?:@\{\}\}|@\{\}|\b[lcrp]{2,}@\{|\b(?:llcc|lccc|llccc|cccc)[lcr]*\b)")),
    (
        "RAW_LATEX_COMMAND",
        re.compile(
            r"\\(?:toprule|midrule|bottomrule|begin\{|end\{|textbf\{|textit\{|emph\{|"
            r"caption\{|label\{|ref\{|cite[a-zA-Z]*\{|usepackage|documentclass|hline|cline|"
            r"multicolumn|multirow|includegraphics)\b"
        ),
    ),
    (
        "BROKEN_MATH_BRACES",
        re.compile(r"(?:\{\s*(?:\u2192|->|\u2194|\u2190|=>|<=)\s*\}|\{\s*\})"),
    ),
    (
        "BROKEN_LIGATURE_OR_UNICODE",
        re.compile(r"(?:\ufffd|[\ue000-\uf8ff]|shi\u014c|iden\u019f|P\u01fb|[A-Za-z][\u014c\u019f\u01fb][A-Za-z]|[\ufb00-\ufb04])"),
    ),
    ("RAW_MARKDOWN_BOLD", re.compile(r"\*\*[^*\n]{2,80}\*\*")),
    ("RAW_MARKDOWN_HEADING", re.compile(r"(?:^|\n)\s*#{1,6}\s+\S")),
    ("RAW_MARKDOWN_FENCE", re.compile(r"```")),
    ("RAW_MARKDOWN_LINK", re.compile(r"\[[^\]]{2,80}\]\(https?://[^)\s]+\)")),
)

BRACKET_CITE_RE = re.compile(r"\[(\d+(?:[\s,\-\u2013]+\d+)*)\]")


def write_json_atomic(path: Path, payload: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(payload, encoding="utf-8", errors="replace")
    os.replace(tmp, path)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def is_aux_debris(path: Path) -> bool:
    if "__pycache__" in path.parts:
        return True
    if path.suffix.lower() in AUX_DEBRIS_EXTS:
        return True
    suffix_chain = "".join(path.suffixes).lower()
    return any(suffix_chain.endswith(ext) for ext in AUX_DEBRIS_EXTS if ext.count(".") > 1)


def strip_tex_comments(tex: str) -> str:
    return "\n".join(re.sub(r"(?<!\\)%.*$", "", line) for line in tex.splitlines())


# ---------------------------------------------------------------------------
# Subcommand 1: package-overleaf
# ---------------------------------------------------------------------------
def resolve_graphic_file(base_dir: Path, raw_ref: str) -> Optional[Path]:
    ref = raw_ref.strip()
    cand = base_dir / ref
    if cand.is_file():
        return cand.resolve()
    for ext in (".pdf", ".png", ".jpg", ".jpeg", ".eps"):
        c2 = base_dir / f"{ref}{ext}"
        if c2.is_file():
            return c2.resolve()
    return None


def cmd_package_overleaf(args: argparse.Namespace) -> int:
    tex_file = args.tex_file.resolve()
    if not tex_file.is_file():
        print(json.dumps({"ok": False, "error": f"TeX file not found: {tex_file}"}), file=sys.stderr)
        return 2
    if args.inline_bbl is not None and not args.inline_bbl.is_file():
        print(json.dumps({"ok": False, "error": f"BBL file not found: {args.inline_bbl}"}), file=sys.stderr)
        return 2

    src_dir = tex_file.parent
    raw_tex = tex_file.read_text(encoding="utf-8", errors="replace")
    clean_tex = strip_tex_comments(raw_tex)

    files_to_pack: Dict[str, Path] = {}
    rewritten_tex = raw_tex

    # 1. Local documentclass & packages (.cls / .sty)
    for m in re.finditer(r"\\documentclass(?:\[[^\]]*\])?\{([^}]+)\}", clean_tex):
        cls_p = src_dir / f"{m.group(1).strip()}.cls"
        if cls_p.is_file():
            files_to_pack[cls_p.name] = cls_p.resolve()
    for m in re.finditer(r"\\usepackage(?:\[[^\]]*\])?\{([^}]+)\}", clean_tex):
        for pkg in m.group(1).split(","):
            sty_p = src_dir / f"{pkg.strip()}.sty"
            if sty_p.is_file():
                files_to_pack[sty_p.name] = sty_p.resolve()

    # 2. Local \input / \include subfiles (inline or keep relative; keep relative if flat-root, warn on collisions)
    for m in re.finditer(r"\\(?:input|include)\{([^}]+)\}", clean_tex):
        ref = m.group(1).strip()
        for cand in (src_dir / ref, src_dir / f"{ref}.tex"):
            if cand.is_file():
                rel = cand.resolve().relative_to(src_dir).as_posix()
                files_to_pack[rel] = cand.resolve()
                break

    # 3. Figures referenced via \includegraphics -> flatten to ZIP root unless basename collides
    used_basenames: Dict[str, Path] = {}
    def _rewrite_graphic(m: re.Match[str]) -> str:
        prefix, ref, suffix = m.group(1), m.group(2), m.group(3)
        resolved = resolve_graphic_file(src_dir, ref)
        if resolved is None:
            return m.group(0)
        bname = resolved.name
        if bname in used_basenames and used_basenames[bname] != resolved:
            rel = resolved.relative_to(src_dir).as_posix()
            files_to_pack[rel] = resolved
            return m.group(0)
        used_basenames[bname] = resolved
        files_to_pack[bname] = resolved
        return f"{prefix}{bname}{suffix}"

    rewritten_tex = re.sub(
        r"(\\includegraphics(?:\[[^\]]*\])?\{)([^}]+)(\})",
        _rewrite_graphic,
        rewritten_tex,
    )

    # 4. Inline .bbl OR include local .bib / .bst
    inlined_bbl = False
    if args.inline_bbl is not None:
        bbl_text = args.inline_bbl.resolve().read_text(encoding="utf-8", errors="replace").strip()
        bib_cmd_re = re.compile(r"^[ \t]*\\bibliography\{[^}]+\}[ \t]*$", re.MULTILINE)
        if bib_cmd_re.search(rewritten_tex):
            rewritten_tex = bib_cmd_re.sub(lambda _: bbl_text, rewritten_tex, count=1)
        else:
            # Insert before \end{document}
            rewritten_tex = rewritten_tex.replace("\\end{document}", bbl_text + "\n\n\\end{document}", 1)
        # Comment out \bibliographystyle if present so cleanroom --no-bibtex is clean
        rewritten_tex = re.sub(r"^([ \t]*)(\\bibliographystyle\{[^}]+\})", r"\1% \2", rewritten_tex, flags=re.MULTILINE)
        inlined_bbl = True
    else:
        for m in re.finditer(r"\\bibliography\{([^}]+)\}", clean_tex):
            for b in m.group(1).split(","):
                bs = b.strip()
                for cand in (src_dir / bs, src_dir / f"{bs}.bib"):
                    if cand.is_file():
                        files_to_pack[cand.name] = cand.resolve()
                        break
        for m in re.finditer(r"\\bibliographystyle\{([^}]+)\}", clean_tex):
            bst = src_dir / f"{m.group(1).strip()}.bst"
            if bst.is_file():
                files_to_pack[bst.name] = bst.resolve()

    out_zip = args.out_zip.resolve()
    out_zip.parent.mkdir(parents=True, exist_ok=True)
    tmp_zip = out_zip.with_suffix(out_zip.suffix + ".tmp")

    packed_entries: List[str] = [tex_file.name]
    with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(tex_file.name, rewritten_tex.encode("utf-8"))
        for arcname in sorted(files_to_pack.keys()):
            if arcname == tex_file.name:
                continue
            src_p = files_to_pack[arcname]
            if is_aux_debris(src_p):
                continue
            zf.write(src_p, arcname=arcname)
            packed_entries.append(arcname)
    os.replace(tmp_zip, out_zip)

    compile_result: Optional[Dict[str, Any]] = None
    compile_ok = True
    if args.verify_compile:
        auditor = Path(__file__).resolve().parent / "cleanroom_latex_auditor.py"
        cmd = [sys.executable, "-B", str(auditor), str(out_zip), "--overleaf-zip"]
        if inlined_bbl:
            cmd.append("--no-bibtex")
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        try:
            compile_result = json.loads(proc.stdout)
        except json.JSONDecodeError:
            compile_result = {"ok": False, "returncode": proc.returncode, "stderr": proc.stderr[-800:]}
        compile_ok = (proc.returncode == 0) and bool(compile_result.get("ok"))

    report = {
        "ok": compile_ok,
        "out_zip": str(out_zip),
        "zip_sha256": sha256_file(out_zip),
        "root_tex": tex_file.name,
        "inlined_bbl": inlined_bbl,
        "entry_count": len(packed_entries),
        "entries": sorted(packed_entries),
        "verify_compile": compile_result,
    }
    print(json.dumps(report, indent=2))
    return 0 if report["ok"] else 1


# ---------------------------------------------------------------------------
# Subcommand 2: audit-docx
# ---------------------------------------------------------------------------
def extract_docx_xml_parts(docx_path: Path) -> Tuple[List[str], int, List[str]]:
    """Pure-stdlib Word XML reader returning (paragraphs, table_count, all_text_chunks)."""
    paragraphs: List[str] = []
    extra_chunks: List[str] = []
    table_count = 0

    with zipfile.ZipFile(docx_path, "r") as zf:
        names = set(zf.namelist())
        if "word/document.xml" not in names:
            raise ValueError("Missing required 'word/document.xml' inside .docx archive.")

        doc_xml = zf.read("word/document.xml")
        root = ET.fromstring(doc_xml)
        table_count = len(root.findall(".//w:tbl", W_NS))

        for p_el in root.findall(".//w:p", W_NS):
            parts: List[str] = []
            for elem in p_el.iter():
                tag = elem.tag
                if tag == f"{{{W_NS['w']}}}t" and elem.text:
                    parts.append(elem.text)
                elif tag == f"{{{W_NS['w']}}}tab":
                    parts.append("\t")
                elif tag == f"{{{W_NS['w']}}}br":
                    parts.append("\n")
            txt = "".join(parts)
            if txt.strip():
                paragraphs.append(txt)

        for name in sorted(names):
            if re.match(r"^word/(?:header\d+|footer\d+|footnotes|endnotes)\.xml$", name):
                sub_root = ET.fromstring(zf.read(name))
                t_parts = [el.text for el in sub_root.findall(".//w:t", W_NS) if el.text]
                if t_parts:
                    extra_chunks.append("".join(t_parts))

    return paragraphs, table_count, extra_chunks


def expand_citation_group(group_str: str) -> List[int]:
    nums: List[int] = []
    for part in group_str.split(","):
        part = part.strip()
        if not part:
            continue
        rm = re.match(r"^(\d+)\s*[-\u2013]\s*(\d+)$", part)
        if rm:
            a, b = int(rm.group(1)), int(rm.group(2))
            if 0 < a <= b and (b - a) <= 50:
                nums.extend(range(a, b + 1))
        elif part.isdigit():
            val = int(part)
            if 0 < val <= 1000:
                nums.append(val)
    return nums


def check_vancouver_citation_order(paragraphs: List[str]) -> Dict[str, Any]:
    """Check sequential first-appearance Vancouver citation order in body paragraphs."""
    seen: Set[int] = set()
    max_seen = 0
    order_first_seen: List[int] = []
    violations: List[Dict[str, Any]] = []

    for idx, p in enumerate(paragraphs, start=1):
        # Stop at References / Bibliography heading
        if re.match(r"^\s*(?:\d+\.?\s+)?(?:References|Bibliography)\s*$", p.strip(), re.IGNORECASE):
            break
        for m in BRACKET_CITE_RE.finditer(p):
            for num in expand_citation_group(m.group(1)):
                if num not in seen:
                    if num > max_seen + 1:
                        violations.append({
                            "paragraph": idx,
                            "found": num,
                            "expected_max_next": max_seen + 1,
                            "context": p[max(0, m.start() - 25) : min(len(p), m.end() + 25)].strip(),
                        })
                    seen.add(num)
                    order_first_seen.append(num)
                    if num > max_seen:
                        max_seen = num

    return {
        "unique_citations_seen": len(seen),
        "max_citation_number": max_seen,
        "first_appearance_order": order_first_seen[:50],
        "violations": violations,
        "ok": len(violations) == 0,
    }


def audit_docx_file(
    docx_path: Path,
    expected_min_tables: Optional[int],
    check_citation_order: bool,
) -> Dict[str, Any]:
    paragraphs, table_count, extra_chunks = extract_docx_xml_parts(docx_path)
    defects: List[Dict[str, Any]] = []

    all_blocks: List[Tuple[str, str]] = [(f"p{i}", p) for i, p in enumerate(paragraphs, start=1)]
    all_blocks.extend((f"extra{i}", c) for i, c in enumerate(extra_chunks, start=1))

    for loc, txt in all_blocks:
        for code, pat in DOCX_DEFECT_PATTERNS:
            for m in pat.finditer(txt):
                defects.append({
                    "code": code,
                    "location": loc,
                    "match": m.group(0)[:80],
                })
        for sname, spat in SECRET_PATTERNS:
            if spat.search(txt):
                defects.append({
                    "code": f"SECRET_{sname.upper()}",
                    "location": loc,
                    "match": "redacted",
                })

    if expected_min_tables is not None and table_count < expected_min_tables:
        defects.append({
            "code": "INSUFFICIENT_TABLES",
            "location": "word/document.xml",
            "match": f"tables={table_count} < expected_min={expected_min_tables}",
        })

    citation_report: Optional[Dict[str, Any]] = None
    if check_citation_order:
        citation_report = check_vancouver_citation_order(paragraphs)
        for v in citation_report["violations"]:
            defects.append({
                "code": "CITATION_ORDER_SHIFT",
                "location": f"p{v['paragraph']}",
                "match": f"Citation [{v['found']}] appeared before [{v['expected_max_next']}] ({v['context']})",
            })

    return {
        "ok": len(defects) == 0,
        "docx_file": str(docx_path),
        "sha256": sha256_file(docx_path),
        "paragraph_count": len(paragraphs),
        "table_count": table_count,
        "citation_order": citation_report,
        "defect_count": len(defects),
        "defects": defects,
    }


def cmd_audit_docx(args: argparse.Namespace) -> int:
    docx_path = args.docx_file.resolve()
    if not docx_path.is_file():
        print(json.dumps({"ok": False, "error": f"DOCX file not found: {docx_path}"}), file=sys.stderr)
        return 2
    try:
        report = audit_docx_file(
            docx_path,
            expected_min_tables=args.expected_min_tables,
            check_citation_order=args.check_citation_order,
        )
    except (zipfile.BadZipFile, ET.ParseError, ValueError, OSError) as exc:
        print(json.dumps({"ok": False, "error": f"Invalid DOCX archive or XML: {exc}"}), file=sys.stderr)
        return 2

    payload = json.dumps(report, indent=2)
    if args.out:
        write_json_atomic(args.out, payload)
    print(payload)
    return 0 if report["ok"] else 1


# ---------------------------------------------------------------------------
# Subcommand 3: audit-portal-dir
# ---------------------------------------------------------------------------
def cmd_audit_portal_dir(args: argparse.Namespace) -> int:
    portal_dir = args.portal_dir.resolve()
    if not portal_dir.is_dir():
        print(json.dumps({"ok": False, "error": f"Portal directory not found: {portal_dir}"}), file=sys.stderr)
        return 2

    all_files = sorted(p for p in portal_dir.rglob("*") if p.is_file())
    defects: List[Dict[str, Any]] = []
    pdf_files: List[str] = []
    zip_files: List[str] = []
    docx_files: List[str] = []

    if not all_files:
        defects.append({"code": "EMPTY_PORTAL_DIR", "file": str(portal_dir), "detail": "No files found in portal directory."})

    for p in all_files:
        rel = p.relative_to(portal_dir).as_posix()
        if is_aux_debris(p):
            defects.append({"code": "PORTAL_AUX_OR_PYCACHE_DEBRIS", "file": rel, "detail": "Auxiliary or bytecode debris found."})
            continue
        if p.name.lower() in CREDENTIAL_FILENAMES:
            defects.append({"code": "PORTAL_CREDENTIAL_FILE", "file": rel, "detail": "Credential file forbidden in portal bundle."})
            continue
        if p.stat().st_size == 0:
            defects.append({"code": "EMPTY_FILE", "file": rel, "detail": "Zero-byte file in portal bundle."})
            continue

        ext = p.suffix.lower()
        if ext == ".pdf":
            pdf_files.append(rel)
            raw = p.read_bytes()
            if not (raw.startswith(b"%PDF-") and b"%%EOF" in raw[-1024:]):
                defects.append({"code": "CORRUPT_PDF", "file": rel, "detail": "Missing %PDF- header or %%EOF trailer."})
        elif ext == ".zip":
            zip_files.append(rel)
            try:
                with zipfile.ZipFile(p, "r") as zf:
                    for info in zf.infolist():
                        if info.filename.endswith("/"):
                            continue
                        zp = Path(info.filename)
                        if is_aux_debris(zp) or "__MACOSX" in zp.parts:
                            defects.append({
                                "code": "ZIP_CONTAINS_DEBRIS",
                                "file": rel,
                                "detail": f"Archive contains debris entry: {info.filename}",
                            })
            except zipfile.BadZipFile as exc:
                defects.append({"code": "CORRUPT_ZIP", "file": rel, "detail": str(exc)})
        elif ext == ".docx":
            docx_files.append(rel)
            try:
                drep = audit_docx_file(p, expected_min_tables=None, check_citation_order=False)
                if not drep["ok"]:
                    defects.append({
                        "code": "DOCX_AUDIT_FAILED",
                        "file": rel,
                        "detail": f"{drep['defect_count']} defect(s) in DOCX: {drep['defects'][:5]}",
                    })
            except Exception as exc:
                defects.append({"code": "CORRUPT_DOCX", "file": rel, "detail": str(exc)})
        elif ext in TEXT_SCAN_EXTS:
            txt = p.read_text(encoding="utf-8", errors="replace")
            for sname, spat in SECRET_PATTERNS:
                if spat.search(txt):
                    defects.append({"code": f"SECRET_{sname.upper()}", "file": rel, "detail": "redacted"})
            if re.search(r"\b(?:TODO|FIXME|TBD)\b", txt):
                defects.append({"code": "UNFINISHED_PLACEHOLDER", "file": rel, "detail": "TODO/FIXME/TBD marker found."})

    if not pdf_files:
        defects.append({"code": "MISSING_MANUSCRIPT_PDF", "file": str(portal_dir), "detail": "No PDF found in portal upload directory."})

    report = {
        "ok": len(defects) == 0,
        "portal_dir": str(portal_dir),
        "total_files": len(all_files),
        "pdf_count": len(pdf_files),
        "zip_count": len(zip_files),
        "docx_count": len(docx_files),
        "defect_count": len(defects),
        "defects": defects,
    }
    payload = json.dumps(report, indent=2)
    if args.out:
        write_json_atomic(args.out, payload)
    print(payload)
    return 0 if report["ok"] else 1


# ---------------------------------------------------------------------------
# Subcommand 4: sanitize-public-artifact
# ---------------------------------------------------------------------------
def cmd_sanitize_public_artifact(args: argparse.Namespace) -> int:
    repo_dir = args.repo_dir.resolve()
    if not repo_dir.is_dir():
        print(json.dumps({"ok": False, "error": f"Repository directory not found: {repo_dir}"}), file=sys.stderr)
        return 2

    allow_scripts = set(DEFAULT_ALLOWLIST_SCRIPTS)
    for item in args.allow_script:
        allow_scripts.add(item.replace("\\", "/").strip())

    defects: List[Dict[str, Any]] = []
    scanned_files = 0

    for p in sorted(repo_dir.rglob("*")):
        rel_parts = p.relative_to(repo_dir).parts
        if ".git" in rel_parts:
            continue
        rel = p.relative_to(repo_dir).as_posix()

        if p.is_dir() and p.name == "__pycache__":
            defects.append({"code": "PYCACHE_DEBRIS", "file": rel + "/", "detail": "__pycache__ forbidden in public artifact."})
            continue
        if not p.is_file():
            continue
        scanned_files += 1

        if p.suffix.lower() in (".pyc", ".pyo") or "__pycache__" in rel_parts:
            defects.append({"code": "PYCACHE_DEBRIS", "file": rel, "detail": "Bytecode file forbidden in public artifact."})
            continue

        if p.name.lower() in CREDENTIAL_FILENAMES:
            defects.append({"code": "CREDENTIAL_FILE_PRESENT", "file": rel, "detail": f"Forbidden credential file: {p.name}"})
            continue

        if p.suffix.lower() in DISALLOWED_SOURCE_EXTS:
            if (p.name not in allow_scripts) and (rel not in allow_scripts):
                defects.append({
                    "code": "DISALLOWED_COMPILER_SOURCE",
                    "file": rel,
                    "detail": f"Source file '{rel}' is outside allowlisted stdlib verifier scripts.",
                })

        if p.suffix.lower() in TEXT_SCAN_EXTS or p.name in ("LICENSE", "SHA256SUMS.txt", "CITATION.cff", "README"):
            txt = p.read_text(encoding="utf-8", errors="replace")
            for sname, spat in SECRET_PATTERNS:
                for m in spat.finditer(txt):
                    ln = txt[: m.start()].count("\n") + 1
                    defects.append({
                        "code": f"SECRET_{sname.upper()}",
                        "file": f"{rel}:L{ln}",
                        "detail": "redacted",
                    })

    # Verify SHA256SUMS.txt integrity
    sums_path = repo_dir / "SHA256SUMS.txt"
    sums_checked = 0
    sums_verified = 0
    if not sums_path.is_file():
        defects.append({
            "code": "MISSING_SHA256SUMS",
            "file": "SHA256SUMS.txt",
            "detail": "Public results artifact must include SHA256SUMS.txt.",
        })
    else:
        for ln_no, raw_line in enumerate(sums_path.read_text(encoding="utf-8", errors="replace").splitlines(), start=1):
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            m = re.match(r"^([0-9a-fA-F]{64})\s+\*?(.+)$", line)
            if not m:
                defects.append({
                    "code": "MALFORMED_SHA256SUMS_LINE",
                    "file": f"SHA256SUMS.txt:L{ln_no}",
                    "detail": line[:80],
                })
                continue
            expected_hex, rel_target = m.group(1).lower(), m.group(2).strip().replace("\\", "/")
            sums_checked += 1
            target_p = (repo_dir / rel_target).resolve()
            if not target_p.is_file():
                defects.append({
                    "code": "SHA256SUMS_MISSING_FILE",
                    "file": rel_target,
                    "detail": "File listed in SHA256SUMS.txt does not exist.",
                })
                continue
            actual_hex = sha256_file(target_p)
            if actual_hex != expected_hex:
                defects.append({
                    "code": "SHA256SUMS_MISMATCH",
                    "file": rel_target,
                    "detail": f"expected={expected_hex[:16]}... actual={actual_hex[:16]}...",
                })
            else:
                sums_verified += 1

    report = {
        "ok": len(defects) == 0,
        "repo_dir": str(repo_dir),
        "scanned_files": scanned_files,
        "allowlisted_scripts": sorted(allow_scripts),
        "sha256sums_checked": sums_checked,
        "sha256sums_verified": sums_verified,
        "defect_count": len(defects),
        "defects": defects,
    }
    payload = json.dumps(report, indent=2)
    if args.out:
        write_json_atomic(args.out, payload)
    print(payload)
    return 0 if report["ok"] else 1


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Package Overleaf ZIPs and audit DOCX, portal upload bundles, and public results archives (V2.0).")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_ov = sub.add_parser("package-overleaf", help="Build a flat-root Overleaf ZIP (optionally inlining .bbl and verifying compile).")
    p_ov.add_argument("tex_file", type=Path)
    p_ov.add_argument("--out-zip", type=Path, required=True)
    p_ov.add_argument("--inline-bbl", type=Path, default=None)
    p_ov.add_argument("--verify-compile", action="store_true")
    p_ov.set_defaults(func=cmd_package_overleaf)

    p_dx = sub.add_parser("audit-docx", help="Pure-stdlib forensic Word .docx validator.")
    p_dx.add_argument("docx_file", type=Path)
    p_dx.add_argument("--expected-min-tables", type=int, default=None)
    p_dx.add_argument("--check-citation-order", action="store_true")
    p_dx.add_argument("--out", type=Path, default=None)
    p_dx.set_defaults(func=cmd_audit_docx)

    p_pd = sub.add_parser("audit-portal-dir", help="Audit a PORTAL_UPLOAD_READY submission directory.")
    p_pd.add_argument("portal_dir", type=Path)
    p_pd.add_argument("--out", type=Path, default=None)
    p_pd.set_defaults(func=cmd_audit_portal_dir)

    p_sp = sub.add_parser("sanitize-public-artifact", help="Audit a public results-only archive for zero source/secret leaks and SHA256SUMS integrity.")
    p_sp.add_argument("repo_dir", type=Path)
    p_sp.add_argument("--allow-script", nargs="+", default=[])
    p_sp.add_argument("--out", type=Path, default=None)
    p_sp.set_defaults(func=cmd_sanitize_public_artifact)

    args = ap.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
