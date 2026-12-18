#!/usr/bin/env python3
"""Empirical SOTA PDF Corpus Style Profiler for Q1 Research Foundry (V2.0).

Profiles a directory (or explicit list) of published SOTA PDFs to measure actual
presentation norms before drafting a manuscript:
  - Table title word counts (median, IQR, range) — case-insensitive Arabic/Roman
  - Figure caption word counts (median, IQR, range) — case-insensitive FIG./FIGURE
  - Paragraph word counts & prose numeric density (numbers per 100 words)
  - Results onset percentage & structural order: Category A (pre_results) vs
    Category B (results_first)
  - Introduction subsection presence (intro_has_subsections)
  - Empirical corpus-derived recommended_master_targets
  - Page count distribution

Pure Python 3 stdlib at import time; lazily imports fitz / pypdfium2 / pypdf
and fails closed when no PDF backend is available.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import statistics
import sys
from typing import Any, Dict, List, Optional, Tuple


FIG_CAPTION_RE = re.compile(
    r"(?:^|\n)\s*(?:fig(?:ure|\.)?\s*(?:[IVXLCDM]+|\d+)[\.\:\s])"
    r"([^\n]+(?:\n(?!\n|(?:fig(?:ure|\.)?|table)\s|\d+\.\s)[^\n]+){0,6})",
    re.MULTILINE | re.IGNORECASE,
)
TAB_CAPTION_RE = re.compile(
    r"(?:^|\n)\s*(?:table\s+(?:[IVXLCDM]+|\d+)[\.\:\s])"
    r"([^\n]+(?:\n(?!\n|(?:table|fig(?:ure|\.)?)\s|\d+\.\s)[^\n]+){0,3})",
    re.MULTILINE | re.IGNORECASE,
)
NUM_TOKEN_RE = re.compile(r"(?<![A-Za-z_])\d+(?:[\.,]\d+)?%?(?![A-Za-z_])")

INTRO_HEADING_RE = re.compile(
    r"(?:^|\n)\s*(?:(?:I|1)\.?[\s]+)?Introduction\b[^\n]*",
    re.IGNORECASE,
)
RESULTS_HEADING_RE = re.compile(
    r"(?:^|\n)\s*(?:(?:[IVX]+|\d+)\.?[\s]+)?(?:Experimental\s+Results|Results(?:\s+and\s+Discussion)?|Evaluation|Experiments)\b[^\n]*",
    re.IGNORECASE,
)
METHODS_HEADING_RE = re.compile(
    r"(?:^|\n)\s*(?:(?:[IVX]+|\d+)\.?[\s]+)?(?:Methods|Methodology|Materials\s+and\s+Methods|"
    r"Background(?:\s+and\s+Related\s+Work)?|Proposed\s+(?:Method|Framework|Architecture)|"
    r"System\s+(?:Design|Architecture)|Algorithm|Approach)\b[^\n]*",
    re.IGNORECASE,
)
TOP_SECTION_RE = re.compile(
    r"(?:^|\n)\s*(?:(?:[IVX]+|[2-9])\.\s+[A-Z][^\n]{2,80}|"
    r"(?:Background|Related\s+Work|Preliminaries|Methods|Methodology|Materials\s+and\s+Methods|"
    r"Results|Evaluation|Experiments|Discussion|Conclusion|Problem\s+Formulation)\b[^\n]*)",
    re.IGNORECASE,
)
INTRO_SUBSEC_RE = re.compile(
    r"(?:^|\n)\s*(?:1\.\d+\.?\s+[A-Z]|I[\.-][A-F]\.?\s+[A-Z]|[A-F]\.\s+[A-Z][a-z])",
)


def write_json_atomic(path: Path, payload: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(payload, encoding="utf-8", errors="replace")
    os.replace(tmp, path)


def extract_pdf_pages(pdf_path: Path) -> List[str]:
    """Extract per-page text lazily using fitz (PyMuPDF), pypdfium2, or pypdf."""
    try:
        import fitz  # type: ignore

        doc = fitz.open(str(pdf_path))
        pages = [page.get_text("text") or "" for page in doc]
        doc.close()
        return pages
    except ImportError:
        pass

    try:
        import pypdfium2 as pdfium  # type: ignore

        doc = pdfium.PdfDocument(str(pdf_path))
        pages = []
        for idx in range(len(doc)):
            tp = doc[idx].get_textpage()
            pages.append(tp.get_text_range() or "")
        doc.close()
        return pages
    except ImportError:
        pass

    try:
        import pypdf  # type: ignore

        reader = pypdf.PdfReader(str(pdf_path))
        return [page.extract_text() or "" for page in reader.pages]
    except ImportError as exc:
        raise RuntimeError(
            "Install 'pymupdf' (fitz), 'pypdfium2', or 'pypdf' in the active Python "
            "environment to extract PDF text (fail-closed)."
        ) from exc


def clean_caption_words(raw: str) -> int:
    text = re.sub(r"-\s*\n\s*", "", raw)
    text = re.sub(r"\s+", " ", text).strip()
    words = [w for w in text.split(" ") if w]
    return len(words[:120])


MAIN_FIG_ID_RE = re.compile(r"(?<!Supplementary )(?<!Extended Data )(?:Fig(?:ure|\.)\s*)(\d+)\s*[\.:|]", re.IGNORECASE)
MAIN_TAB_ID_RE = re.compile(r"(?<!Supplementary )(?<!Extended Data )(?:Table)\s+([0-9]+|[IVX]+)\s*[\.:|\n]", re.IGNORECASE)

SECTION_BUCKET_PATTERNS = [
    ("introduction", re.compile(r"(?m)^\s*(?:(?:I|1)\.?\s+)?(?:Introduction)\b[^\n]*$", re.IGNORECASE)),
    ("background_model", re.compile(r"(?m)^\s*(?:(?:[IVX]+|\d+)\.?\s+)?(?:Background|Related\s+Works?|Preliminaries|System\s+Model|Network\s+Model|Problem\s+Formulation|Model\s+and\s+Design)\b[^\n]*$", re.IGNORECASE)),
    ("methods_design", re.compile(r"(?m)^\s*(?:(?:[IVX]+|\d+)\.?\s+)?(?:Methods|Methodology|Materials\s+and\s+Methods|Proposed\s+(?:Method|Framework|Architecture)|Architecture|System\s+Design|Compiler\s+Design|Experimental\s+Setup|Experimental\s+Methodology)\b[^\n]*$", re.IGNORECASE)),
    ("results", re.compile(r"(?m)^\s*(?:(?:[IVX]+|\d+)\.?\s+)?(?:Experimental\s+Results|Results(?:\s+and\s+Discussion)?|Experimental\s+Evaluation|Evaluation|Performance\s+Analysis|Benchmarks|Experiments)\b[^\n]*$", re.IGNORECASE)),
    ("discussion_conclusion", re.compile(r"(?m)^\s*(?:(?:[IVX]+|\d+)\.?\s+)?(?:Discussion(?:\s+and\s+Conclusion)?|Conclusions?(?:\s+and\s+Future\s+Work)?|Outlook|Threats\s+to\s+Validity)\b[^\n]*$", re.IGNORECASE)),
]


def compute_section_word_budgets(body_text: str) -> Dict[str, Any]:
    """Estimate per-section word counts and share of body text for what-goes-where profiling."""
    spans: List[Tuple[int, int, str, str]] = []
    for bucket, pat in SECTION_BUCKET_PATTERNS:
        for m in pat.finditer(body_text):
            line = m.group(0).strip()
            if len(line) <= 85:
                spans.append((m.start(), m.end(), bucket, line))
    spans.sort(key=lambda x: x[0])
    # Deduplicate overlapping/same-position matches
    dedup: List[Tuple[int, int, str, str]] = []
    for item in spans:
        if dedup and item[0] < dedup[-1][1] + 5:
            continue
        dedup.append(item)
    total_body_words = max(len(body_text.split()), 1)
    if not dedup:
        return {"body_words_est": total_body_words, "sections_detected": 0, "bucket_words": {}, "bucket_pct": {}, "ordered_headings": []}

    bucket_words: Dict[str, int] = {}
    ordered_headings: List[Dict[str, Any]] = []
    for idx, (s_pos, e_pos, bucket, heading) in enumerate(dedup):
        next_pos = dedup[idx + 1][0] if idx + 1 < len(dedup) else len(body_text)
        w = len(body_text[e_pos:next_pos].split())
        bucket_words[bucket] = bucket_words.get(bucket, 0) + w
        ordered_headings.append({
            "bucket": bucket,
            "heading": heading,
            "start_pct": round(100.0 * s_pos / max(len(body_text), 1), 1),
            "words": w,
        })
    bucket_pct = {k: round(100.0 * v / total_body_words, 1) for k, v in bucket_words.items()}
    return {
        "body_words_est": total_body_words,
        "sections_detected": len(dedup),
        "bucket_words": bucket_words,
        "bucket_pct": bucket_pct,
        "ordered_headings": ordered_headings[:16],
    }


def detect_structure_metrics(pages: List[str], body_text: str) -> Dict[str, Any]:
    """Measure Results onset percentage, Category A/B order, and Intro subsections."""
    body_len = max(len(body_text), 1)
    res_m = RESULTS_HEADING_RE.search(body_text)
    meth_m = METHODS_HEADING_RE.search(body_text)
    intro_m = INTRO_HEADING_RE.search(body_text)

    results_onset_pct: Optional[float] = None
    results_onset_page: Optional[int] = None
    if res_m:
        results_onset_pct = round(100.0 * res_m.start() / body_len, 1)
        for idx, page_txt in enumerate(pages, start=1):
            if RESULTS_HEADING_RE.search(page_txt):
                results_onset_page = idx
                break

    if res_m and meth_m:
        if res_m.start() < meth_m.start():
            structure_category = "results_first"
        else:
            structure_category = "pre_results"
    elif res_m:
        structure_category = "results_first" if (results_onset_pct is not None and results_onset_pct < 35.0) else "pre_results"
    else:
        structure_category = "unknown"

    intro_has_subsections = False
    if intro_m:
        after_intro = body_text[intro_m.end():]
        next_sec = TOP_SECTION_RE.search(after_intro)
        intro_slice = after_intro[: next_sec.start()] if next_sec else after_intro[:6000]
        intro_has_subsections = bool(INTRO_SUBSEC_RE.search(intro_slice))

    return {
        "results_onset_pct": results_onset_pct,
        "results_onset_page": results_onset_page,
        "structure_category": structure_category,
        "intro_has_subsections": intro_has_subsections,
    }


def profile_pdf(pdf_path: Path) -> Dict[str, Any]:
    pages = extract_pdf_pages(pdf_path)
    full_text = "\n\n".join(pages)
    # Strip references tail heuristically so bibliography numbers do not inflate density
    ref_match = re.search(r"\n\s*(?:References|REFERENCES|Bibliography)\s*\n", full_text)
    body_text = full_text[: ref_match.start()] if ref_match else full_text

    fig_lens = [clean_caption_words(m.group(1)) for m in FIG_CAPTION_RE.finditer(body_text)]
    tab_lens = [clean_caption_words(m.group(1)) for m in TAB_CAPTION_RE.finditer(body_text)]
    # Filter obvious OCR/table-header noise (<3 words or >100 words bleed)
    fig_lens = [n for n in fig_lens if 3 <= n <= 100]
    tab_lens = [n for n in tab_lens if 3 <= n <= 60]

    paragraphs = [
        re.sub(r"\s+", " ", p).strip()
        for p in re.split(r"\n\s*\n", body_text)
        if len(p.split()) >= 40 and not re.match(r"^(?:fig(?:ure|\.)?|table|algorithm)\b", p.strip(), re.IGNORECASE)
    ]
    para_lens = [len(p.split()) for p in paragraphs]
    total_words = sum(para_lens)
    total_nums = sum(len(NUM_TOKEN_RE.findall(p)) for p in paragraphs)
    nums_per_100w = round((100.0 * total_nums / total_words), 2) if total_words else 0.0

    def stats(vals: List[int]) -> Dict[str, Any]:
        if not vals:
            return {"count": 0, "median": None, "min": None, "max": None}
        return {
            "count": len(vals),
            "median": round(float(statistics.median(vals)), 1),
            "min": min(vals),
            "max": max(vals),
        }

    struct = detect_structure_metrics(pages, body_text)
    sec_budgets = compute_section_word_budgets(body_text)
    fig_ids = {m.group(1) for m in MAIN_FIG_ID_RE.finditer(body_text)}
    tab_ids = {m.group(1).upper() for m in MAIN_TAB_ID_RE.finditer(body_text)}
    fig_count = max(len(fig_ids), len(fig_lens)) if fig_ids else len(fig_lens)
    tab_count = max(len(tab_ids), len(tab_lens)) if tab_ids else len(tab_lens)

    return {
        "file": pdf_path.name,
        "path": str(pdf_path),
        "pages": len(pages),
        "body_words_est": sec_budgets["body_words_est"],
        "figure_count": fig_count,
        "table_count": tab_count,
        "total_display_items": fig_count + tab_count,
        "table_title_words": stats(tab_lens),
        "figure_caption_words": stats(fig_lens),
        "paragraph_words": stats(para_lens),
        "prose_nums_per_100w": nums_per_100w,
        "results_onset_pct": struct["results_onset_pct"],
        "results_onset_page": struct["results_onset_page"],
        "structure_category": struct["structure_category"],
        "intro_has_subsections": struct["intro_has_subsections"],
        "section_word_budgets": sec_budgets,
    }


def compute_empirical_targets(
    tab_med: Optional[float],
    fig_med: Optional[float],
    para_med: Optional[float],
    dens_med: Optional[float],
    onset_med: Optional[float],
    dominant_category: str,
) -> Dict[str, Any]:
    """Compute recommended master targets directly from observed corpus medians."""
    if tab_med is not None:
        t_lo = max(4, int(round(tab_med * 0.75)))
        t_hi = max(t_lo + 2, int(round(tab_med * 1.25)))
        t_cap = max(t_hi + 2, min(20, int(round(tab_med * 1.5))))
        tab_str = f"{t_lo}-{t_hi} (empirical median {tab_med:.1f}, hard cap <={t_cap})"
    else:
        t_cap = 16
        tab_str = "6-14 (fallback default; hard cap <=16)"

    if fig_med is not None:
        f_lo = max(10, int(round(fig_med * 0.75)))
        f_hi = max(f_lo + 4, int(round(fig_med * 1.25)))
        f_cap = max(f_hi + 3, min(48, int(round(fig_med * 1.45))))
        fig_str = f"{f_lo}-{f_hi} (empirical median {fig_med:.1f}, hard cap <={f_cap})"
    else:
        f_cap = 38
        fig_str = "18-35 (fallback default; hard cap <=38)"

    if para_med is not None:
        p_lo = max(50, int(round(para_med * 0.75)))
        p_hi = max(p_lo + 20, int(round(para_med * 1.25)))
        p_cap = max(p_hi + 15, min(200, int(round(para_med * 1.5))))
        para_str = f"{p_lo}-{p_hi} (empirical median {para_med:.1f}, soft cap <={p_cap})"
    else:
        p_cap = 180
        para_str = "75-135 (fallback default; soft cap <=180)"

    if dens_med is not None:
        d_cap = round(max(6.0, min(12.0, dens_med * 1.15)), 1)
        dens_str = f"<={d_cap} (empirical median {dens_med:.2f} nums/100w)"
    else:
        d_cap = 9.5
        dens_str = "<=9.5 (fallback default; keep raw grids in tables)"

    return {
        "table_title_words": tab_str,
        "figure_caption_words": fig_str,
        "paragraph_words": para_str,
        "prose_nums_per_100w": dens_str,
        "results_onset_pct": f"~{onset_med:.1f}% ({dominant_category})" if onset_med is not None else "undetermined",
        "numeric_caps": {
            "max_table_words": t_cap,
            "max_figure_words": f_cap,
            "max_para_words": p_cap,
            "max_nums_per_100w": d_cap,
        },
    }


def aggregate_corpus(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    tab_meds = [r["table_title_words"]["median"] for r in records if r["table_title_words"]["median"] is not None]
    fig_meds = [r["figure_caption_words"]["median"] for r in records if r["figure_caption_words"]["median"] is not None]
    para_meds = [r["paragraph_words"]["median"] for r in records if r["paragraph_words"]["median"] is not None]
    densities = [r["prose_nums_per_100w"] for r in records if r["prose_nums_per_100w"] > 0]
    pages = [r["pages"] for r in records]
    body_words_list = [float(r["body_words_est"]) for r in records if r.get("body_words_est", 0) > 0]
    fig_counts = [float(r["figure_count"]) for r in records]
    tab_counts = [float(r["table_count"]) for r in records]
    display_counts = [float(r["total_display_items"]) for r in records]
    onsets = [r["results_onset_pct"] for r in records if r["results_onset_pct"] is not None]
    bucket_shares: Dict[str, List[float]] = {}
    for r in records:
        bp = r.get("section_word_budgets", {}).get("bucket_pct", {})
        for k, v in bp.items():
            bucket_shares.setdefault(k, []).append(float(v))

    cat_counts = {"pre_results": 0, "results_first": 0, "unknown": 0}
    for r in records:
        cat = r.get("structure_category", "unknown")
        cat_counts[cat] = cat_counts.get(cat, 0) + 1

    known_cats = {k: v for k, v in cat_counts.items() if k != "unknown" and v > 0}
    dominant_category = max(known_cats, key=lambda k: known_cats[k]) if known_cats else "unknown"

    intro_sub_count = sum(1 for r in records if r.get("intro_has_subsections"))
    intro_sub_rate = round(intro_sub_count / len(records), 3) if records else 0.0

    def med(xs: List[float]) -> Optional[float]:
        return round(float(statistics.median(xs)), 2) if xs else None

    tab_m = med(tab_meds)
    fig_m = med(fig_meds)
    para_m = med(para_meds)
    dens_m = med(densities)
    onset_m = med(onsets)

    bw_m = med(body_words_list)
    fc_m = med(fig_counts)
    tc_m = med(tab_counts)
    dc_m = med(display_counts)
    sec_share_meds = {k: med(vs) for k, vs in sorted(bucket_shares.items()) if vs}
    targets = compute_empirical_targets(
        tab_m, fig_m, para_m, dens_m, onset_m, dominant_category
    )
    targets["main_body_words"] = f"~{int(round(bw_m))}w (empirical median across {len(body_words_list)} PDFs)" if bw_m is not None else "undetermined"
    targets["main_display_items"] = (
        f"~{int(round(fc_m or 0))} figures + ~{int(round(tc_m or 0))} tables (median total {dc_m}; offload overflow tables to SI/Archive)"
        if dc_m is not None else "undetermined"
    )
    targets["section_share_medians_pct"] = sec_share_meds

    return {
        "pdfs_profiled": len(records),
        "median_pages": med([float(p) for p in pages]),
        "corpus_median_body_words": bw_m,
        "corpus_median_figures": fc_m,
        "corpus_median_tables": tc_m,
        "corpus_median_display_items": dc_m,
        "corpus_median_table_title_words": tab_m,
        "corpus_median_figure_caption_words": fig_m,
        "corpus_median_paragraph_words": para_m,
        "corpus_median_nums_per_100w": dens_m,
        "corpus_median_results_onset_pct": onset_m,
        "corpus_median_section_share_pct": sec_share_meds,
        "structure_distribution": cat_counts,
        "dominant_structure_category": dominant_category,
        "intro_has_subsections_count": intro_sub_count,
        "intro_has_subsections_rate": intro_sub_rate,
        "recommended_master_targets": targets,
    }


def collect_pdfs(inputs: List[str], limit: int) -> List[Path]:
    found: List[Path] = []
    for raw in inputs:
        p = Path(raw).resolve()
        if p.is_file() and p.suffix.lower() == ".pdf":
            found.append(p)
        elif p.is_dir():
            found.extend(sorted(p.rglob("*.pdf")))
    dedup = list(dict.fromkeys(found))
    return dedup[:limit] if limit > 0 else dedup


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Profile SOTA corpus PDFs for caption, table, structure, and prose norms.")
    ap.add_argument("inputs", nargs="+", help="PDF files or directories containing SOTA exemplar PDFs.")
    ap.add_argument("--limit", type=int, default=20, help="Maximum PDFs to profile (0 = unlimited).")
    ap.add_argument("--strict-all", action="store_true", help="Fail if ANY input PDF raises an extraction/parse error.")
    ap.add_argument("--out", type=Path, default=None, help="Optional JSON output file path.")
    args = ap.parse_args(argv)

    pdfs = collect_pdfs(args.inputs, args.limit)
    if not pdfs:
        print(json.dumps({"ok": False, "error": "No PDF files found in inputs."}), file=sys.stderr)
        return 2

    records: List[Dict[str, Any]] = []
    errors: List[Dict[str, str]] = []
    for pdf in pdfs:
        try:
            records.append(profile_pdf(pdf))
        except Exception as exc:
            errors.append({"file": str(pdf), "error": str(exc)})

    total_attempted = len(pdfs)
    error_ratio = len(errors) / total_attempted if total_attempted else 1.0
    if args.strict_all:
        ok = len(records) > 0 and len(errors) == 0
    else:
        ok = len(records) > 0 and (len(errors) <= total_attempted / 2.0)

    report = {
        "ok": ok,
        "total_attempted": total_attempted,
        "error_count": len(errors),
        "error_ratio": round(error_ratio, 3),
        "strict_all": args.strict_all,
        "summary": aggregate_corpus(records),
        "papers": records,
        "errors": errors,
    }
    payload = json.dumps(report, indent=2)
    if args.out:
        write_json_atomic(args.out, payload)
    print(payload)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
