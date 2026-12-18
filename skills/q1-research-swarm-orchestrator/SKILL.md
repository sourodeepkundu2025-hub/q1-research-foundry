---
name: q1-research-swarm-orchestrator
description: "Orchestrate 8-wave Q1 research swarms with disjoint write scopes, pre-code contracts, Gates 0-7, and stall recovery. Trigger: research swarm, q1 pipeline, publication waves."
---

# Q1 Research Swarm Orchestrator

Run an end-to-end, reproducible Q1 research-to-publication campaign across **any scientific or engineering domain** (quantum computing, ML/AI, biomedical/clinical informatics, systems, EDA, robotics, SE). Every wave enforces disjoint write ownership, frozen baselines, deterministic pure-stdlib verification, blind Gate 4/5 auditing, and cold 3-referee Gate 6 sign-off.

## Eight-Wave End-to-End Pipeline

Execute waves sequentially; parallelize independent tracks inside a wave ONLY when owned file paths are 100% disjoint.

| Wave | Goal | Core Roles / Skills | Mandatory Exit Gate |
| :--- | :--- | :--- | :--- |
| **Wave 0** | Read-only baseline lock, TinyTeX `.cls` check, lineage banlist, live venue & SOTA corpus profile | `foundry-corpus-scholar`, `cartographer`, `venue-and-paper-schema-miner`, `research-paper-form-extractor` | `G0`: `build_receipt_manager.py snapshot` saved; tests green; corpus & `.cls` audited |
| **Wave 1** | Pre-Code Contract Verification + bounded `/autoresearch` coding & classical benchmarks | `q1-research-coding-harness`, `autoresearch`, `karpathy-guidelines`, `research-scientist` / `implementer` | `G1`: Pre-code contract PASS vs. frozen baseline; Gate 4 blind replay (`0` NaNs, `0` leaks, tests green) |
| **Wave 2** | Hardware / QPU or quota-billed compute pre-flight -> authorized live run -> blind replay | `qpu-preflight-and-hardware-validation` + `foundry-gate5-auditor` | `G2/G3`: Pre-flight `qpu_submission_authorized=True` (`>=2x` quota margin) BEFORE run; interleaved replay PASS |
| **Wave 3** | Programmatic 1:1 print-width vector figures & sibling-paper visual isolation | `foundry-figure-architect` (`programmatic-vector-figures` + `research-architecture-figures`) | `G4`: `audit_vector_figures.py` PASS (`0%` sibling hex overlap, `0` text leaks) + 100% 3x PNG review |
| **Wave 4** | Venue-neutral Master Edition drafting + VoR BibTeX + first-reader & prose hygiene | `foundry-manuscript-professor` (`sota-corpus-writing-studio`) + optional `academic-prose-humanizer` | `G5-Pre`: `manuscript_readability_linter.py --strict`, `first_reader_auditor.py`, `bib_vor_and_venue_auditor.py`, `prose_clean_lock.py` PASS |
| **Wave 5** | 2-Round 10D Editorial Critique + Blind Gate 5 Clean-Room Audit + Cold 3-Referee Gate 6 | `foundry-editorial-critic` + `foundry-gate5-auditor` + `cold-adversarial-referee-gate` (`foundry-systems-referee`, `foundry-stats-referee`) | `G5-E/G5-F/G6-Ref`: Editorial `>=9.0/10`, Clean-Room Gate 5 PASS, AND Cold 3-Referee Gate 6 `0` P0 defects |
| **Wave 6** | Multi-venue Dual-Bundle porting, `PORTAL_UPLOAD_READY/`, results-only archive, IP pitch, or reviewer closure | `multivenue-and-ip-safe-pitch` / `peer-reviewer-closure-protocol` | `G6-Pkg`: Overleaf ZIP clean-room + forensic `.docx` + `audit-portal-dir` + `ip_pitch_scanner.py` PASS |
| **Wave 7** | Final regression, frozen-tree check, receipt freeze & owner-gated checkpoint | `foundry-gate5-auditor` + `release-steward` | `G7`: `check-frozen --fail-on-pycache` PASS, full tests green, explicit owner push approval |

## Swarm Operational Invariants

1. **Freeze Before Mutating (Including Concurrent Sibling Papers):** Before Wave 1 or any revision in a shared monorepo, snapshot frozen code, frozen experiments, and any sibling paper's live working tree:
   ```powershell
   $env:PYTHONDONTWRITEBYTECODE="1"
   python -B ${PLUGIN_ROOT}\scripts\build_receipt_manager.py snapshot src experiments manuscript\sibling_paper --out qa\frozen_baseline.json
   ```
   Verify afterward with `build_receipt_manager.py check-frozen qa\frozen_baseline.json --fail-on-pycache`.
2. **Pre-Code Contract Gate (Wave 1 -> Wave 2):** Never let implementation workers start coding until a read-only verifier tests the proposed spec live against the frozen baseline codebase (capacities, split/hop distributions, denominators, runtime budgets).
3. **Worker Naming & Disjoint Scopes:** Keep every swarm roster name `<= 24` chars (lowercase `[a-z0-9-_]`, e.g., `r2-stats-ref`, `algo-h1h2`). Every brief MUST specify `REPO & PYTHON`, `OWNED WRITE SCOPE`, `DO NOT TOUCH`, and exact `HANDOFF` peer `@mention`. Two authors never edit the same directory.
4. **Silent 503/Timeout Stall Recovery:** Use a dedicated `monitor` (`swarm_monitor`). If a worker silently drops to `waiting` without posting `[done]` after a transient HTTP 503/429/timeout, **inspect its disk artifacts first** and send a targeted `@worker` resume nudge—do NOT blindly kill and redo completed disk work.
5. **Context-Pressure `SPLIT_OR_RESET` Protocol (`chat-conductor`):** Monitor prompt token pressure and API error streaks. At `>= 200k` tokens or clean git checkpoint boundaries, hand off to `chat-conductor` to produce a blind-verified, self-contained handover prompt—ALWAYS re-verifying live external state (git HEAD, credentials, TeX classes, quota) instead of copying stale prior-thread assumptions.
6. **Peer-to-Peer Routing & Owner Gates:** Route intermediate handoffs peer-to-peer (`builder -> @verifier -> @author`), tagging `@coordinator` only for blockers or final gate sign-off. Require explicit owner approval before any remote git push (`@primary`/`@second`, repo, non-`main` branch) or physical hardware submission.
7. **Executive Milestone Reporting Format:** End every major wave or `/goal` completion with a concise **Executive Decision + Mermaid Flowchart + Tabular Scorecard + Concrete Next Steps**—never a wall of raw logs.

## Ecosystem Handoffs (`q1-research-foundry` <-> `personal-core`)
- **Coding & SOTA Corpus:** `q1-research-coding-harness` <-> `autoresearch`, `karpathy-guidelines`, `venue-and-paper-schema-miner`, `research-paper-form-extractor`
- **Figures & Writing:** `programmatic-vector-figures` <-> `research-architecture-figures`; `sota-corpus-writing-studio` <-> `academic-prose-humanizer`
- **Verification & Context:** `blind-gate5-manuscript-auditor` + `cold-adversarial-referee-gate` <-> `chat-conductor`
- **Hardware, Rebuttal & Delivery:** `qpu-preflight-and-hardware-validation`, `peer-reviewer-closure-protocol`, `multivenue-and-ip-safe-pitch`

## References
- [references/wave-roster-templates.md](./references/wave-roster-templates.md) — Proven Wave 0–7 rosters, `<= 24`-char naming, stall recovery, and mandatory brief header template
- [references/gate-checklist.md](./references/gate-checklist.md) — Objective pass/fail proof for Gates G0 through G7 (including Pre-Code Contract & Cold Gate 6)
