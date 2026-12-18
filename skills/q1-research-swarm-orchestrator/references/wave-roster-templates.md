# Proven Swarm Roster, Stall Recovery & Brief Templates

Domain-general multi-wave rosters distilled from large Q1 research campaigns across quantum computing, biomedical/clinical AI, modular systems, and multi-repo harnesses.

## 1. Swarm Naming & Concurrency Rules
- **Name Cap:** Every worker roster name MUST be `<= 24` characters (`[a-z0-9-_]`, e.g., `r2-stats-ref`, `algo-h1h2`, `portal-pack`), never exceeding 24 characters (`swarm add` rejects longer names).
- **One Role Per Disjoint Scope:** Never assign two writers to the same file or directory. Put all verification artifacts strictly in `qa/`.
- **Dedicated Monitor:** Spawn `monitor` (`swarm_monitor`) on every multi-wave swarm to surface stalled agents without manual coordinator polling.

## 2. Proven Wave Rosters

### Wave 0: Read-Only Discovery & Corpus Trio
- `baseline-auditor`: Checks `git status`, unit tests (`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, `python -B`), installed TinyTeX `.cls`/`.sty` files, and creates `qa/frozen_baseline.json` (plus sibling-paper working-tree lock if in a shared monorepo).
- `lineage-auditor`: Audits prior experiments/rejections to produce `R-01..R-N` root-cause ledger and `BAN-01..BAN-N` contamination banlist (for iterative or resubmission projects).
- `corpus-scholar` (`foundry-corpus-scholar`): Profiles on-disk SOTA PDFs (`corpus_style_profiler.py`), audits live target-venue published articles (PMC/open-access structure check), generates `USER_PDF_ACQUISITION_DOIS.md`, and checks VoR BibTeX (`bib_vor_and_venue_auditor.py`).

### Wave 1–2: Pre-Code Contract -> Parallel Research & Hardware Tracks
- `contract-check` (read-only Gate 1-C): Tests proposed Wave 1 spec live against frozen baseline code BEFORE builders write Wave 2 code.
- `algo-track-a` / `bench-track-b` (`implementer` / `research-scientist`): Disjoint `src/<pkg>/<module>.py`, `tests/test_<module>.py`, `experiments/<study_id>/`.
- `hw-validator`: Owns `experiments/<hw_id>/` (`qpu_jobs_submitted = 0` until Gate 4 PASS).
- `gate4-verifier` (`foundry-gate5-auditor`): Owns ONLY `qa/<study>_review.{json,md}`; zero author-code imports on replay.

### Wave 3–5: Master Manuscript, Editorial & Cold Gate 6 Loop
- `fig-architect` (`foundry-figure-architect`): Owns `manuscript/<bundle>/figures/*` and `scripts/generate_*_figs.py`.
- `master-author` (`foundry-manuscript-professor`): Owns `manuscript/<bundle>/{*.tex,*.pdf,references.bib,BUILD_RECEIPT.json,README.md}`.
- `editorial-critic` (`foundry-editorial-critic`): Owns ONLY `qa/editorial_10d_review.md`.
- `gate5-auditor` (`foundry-gate5-auditor`): Owns ONLY `qa/gate5_review.{json,md}`.
- **Cold Gate 6 Panel (fresh workers with ZERO authoring history):**
  - `g6-sys-ref` (`foundry-systems-referee`): Owns ONLY `qa/gate6_systems_referee.md`.
  - `g6-stat-ref` (`foundry-stats-referee`): Owns ONLY `qa/gate6_stats_referee.md`.
  - `g6-prof-ref` (`foundry-editorial-critic`): Owns ONLY `qa/gate6_editorial_referee.md`.

## 3. Transient-503 Silent-Stall Recovery & Context Reset
- **Detecting Silent Stalls:** When `swarm{action:"status"}` shows a worker in `waiting` without a `[done]` post after HTTP 503/429 or stream timeouts:
  1. Inspect the worker's owned files on disk first (work is often 70–100% complete).
  2. Post a concise `@worker` resume nudge listing what is already on disk and only the remaining steps—never kill and redo finished files.
- **Context Pressure (`>= 200k` tokens or `>= 10` API errors):** Finish the current wave at a clean checkpoint, invoke `chat-conductor`, and run a blind check on the generated handover prompt so zero stale state carries into the fresh chat.

## 4. Mandatory Worker Brief Header Block
Every swarm worker brief MUST start with:
1. `REPO & PYTHON`: Exact repo path, branch, venv executable, `$env:PYTHONDONTWRITEBYTECODE="1"`, `python -B`, and `PYTHONPATH=src` (if applicable).
2. `OWNED WRITE SCOPE`: Exact files/directories this worker may create or edit.
3. `DO NOT TOUCH`: Explicit frozen code, frozen experiments, sibling papers, and other workers' directories.
4. `HANDOFF`: Required `[done]` receipt fields (artifact paths, exact metrics, validator outputs, SHA-256 hashes, zero-leak confirmation) and exact next peer `@mention`.
