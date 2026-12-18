# Forensic Reviewer Triage, Banlist & Word Rebuttal Template

Use this structure for `reports/<VENUE>_REVIEWER_POINT_BY_POINT_DEFENCE.md` and its formatted companion `reports/<PAPER>_Response_to_Reviewer.docx`.

## Section 0: Historical Contamination Banlist (Resubmissions Only)
Keep strictly internal (`reports/`); never print `R-*` or `BAN-*` IDs in manuscripts or figures.
| Ban ID | Historical Defect / Rejection Cause | Verification Rule Confirming Permanent Elimination |
| :--- | :--- | :--- |
| `BAN-01` | Example: `1000x` unit conversion slip (`mm^2` vs `um^2`) | Automated constant check `UM2_PER_MM2 = 1e6` + blind replay |
| `BAN-02` | Example: Unverified placeholder citation or collapsed baseline claim | `bib_vor_and_venue_auditor.py` PASS + live control rerun |

## Section 1: Executive Forensic Integrity Audit (Before Editing)
For every mathematical, algorithmic, or numerical objection raised by the reviewer:
1. Cite exact frozen file & line range audited (`src/<pkg>/<module>.py:L1-L2`) and raw JSON path.
2. State the independent zero-author-import calculation/replay executed.
3. State the exact verdict:
   - **Verified Reviewer Error (Refuted):** Exact arithmetic/code proof showing reviewer's error; calm clarification added only if helpful.
   - **Implementation Bug (Fixed & Re-Run):** Patch commit + new regression test + versioned `experiments/vN_*/` JSON.
   - **Transcription / Figure Slip (Programmatically Fixed):** Frozen data remains 100% valid; regenerated from trace.
   - **Genuine Evidence Gap (Closed):** New controlled ablation/validation JSON.
   - **Out-of-Contract Scope Boundary (Qualified):** Explicit contract note in Limitations/Future Work.

## Section 2: Point-by-Point Closure Matrix
| Reviewer Item | Priority | Critique Summary | Disposition | Concrete Action & Verified Evidence (Section / Metric / SHA-256) |
| :--- | :---: | :--- | :--- | :--- |
| Major 1a | P0 | Factorial arithmetic claim | **Refuted (Verified Reviewer Error)** | Exact Yates identity replay proving 4 sign/shift errors in critique; formula clarified in Sec. 4.1 |
| Major 1b | P0 | Missing matched baseline | **Accepted & Closed** | New versioned `experiments/v2_*/` JSON + exact delta & clustered 95% CI in Table 3 |
| Major 2 | P1 | Figure transcription slip | **Fixed (Trace-Generated)** | Regenerated via `generate_figs.py` (independent replay error `0.0`); `audit_vector_figures.py` PASS |
| Minor 1 | P2 | Out-of-contract comparator | **Candidly Scoped** | Exact `[S]` vs `[O]` distinction in Related Work & Limitations |

## Section 3: Formatted Word (`.docx`) Rebuttal Hygiene
When generating `<PAPER>_Response_to_Reviewer.docx`:
- Render clean Unicode math (`Δ`, `≤`, `≥`, `×`, `±`, native Word subscripts/superscripts)—`0` raw LaTeX (`\toprule`, `\begin{`, `@{}}`, `llcc`) and `0` raw Markdown (`**`, `###`).
- Use color-coded disposition badges, repeating table header rows, and non-splitting rows (`cantSplit`).
- Run `portal_bundle_and_docx_auditor.py audit-docx` to verify `0` defects before delivery.

## Section 4: Final Rebuilt Artifact SHA-256 Manifest
Record exact byte sizes, page counts, clean-room warning counts (`0`), optional `latexdiff` tracked-changes PDF digest, and 64-character SHA-256 hashes for all rebuilt manuscripts, figures, and new JSONs.
