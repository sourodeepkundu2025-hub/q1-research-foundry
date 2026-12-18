# Anti-Scoop IP Protection & Results-Only Archive Rules

## 1. Two-Page Executive Professor Pitch (`ip_pitch_scanner.py`)
Pre-publication faculty/collaborator pitches (`--exact-pages 2`) must establish technical credibility without enabling scooping of unpublished core methods.

### Safe to Include (Allowlist)
- High-level problem statement, scientific/engineering motivation, and black-box system overview diagram.
- Verified headline empirical outcomes (gains, hardware fidelity/MAE, external validation AUROC/ECE, scalability bounds, clustered 95% CIs).
- 1–2 centerpiece empirical result figures (byte-exact parity with the manuscript).
- Honest scope boundaries, limitations, and concrete collaboration/mentorship objectives.
- Explicit confidentiality / pre-publication embargo banner in the header AND footer of **EVERY page (`1..N`)** (verified automatically by `ip_pitch_scanner.py --pdf`).
- Companion `PROFESSOR_OUTREACH_EMAILS.md` (3 tailored emails `<= 160` words each) and `IP_PROTECTION_CHECKLIST.md` (staggered disclosure plan).

### Strictly Redacted Until Submission / NDA (Denylist)
- Exact internal scoring / loss / objective equations, update rules, and tuned numerical weight/hyperparameter tuples.
- Complete algorithm pseudocode (`\begin{algorithm}`, `\begin{algorithmic}`), tie-breaking logic, or exact search-bucket formulas.
- Complete step-by-step mathematical proofs (`\begin{proof}`) of unpublished theorems or propositions.
- Repository source paths or code filenames (`.py`, `.cu`, `.rs`, `.cpp`, `src/`, `scripts/`), function signatures, private repo URLs, or git SHAs.
- Credentials, API keys, cloud CRNs, raw runtime job IDs, or personal workstation paths (`C:\Users\`, `C:/Users/`).

## 2. Results-Only Public Reproducibility Archive (`sanitize-public-artifact`)
When publishing a pre-acceptance or IP-protected reproducibility artifact on GitHub/Zenodo:
- **Include:** Sanitized calibration/cohort metadata, raw measurement counts (raw runtime job IDs replaced with `job_id_sha256`), benchmark JSON/CSV tables, `SHA256SUMS.txt`, dual `LICENSE` (`CC-BY-4.0` data / `MIT` verification scripts), `CITATION.cff`, and allowlisted pure-stdlib scripts (`verify_artifact_integrity.py`, `reproduce_tables.py`).
- **Exclude (`0` tolerance):** Proprietary compiler/model/algorithm source code outside `--allow-script`, copyrighted third-party PDFs, secrets, CRNs, raw job IDs, local paths, and `.pyc` debris.
