#!/usr/bin/env python3
"""Cryptographic WHITE-Sentence Lock & Scientific-Integrity Verifier (V2.0).

Pure Python 3 stdlib defense against BOTH:
  - Turnitin Wave-8 WHITE-sentence destruction (SHA-256 locks designated WHITE
    sentences at strictly 0 bytes altered, preserving relative order), AND
  - Wave-10 external-humanizer scientific hallucinations (verifies exact
    \\cite{...} order, numeric token parity, inequality sign parity
    (< / > / <= / >=), LaTeX brace balance, and zero prose em-dashes / spaced hyphens).

Subcommands:
  - lock   text_file --out PATH [--clean-indices 0,1,2 | --flagged-indices 3,4 | --all-clean]
  - verify text_file --lock PATH [--forbid-em-dash] [--out PATH]
"""
from __future__ import annotations

import argparse
from collections import Counter
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from typing import Any, Dict, List, Optional, Set, Tuple


ABBREV_END_RE = re.compile(
    r"\b(?:Fig|Figs|Tab|Tabs|Eq|Eqs|Sec|Secs|Ref|Refs|al|e\.g|i\.e|vs|Dr|Prof|No|Vol|pp|cf|etc|St|"
    r"Jan|Feb|Mar|Apr|Aug|Sept|Oct|Nov|Dec)\.$",
    re.IGNORECASE,
)

CITE_CMD_RE = re.compile(r"\\cite[a-zA-Z]*(?:\[[^\]]*\])*\{([^}]+)\}")
BRACKET_NUM_CITE_RE = re.compile(r"\[(\d+(?:[\s,\-\u2013]+\d+)*)\]")

# Numeric tokens (signed/unsigned decimals, scientific notation, percentages, comma-grouped thousands)
NUM_TOKEN_RE = re.compile(
    r"(?<![A-Za-z0-9_\\])(?:[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?%?|[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?%?)(?![A-Za-z0-9_])"
)

# Inequality operators with optional following numeric/symbolic RHS
INEQ_RE = re.compile(
    r"(\\leq|\\geq|\\le|\\ge|\\ll|\\gg|<=|>=|\u2264|\u2265|<|>)"
    r"(?:\s*(?:[+-]?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?%?))?"
)

EM_DASH_RE = re.compile(r"(?:\u2014|(?<!-)---(?!-)|(?<=\S)[ \t]+[-\u2013][ \t]+(?=\S))")


def write_json_atomic(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", errors="replace")
    os.replace(tmp, path)


def normalize_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def sha256_str(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def split_sentences(text: str) -> List[str]:
    """Deterministic academic sentence splitter preserving LaTeX commands & abbreviations."""
    norm = normalize_newlines(text)
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", norm) if p.strip()]
    sentences: List[str] = []

    for para in paragraphs:
        buf: List[str] = []
        n = len(para)
        i = 0
        brace_depth = 0
        in_math = False
        while i < n:
            ch = para[i]
            if ch == "\\" and i + 1 < n:
                buf.append(ch)
                buf.append(para[i + 1])
                i += 2
                continue
            if ch == "$":
                in_math = not in_math
            elif ch == "{":
                brace_depth += 1
            elif ch == "}" and brace_depth > 0:
                brace_depth -= 1

            buf.append(ch)
            if ch in ".!?" and brace_depth == 0 and not in_math:
                # Look ahead for whitespace followed by sentence-starting character or end of paragraph
                j = i + 1
                while j < n and para[j] in "'\")]}":
                    buf.append(para[j])
                    j += 1
                if j >= n:
                    sent = "".join(buf).strip()
                    if sent:
                        sentences.append(sent)
                    buf = []
                    i = j
                    continue
                if para[j].isspace():
                    current = "".join(buf)
                    # Do not split on decimal numbers (e.g., 0.98) or known abbreviations (Fig., e.g., et al.)
                    prev_is_digit = (i > 0 and para[i - 1].isdigit() and j < n and para[j].isdigit())
                    if not prev_is_digit and not ABBREV_END_RE.search(current.rstrip("'\")]} ")):
                        # Peek next non-space char
                        k = j
                        while k < n and para[k].isspace():
                            k += 1
                        if k >= n or para[k].isupper() or para[k] in "\\$\"'(":
                            sent = current.strip()
                            if sent:
                                sentences.append(sent)
                            buf = []
                            i = k
                            continue
                i = j
                continue
            i += 1
        rem = "".join(buf).strip()
        if rem:
            sentences.append(rem)
    return sentences


def extract_citations_ordered(text: str) -> List[str]:
    """Extract ordered citation keys from \\cite...{k1,k2} (or bracketed numeric citations if no \\cite)."""
    latex_cites: List[str] = []
    for m in CITE_CMD_RE.finditer(text):
        keys = [k.strip() for k in m.group(1).split(",") if k.strip()]
        latex_cites.extend(keys)
    if latex_cites:
        return latex_cites
    # Fallback for plain/Word text with bracketed numeric citations
    num_cites: List[str] = []
    for m in BRACKET_NUM_CITE_RE.finditer(text):
        num_cites.append(f"[{re.sub(r'\\s+', '', m.group(1))}]")
    return num_cites


def strip_non_numeric_commands(text: str) -> str:
    """Remove \\label/\\ref/\\cite/\\includegraphics args so cite keys/labels don't pollute number parity."""
    s = re.sub(r"(?<!\\)%.*$", "", text, flags=re.MULTILINE)
    s = re.sub(r"\\(?:cite[a-zA-Z]*(?:\[[^\]]*\])*|label|ref|eqref|includegraphics(?:\[[^\]]*\])*|url|href)\{[^}]*\}", "", s)
    return s


def extract_numbers_multiset(text: str) -> Dict[str, int]:
    cleaned = strip_non_numeric_commands(text)
    # Normalize LaTeX thousands separators like 761{,}856 -> 761856 and 761,856 -> 761856
    cleaned = re.sub(r"(\d)\{,\}(\d{3})", r"\1\2", cleaned)
    tokens: List[str] = []
    for m in NUM_TOKEN_RE.finditer(cleaned):
        tok = m.group(0).replace(",", "")
        # Normalize leading + sign on positive numbers only? Preserve sign if negative; keep exact token!
        tokens.append(tok)
    return dict(sorted(Counter(tokens).items()))


def normalize_ineq_op(op: str) -> str:
    op = op.strip()
    if op in ("\\le", "\\leq", "\u2264", "<="):
        return "<="
    if op in ("\\ge", "\\geq", "\u2265", ">="):
        return ">="
    if op == "\\ll":
        return "<<"
    if op == "\\gg":
        return ">>"
    return op


def extract_inequalities(text: str) -> List[str]:
    """Extract normalized inequality tokens (operator + optional RHS number) in document order."""
    cleaned = strip_non_numeric_commands(text)
    # Ignore HTML/XML tags like <tag> or </tag>
    cleaned = re.sub(r"</?[A-Za-z][A-Za-z0-9_-]*(?:\s+[^>]*)?>", " ", cleaned)
    # Ignore arrow operators ->, <-, =>, <=>
    cleaned = re.sub(r"(?:<=>|<->|->|<-|=>)", " ", cleaned)

    found: List[str] = []
    for m in INEQ_RE.finditer(cleaned):
        op = normalize_ineq_op(m.group(1))
        full = m.group(0)
        rhs = full[len(m.group(1)) :].strip()
        found.append(f"{op} {rhs}".strip())
    return found


def check_latex_brace_balance(text: str) -> Dict[str, Any]:
    """Verify running {} brace balance (ignoring escaped \\{, \\} and % comments)."""
    clean = re.sub(r"(?<!\\)%.*$", "", text, flags=re.MULTILINE)
    depth = 0
    min_depth = 0
    first_negative_line: Optional[int] = None
    i = 0
    n = len(clean)
    while i < n:
        ch = clean[i]
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth < min_depth:
                min_depth = depth
                if first_negative_line is None:
                    first_negative_line = clean[:i].count("\n") + 1
        i += 1
    return {
        "balanced": (depth == 0 and min_depth == 0),
        "final_depth": depth,
        "min_depth": min_depth,
        "first_negative_line": first_negative_line,
    }


def find_em_dashes(text: str) -> List[Dict[str, Any]]:
    """Detect prose em-dashes (—, ---, and spaced hyphens ' - ' / ' – ') outside math & comments."""
    clean = re.sub(r"(?<!\\)%.*$", "", text, flags=re.MULTILINE)
    # Mask math so $a - b$ is never flagged as a spaced hyphen
    def _blank(m: re.Match[str]) -> str:
        return "\n" * m.group(0).count("\n")

    masked = re.sub(r"\$\$.*?\$\$", _blank, clean, flags=re.S)
    masked = re.sub(r"\\\[.*?\\\]", _blank, masked, flags=re.S)
    masked = re.sub(r"(?<!\\)\$(?!\$)(?:\\.|[^$\\])+(?<!\\)\$", _blank, masked)

    hits: List[Dict[str, Any]] = []
    for m in EM_DASH_RE.finditer(masked):
        ln = masked[: m.start()].count("\n") + 1
        ctx = masked[max(0, m.start() - 15) : min(len(masked), m.end() + 15)].replace("\n", " ").strip()
        hits.append({"line": ln, "match": m.group(0), "context": ctx})
    return hits


def parse_index_spec(spec: str, max_len: int) -> List[int]:
    indices: List[int] = []
    for raw_part in spec.split(","):
        part = raw_part.strip()
        if not part:
            continue
        if "-" in part:
            lo_s, hi_s = part.split("-", 1)
            lo, hi = int(lo_s.strip()), int(hi_s.strip())
            if lo < 0 or hi >= max_len or lo > hi:
                raise ValueError(f"Index range '{part}' out of bounds [0, {max_len - 1}].")
            indices.extend(range(lo, hi + 1))
        else:
            val = int(part)
            if val < 0 or val >= max_len:
                raise ValueError(f"Index {val} out of bounds [0, {max_len - 1}].")
            indices.append(val)
    return sorted(set(indices))


def cmd_lock(args: argparse.Namespace) -> int:
    text_path = args.text_file.resolve()
    if not text_path.is_file():
        print(json.dumps({"ok": False, "error": f"File not found: {text_path}"}), file=sys.stderr)
        return 2

    raw_text = normalize_newlines(text_path.read_text(encoding="utf-8", errors="replace"))
    sentences = split_sentences(raw_text)
    if not sentences:
        print(json.dumps({"ok": False, "error": "No sentences detected in input text file."}), file=sys.stderr)
        return 2

    all_idx = list(range(len(sentences)))
    try:
        if args.clean_indices is not None:
            white_idx = parse_index_spec(args.clean_indices, len(sentences))
            flagged_idx = [i for i in all_idx if i not in set(white_idx)]
        elif args.flagged_indices is not None:
            flagged_idx = parse_index_spec(args.flagged_indices, len(sentences))
            white_idx = [i for i in all_idx if i not in set(flagged_idx)]
        else:
            # --all-clean or default
            white_idx = all_idx
            flagged_idx = []
    except ValueError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 2

    white_records = [
        {
            "index": idx,
            "sha256": sha256_str(sentences[idx]),
            "length": len(sentences[idx]),
            "preview": sentences[idx][:90],
        }
        for idx in white_idx
    ]

    lock_payload = {
        "schema": "q1-research-foundry-prose-clean-lock-v1",
        "created_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source_file": str(text_path),
        "sentence_count": len(sentences),
        "white_count": len(white_idx),
        "flagged_count": len(flagged_idx),
        "white_indices": white_idx,
        "flagged_indices": flagged_idx,
        "white_sentences": white_records,
        "doc_citations": extract_citations_ordered(raw_text),
        "doc_numbers": extract_numbers_multiset(raw_text),
        "doc_inequalities": extract_inequalities(raw_text),
    }
    out_path = args.out.resolve()
    write_json_atomic(out_path, lock_payload)

    summary = {
        "ok": True,
        "lock_file": str(out_path),
        "sentence_count": len(sentences),
        "white_locked": len(white_idx),
        "flagged_editable": len(flagged_idx),
        "citations_locked": len(lock_payload["doc_citations"]),
        "unique_numbers_locked": len(lock_payload["doc_numbers"]),
        "inequalities_locked": len(lock_payload["doc_inequalities"]),
    }
    print(json.dumps(summary, indent=2))
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    text_path = args.text_file.resolve()
    lock_path = args.lock.resolve()
    if not text_path.is_file():
        print(json.dumps({"ok": False, "error": f"Text file not found: {text_path}"}), file=sys.stderr)
        return 2
    if not lock_path.is_file():
        print(json.dumps({"ok": False, "error": f"Lock file not found: {lock_path}"}), file=sys.stderr)
        return 2

    try:
        lock_data = json.loads(lock_path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError, OSError) as exc:
        print(json.dumps({"ok": False, "error": f"Invalid UTF-8 or JSON lock file: {exc}"}), file=sys.stderr)
        return 2

    raw_text = normalize_newlines(text_path.read_text(encoding="utf-8", errors="replace"))
    current_sentences = split_sentences(raw_text)
    current_hashes = [sha256_str(s) for s in current_sentences]

    defects: List[Dict[str, Any]] = []

    # 1. Cryptographic WHITE-sentence lock verification (exact SHA-256 + exact relative order)
    white_expected: List[Dict[str, Any]] = lock_data.get("white_sentences", [])
    search_cursor = 0
    white_preserved = 0
    white_altered: List[Dict[str, Any]] = []

    for rec in white_expected:
        exp_hash = rec["sha256"]
        found_pos: Optional[int] = None
        for pos in range(search_cursor, len(current_hashes)):
            if current_hashes[pos] == exp_hash:
                found_pos = pos
                break
        if found_pos is not None:
            white_preserved += 1
            search_cursor = found_pos + 1
        else:
            # Check if present out of order vs altered/deleted
            out_of_order = exp_hash in current_hashes
            reason = "reordered" if out_of_order else "altered_or_deleted"
            white_altered.append({
                "orig_index": rec["index"],
                "expected_sha256": exp_hash[:16],
                "reason": reason,
                "preview": rec.get("preview", ""),
            })
            defects.append({
                "code": "WHITE_SENTENCE_ALTERED",
                "detail": f"Locked WHITE sentence #{rec['index']} ({reason}): {rec.get('preview', '')[:70]}",
            })

    # 2. Exact citation order parity
    exp_cites = lock_data.get("doc_citations", [])
    act_cites = extract_citations_ordered(raw_text)
    if act_cites != exp_cites:
        defects.append({
            "code": "CITATION_ORDER_MISMATCH",
            "detail": f"Expected {len(exp_cites)} citations {exp_cites[:12]}, got {len(act_cites)} citations {act_cites[:12]}.",
        })

    # 3. Numeric token multiset parity
    exp_nums = Counter(lock_data.get("doc_numbers", {}))
    act_nums = Counter(extract_numbers_multiset(raw_text))
    missing_nums = dict(sorted((exp_nums - act_nums).items()))
    added_nums = dict(sorted((act_nums - exp_nums).items()))
    if missing_nums or added_nums:
        defects.append({
            "code": "NUMERIC_TOKEN_MISMATCH",
            "detail": {"missing": missing_nums, "added": added_nums},
        })

    # 4. Inequality sign parity
    exp_ineqs = lock_data.get("doc_inequalities", [])
    act_ineqs = extract_inequalities(raw_text)
    if Counter(act_ineqs) != Counter(exp_ineqs):
        defects.append({
            "code": "INEQUALITY_SIGN_MISMATCH",
            "detail": {"expected": exp_ineqs, "actual": act_ineqs},
        })

    # 5. LaTeX brace balance
    brace_info = check_latex_brace_balance(raw_text)
    if not brace_info["balanced"]:
        defects.append({
            "code": "UNBALANCED_LATEX_BRACES",
            "detail": brace_info,
        })

    # 6. Prose em-dash / spaced-hyphen check
    em_dash_hits = find_em_dashes(raw_text)
    if args.forbid_em_dash and em_dash_hits:
        for hit in em_dash_hits[:20]:
            defects.append({
                "code": "PROSE_EM_DASH",
                "detail": f"L{hit['line']}: {hit['context']}",
            })

    ok = len(defects) == 0
    report = {
        "ok": ok,
        "text_file": str(text_path),
        "lock_file": str(lock_path),
        "white_total": len(white_expected),
        "white_preserved": white_preserved,
        "white_altered": white_altered,
        "citation_parity_ok": (act_cites == exp_cites),
        "numeric_parity_ok": (not missing_nums and not added_nums),
        "inequality_parity_ok": (Counter(act_ineqs) == Counter(exp_ineqs)),
        "brace_balance": brace_info,
        "em_dash_count": len(em_dash_hits),
        "em_dash_hits": em_dash_hits[:20],
        "defect_count": len(defects),
        "defects": defects,
    }
    if args.out:
        write_json_atomic(args.out.resolve(), report)
    print(json.dumps(report, indent=2))
    return 0 if ok else 1


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Cryptographic WHITE-sentence lock & scientific-integrity verifier (V2.0).")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_lock = sub.add_parser("lock", help="Lock WHITE sentences and scientific invariants into a JSON receipt.")
    p_lock.add_argument("text_file", type=Path)
    p_lock.add_argument("--out", type=Path, required=True)
    grp = p_lock.add_mutually_exclusive_group()
    grp.add_argument("--clean-indices", type=str, default=None, help="Comma-separated indices/ranges of WHITE sentences (e.g. 0,1,2 or 0-2).")
    grp.add_argument("--flagged-indices", type=str, default=None, help="Comma-separated indices/ranges of flagged/editable sentences; all others locked WHITE.")
    grp.add_argument("--all-clean", action="store_true", help="Lock ALL sentences as WHITE.")
    p_lock.set_defaults(func=cmd_lock)

    p_ver = sub.add_parser("verify", help="Verify edited text against a WHITE-sentence lock receipt.")
    p_ver.add_argument("text_file", type=Path)
    p_ver.add_argument("--lock", type=Path, required=True)
    p_ver.add_argument("--forbid-em-dash", action="store_true", help="Fail if any prose em-dash (— / --- / spaced hyphen) appears.")
    p_ver.add_argument("--out", type=Path, default=None)
    p_ver.set_defaults(func=cmd_verify)

    args = ap.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
