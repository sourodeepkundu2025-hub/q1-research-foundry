#!/usr/bin/env python3
"""Deterministic Manuscript Readability, Caption, Tone & Hygiene Linter (V2.0).

Enforces senior-professor SOTA readability and cleanliness gates on any LaTeX
manuscript (.tex), resolving \\input{}/\\include{} subfiles recursively:
  - Table title word-count ceiling (default <= 16 words)
  - Figure caption word-count ceiling (default <= 38 words)
  - Global AND per-paragraph localized prose numeric density (nums/100w)
  - Paragraph word cap, marathon sentences, and optional Abstract word cap
  - Zero Franken-table cramping (\\scriptsize / \\resizebox inside tables)
  - Zero bolted-on \\appendix or broken Supplement pointers
  - Context-aware first-person check (NEVER flags 'US' or '100 us'; skips
    \\title/\\author/math/verbatim)
  - Zero promotional hype, zero tracker/defence jargon, zero prose em-dashes,
    optional footnote ban, panel-case check, custom regex banlist, and extra-files scan
  - Theorem \\text{}-vs-\\mathrm{} upright-subscript warning
  - BibTeX 100% utilization (ignoring @string/@preamble/@comment)
  - Universal synced secret / API key / CRN / job-ID / credential / path leak scan
  - --strict mode promoting warnings & marathon sentences to errors
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import sys
from typing import Any, Dict, List, Optional, Set, Tuple


HYPE_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("flagship", re.compile(r"\bflagship\b", re.IGNORECASE)),
    ("unanimous_dominance", re.compile(r"\bunanimous\s+dominance\b", re.IGNORECASE)),
    ("sweeps_competitor", re.compile(r"\bsweeps\s+(?:every|all)\b", re.IGNORECASE)),
    ("four_decisive_findings", re.compile(r"\bdecisive\s+findings?\b", re.IGNORECASE)),
    ("slashes", re.compile(r"\bslash(?:es|ed|ing)?\b", re.IGNORECASE)),
    ("resolves_regime_boundary", re.compile(r"\bresolves\s+the\s+regime\s+boundary\b", re.IGNORECASE)),
    ("physics_grounded", re.compile(r"\bphysics[- ]grounded\b", re.IGNORECASE)),
    ("first_of_its_kind", re.compile(r"\bfirst[- ]of[- ]its[- ]kind\b", re.IGNORECASE)),
)

SECRET_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("cloud_crn", re.compile(r"crn:v1:", re.IGNORECASE)),
    ("api_key_assign", re.compile(r"api[_-]?key\s*[:=]", re.IGNORECASE)),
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
    ("local_windows_path", re.compile(r"[A-Za-z]:(?:\\{1,2}|/)Users(?:\\{1,2}|/)", re.IGNORECASE)),
)

VENUE_LOCKIN_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("ieee_tcad_brand", re.compile(r"\b(?:IEEE\s+TCAD|Transactions\s+on\s+Computer[- ]Aided\s+Design)\b")),
    ("acmart_class", re.compile(r"\\documentclass(?:\[[^\]]*\])?\{acmart\}")),
    ("quantumarticle_class", re.compile(r"\\documentclass(?:\[[^\]]*\])?\{quantumarticle\}")),
    ("ieeetran_class", re.compile(r"\\documentclass(?:\[[^\]]*\])?\{IEEEtran\}")),
    ("this_transactions", re.compile(r"\bthis\s+Transactions\s+(?:paper|article|manuscript)\b", re.IGNORECASE)),
)

TRACKER_JARGON_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("hypothesis_id", re.compile(r"(?<![A-Za-z0-9_\\])H[0-9](?![A-Za-z0-9_])")),
    ("eval_code", re.compile(r"\bEC-\d+[a-z]?\b")),
    ("claim_id", re.compile(r"\bC0[1-9]\b")),
    ("tracker_prefix", re.compile(r"\b(?:KILL|NEG|BAN|EXP|CCF|PIPE|DEF-W\d+)-[A-Za-z0-9_-]+\b")),
    ("internal_wave_gate", re.compile(r"\b(?:Wave\s+\d+|Gate\s+G-?\d+)\b")),
    ("internal_schema_key", re.compile(r"\b(?:qpu_jobs_submitted|method_promoted|SamplerV2|frozen\s+baseline)\b")),
    ("ephemeral_version", re.compile(r"\b(?:v[12](?:\.\d+)?|legacy\s+(?:code|pipeline|baseline|version|patent))\b", re.IGNORECASE)),
)

SUPPLEMENT_PTR_RE = re.compile(r"\b(?:Supplementary\s+Material|Table~?S-[IVXLCDM\d]+|Fig\.?~?S\d+|Sec\.?~?S-[IVXLCDM\d]+)\b")
FIRST_PERSON_CAND_RE = re.compile(r"\b(?:we|our|ours|us|ourselves|my|mine)\b", re.IGNORECASE)
NUM_TOKEN_RE = re.compile(r"(?<![A-Za-z_\\])\d+(?:[\.,]\d+)?%?(?![A-Za-z_])")
EM_DASH_RE = re.compile(r"(?:\u2014|(?<!-)---(?!-)|(?<=\S)[ \t]+[-\u2013][ \t]+(?=\S))")
FOOTNOTE_RE = re.compile(r"\\footnote(?:mark|text)?\b")
BIB_ENTRY_RE = re.compile(r"@([A-Za-z]+)\s*[\{\(]\s*([^,\s\}\)]+)\s*,")
IGNORED_BIB_TYPES = frozenset({"string", "preamble", "comment"})

UPPER_PANEL_CTX_RE = re.compile(
    r"(?:(?:Fig(?:ure|\.)?|Panel|panels?)\s*(?:~?\d+|~?\\ref\{[^}]+\})?\s*\(([A-H])\)|\\textbf\{([A-H])\}\s*[,\.])"
)
LOWER_PANEL_CTX_RE = re.compile(
    r"(?:(?:Fig(?:ure|\.)?|Panel|panels?)\s*(?:~?\d+|~?\\ref\{[^}]+\})?\s*\(([a-h])\)|\\textbf\{([a-h])\}\s*[,\.])"
)


def write_json_atomic(path: Path, payload: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(payload, encoding="utf-8", errors="replace")
    os.replace(tmp, path)


def strip_comments(tex: str) -> str:
    return "\n".join(re.sub(r"(?<!\\)%.*$", "", line) for line in tex.splitlines())


def resolve_tex_tree(tex_path: Path, root_dir: Optional[Path] = None, stack: Optional[Set[Path]] = None) -> Tuple[str, str, List[str]]:
    """Read tex_path and recursively expand \\input{}/\\include{} safely (cycle-proof)."""
    resolved = tex_path.resolve()
    base_root = root_dir or resolved.parent
    active = set(stack) if stack else set()
    if resolved in active:
        return "", "", []
    active.add(resolved)

    raw = resolved.read_text(encoding="utf-8", errors="replace")
    clean = strip_comments(raw)
    visited_files: List[str] = [str(resolved)]

    input_re = re.compile(r"\\(?:input|include)\{([^}]+)\}")

    def _expand(text: str, keep_comments: bool) -> str:
        out_parts: List[str] = []
        pos = 0
        for m in input_re.finditer(text):
            # Skip commented-out \input lines when expanding raw text
            line_start = text.rfind("\n", 0, m.start()) + 1
            prefix = text[line_start : m.start()]
            if keep_comments and re.search(r"(?<!\\)%", prefix):
                continue
            target_str = m.group(1).strip()
            candidates = [
                resolved.parent / target_str,
                resolved.parent / f"{target_str}.tex",
                base_root / target_str,
                base_root / f"{target_str}.tex",
            ]
            found: Optional[Path] = None
            for cand in candidates:
                if cand.is_file():
                    found = cand.resolve()
                    break
            if found is not None and found not in active:
                sub_raw, sub_clean, sub_files = resolve_tex_tree(found, base_root, active)
                for sf in sub_files:
                    if sf not in visited_files:
                        visited_files.append(sf)
                out_parts.append(text[pos : m.start()])
                out_parts.append("\n" + (sub_raw if keep_comments else sub_clean) + "\n")
                pos = m.end()
        out_parts.append(text[pos:])
        return "".join(out_parts)

    expanded_clean = _expand(clean, keep_comments=False)
    expanded_raw = _expand(raw, keep_comments=True)
    return expanded_raw, expanded_clean, visited_files


def extract_braced_arg(text: str, start_brace: int) -> Tuple[str, int]:
    """Return balanced content inside {...} starting at text[start_brace] == '{'."""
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


def strip_commands_with_braced_arg(text: str, cmd_names: Tuple[str, ...], replacement: str = "") -> str:
    """Strip \\cmd*[...]{...} with balanced brace matching (handles nested braces)."""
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
        # Preserve newline count so line numbers remain accurate
        newlines = text[m.start() : end_idx].count("\n")
        out.append(replacement + ("\n" * newlines if replacement == "" else ""))
        pos = end_idx
    return "".join(out)


def mask_math_and_verbatim(text: str) -> str:
    """Replace verbatim/code/math blocks with spaces preserving newlines for accurate line numbers."""
    def _blank(m: re.Match[str]) -> str:
        return "\n" * m.group(0).count("\n")

    s = text
    for env in (
        "verbatim", "verbatim*", "lstlisting", "minted",
        "equation", "equation*", "align", "align*", "gather", "gather*", "multline", "multline*", "eqnarray", "eqnarray*",
    ):
        s = re.sub(rf"\\begin\{{{re.escape(env)}\}}.*?\\end\{{{re.escape(env)}\}}", _blank, s, flags=re.S)
    # Display math $$...$$ and \[...\]
    s = re.sub(r"\$\$.*?\$\$", _blank, s, flags=re.S)
    s = re.sub(r"\\\[.*?\\\]", _blank, s, flags=re.S)
    # Inline math $...$ (ignoring escaped \$)
    s = re.sub(r"(?<!\\)\$(?!\$)(?:\\.|[^$\\])+(?<!\\)\$", _blank, s)
    return s


def latex_to_plain_words(fragment: str) -> List[str]:
    s = fragment
    s = re.sub(r"\\(?:cite[a-zA-Z]*|ref|eqref|label)\{[^}]*\}", "", s)
    s = re.sub(r"\\texorpdfstring\{[^}]*\}\{([^}]*)\}", r"\1", s)
    for _ in range(5):
        s = re.sub(
            r"\\(?:textbf|textit|emph|texttt|mathrm|text|mathcal|mathbf|operatorname|color|textcolor(?:\{[^}]*\})?)\{([^{}]*)\}",
            r"\1",
            s,
        )
    s = re.sub(r"\\[a-zA-Z]+\*?", " ", s)
    s = s.replace("~", " ").replace("$", " ").replace("{", " ").replace("}", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return [w for w in s.split(" ") if re.search(r"[A-Za-z0-9]", w)]


def parse_floats(tex: str, env_prefix: str) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    pattern = re.compile(rf"\\begin\{{{env_prefix}\*?\}}(.*?)\\end\{{{env_prefix}\*?\}}", re.S)
    for m in pattern.finditer(tex):
        block = m.group(1)
        line_no = tex[: m.start()].count("\n") + 1
        cap_match = re.search(r"\\caption(?:\[[^\]]*\])?\s*\{", block)
        caption_raw = ""
        if cap_match:
            caption_raw, _ = extract_braced_arg(block, cap_match.end() - 1)
        lbl_match = re.search(r"\\label\{([^}]+)\}", block)
        label = lbl_match.group(1) if lbl_match else f"{env_prefix}@L{line_no}"
        words = latex_to_plain_words(caption_raw)
        results.append(
            {
                "label": label,
                "line": line_no,
                "word_count": len(words),
                "has_scriptsize": bool(re.search(r"\\scriptsize\b", block)),
                "has_resizebox": bool(re.search(r"\\resizebox\b", block)),
                "preview": " ".join(words[:18]),
                "caption_raw": caption_raw,
            }
        )
    return results


def extract_abstract_text(clean_tex: str) -> str:
    m = re.search(r"\\begin\{abstract\}(.*?)\\end\{abstract\}", clean_tex, re.S)
    if m:
        return m.group(1)
    # Inline journal style: \textbf{\color{...}Abstract.} or \section*{Abstract}
    m2 = re.search(
        r"(?:\\textbf\{(?:[^{}]|\{[^{}]*\})*Abstract\.?\}|\\section\*?\{Abstract\})\s*(?:\\;|\s)*(.*?)(?:\n\s*\n|\\section\b|\\vspace\b)",
        clean_tex,
        re.S,
    )
    return m2.group(1) if m2 else ""


def extract_body_prose(tex: str) -> str:
    m = re.search(r"\\begin\{document\}(.*)\\end\{document\}", tex, re.S)
    body = m.group(1) if m else tex
    for env in (
        "table", "table*", "figure", "figure*", "algorithm", "algorithm*",
        "equation", "equation*", "align", "align*", "gather", "gather*",
        "thebibliography", "verbatim", "verbatim*", "lstlisting", "minted",
        "flushleft", "titlepage", "proof",
    ):
        body = re.sub(rf"\\begin\{{{re.escape(env)}\}}.*?\\end\{{{re.escape(env)}\}}", "\n\n", body, flags=re.S)
    # Prevent bullet items or theorem/proposition boundaries from merging into artificial marathon sentences
    body = re.sub(r"\\item\b(?:\[[^\]]*\])?", "\n\n", body)
    body = re.sub(r"\\(?:begin|end)\{(?:enumerate|itemize|description|proposition|theorem|lemma|corollary|definition)\*?\}(?:\[[^\]]*\])?", "\n\n", body)
    body = strip_commands_with_braced_arg(
        body,
        ("section", "subsection", "subsubsection", "paragraph", "title", "author", "affil", "thanks", "date", "tablenote"),
        replacement="\n\n",
    )
    body = re.sub(
        r"\\(?:maketitle|bibliography|bibliographystyle|FloatBarrier|clearpage|newpage|thispagestyle|linenumbers)\b(?:\{[^}]*\})?",
        "",
        body,
    )
    return body


def analyze_prose(
    body: str,
    max_sentence_words: int,
    max_para_words: int,
    max_para_nums_per_100w: float,
) -> Dict[str, Any]:
    paras = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
    total_words = 0
    total_nums = 0
    marathon_sentences: List[Dict[str, Any]] = []
    long_paragraphs_list: List[Dict[str, Any]] = []
    dense_paragraphs: List[Dict[str, Any]] = []
    max_para_density = 0.0
    max_observed_para_words = 0

    for idx, p in enumerate(paras, start=1):
        words = latex_to_plain_words(p)
        if len(words) < 25:
            continue
        wcount = len(words)
        total_words += wcount
        if wcount > max_observed_para_words:
            max_observed_para_words = wcount
        plain = " ".join(words)
        p_nums = len(NUM_TOKEN_RE.findall(plain))
        total_nums += p_nums
        p_density = round(100.0 * p_nums / wcount, 2) if wcount else 0.0
        if p_density > max_para_density:
            max_para_density = p_density
        if p_density > max_para_nums_per_100w:
            dense_paragraphs.append({
                "para_index": idx,
                "words": wcount,
                "numbers": p_nums,
                "nums_per_100w": p_density,
                "preview": " ".join(words[:18]) + "...",
            })
        if wcount > max_para_words:
            long_paragraphs_list.append({
                "para_index": idx,
                "words": wcount,
                "preview": " ".join(words[:18]) + "...",
            })
        for sent in re.split(r"(?<=[.!?])\s+", plain):
            sw = [w for w in sent.split() if re.search(r"[A-Za-z0-9]", w)]
            if len(sw) > max_sentence_words:
                marathon_sentences.append({"words": len(sw), "preview": " ".join(sw[:20]) + "..."})

    density = round(100.0 * total_nums / total_words, 2) if total_words else 0.0
    return {
        "prose_words": total_words,
        "prose_numbers": total_nums,
        "nums_per_100w": density,
        "max_para_nums_per_100w": max_para_density,
        "dense_paragraphs": dense_paragraphs[:25],
        "dense_paragraph_count": len(dense_paragraphs),
        "max_para_words_observed": max_observed_para_words,
        "long_paragraphs_gt_180w": sum(1 for lp in long_paragraphs_list if lp["words"] > 180),
        "long_paragraphs": long_paragraphs_list[:25],
        "long_paragraph_count": len(long_paragraphs_list),
        "marathon_sentences": marathon_sentences[:25],
        "marathon_sentence_count": len(marathon_sentences),
    }


def find_first_person_hits(clean_tex: str) -> List[Tuple[int, str]]:
    """Scan body prose for first-person pronouns while excluding US / microsecond us / title / author / math / verbatim."""
    doc_m = re.search(r"\\begin\{document\}(.*)\\end\{document\}", clean_tex, re.S)
    scan_body = doc_m.group(1) if doc_m else clean_tex
    base_line = clean_tex[: doc_m.start(1)].count("\n") if doc_m else 0

    sanitized = mask_math_and_verbatim(scan_body)
    sanitized = strip_commands_with_braced_arg(
        sanitized,
        (
            "title", "author", "affil", "thanks", "email", "address",
            "label", "ref", "eqref", "includegraphics", "url", "href", "texttt",
            "cite", "citep", "citet", "citealp", "citealt", "citeauthor", "citeyear",
        ),
    )

    hits: List[Tuple[int, str]] = []
    for m in FIRST_PERSON_CAND_RE.finditer(sanitized):
        tok = m.group(0)
        if tok.lower() == "us":
            # Never flag uppercase 'US' (United States)
            if tok == "US":
                continue
            # Never flag microsecond '100 us', '50~us', '10\,us', '10-20 us', '/us', 'per us'
            ctx_before = sanitized[max(0, m.start() - 24) : m.start()]
            if re.search(r"(?:\d[\d.,\-–]*\s*(?:~|\\,|\\;)?\s*$|/\s*$|\bper\s+$|\bin\s+units\s+of\s+$)", ctx_before, re.IGNORECASE):
                continue
        ln = base_line + sanitized[: m.start()].count("\n") + 1
        hits.append((ln, tok))
    return hits


def find_theorem_text_warnings(clean_tex: str) -> List[Dict[str, Any]]:
    """Detect \\text{...} inside math inside theorem-like environments (renders italic under amsthm)."""
    hits: List[Dict[str, Any]] = []
    thm_re = re.compile(
        r"\\begin\{(theorem|proposition|lemma|corollary|definition)\*?\}(.*?)\\end\{\1\*?\}",
        re.S,
    )
    for m in thm_re.finditer(clean_tex):
        env_name = m.group(1)
        block = m.group(2)
        base_ln = clean_tex[: m.start()].count("\n")
        # Look for $...$ or equation/align containing \text{...}
        for math_m in re.finditer(r"(?<!\\)\$(?!\$)(?:\\.|[^$\\])+(?<!\\)\$|\\begin\{(?:equation|align)\*?\}.*?\\end\{(?:equation|align)\*?\}", block, re.S):
            if re.search(r"\\text\{", math_m.group(0)):
                ln = base_ln + block[: math_m.start()].count("\n") + 1
                hits.append({
                    "severity": "warning",
                    "code": "THEOREM_TEXT_ITALIC",
                    "location": f"{env_name}@L{ln}",
                    "detail": "Use \\mathrm{...} instead of \\text{...} inside theorem/proposition math so text stays upright.",
                })
    return hits


def load_forbid_regex_file(path: Path) -> List[Tuple[str, re.Pattern[str]]]:
    patterns: List[Tuple[str, re.Pattern[str]]] = []
    text = path.read_text(encoding="utf-8", errors="replace")
    for idx, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        patterns.append((f"custom_L{idx}", re.compile(line)))
    return patterns


def lint_tex(
    tex_path: Path,
    max_table_words: int,
    max_figure_words: int,
    max_nums_per_100w: float,
    max_para_nums_per_100w: float,
    max_para_words: int,
    max_sentence_words: int,
    abstract_max_words: Optional[int],
    venue_neutral: bool,
    forbid_appendix: bool,
    forbid_supplement_ptrs: bool,
    forbid_first_person: bool,
    forbid_tracker_jargon: bool,
    forbid_em_dash: bool,
    forbid_footnotes: bool,
    panel_case: Optional[str],
    custom_regexes: List[Tuple[str, re.Pattern[str]]],
    extra_files: List[Path],
    bib_path: Optional[Path],
    strict: bool,
) -> Dict[str, Any]:
    raw, clean, resolved_files = resolve_tex_tree(tex_path)

    tables = parse_floats(clean, "table")
    figures = parse_floats(clean, "figure")
    body_prose = extract_body_prose(clean)
    prose = analyze_prose(
        body_prose,
        max_sentence_words=max_sentence_words,
        max_para_words=max_para_words,
        max_para_nums_per_100w=max_para_nums_per_100w,
    )
    abstract_raw = extract_abstract_text(clean)
    abstract_word_count = len(latex_to_plain_words(abstract_raw)) if abstract_raw else 0

    defects: List[Dict[str, Any]] = []

    for t in tables:
        if t["word_count"] > max_table_words:
            defects.append({
                "severity": "error", "code": "TABLE_TITLE_TOO_LONG",
                "location": f"{t['label']} (L{t['line']})",
                "detail": f"{t['word_count']} words > cap {max_table_words}",
            })
        if t["has_scriptsize"] or t["has_resizebox"]:
            defects.append({
                "severity": "warning", "code": "TABLE_CRAMPED_TYPOGRAPHY",
                "location": f"{t['label']} (L{t['line']})",
                "detail": f"scriptsize={t['has_scriptsize']}, resizebox={t['has_resizebox']}",
            })

    for f in figures:
        if f["word_count"] > max_figure_words:
            defects.append({
                "severity": "error", "code": "FIGURE_CAPTION_TOO_LONG",
                "location": f"{f['label']} (L{f['line']})",
                "detail": f"{f['word_count']} words > cap {max_figure_words}",
            })

    if prose["nums_per_100w"] > max_nums_per_100w:
        defects.append({
            "severity": "warning", "code": "HIGH_PROSE_NUMERIC_DENSITY",
            "location": "body",
            "detail": f"{prose['nums_per_100w']} nums/100w > target {max_nums_per_100w}",
        })

    for dp in prose["dense_paragraphs"]:
        defects.append({
            "severity": "warning", "code": "PARAGRAPH_NUMERIC_SPIKE",
            "location": f"para#{dp['para_index']}",
            "detail": f"{dp['nums_per_100w']} nums/100w > cap {max_para_nums_per_100w} ({dp['preview']})",
        })

    for lp in prose["long_paragraphs"]:
        defects.append({
            "severity": "warning", "code": "LONG_PARAGRAPH",
            "location": f"para#{lp['para_index']}",
            "detail": f"{lp['words']} words > cap {max_para_words} ({lp['preview']})",
        })

    for ms in prose["marathon_sentences"]:
        defects.append({
            "severity": "warning", "code": "MARATHON_SENTENCE",
            "location": "body",
            "detail": f"{ms['words']} words > cap {max_sentence_words} ({ms['preview']})",
        })

    if abstract_max_words is not None and abstract_word_count > abstract_max_words:
        defects.append({
            "severity": "error", "code": "ABSTRACT_TOO_LONG",
            "location": "abstract",
            "detail": f"{abstract_word_count} words > cap {abstract_max_words}",
        })

    if forbid_appendix and re.search(r"\\appendix\b", clean):
        defects.append({"severity": "error", "code": "APPENDIX_PRESENT", "location": "tex", "detail": "\\appendix found"})

    if forbid_supplement_ptrs:
        for m in SUPPLEMENT_PTR_RE.finditer(clean):
            ln = clean[: m.start()].count("\n") + 1
            defects.append({
                "severity": "error", "code": "SUPPLEMENT_POINTER",
                "location": f"L{ln}", "detail": m.group(0),
            })

    if forbid_first_person:
        for ln, tok in find_first_person_hits(clean):
            defects.append({
                "severity": "error", "code": "FIRST_PERSON_PRONOUN",
                "location": f"L{ln}", "detail": tok,
            })

    # Mask math/verbatim & non-prose arguments for prose-style scans
    doc_m = re.search(r"\\begin\{document\}(.*)\\end\{document\}", clean, re.S)
    body_for_scan = doc_m.group(1) if doc_m else clean
    body_base_line = clean[: doc_m.start(1)].count("\n") if doc_m else 0
    prose_scan_text = mask_math_and_verbatim(body_for_scan)
    prose_scan_no_args = strip_commands_with_braced_arg(
        prose_scan_text,
        ("label", "ref", "eqref", "includegraphics", "url", "href", "cite", "citep", "citet"),
    )

    if forbid_tracker_jargon:
        for name, pat in TRACKER_JARGON_PATTERNS:
            for m in pat.finditer(prose_scan_no_args):
                ln = body_base_line + prose_scan_no_args[: m.start()].count("\n") + 1
                defects.append({
                    "severity": "error", "code": f"TRACKER_JARGON_{name.upper()}",
                    "location": f"L{ln}", "detail": m.group(0),
                })

    if forbid_em_dash:
        for m in EM_DASH_RE.finditer(prose_scan_no_args):
            ln = body_base_line + prose_scan_no_args[: m.start()].count("\n") + 1
            ctx = prose_scan_no_args[max(0, m.start() - 12) : min(len(prose_scan_no_args), m.end() + 12)].replace("\n", " ")
            defects.append({
                "severity": "error", "code": "PROSE_EM_DASH",
                "location": f"L{ln}", "detail": ctx.strip(),
            })

    if forbid_footnotes:
        for m in FOOTNOTE_RE.finditer(body_for_scan):
            ln = body_base_line + body_for_scan[: m.start()].count("\n") + 1
            defects.append({
                "severity": "error", "code": "FOOTNOTE_FORBIDDEN",
                "location": f"L{ln}", "detail": m.group(0),
            })

    if panel_case == "upper":
        for m in LOWER_PANEL_CTX_RE.finditer(body_for_scan):
            ln = body_base_line + body_for_scan[: m.start()].count("\n") + 1
            defects.append({
                "severity": "error", "code": "PANEL_CASE_MISMATCH",
                "location": f"L{ln}", "detail": f"Expected uppercase panel label, found: {m.group(0)}",
            })
    elif panel_case == "lower":
        for m in UPPER_PANEL_CTX_RE.finditer(body_for_scan):
            ln = body_base_line + body_for_scan[: m.start()].count("\n") + 1
            defects.append({
                "severity": "error", "code": "PANEL_CASE_MISMATCH",
                "location": f"L{ln}", "detail": f"Expected lowercase panel label, found: {m.group(0)}",
            })

    for name, pat in custom_regexes:
        for m in pat.finditer(clean):
            ln = clean[: m.start()].count("\n") + 1
            defects.append({
                "severity": "error", "code": "FORBIDDEN_CUSTOM_REGEX",
                "location": f"L{ln}", "detail": f"{name}: {m.group(0)[:60]}",
            })

    defects.extend(find_theorem_text_warnings(clean))

    bib_summary: Optional[Dict[str, Any]] = None
    if bib_path is not None and bib_path.is_file():
        bib_txt = bib_path.read_text(encoding="utf-8", errors="replace")
        bib_keys: List[str] = []
        for etype, key in BIB_ENTRY_RE.findall(bib_txt):
            if etype.lower() in IGNORED_BIB_TYPES:
                continue
            bib_keys.append(key.strip())
        cited: Set[str] = set()
        for m in re.finditer(r"\\cite[a-zA-Z]*(?:\[[^\]]*\])*\{([^}]+)\}", clean):
            for k in m.group(1).split(","):
                if k.strip():
                    cited.add(k.strip())
        uncited = [k for k in bib_keys if k not in cited]
        missing_in_bib = sorted(k for k in cited if k not in set(bib_keys))
        uses_compress = bool(re.search(r"\\usepackage\[[^\]]*compress[^\]]*\]\{natbib\}", clean))
        bib_summary = {
            "bib_entries": len(bib_keys),
            "cited_entries": len(set(bib_keys) & cited),
            "uncited": uncited,
            "missing_in_bib": missing_in_bib,
            "uses_natbib_compress": uses_compress,
        }
        for k in uncited:
            defects.append({"severity": "error", "code": "UNCITED_BIB_ENTRY", "location": bib_path.name, "detail": k})
        for k in missing_in_bib:
            defects.append({"severity": "error", "code": "MISSING_BIB_KEY", "location": "tex", "detail": k})
        if uses_compress:
            defects.append({
                "severity": "warning", "code": "NATBIB_COMPRESS_HIDES_NUMBERS",
                "location": "preamble",
                "detail": "Use [numbers,sort] instead of [numbers,sort&compress] so every [k] prints visibly.",
            })

    for name, pat in HYPE_PATTERNS:
        for m in pat.finditer(clean):
            ln = clean[: m.start()].count("\n") + 1
            defects.append({"severity": "error", "code": f"HYPE_{name.upper()}", "location": f"L{ln}", "detail": m.group(0)})

    for name, pat in SECRET_PATTERNS:
        for m in pat.finditer(raw):
            ln = raw[: m.start()].count("\n") + 1
            defects.append({"severity": "error", "code": f"SECRET_{name.upper()}", "location": f"L{ln}", "detail": "redacted_pattern_match"})

    if venue_neutral:
        for name, pat in VENUE_LOCKIN_PATTERNS:
            for m in pat.finditer(clean):
                ln = clean[: m.start()].count("\n") + 1
                defects.append({"severity": "error", "code": f"VENUE_LOCKIN_{name.upper()}", "location": f"L{ln}", "detail": m.group(0)})

    # Optional --extra-files scan (README.md, checklists, etc.)
    for ef in extra_files:
        ef_raw = ef.read_text(encoding="utf-8", errors="replace")
        for name, pat in SECRET_PATTERNS:
            for m in pat.finditer(ef_raw):
                ln = ef_raw[: m.start()].count("\n") + 1
                defects.append({"severity": "error", "code": f"SECRET_{name.upper()}", "location": f"{ef.name}:L{ln}", "detail": "redacted_pattern_match"})
        for name, pat in HYPE_PATTERNS:
            for m in pat.finditer(ef_raw):
                ln = ef_raw[: m.start()].count("\n") + 1
                defects.append({"severity": "error", "code": f"HYPE_{name.upper()}", "location": f"{ef.name}:L{ln}", "detail": m.group(0)})
        if forbid_tracker_jargon:
            for name, pat in TRACKER_JARGON_PATTERNS:
                for m in pat.finditer(ef_raw):
                    ln = ef_raw[: m.start()].count("\n") + 1
                    defects.append({"severity": "error", "code": f"TRACKER_JARGON_{name.upper()}", "location": f"{ef.name}:L{ln}", "detail": m.group(0)})
        if forbid_em_dash:
            for m in EM_DASH_RE.finditer(ef_raw):
                ln = ef_raw[: m.start()].count("\n") + 1
                defects.append({"severity": "error", "code": "PROSE_EM_DASH", "location": f"{ef.name}:L{ln}", "detail": m.group(0)})
        for name, pat in custom_regexes:
            for m in pat.finditer(ef_raw):
                ln = ef_raw[: m.start()].count("\n") + 1
                defects.append({"severity": "error", "code": "FORBIDDEN_CUSTOM_REGEX", "location": f"{ef.name}:L{ln}", "detail": f"{name}: {m.group(0)[:60]}"})

    if strict:
        for d in defects:
            if d["severity"] == "warning":
                d["severity"] = "error"
                d["promoted_by_strict"] = True

    errors = [d for d in defects if d["severity"] == "error"]
    warnings = [d for d in defects if d["severity"] == "warning"]

    # Omit raw caption strings from final JSON tables/figures to stay compact
    clean_tables = [{k: v for k, v in t.items() if k != "caption_raw"} for t in tables]
    clean_figures = [{k: v for k, v in f.items() if k != "caption_raw"} for f in figures]

    return {
        "ok": len(errors) == 0,
        "file": str(tex_path),
        "resolved_files": resolved_files,
        "strict": strict,
        "abstract_word_count": abstract_word_count,
        "table_count": len(clean_tables),
        "figure_count": len(clean_figures),
        "max_table_title_words": max((t["word_count"] for t in clean_tables), default=0),
        "max_figure_caption_words": max((f["word_count"] for f in clean_figures), default=0),
        "prose_metrics": prose,
        "bib_summary": bib_summary,
        "tables": clean_tables,
        "figures": clean_figures,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "defects": defects,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Lint LaTeX manuscript readability, captions, tone, and hygiene (V2.0).")
    ap.add_argument("tex_file", type=Path, help="Path to target .tex manuscript.")
    ap.add_argument("--max-table-words", type=int, default=16)
    ap.add_argument("--max-figure-words", type=int, default=38)
    ap.add_argument("--max-nums-per-100w", type=float, default=9.5)
    ap.add_argument("--max-para-nums-per-100w", type=float, default=12.0)
    ap.add_argument("--max-para-words", type=int, default=180)
    ap.add_argument("--max-sentence-words", type=int, default=50)
    ap.add_argument("--abstract-max-words", type=int, default=None, help="Optional maximum Abstract word count.")
    ap.add_argument("--venue-neutral", action="store_true", help="Fail on IEEE/ACM/Quantum venue self-branding.")
    ap.add_argument("--forbid-first-person", action="store_true", help="Fail on first-person pronouns (we/our/ours/us/my; skips US and 100 us).")
    ap.add_argument("--forbid-tracker-jargon", action="store_true", help="Fail on internal tracker/wave/hypothesis/legacy jargon.")
    ap.add_argument("--forbid-em-dash", action="store_true", help="Fail on prose em-dashes (— / --- / spaced hyphens).")
    ap.add_argument("--forbid-footnotes", action="store_true", help="Fail on LaTeX footnotes.")
    ap.add_argument("--panel-case", choices=("upper", "lower"), default=None, help="Enforce uppercase (A) or lowercase (a) figure panel labels.")
    ap.add_argument("--forbid-regex-file", type=Path, default=None, help="File containing forbidden regex patterns (one per line).")
    ap.add_argument("--extra-files", nargs="+", type=Path, default=[], help="Additional README/checklist files to scan for leaks/jargon.")
    ap.add_argument("--bib", type=Path, default=None, help="Optional references.bib to verify 100%% citation utilization.")
    ap.add_argument("--allow-appendix", action="store_true", help="Allow \\appendix in target file.")
    ap.add_argument("--allow-supplement-ptrs", action="store_true", help="Allow Supplementary Material / Table S- pointers.")
    ap.add_argument("--strict", action="store_true", help="Promote all warnings and marathon sentences to hard errors.")
    ap.add_argument("--out", type=Path, default=None, help="Optional JSON report path.")
    args = ap.parse_args(argv)

    if not args.tex_file.is_file():
        print(json.dumps({"ok": False, "error": f"File not found: {args.tex_file}"}), file=sys.stderr)
        return 2

    custom_regexes: List[Tuple[str, re.Pattern[str]]] = []
    if args.forbid_regex_file is not None:
        if not args.forbid_regex_file.is_file():
            print(json.dumps({"ok": False, "error": f"Regex file not found: {args.forbid_regex_file}"}), file=sys.stderr)
            return 2
        try:
            custom_regexes = load_forbid_regex_file(args.forbid_regex_file.resolve())
        except re.error as exc:
            print(json.dumps({"ok": False, "error": f"Invalid regex in {args.forbid_regex_file}: {exc}"}), file=sys.stderr)
            return 2

    resolved_extra: List[Path] = []
    for ef in args.extra_files:
        p = ef.resolve()
        if not p.is_file():
            print(json.dumps({"ok": False, "error": f"Extra file not found: {p}"}), file=sys.stderr)
            return 2
        resolved_extra.append(p)

    try:
        report = lint_tex(
            args.tex_file.resolve(),
            max_table_words=args.max_table_words,
            max_figure_words=args.max_figure_words,
            max_nums_per_100w=args.max_nums_per_100w,
            max_para_nums_per_100w=args.max_para_nums_per_100w,
            max_para_words=args.max_para_words,
            max_sentence_words=args.max_sentence_words,
            abstract_max_words=args.abstract_max_words,
            venue_neutral=args.venue_neutral,
            forbid_appendix=not args.allow_appendix,
            forbid_supplement_ptrs=not args.allow_supplement_ptrs,
            forbid_first_person=args.forbid_first_person,
            forbid_tracker_jargon=args.forbid_tracker_jargon,
            forbid_em_dash=args.forbid_em_dash,
            forbid_footnotes=args.forbid_footnotes,
            panel_case=args.panel_case,
            custom_regexes=custom_regexes,
            extra_files=resolved_extra,
            bib_path=args.bib.resolve() if args.bib else None,
            strict=args.strict,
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
