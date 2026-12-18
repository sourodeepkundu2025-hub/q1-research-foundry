---
name: q1-research-coding-harness
description: "Build fail-closed Q1 research code, pre-code contract checks, leakage audits, and SOTA corpus/VoR BibTeX harnesses. Trigger: research harness, pre-code contract, leakage audit."
---

# Q1 Research Coding, Verification & SOTA Harness

Engineer bulletproof, domain-general Q1 research codebases, evaluation harnesses, and SOTA literature corpora across ML/AI, biomedical/clinical, quantum computing, systems, EDA, robotics, and SE. Pairs directly with `karpathy-guidelines` and `autoresearch` in `personal-core`.

## 1. Pre-Code Contract Verification (Wave 1 -> Wave 2 Gate)
Before writing implementation code for any new algorithm, ablation, or benchmark:
1. Freeze baselines with `build_receipt_manager.py snapshot` and write a crisp contract (`01_CONTRACTS.md` / `02_V2_CONTRACTS.md`) stating exact input/output invariants, equivalence classes (`[S]` strict, `[O]` open-layout, `[A]` observable-absorbed), evidence classes, and baseline fairness parity.
2. Have a read-only verifier test the proposed contract **live against frozen baseline source code** (checking slot/memory capacities, split/hop distributions, denominator conservation, and runtime budgets). Fixing contract bugs pre-code saves hours of invalid runs.
3. **Single-Engine Rule:** Every table and figure claiming to evaluate "Method X" MUST execute the exact same canonical module and commit—never benchmark v1 in Table III and an unbenchmarked v2 in Table VII.

## 2. Fail-Closed Coding, Leakage & Replay Rules (`F-1`–`F-7`)
Follow [references/fail-closed-coding-rules.md](./references/fail-closed-coding-rules.md) strictly:
- **Fail Closed Everywhere:** Never swallow `ImportError` on a required backend or pass missing safety/TVD/budget keys vacuously (`F-1`, `F-3`). Guard numeric checks with `isinstance(x, int) and not isinstance(x, bool)` (`F-7`).
- **Cross-Platform & Windows Determinism:**
  - Always run Python with `$env:PYTHONDONTWRITEBYTECODE="1"` and `python -B` (zero `.pyc` debris).
  - In PowerShell 5.1, pipe multi-line Python via `@' ... '@ | python -B -` and chain commands with `;` + `$LASTEXITCODE` (never POSIX `&&`).
  - Set `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, `MPLBACKEND=Agg`, and `PYTHONPATH=src` (preventing Anaconda plugin hangs, Tk GUI crashes, and stale site-packages shadows).
  - Isolate per-repo `.venv` and `.rhf/<repo>` state dirs; exclude bulk simulation JSONs/lockfiles from indexing and verify dual-build determinism (`logical_hash`).
- **Zero-Author-Import Replay & Mutation Witnesses:** Independent verifiers must replay core outputs using pure stdlib/NumPy with zero author module imports and assert `100%` detection on planted negative mutations (swapped order, flipped sign/parity, planted secret/path leaks across `C:\Users\`, `C:\\Users\\`, `C:/Users/`).
- **Zero-Trust Data, Split & Threshold Leakage Audits:** Inspect raw CSV quantization (catching label-derived frequency maps `100/n_class`), exact/near-duplicate inflation, pre-split scaling, test-set operating-threshold fitting (Youden/conformal thresholds MUST be strictly `discovery_locked` on `D_dev` OOF), and `H-01` cross-snapshot double-lowering.
- **Honest Benchmarking & Bounded `/autoresearch`:** Use **5-repeat warm-import median +/- IQR** on matched cohorts (never single-run Windows timings). Never pool distinct evidence classes. Log every single-hypothesis run in `HYPOTHESIS_LOG.jsonl`, gate promotions via `evaluate_workflow_candidate.py`, and honestly `REVERT` guardrail regressions.
- **Pure-Stdlib Table Reproducer:** Ship a zero-dependency `reproduce_tables.py` (`--check-only`, `--markdown`, `--json`) recomputing every manuscript table directly from raw JSONs/counts with `0` row mismatches.

## 3. Two-Tier SOTA Corpus & VoR BibTeX Harness
Follow [references/sota-search-and-contracts.md](./references/sota-search-and-contracts.md) (combining upstream `venue-and-paper-schema-miner` and `research-paper-form-extractor`):
1. **Two-Tier Legal Corpus:** Fetch open-access PDFs legally (verify `%PDF-` header + page-1 title match; zero paywall/CAPTCHA bypass) and generate a prioritized `USER_PDF_ACQUISITION_DOIS.md` (Tier 1 direct comparators, Tier 2 landmarks) targeting a `.gitignore`d `corpus/user_supplied_pdfs/` folder (`0` third-party PDFs ever committed).
2. **Empirical Venue & Corpus Profiling:** Never trust template folklore. Verify published layout norms on 10–20 real target-venue articles and profile on-disk PDFs:
   ```powershell
   python -B ${PLUGIN_ROOT}\scripts\corpus_style_profiler.py corpus\pdfs --limit 20 --strict-all --out reports\sota_corpus_profile.json
   ```
3. **Version-of-Record (VoR) BibTeX Audit:** Verify DOIs, years, page ranges, and preprint publication status directly against PDF page-1 headers and live registries (disambiguating same-author separate papers; zero placeholder DOIs):
   ```powershell
   python -B ${PLUGIN_ROOT}\scripts\bib_vor_and_venue_auditor.py manuscript\master\references.bib --tex manuscript\master\master.tex --corpus-dir corpus\pdfs --out qa\bib_vor_audit.json
   ```

## References
- [references/fail-closed-coding-rules.md](./references/fail-closed-coding-rules.md) — `F-1`–`F-7` safety-gate coding rules, Windows/PowerShell 5.1 determinism, leakage checks, and bounded autoresearch hygiene
- [references/sota-search-and-contracts.md](./references/sota-search-and-contracts.md) — 3-tier comparator taxonomy, equivalence contracts, two-tier OA/user PDF corpus workflow, and VoR BibTeX verification
