---
name: multivenue-and-ip-safe-pitch
description: "Port Master manuscripts into journal portal bundles (Overleaf ZIP, DOCX, results-only repos) and scoop-proof 2-page faculty pitches. Trigger: venue port, portal bundle, ip pitch."
---

# Multi-Venue Portal Packaging, Results-Only Archives & IP-Safe Pitch

Convert one verified venue-neutral Master Edition into submission-ready journal portal packs, results-only public reproducibility repos, and scoop-proof 2-page faculty pitches across any domain. Pairs upstream with `venue-and-paper-schema-miner` (live turnaround & APC-discount matrices) and `q1-journal-paper-team` in `personal-core`.

## Workflow A: Dual-Bundle Multi-Venue Porting
1. **Single Source of Truth:** Always port FROM the verified Master Edition (`manuscript/<paper>_master/`), preserving `100%` text parity and exact `figures/*.pdf` SHA-256 parity across bundles. Verify installed TinyTeX `.cls`/`.sty` files in Wave 0!
2. **Apply Exact Venue Recipe:** Follow [references/venue-porting-recipes.md](./references/venue-porting-recipes.md) (covering Nature Portfolio/*Scientific Reports*/*npj*, *Frontiers* `FrontiersinVancouver.cls`, IEEE TCAD/TQE/Access, ACM `acmart`, *Quantum*, *EPJ QT*, *IOP QST*, NeurIPS/ICML, and Elsevier).
3. **Title, Lineage & Cross-Venue Hygiene:**
   - **Timeless Title Rule:** Drop chip-generation qubit counts (`"156-Qubit"`) and hype (`"Breaking the ... Wall"`) from archival journal titles.
   - **Patent-to-Paper Zero-Contamination Rule:** Never mention internal prior patent filings, working codenames, or version numbers (`v2`) in standalone journal manuscripts unless explicitly required by journal disclosure policy.
   - Purge all source-venue phrasing (`0` `"IEEE"` in ACM/*Quantum*; `0` `"ACM"` in *Scientific Reports*). For TeX Live upstream benign class notices (e.g., `quantumarticle.cls`), verify with an empty 4-line probe and pass `--allow-benign-class-notices` transparently.

## Workflow B: `PORTAL_UPLOAD_READY/` Bundle, Flat Overleaf ZIP & Forensic `.docx`
Package 1-to-1 portal slots (`01_Main_Manuscript_PDF/`, `02_LaTeX_Source_ZIP/`, `03_Main_Figures_Vector_PDF/` + `300DPI_PNG/` renumbered `Figure_01..Figure_N`, `04_Supplementary_Information/`, `05_Cover_Letter.docx`, `06_Portal_Copy_Paste_Fields.txt` plain Unicode ready for SNAPP/Frontiers/ScholarOne). NEVER ship an unverified ZIP or `.docx`:
```powershell
$env:PYTHONDONTWRITEBYTECODE="1"
$S = "${PLUGIN_ROOT}\scripts"

# 1. Build flat-root Overleaf ZIP with inline .bbl and verify clean-room compile
python -B "$S\portal_bundle_and_docx_auditor.py" package-overleaf manuscript\<venue>\<paper>.tex --out-zip manuscript\<venue>\PORTAL_UPLOAD_READY\02_LaTeX_Source_ZIP\overleaf_source.zip --inline-bbl manuscript\<venue>\<paper>.bbl --verify-compile
python -B "$S\cleanroom_latex_auditor.py" manuscript\<venue>\PORTAL_UPLOAD_READY\02_LaTeX_Source_ZIP\overleaf_source.zip --overleaf-zip --no-bibtex --out qa\overleaf_zip_audit.json

# 2. Forensic DOCX audit (catches @{}}, llcc, {->}, ligatures, raw Markdown, citation-order shifts)
python -B "$S\portal_bundle_and_docx_auditor.py" audit-docx manuscript\<venue>\PORTAL_UPLOAD_READY\01_Main_Manuscript_PDF\<paper>.docx --expected-min-tables 1 --check-citation-order --out qa\docx_audit.json

# 3. Portal directory integrity audit
python -B "$S\portal_bundle_and_docx_auditor.py" audit-portal-dir manuscript\<venue>\PORTAL_UPLOAD_READY --out qa\portal_dir_audit.json
```

## Workflow C: Results-Only Public Reproducibility Archive (Zero Proprietary Source)
Publish sanitized hardware/dataset snapshots, raw counts (raw runtime job IDs hashed to `job_id_sha256`), benchmark JSONs, `SHA256SUMS.txt`, dual `LICENSE` (CC-BY-4.0 data / MIT scripts), `CITATION.cff`, and pure-stdlib `verify_artifact_integrity.py` + `reproduce_tables.py`—with **ZERO proprietary compiler/model source code**:
```powershell
python -B "$S\portal_bundle_and_docx_auditor.py" sanitize-public-artifact <public-artifact-repo> --allow-script verify_artifact_integrity.py reproduce_tables.py --out qa\public_archive_audit.json
```

## Workflow D: Scoop-Proof 2-Page Executive Professor Pitch
Produce a 3-file outreach pack (`<paper>_executive_pitch_2p.{tex,pdf}`, `PROFESSOR_OUTREACH_EMAILS.md` with 3 emails `<= 160w`, `IP_PROTECTION_CHECKLIST.md`) obeying [references/ip-anti-scoop-rules.md](./references/ip-anti-scoop-rules.md)—strictly `2` balanced pages with confidentiality banner in header AND footer of EVERY page, zero internal equations/weights/pseudocode/proofs/source refs:
```powershell
python -B "$S\ip_pitch_scanner.py" manuscript\<pitch>\pitch_2p.tex manuscript\<pitch>\PROFESSOR_OUTREACH_EMAILS.md --pdf manuscript\<pitch>\pitch_2p.pdf --exact-pages 2 --out qa\ip_pitch_audit.json
```
Visually inspect both rendered pitch pages via `read_file` and verify `0` defects via `foundry-gate5-auditor`.

## References
- [references/venue-porting-recipes.md](./references/venue-porting-recipes.md) — Cross-domain LaTeX class, bibliography, panel-case, APC, and portal recipes across major Q1 publishers
- [references/ip-anti-scoop-rules.md](./references/ip-anti-scoop-rules.md) — Allowlist vs. denylist rules for 2-page executive outreach pitches and results-only public archives
