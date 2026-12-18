#!/usr/bin/env python3
"""First-Time-Reader & Citation Discipline Auditor for Q1 Research Foundry (V2.0).

Pure Python 3 stdlib manuscript auditor catching "drops out of nowhere" defects
before journal submission:
  (a) Every named external tool (--external-tools) MUST be cited on its exact
      first body mention.
  (b) Every named internal control arm (--internal-arms) MUST NEVER be cited.
  (c) Uppercase acronyms MUST be expanded on or before first body use.
  (d) Zero leaked repository filenames (*.json, *.csv, *.py, *.jsonl, *.ps1,
      src/..., experiments/...) anywhere in manuscript body prose.
  (e) Abstract multi-tokenizer word count (whitespace, hyphen-split, alnum)
      within --abstract-max-words AND strictly zero citations in Abstract.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import sys
from typing import Any, Dict, List, Optional, Set, Tuple


CITE_RE = re.compile(r"\\cite[a-zA-Z]*(?:\[[^\]]*\])*\{([^}]+)\}")

# Universal standard abbreviations/units/Roman numerals/publishers that need no expansion
DEFAULT_ALLOWED_ACRONYMS: Set[str] = {
    # Roman numerals
    "II", "III", "IV", "VI", "VII", "VIII", "IX", "XI", "XII", "XIII", "XIV", "XV",
    # Universal SI / computing / data / publishing / countries
    "KB", "MB", "GB", "TB", "PB", "HZ", "KHZ", "MHZ", "GHZ", "THZ",
    "CPU", "GPU", "TPU", "RAM", "ROM", "SSD", "HDD", "USB", "API", "CLI", "GUI", "SDK",
    "PDF", "CSV", "PNG", "JPG", "JPEG", "SVG", "EPS", "ZIP", "TAR", "HTML", "XML", "JSON", "YAML", "TOML",
    "HTTP", "HTTPS", "URL", "URI", "DOI", "ISSN", "ISBN", "ORCID", "ASCII", "UTF", "SHA", "MD5", "RGB", "CMYK",
    "IEEE", "ACM", "APS", "IOP", "SIAM", "AAAI", "ICML", "ICLR", "CVPR", "ACL", "EMNLP",
    "USA", "UK", "EU", "UN", "IBM", "MIT", "NSF", "DOE", "NIH", "FDA", "WHO", "VIT", "APC", "CC", "BY",
    # Common uppercase short English / LaTeX / physics / standard gate tokens
    "THE", "AND", "FOR", "NOT", "ALL", "ARE", "BUT", "WITH", "FROM", "THIS", "THAT", "INTO", "OVER",
    "XOR", "NAND", "NOR", "XNOR",
    "XX", "YY", "ZZ", "XY", "XZ", "YZ", "YX", "ZX", "ZY", "CZ", "CX", "CR", "RZ", "RX", "RY", "SX",
    "SWAP", "TABLE", "FIGURE", "FIG", "SEC", "EQ", "REF", "APP", "ALG",
}

# Explicit 2-letter domain acronyms that SHOULD be expanded if dropped cold
WATCHED_TWO_LETTER_ACRONYMS: Set[str] = {
    "CI", "SE", "SD", "DD", "ML", "DL", "RL", "QC", "CV", "LR", "RF", "NN", "AI", "IQ", "OR", "HR",
}

LEAKED_FILENAME_RE = re.compile(
    r"(?:"
    r"\b[A-Za-z0-9](?:[A-Za-z0-9_.-]|\\_)*\.(?:json|jsonl|csv|tsv|py|ps1|sh|bat|yaml|yml|toml|npz|npy|pkl|parquet|ipynb)\b"
    r"|\b(?:src|experiments|scripts|results|work|qa|tests|data)/(?:[A-Za-z0-9_./-]|\\_)+\b"
    r")"
)

ACRONYM_TOKEN_RE = re.compile(r"\b([A-Z]{2,}[0-9]*[A-Z]*)(s)?\b")


def write_json_atomic(path: Path, payload: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(payload, encoding="utf-8", errors="replace")
    os.replace(tmp, path)


def strip_comments(tex: str) -> str:
    return "\n".join(re.sub(r"(?<!\\)%.*$", "", line) for line in tex.splitlines())


def resolve_tex_tree(tex_path: Path, root_dir: Optional[Path] = None, stack: Optional[Set[Path]] = None) -> Tuple[str, List[str]]:
    resolved = tex_path.resolve()
    base_root = root_dir or resolved.parent
    active = set(stack) if stack else set()
    if resolved in active:
        return "", []
    active.add(resolved)

    raw = resolved.read_text(encoding="utf-8", errors="replace")
    clean = strip_comments(raw)
    visited: List[str] = [str(resolved)]

    input_re = re.compile(r"\\(?:input|include)\{([^}]+)\}")
    out_parts: List[str] = []
    pos = 0
    for m in input_re.finditer(clean):
        target_str = m.group(1).strip()
        found: Optional[Path] = None
        for cand in (
            resolved.parent / target_str,
            resolved.parent / f"{target_str}.tex",
            base_root / target_str,
            base_root / f"{target_str}.tex",
        ):
            if cand.is_file():
                found = cand.resolve()
                break
        if found is not None and found not in active:
            sub_clean, sub_files = resolve_tex_tree(found, base_root, active)
            for sf in sub_files:
                if sf not in visited:
                    visited.append(sf)
            out_parts.append(clean[pos : m.start()])
            out_parts.append("\n" + sub_clean + "\n")
            pos = m.end()
    out_parts.append(clean[pos:])
    return "".join(out_parts), visited


def extract_braced_arg(text: str, start_brace: int) -> Tuple[str, int]:
    depth = 0
    chars: List[str] = []
    i = start_brace
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "\\" and i + 1 < n:
            chars.append(ch)
            chars.append(text[i + 1])
            i += 2
            continue
        if ch == "{":
            if depth > 0:
                chars.append(ch)
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return "".join(chars), i + 1
            chars.append(ch)
        else:
            chars.append(ch)
        i += 1
    return "".join(chars), n


def strip_commands_with_braced_arg(text: str, cmd_names: Tuple[str, ...]) -> str:
    pat = re.compile(r"\\(?:" + "|".join(re.escape(c) for c in cmd_names) + r")\*?(?:\[[^\]]*\])*\s*\{")
    out: List[str] = []
    pos = 0
    while True:
        m = pat.search(text, pos)
        if not m:
            out.append(text[pos:])
            break
        out.append(text[pos : m.start()])
        _, end_idx = extract_braced_arg(text, m.end() - 1)
        out.append("\n" * text[m.start() : end_idx].count("\n"))
        pos = end_idx
    return "".join(out)


def unwrap_formatting(text: str) -> str:
    s = text
    for _ in range(4):
        s = re.sub(
            r"\\(?:textbf|textit|emph|texttt|textsf|textsc|mathrm|text|color|textcolor(?:\{[^}]*\})?)\{([^{}]*)\}",
            r"\1",
            s,
        )
    return s


def mask_math_and_verbatim(text: str) -> str:
    def _blank(m: re.Match[str]) -> str:
        return "\n" * m.group(0).count("\n")

    s = text
    for env in (
        "verbatim", "verbatim*", "lstlisting", "minted",
        "equation", "equation*", "align", "align*", "gather", "gather*", "multline", "multline*", "eqnarray", "eqnarray*",
    ):
        s = re.sub(rf"\\begin\{{{re.escape(env)}\}}.*?\\end\{{{re.escape(env)}\}}", _blank, s, flags=re.S)
    s = re.sub(r"\$\$.*?\$\$", _blank, s, flags=re.S)
    s = re.sub(r"\\\[.*?\\\]", _blank, s, flags=re.S)
    s = re.sub(r"(?<!\\)\$(?!\$)(?:\\.|[^$\\])+(?<!\\)\$", _blank, s)
    return s


def extract_abstract_and_body(clean_tex: str) -> Tuple[str, int, str, int]:
    """Return (abstract_raw, abstract_base_line, body_raw, body_base_line)."""
    doc_m = re.search(r"\\begin\{document\}(.*)\\end\{document\}", clean_tex, re.S)
    doc_body = doc_m.group(1) if doc_m else clean_tex
    doc_base_line = clean_tex[: doc_m.start(1)].count("\n") if doc_m else 0

    # Cut bibliography tail from body
    bib_cut = re.search(r"(?:\\bibliography\{|\\begin\{thebibliography\})", doc_body)
    if bib_cut:
        doc_body = doc_body[: bib_cut.start()]

    abs_raw = ""
    abs_base_line = doc_base_line
    body_start_idx = 0

    m_env = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", doc_body, re.S)
    if m_env:
        abs_raw = m_env.group(1)
        abs_base_line = doc_base_line + doc_body[: m_env.start(1)].count("\n")
        body_start_idx = m_env.end()
    else:
        m_inline = re.search(
            r"(?:\\textbf\{(?:[^{}]|\{[^{}]*\})*Abstract\.?\}|\\section\*?\{Abstract\})\s*(?:\\;|\s)*(.*?)(?=\n\s*\n|\\section\b|\\vspace\b)",
            doc_body,
            re.S,
        )
        if m_inline:
            abs_raw = m_inline.group(1)
            abs_base_line = doc_base_line + doc_body[: m_inline.start(1)].count("\n")
            body_start_idx = m_inline.end()

    # If a \section{...} starts after Abstract (skipping Keywords/title block), begin main body there
    sec_m = re.search(r"\\section\*?\{", doc_body[body_start_idx:])
    if sec_m:
        body_start_idx = body_start_idx + sec_m.start()

    body_raw = doc_body[body_start_idx:]
    body_base_line = doc_base_line + doc_body[:body_start_idx].count("\n")
    return abs_raw, abs_base_line, body_raw, body_base_line


def plain_text_for_word_count(fragment: str) -> str:
    s = CITE_RE.sub("", fragment)
    s = re.sub(r"\\(?:ref|eqref|label)\{[^}]*\}", "", s)
    s = re.sub(r"\\texorpdfstring\{[^}]*\}\{([^}]*)\}", r"\1", s)
    s = unwrap_formatting(s)
    s = re.sub(r"\\[a-zA-Z]+\*?", " ", s)
    s = s.replace("~", " ").replace("$", " ").replace("{", " ").replace("}", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def count_abstract_metrics(abs_raw: str) -> Dict[str, Any]:
    cites_in_abs = [m.group(0) for m in CITE_RE.finditer(abs_raw)]
    plain = plain_text_for_word_count(abs_raw)
    ws_words = [w for w in plain.split(" ") if re.search(r"[A-Za-z0-9]", w)]
    hyphen_split = [w for w in re.split(r"[\s\-–—]+", plain) if re.search(r"[A-Za-z0-9]", w)]
    alnum_tokens = re.findall(r"[A-Za-z0-9]+", plain)
    return {
        "found": bool(abs_raw.strip()),
        "whitespace_words": len(ws_words),
        "hyphen_split_words": len(hyphen_split),
        "alpha_num_tokens": len(alnum_tokens),
        "citations_in_abstract": cites_in_abs,
    }


def build_tool_pattern(name: str) -> re.Pattern[str]:
    return re.compile(rf"(?<![A-Za-z0-9_]){re.escape(name)}(?![A-Za-z0-9_])")


def audit_external_tools(body_raw: str, body_base_line: int, external_tools: List[str]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Verify every named external tool is cited on its exact first body mention."""
    # Replace \cite... with <<CITE>> while preserving line numbers
    def _cite_marker(m: re.Match[str]) -> str:
        return "<<CITE>>" + ("\n" * m.group(0).count("\n"))

    work = CITE_RE.sub(_cite_marker, body_raw)
    work = strip_commands_with_braced_arg(work, ("label", "ref", "eqref", "includegraphics", "url", "href"))
    work = unwrap_formatting(work)

    summary: List[Dict[str, Any]] = []
    defects: List[Dict[str, Any]] = []

    for tool in external_tools:
        pat = build_tool_pattern(tool)
        m = pat.search(work)
        if not m:
            summary.append({"tool": tool, "mentioned": False, "first_line": None, "cited_on_first_mention": None})
            continue
        ln = body_base_line + work[: m.start()].count("\n") + 1
        # Inspect clause immediately following first mention up to punctuation / conjunction boundary
        tail = work[m.end() : m.end() + 120]
        # Stop at sentence/clause boundaries: ., ;, ,, double newline, or ' and '
        stop_m = re.search(r"(?:\.\s|\.$|;|,|\n\s*\n|\band\b|\bversus\b|\bvs\.?\b|\bover\b)", tail)
        clause = tail[: stop_m.start()] if stop_m else tail
        cited = "<<CITE>>" in clause
        summary.append({
            "tool": tool,
            "mentioned": True,
            "first_line": ln,
            "cited_on_first_mention": cited,
            "context": work[max(0, m.start() - 20) : min(len(work), m.end() + 60)].replace("\n", " ").strip(),
        })
        if not cited:
            defects.append({
                "severity": "error",
                "code": "EXTERNAL_TOOL_UNCITED_FIRST_MENTION",
                "location": f"L{ln}",
                "detail": f"External tool '{tool}' is not cited at its first body mention.",
            })
    return summary, defects


def audit_internal_arms(full_doc_body: str, base_line: int, internal_arms: List[str]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Verify named internal control arms are NEVER directly cited."""
    def _cite_marker(m: re.Match[str]) -> str:
        return "<<CITE>>" + ("\n" * m.group(0).count("\n"))

    work = CITE_RE.sub(_cite_marker, full_doc_body)
    work = strip_commands_with_braced_arg(work, ("label", "ref", "eqref", "includegraphics", "url", "href"))
    work = unwrap_formatting(work)

    direct_cite_re = re.compile(r"^[\s~]*(?:\[[A-Za-z0-9+\-]+\])?[\s~]*\)?[\s~]*<<CITE>>")
    summary: List[Dict[str, Any]] = []
    defects: List[Dict[str, Any]] = []

    for arm in internal_arms:
        pat = build_tool_pattern(arm)
        matches = list(pat.finditer(work))
        cited_lines: List[int] = []
        for m in matches:
            tail = work[m.end() : m.end() + 40]
            if direct_cite_re.match(tail):
                ln = base_line + work[: m.start()].count("\n") + 1
                cited_lines.append(ln)
                defects.append({
                    "severity": "error",
                    "code": "INTERNAL_ARM_CITED",
                    "location": f"L{ln}",
                    "detail": f"Internal control arm '{arm}' must NOT be cited.",
                })
        summary.append({
            "arm": arm,
            "mentions": len(matches),
            "cited_lines": cited_lines,
            "ok": len(cited_lines) == 0,
        })
    return summary, defects


def is_acronym_expanded_at(text: str, start: int, end: int, base_acr: str) -> bool:
    """Check whether acronym occurrence at text[start:end] is introduced/expanded in-place."""
    before = text[max(0, start - 90) : start]
    after = text[end : min(len(text), end + 90)]

    # Pattern 1: "... full expansion (ACR)" or "OpenQASM~3 (QASM3)" or "(CNOT, written CX)"
    if re.search(
        r"(?:[A-Za-z]{2,}[\s\-~]+[A-Za-z0-9]{1,}|[A-Za-z]{5,})\s*[\(\[]"
        r"(?:[A-Z]{2,}[,;]\s*(?:written|denoted|or)\s+|(?:also\s+)?(?:written|denoted|abbreviated)\s+)?$",
        before,
    ):
        return True
    # Pattern 2: "ACR (full expansion words)" or "ACR [full expansion words]"
    if re.match(r"^\s*[\(\[]\s*[A-Za-z]{2,}[\s\-~]+[A-Za-z0-9]{1,}", after):
        return True
    # Pattern 3: "ACR, short for ..." / "ACR stands for ..." / "ACR denotes ..."
    if re.match(r"^\s*,?\s*(?:short\s+for|stands\s+for|denotes|refers\s+to|or\s+[A-Za-z]{3,}\s+[A-Za-z]{3,})", after, re.IGNORECASE):
        return True
    # Pattern 4: "... (also written ACR)" / "... known as ACR"
    if re.search(r"(?:written|denoted|termed|called|known\s+as|abbreviated)\s+$", before, re.IGNORECASE):
        return True
    # Pattern 5: Cited external tool/system proper name immediately followed by <<CITE>> (e.g., SABRE \cite{...})
    if re.match(r"^[\s~]*(?:\[[A-Za-z0-9+\-]+\])?[\s~]*<<CITE>>", after):
        return True
    return False


def audit_cold_acronyms(
    abs_raw: str,
    body_raw: str,
    body_base_line: int,
    allowed_acronyms: Set[str],
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Ensure uppercase domain acronyms are expanded on or before first body use."""
    # Preserve <<CITE>> markers so cited proper system names (e.g. SABRE \cite{...}) are recognized
    def _cite_marker(m: re.Match[str]) -> str:
        return "<<CITE>>" + ("\n" * m.group(0).count("\n"))

    clean_body = CITE_RE.sub(_cite_marker, body_raw)
    clean_body = mask_math_and_verbatim(clean_body)
    clean_body = re.sub(
        r"\\begin\{(?:tabular|tabularx|array|algorithmic)\*?\}.*?\\end\{(?:tabular|tabularx|array|algorithmic)\*?\}",
        lambda m: "\n" * m.group(0).count("\n"),
        clean_body,
        flags=re.S,
    )
    clean_body = strip_commands_with_braced_arg(
        clean_body,
        (
            "label", "ref", "eqref", "includegraphics", "url", "href", "texttt",
            "definecolor", "color", "section", "subsection", "subsubsection", "tablenote",
        ),
    )
    clean_body = unwrap_formatting(clean_body)

    # Harvest inline glossary definitions from \tablenote{...} legends (e.g., "KAK Cartan two-qubit decomposition")
    expanded_set: Set[str] = set()
    for tn_m in re.finditer(r"\\tablenote\s*\{", body_raw):
        tn_content, _ = extract_braced_arg(body_raw, tn_m.end() - 1)
        tn_plain = unwrap_formatting(tn_content)
        for gm in re.finditer(r"\b([A-Z]{2,}[0-9]*)\s+[A-Za-z][a-z]+(?:[\s\-]+[A-Za-z][a-z]+)?", tn_plain):
            expanded_set.add(gm.group(1))

    # Pre-check expansions that may already occur in Abstract
    clean_abs = unwrap_formatting(mask_math_and_verbatim(abs_raw))

    for m in ACRONYM_TOKEN_RE.finditer(clean_abs):
        base = m.group(1)
        if is_acronym_expanded_at(clean_abs, m.start(), m.end(), base):
            expanded_set.add(base)

    seen_first: Set[str] = set()
    cold_hits: List[Dict[str, Any]] = []
    defects: List[Dict[str, Any]] = []

    for m in ACRONYM_TOKEN_RE.finditer(clean_body):
        base = m.group(1)
        if base == "CITE":
            continue
        alpha_only = re.sub(r"[0-9]+$", "", base)
        if len(alpha_only) < 2:
            continue
        if len(alpha_only) == 2 and alpha_only not in WATCHED_TWO_LETTER_ACRONYMS:
            continue
        if base in allowed_acronyms or alpha_only in allowed_acronyms:
            continue

        if is_acronym_expanded_at(clean_body, m.start(), m.end(), base):
            expanded_set.add(base)
            expanded_set.add(alpha_only)
            seen_first.add(base)
            continue

        if base in seen_first or alpha_only in seen_first:
            continue
        seen_first.add(base)

        if base in expanded_set or alpha_only in expanded_set:
            continue

        ln = body_base_line + clean_body[: m.start()].count("\n") + 1
        ctx = clean_body[max(0, m.start() - 25) : min(len(clean_body), m.end() + 25)].replace("\n", " ").strip()
        cold_hits.append({"acronym": m.group(0), "line": ln, "context": ctx})
        defects.append({
            "severity": "error",
            "code": "COLD_ACRONYM",
            "location": f"L{ln}",
            "detail": f"Acronym '{m.group(0)}' used without expansion on/before first body use ({ctx}).",
        })

    return cold_hits, defects


def audit_leaked_filenames(clean_tex: str) -> List[Dict[str, Any]]:
    """Detect leaked repository filenames (*.json, *.csv, *.py, src/..., experiments/...) in scientific body."""
    doc_m = re.search(r"\\begin\{document\}(.*)\\end\{document\}", clean_tex, re.S)
    scan = doc_m.group(1) if doc_m else clean_tex
    base_ln = clean_tex[: doc_m.start(1)].count("\n") if doc_m else 0

    # Stop before bibliography or Data/Code Availability disclosures (where public verifier scripts are intentionally named)
    tail_cut = re.search(
        r"(?:\\bibliography\{|\\begin\{thebibliography\}|\\section\*?\{(?:Code|Data)\s+Availability\})",
        scan,
        re.IGNORECASE,
    )
    if tail_cut:
        scan = scan[: tail_cut.start()]

    # Strip legitimate TeX file-loading commands and URLs
    sanitized = strip_commands_with_braced_arg(
        scan,
        ("includegraphics", "bibliography", "bibliographystyle", "input", "include", "url", "href", "label", "ref", "eqref"),
    )

    defects: List[Dict[str, Any]] = []
    for m in LEAKED_FILENAME_RE.finditer(sanitized):
        ln = base_ln + sanitized[: m.start()].count("\n") + 1
        defects.append({
            "severity": "error",
            "code": "LEAKED_REPO_FILENAME",
            "location": f"L{ln}",
            "detail": m.group(0).replace("\\_", "_"),
        })
    return defects


def audit_tex(
    tex_path: Path,
    external_tools: List[str],
    internal_arms: List[str],
    allow_acronyms: List[str],
    abstract_max_words: int,
) -> Dict[str, Any]:
    clean_tex, resolved_files = resolve_tex_tree(tex_path)
    abs_raw, abs_base_line, body_raw, body_base_line = extract_abstract_and_body(clean_tex)

    defects: List[Dict[str, Any]] = []

    # (e) Abstract word count + zero citations in Abstract
    abs_metrics = count_abstract_metrics(abs_raw)
    if abs_metrics["found"]:
        if abs_metrics["whitespace_words"] > abstract_max_words:
            defects.append({
                "severity": "error",
                "code": "ABSTRACT_TOO_LONG",
                "location": f"L{abs_base_line + 1}",
                "detail": f"Abstract has {abs_metrics['whitespace_words']} whitespace words > cap {abstract_max_words}.",
            })
        for c in abs_metrics["citations_in_abstract"]:
            defects.append({
                "severity": "error",
                "code": "ABSTRACT_HAS_CITATION",
                "location": f"L{abs_base_line + 1}",
                "detail": f"Citation not allowed in Abstract: {c}",
            })

    # (a) External tools cited on first body mention
    ext_summary, ext_defects = audit_external_tools(body_raw, body_base_line, external_tools)
    defects.extend(ext_defects)

    # (b) Internal arms NEVER cited (check Abstract + Body)
    doc_m = re.search(r"\\begin\{document\}(.*)\\end\{document\}", clean_tex, re.S)
    full_doc_body = doc_m.group(1) if doc_m else clean_tex
    full_base_line = clean_tex[: doc_m.start(1)].count("\n") if doc_m else 0
    bib_cut = re.search(r"(?:\\bibliography\{|\\begin\{thebibliography\})", full_doc_body)
    if bib_cut:
        full_doc_body = full_doc_body[: bib_cut.start()]
    arm_summary, arm_defects = audit_internal_arms(full_doc_body, full_base_line, internal_arms)
    defects.extend(arm_defects)

    # (c) Uppercase acronyms expanded on/before first body use
    allowed_set = set(DEFAULT_ALLOWED_ACRONYMS)
    for a in allow_acronyms:
        allowed_set.add(a.strip().rstrip("s"))
        allowed_set.add(a.strip())
    # Automatically allow uppercase tokens embedded inside declared tool/arm names (e.g., TKET-GPS, QuCLEAR, Reset-EqCPU)
    for token_src in list(external_tools) + list(internal_arms):
        for tok in re.findall(r"[A-Z]{2,}[0-9]*[A-Z]*", token_src):
            allowed_set.add(tok)
    cold_acronyms, acr_defects = audit_cold_acronyms(abs_raw, body_raw, body_base_line, allowed_set)
    defects.extend(acr_defects)

    # (d) Leaked repo filenames
    file_defects = audit_leaked_filenames(clean_tex)
    defects.extend(file_defects)

    errors = [d for d in defects if d["severity"] == "error"]
    return {
        "ok": len(errors) == 0,
        "file": str(tex_path),
        "resolved_files": resolved_files,
        "abstract_metrics": abs_metrics,
        "abstract_max_words": abstract_max_words,
        "external_tools": ext_summary,
        "internal_arms": arm_summary,
        "cold_acronyms": cold_acronyms,
        "leaked_filenames": [d["detail"] for d in file_defects],
        "error_count": len(errors),
        "defects": defects,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="First-time-reader audit for external-tool cites, internal arms, acronyms, repo filenames, and Abstract.")
    ap.add_argument("tex_file", type=Path, help="Path to target .tex manuscript.")
    ap.add_argument("--external-tools", nargs="+", default=[], help="Named external tools that MUST be cited on first body mention.")
    ap.add_argument("--internal-arms", nargs="+", default=[], help="Named internal control arms that MUST NEVER be cited.")
    ap.add_argument("--allow-acronyms", nargs="+", default=[], help="Additional uppercase acronyms allowed without expansion.")
    ap.add_argument("--abstract-max-words", type=int, default=200, help="Maximum Abstract word count (default 200).")
    ap.add_argument("--out", type=Path, default=None, help="Optional JSON report path.")
    args = ap.parse_args(argv)

    if not args.tex_file.is_file():
        print(json.dumps({"ok": False, "error": f"File not found: {args.tex_file}"}), file=sys.stderr)
        return 2

    try:
        report = audit_tex(
            args.tex_file.resolve(),
            external_tools=args.external_tools,
            internal_arms=args.internal_arms,
            allow_acronyms=args.allow_acronyms,
            abstract_max_words=args.abstract_max_words,
        )
    except OSError as exc:
        print(json.dumps({"ok": False, "error": f"Failed to read TeX file: {exc}"}), file=sys.stderr)
        return 2

    payload = json.dumps(report, indent=2)
    if args.out:
        write_json_atomic(args.out, payload)
    print(payload)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
