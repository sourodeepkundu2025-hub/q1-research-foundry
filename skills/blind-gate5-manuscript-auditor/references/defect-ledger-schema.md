# Blind Gate 4/5 Audit Report Schema (`qa/*_review.{json,md}`)

Every blind verification pass produces paired machine-readable `.json` and human-readable `.md` reports inside `qa/`.

## Required JSON Fields
```json
{
  "audit_id": "PROJECT-GATE5-001",
  "verdict": "PASS | FAIL",
  "open_blocking_defects": 0,
  "defects_caught_and_closed": [
    {
      "id": "G5-ALG-1",
      "severity": "blocking",
      "owner": "master-author",
      "location": "manuscript/master/paper.tex:L312",
      "observed": "Prose printed linear approximation 0.946",
      "expected": "Exact nonlinear formula value 0.94226 (~0.942)",
      "status": "CLOSED"
    }
  ],
  "cleanroom_build": {
    "pages": 22,
    "pass_exit_codes": [0, 0, 0, 0],
    "latex_errors": 0,
    "latex_warnings": 0,
    "font_warnings": 0,
    "bibtex_warnings": 0,
    "overfull_hbox": 0,
    "overfull_vbox": 0,
    "stuck_floats": 0,
    "aux_debris": 0,
    "overleaf_zip_verified": true
  },
  "hygiene_gates": {
    "max_table_title_words": 12,
    "max_figure_caption_words": 32,
    "global_nums_per_100w": 6.4,
    "max_para_nums_per_100w": 11.1,
    "max_para_words": 148,
    "tracker_jargon_hits": 0,
    "em_dash_hits": 0,
    "hype_hits": 0,
    "secret_hits": 0,
    "venue_lockin_hits": 0,
    "first_reader_ok": true,
    "bib_vor_ok": true,
    "figure_text_layer_ok": true,
    "docx_forensic_ok": true,
    "prose_clean_lock_ok": true
  },
  "provenance_checks": {
    "zero_author_import_replay": true,
    "leakage_audit_clean": true,
    "numeric_checks_passed": 124,
    "numeric_checks_total": 124,
    "receipt_hashes_verified": "28/28",
    "strict_untracked_clean": true,
    "frozen_trees_clean": true
  },
  "regression_tests": {
    "command": "python -B -m pytest -q",
    "passed": 260,
    "failed": 0,
    "new_pyc_files": 0
  },
  "visual_pages_inspected": 22,
  "gate6_cold_referee_next": true
}
```

## Severity Classification
- **`blocking` (P0/P1):** Any numeric/algebraic mismatch vs. frozen JSON or exact equations, data/threshold leakage, LaTeX/font/BibTeX warning, overfull/stuck float, localized `> 12 nums/100w` spike, tracker/legacy/modality/README-schema leak, broken first-reader cite/acronym, placeholder DOI, broken `.docx` ligature/LaTeX/citation shift, WHITE sentence lock violation, receipt drift, untracked bundle file, frozen-tree edit, `.pyc` debris, or failing unit test. Must equal `0` for `PASS`.
- **`minor` (P2):** Cosmetic polish that does not affect correctness or venue compliance; still recommended closed before Gate 6 handoff.
