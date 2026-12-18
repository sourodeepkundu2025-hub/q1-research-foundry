---
name: blind-gate5-manuscript-auditor
description: "Run read-only blind Gate 4/5 verification: clean-room LaTeX/Overleaf builds, readability/first-reader/DOCX audits, receipts, and frozen trees. Trigger: gate 5, cleanroom, verify."
---

# Blind Gate 4/5 Manuscript, Experiment & Export Auditor

Enforce completely independent, read-only verification across experiments, hardware runs, vector figures, compiled LaTeX manuscripts, Overleaf ZIPs, `.docx` exports, portal bundles, public archives, and frozen repository trees across any domain.

## Non-Negotiable Verifier Rules

1. **Strictly Read-Only Outside `qa/`:** NEVER edit author code (`src/`), scripts, figures, experiments, `.tex`, `.docx`, or `README.md`. Write ONLY `qa/<audit_id>_review.json` and `qa/<audit_id>_review.md`.
2. **Zero Author-Code Imports on Replay (Gate 4):** Replay algorithms, unitary/symplectic/CPTP equivalence, algebraic equations, clinical splits, and summary statistics from scratch using pure stdlib/NumPy—catching both code bugs and prose algebraic slips (e.g., linear approximations printed instead of exact nonlinear formulas).
3. **Zero-Trust Leakage & Pre-Code Checks (Gate 4):** Verify pre-code specs live against frozen baselines, audit raw CSV quantization (catching `100/n_class` label leaks) and duplicate inflation, confirm operating thresholds are strictly `discovery_locked` on `D_dev` OOF (never `y_ext`), and check for `H-01` cross-snapshot double-lowering.
4. **Structured Defect Routing:** Assign every defect a unique ID (e.g., `G4-LEAK-1`, `G5-ALG-1`, `G5-FIG-1`, `G5-DOCX-1`) with exact file, line/page, observed vs. expected ground truth, and route directly back to the owning author. Re-verify from scratch after fixes.

## 9-Point Deterministic + Visual Gate 5 Protocol

Run all applicable pure-stdlib foundry auditors with `$env:PYTHONDONTWRITEBYTECODE="1"`:

```powershell
$S = "${PLUGIN_ROOT}\scripts"

# 1. Clean-room LaTeX build (and --overleaf-zip round-trip when shipping a ZIP)
python -B "$S\cleanroom_latex_auditor.py" manuscript\<bundle>\<paper>.tex --png-dir <scratch>\gate5_pngs --out qa\g5_cleanroom.json
python -B "$S\cleanroom_latex_auditor.py" manuscript\<bundle>\PORTAL_UPLOAD_READY\02_LaTeX_Source_ZIP\overleaf.zip --overleaf-zip --no-bibtex --out qa\g5_overleaf.json

# 2. Strict readability, localized numeric density, tracker/em-dash/first-person, BibTeX & README scan
python -B "$S\manuscript_readability_linter.py" manuscript\<bundle>\<paper>.tex --venue-neutral --forbid-first-person --forbid-tracker-jargon --forbid-em-dash --max-para-nums-per-100w 12.0 --max-para-words 180 --bib manuscript\<bundle>\references.bib --extra-files manuscript\<bundle>\README.md --strict --out qa\g5_readability.json

# 3. First-time-reader citation, acronym, repo-filename & Abstract audit
python -B "$S\first_reader_auditor.py" manuscript\<bundle>\<paper>.tex --external-tools ToolA ToolB --internal-arms ControlArm --abstract-max-words 200 --out qa\g5_first_reader.json

# 4. Version-of-Record BibTeX & placeholder DOI audit
python -B "$S\bib_vor_and_venue_auditor.py" manuscript\<bundle>\references.bib --tex manuscript\<bundle>\<paper>.tex --corpus-dir corpus\pdfs --out qa\g5_bib_vor.json

# 5. Vector figure integrity, embedded PDF text-layer/filename leak scan & 3x PNG previews
python -B "$S\audit_vector_figures.py" manuscript\<bundle>\figures --png-dir <scratch>\gate5_figs --scale 3.0 --forbid-tracker-jargon --min-font-pt 7.0 --out qa\g5_figures.json

# 6. Export & archive audits (DOCX, portal dir, results-only public repo, post-humanizer clean lock)
python -B "$S\portal_bundle_and_docx_auditor.py" audit-docx manuscript\<bundle>\<paper>.docx --check-citation-order --out qa\g5_docx.json
python -B "$S\portal_bundle_and_docx_auditor.py" audit-portal-dir manuscript\<bundle>\PORTAL_UPLOAD_READY --out qa\g5_portal.json
python -B "$S\prose_clean_lock.py" verify manuscript\<bundle>\<paper>.tex --lock qa\white_locks.json --forbid-em-dash --out qa\g5_prose_lock.json

# 7. SHA-256 build receipt (--strict-untracked) & frozen-tree immutability (--fail-on-pycache)
python -B "$S\build_receipt_manager.py" verify manuscript\<bundle>\BUILD_RECEIPT.json --strict-untracked
python -B "$S\build_receipt_manager.py" check-frozen qa\frozen_baseline.json --fail-on-pycache
```

8. **100% Numeric/Algebraic Provenance + Full Visual PNG Audit:** Cross-check every table cell, formula, CI, and $p$-value against frozen JSONs, and visually inspect **100%** of rendered page PNGs (`<scratch>\gate5_pngs`) and 3x figure PNGs via `read_file`. Check `README.md`/checklists for internal schema key leaks (e.g., `qpu_jobs_submitted = 0`).
9. **Full Regression & Bytecode Hygiene:** Run the repository test suite (`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, `MPLBACKEND=Agg`, `python -B`) and verify `0` new `.pyc` files and `0` aux LaTeX debris.

Write the final audit ledger following [references/defect-ledger-schema.md](./references/defect-ledger-schema.md), issuing `PASS` ONLY when `open_blocking_defects == 0`. **Important:** Gate 4/5 proves internal consistency—ALWAYS escalate to `cold-adversarial-referee-gate` (Gate 6) before final journal submission! (Pairs with `academic-prose-humanizer` whenever `prose_clean_lock.py` verifies post-humanization integrity.)

## References
- [references/defect-ledger-schema.md](./references/defect-ledger-schema.md) — Required JSON/Markdown Gate 4/5 audit report schema and defect severity definitions
