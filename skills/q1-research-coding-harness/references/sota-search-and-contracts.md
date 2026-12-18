# SOTA Literature Search, Comparator Contracts & VoR BibTeX Protocol

## 1. Two-Tier Legal SOTA Corpus Workflow
Coordinate with `venue-and-paper-schema-miner` (live DOAJ/JCR/OpenAlex turnaround + APC matrix) and `research-paper-form-extractor` (structure & writing-move extraction):
1. **Tier 1 (Open-Access Direct Fetch):** Download legal open-access PDFs (PMC, arXiv, OpenReview, IEEE/ACM/Springer OA; zero paywall or CAPTCHA bypass). Verify `%PDF-` magic header AND page-1 title match on every saved PDF.
2. **Tier 2 (Licensed / Publisher-Gated PDFs):** Emit a prioritized `USER_PDF_ACQUISITION_DOIS.md` (Tier 1 direct comparators, Tier 2 domain landmarks/physical constants) pointing to a `.gitignore`d drop folder (`corpus/user_supplied_pdfs/`). Never stage or commit copyrighted third-party PDFs; deduplicate via SHA-256.
3. **Empirical Venue Structure Audit:** Before drafting, audit 15–20 real published articles from the target journal in the exact subfield (e.g., NIH PMC JATS XML or publisher PDFs) to verify actual section order (`Category A: Pre-Results` vs. `Category B: Results-First`), median `results_onset_pct`, Intro subsection norms, and Discussion depth. Never trust generic blog folklore.

## 2. Three-Tier Comparator Taxonomy & Equivalence Contracts
| Tier | Scope | Integrity Rule |
| :--- | :--- | :--- |
| **Tier 1: Live Matched Binaries** | Installed in isolated `.venv` with `ENV_LOCK.json` (pinned versions, exact CLI/flags) | Run on identical benchmark cohort and matched hardware/calibration tier (never give proposed method calibration data while starving baselines). |
| **Tier 2: In-Repo Faithful Controls** | Clean re-implementations & matched-budget non-novel surrogates (`[C-Surr]`, zero-entanglement/equal-CPU controls) | Test inside the exact same pipeline gate; verify parity against reference test cases. |
| **Tier 3: Reported External Literature** | Published numbers from papers without runnable code | Explicitly tagged as reported external; never pooled into live statistical tests. |

- **Explicit Equivalence Contracts:** Tag every comparator clearly—for example, `[S]` strict fixed-interface/fixed-site equivalence, `[O]` open-layout/permutation-allowed, or `[A]` observable-absorbed. Never bolt an unnatural post-hoc penalty onto an open-contract external baseline without reporting BOTH strict and native contract scores.

## 3. Version-of-Record (VoR) BibTeX Verification
Run `bib_vor_and_venue_auditor.py` and confirm live against page-1 PDF headers + Crossref/venue registries:
- **Catch VoR Metadata Drift:** Advance Access year vs. VoR publication year (`2022 -> 2023`), journal title renames, off-by-one page ranges, reversed author name order, dropped subtitles, and missing article numbers.
- **Catch Publisher Template Placeholders:** Even real published PDFs occasionally print template placeholder DOIs (e.g., `10.1109/TQE.2020.DOI`) alongside the real DOI—always verify DOI resolution!
- **Disambiguate arXiv Preprints Live:** Check every `@misc`/arXiv entry live for peer-reviewed publication. Disambiguate same-author separate papers carefully; keep unpublished preprints honestly as `@misc` (never fabricate proceedings), and record verified acceptances cleanly in `note`.
- **Zero Placeholder Strings:** Ban `TBD`, `unverified`, or unused BibTeX entries (`100%` citation utilization against `--tex`).
