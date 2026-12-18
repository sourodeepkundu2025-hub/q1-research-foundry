---
name: peer-reviewer-closure-protocol
description: "Triage peer reviews forensically, refute verified errors, close P0-P3 gaps in disjoint tracks, and export clean DOCX rebuttals. Trigger: reviewer response, rebuttal, r1 revision."
---

# Peer-Reviewer Closure Protocol

Resolve harsh journal revisions, external red-team critiques, or prior-rejection histories surgically without breaking verified code, conceding false critiques, or introducing defensive prose. Pairs cleanly with `q1-journal-paper-team` in `personal-core`.

## 5-Phase Forensic Closure Workflow

### Phase 0: Historical Rejection & Contamination Banlist (When Revising Prior Submissions)
If reviving a previously rejected manuscript, audit all historical drafts and rejection letters BEFORE touching code or prose:
- Produce a numbered **Rejection Root-Cause Ledger (`R-01..R-N`)** and a **Contamination Banlist (`BAN-01..BAN-N`)** flagging every debunked claim, unit error, placeholder citation, or invalid baseline so zero legacy bugs re-enter the revision.
- Keep `R-*`/`BAN-*` IDs strictly inside `reports/` or `qa/`—NEVER print them in the revised manuscript or figures!

### Phase 1: Forensic Code-vs.-Manuscript Feasibility Triage (NEVER Treat Reviews as Infallible!)
Before editing a single file, verify EVERY reviewer claim directly against frozen source code (`src/`), raw experiment JSONs, and exact arithmetic. Classify every item into one of **five honest dispositions**:
1. **Verified Reviewer Error (Politely & Decisively Refute):** Prove the error with exact arithmetic, equations, or code line ranges (e.g., reviewer sign/shift errors in a factorial computation). Never corrupt valid science to appease an incorrect critique; tighten exposition only if prose wording invited the misreading.
2. **Code Bug (Critical — Fix & Re-Run):** Patch cleanly, add a regression test, and re-run affected experiments inside a new versioned `experiments/vN_*/` directory (preserving frozen originals).
3. **Manuscript/Figure Transcription Slip:** Frozen code and raw data are exact; regenerate the flagged equation/table/figure programmatically from verified traces—zero experiments invalidated.
4. **Genuine Evidence Gap (Accept & Close):** Run missing matched controls (e.g., classical surrogate inside identical gate), ablations, external validation, clustered Holm stats, or targeted hardware controls in a new versioned directory.
5. **Scope Boundary / Out-of-Contract Request (Candidly Qualify):** Clarify the exact equivalence contract or scope boundary calmly and place extensions in Limitations / Future Work.

### Phase 2: Disjoint Parallel Closure Tracks (`P0 -> P3`)
Lock frozen trees via `build_receipt_manager.py snapshot` first, then run collision-free tracks:
- **Track R1 (Classical Experiments & Controls):** Missing ablations, live SOTA comparators, matched 5-repeat timing, scalability (`0` hardware jobs).
- **Track R2 (Stats & Hardware Controls):** Zero-cost clustered Holm/ICC/finite-shot re-analysis + targeted interleaved hardware controls (`qpu-preflight-and-hardware-validation`).
- **Track R3 (Programmatic Figures):** Regenerate flagged vector PDFs (`programmatic-vector-figures`).
- **Track R4 (Manuscript & Rebuttal Memo):** Revise `.tex` with zero defensive phrasing, update VoR BibTeX, generate optional `latexdiff` tracked-changes PDF, and author `reports/REVIEWER_POINT_BY_POINT_DEFENCE.md` + formatted Word `.docx` rebuttal per [references/triage-and-defence-template.md](./references/triage-and-defence-template.md).
- **Track R5 (Blind Verifier):** Certify every changed claim and artifact (`blind-gate5-manuscript-auditor`).

### Phase 3: Zero-Defence Archival Tone & Readability Gate
```powershell
$env:PYTHONDONTWRITEBYTECODE="1"
python -B ${PLUGIN_ROOT}\scripts\manuscript_readability_linter.py manuscript\<bundle>\<paper>.tex --forbid-tracker-jargon --forbid-em-dash --bib manuscript\<bundle>\references.bib --strict --out qa\rebuttal_lint.json
```
Ensure zero defensive phrasing ("as requested by Reviewer 2"), zero tracker IDs, zero hype, and crisp phase-boundary framing for negative regimes.

### Phase 4: Forensic `.docx` Rebuttal Audit & SHA-256 Sign-Off
Verify the formatted Word Response-to-Reviewer (clean Unicode math, native sub/superscripts, repeating table headers, non-splitting rows, color-coded disposition matrix) has `0` raw LaTeX/Markdown/ligature leaks and every row maps to a live section/table/SHA-256 in the rebuilt PDF:
```powershell
python -B ${PLUGIN_ROOT}\scripts\portal_bundle_and_docx_auditor.py audit-docx reports\<PAPER>_Response_to_Reviewer.docx --expected-min-tables 1 --out qa\rebuttal_docx_audit.json
```

## References
- [references/triage-and-defence-template.md](./references/triage-and-defence-template.md) — Forensic 5-disposition audit template, Word `.docx` rebuttal formatting spec, and SHA-256 closure matrix
