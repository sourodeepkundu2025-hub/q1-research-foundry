---
name: cold-adversarial-referee-gate
description: "Execute cold 3-referee Gate 6 audits attacking code-to-equation parity, baseline fairness, data leakage, clustered stats, and readability. Trigger: gate 6, cold review, referee."
---

# Cold Adversarial 3-Referee Gate (Gate 6)

Internal Gate 4/5 verification confirms numeric parity and clean compilation, yet papers with `0` internal Gate 5 defects and `9.5+/10` internal editorial scores can still earn unanimous **`REJECT`** verdicts from external referees due to hidden algorithm-to-code schisms, unimplemented equations, unfair baselines, data leakage, or collapsed clustered significance.

**Gate 6** eliminates self-flattery by spawning **three independent, cold adversarial referees** (fresh workers with ZERO authoring history and read-only permissions outside `qa/gate6_*.md`) BEFORE final submission or checkpoint lock.

## Mandatory 3-Referee Cold Panel

Spawn all 3 referees in parallel on the frozen manuscript, source code (`src/`), raw experiment JSONs, and rendered PDF PNGs:

| Cold Referee | Mounted Agent | Owned Output | Primary Attack Surface |
| :--- | :--- | :--- | :--- |
| **Referee 1: Systems & Algorithms Architect** | `foundry-systems-referee` | `qa/gate6_systems_referee.md` | Single-engine code-to-paper traceability; equation-to-oracle exactness; analytical parameter lock; silent input/output contract violations; symmetric baseline fairness (`Target`/calibration parity, matched-budget `[C-Surr]` controls). |
| **Referee 2: Experimentalist & Statistician** | `foundry-stats-referee` | `qa/gate6_stats_referee.md` | Raw-data/threshold leakage (`D-LEAK`, `discovery_locked` OOF vs. test splits); TRIPOD+AI / held-out external validity; observable completeness (phase-sensitive, non-Clifford, clinical thresholds); workload-clustered Holm–Bonferroni survival; evidence-class non-pooling; external-bar acceptance calibration. |
| **Referee 3: Senior Professor & First-Time Reader** | `foundry-editorial-critic` | `qa/gate6_editorial_referee.md` | Cold 10D rubric, empirical target-venue section order (`results_onset_pct`), deterministic readability/first-reader/VoR-BibTeX/figure-text-layer lints, and full page-by-page PNG inspection. |

## Mandatory Deterministic Evidence Run (Cold)
Referees MUST execute live checks rather than reading prose passively:
```powershell
$env:PYTHONDONTWRITEBYTECODE="1"
$S = "${PLUGIN_ROOT}\scripts"
python -B "$S\manuscript_readability_linter.py" manuscript\<bundle>\<paper>.tex --forbid-first-person --forbid-tracker-jargon --forbid-em-dash --max-para-nums-per-100w 12.0 --bib manuscript\<bundle>\references.bib --strict --out qa\g6_lint.json
python -B "$S\first_reader_auditor.py" manuscript\<bundle>\<paper>.tex --abstract-max-words 200 --out qa\g6_first_reader.json
python -B "$S\bib_vor_and_venue_auditor.py" manuscript\<bundle>\references.bib --tex manuscript\<bundle>\<paper>.tex --corpus-dir corpus\pdfs --out qa\g6_bib_vor.json
python -B "$S\audit_vector_figures.py" manuscript\<bundle>\figures --forbid-tracker-jargon --min-font-pt 7.0 --out qa\g6_figures.json
```
Referee 1 additionally executes a cold small-$n$ brute-force Python oracle (`python -B`) comparing the exact LaTeX equations directly against the production Python functions in `src/`. Referee 2 independently recomputes cluster-level Wilcoxon + Holm–Bonferroni $p$-values and checks raw dataset/JSON integrity from scratch.

## Gate 6 Adjudication & Exit Rule
1. Consult [references/gate6-referee-rubrics.md](./references/gate6-referee-rubrics.md) for the 7 fatal P0 rejection triggers and verdict rubric (`ACCEPT`, `MINOR REVISION`, `MAJOR REVISION`, `REJECT`).
2. **Hard Blocking Rule:** Any verified P0 finding from ANY of the 3 cold referees triggers **`GATE6_FAIL`**. Do NOT paper over a P0 code/equation/fairness/leakage defect with prose softening!
3. If `GATE6_FAIL` exposes a major structural or architectural defect (e.g., split v1/v2 compilers or missing matched control), route through `peer-reviewer-closure-protocol` (or `chat-conductor` for a clean multi-wave overhaul handover), fix cleanly in a unified module, re-run Gate 4/5, and re-verify with a cold Gate 6 pass until all 3 referees confirm `0` open P0 defects (`GATE6_PASS`).

## References
- [references/gate6-referee-rubrics.md](./references/gate6-referee-rubrics.md) — Exact 7 P0 rejection-trigger checklist, small-n oracle verification protocol, and cold referee report schema
