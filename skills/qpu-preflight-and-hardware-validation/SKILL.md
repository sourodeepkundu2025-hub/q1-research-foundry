---
name: qpu-preflight-and-hardware-validation
description: "Run quota-safe QPU experiments with read-only telemetry, 2x pre-flight gates, blind replay, interleaved runs, and clustered stats. Trigger: qpu preflight, hardware run, ibm qpu."
---

# QPU Pre-Flight & Hardware Validation Protocol

Execute quota-safe, referee-proof physical quantum hardware experiments across superconducting (IBM Heron/Eagle, IQM), trapped-ion, neutral-atom, photonic, or silicon backends. Pairs cleanly with `quantum-research-expert-team` in `personal-core` (owning hardware pre-flight, execution gates, and statistical validation).

## Mandatory 5-Stage Hardware Lifecycle

### Stage 1: Read-Only Telemetry & Quota Probe (`qpu_jobs_submitted = 0`)
- Use the official Python SDK (e.g., `qiskit_ibm_runtime` `QiskitRuntimeService()`)—avoid direct REST/MCP endpoints that trigger Cloudflare HTTP 403 blocks, and check `%USERPROFILE%\.qiskit\qiskit-ibm.json` for malformed brace-paste errors without ever echoing secrets.
- Query live backend properties (`T1`, `T2`, 2Q gate error, readout error, coupling map, native ISA) and live `quota_remaining_seconds` with zero jobs submitted.
- Save sanitized snapshots only (`0` API keys, tokens, CRNs, or raw local paths). Pin explicit physical qubit patches and reserve at least one held-out QPU unseen during compiler tuning.

### Stage 2: Frozen Native-ISA Pre-Flight & `2.0x` Quota Buffer (`qpu_jobs_submitted = 0`)
- Compile all comparator arms onto the exact pinned physical patch and native basis gate set with `optimization_level=0` (zero post-compilation re-routing or hidden passes), saving frozen QASM3 + SHA-256 digests.
- **Mandatory `>= 2.0x` Quota Safety Margin:** Real QPU billing routinely exceeds pre-flight runtime estimates by `~1.87x` (`18.74 s -> 35.0 s`). Require `estimated_qpu_seconds * 2.0 <= quota_remaining_seconds`.
- **Modality Precision Guard:** Lock exact physical modality across JSONs, `.tex`, and figures (`superconducting` transmon hardware is NEVER labeled `"silicon"`!).
- Verify every ISA circuit noiselessly (`max_tvd <= 1e-10`; fail closed if TVD is omitted) and audit deterministically:
  ```powershell
  python -B ${PLUGIN_ROOT}\scripts\qpu_preflight_auditor.py experiments\<run>\PREFLIGHT.json --mode preflight --max-qpu-seconds 35 --quota-safety-multiplier 2.0 --max-tvd 1e-10 --hardware-modality superconducting --check-interleaved-balance --out qa\qpu_preflight_audit.json
  ```

### Stage 3: Blind Zero-Author-Import Gate 4 Authorization
- Hand `PREFLIGHT.json` and frozen `ISA.json` to `foundry-gate5-auditor`.
- The auditor MUST replay QASM3 (including multi-statement lines and `if (...)` dynamic branches) with independent pure-NumPy/stabilizer code (**zero author imports**), verifying gate/edge legality, dirty/non-`|0>` input state contracts, exact TVD, quota safety, and zero secret leaks.
- **Hard Rule:** Never submit any QPU job until the blind auditor writes `qpu_submission_authorized = True` (`0` defects) and the owner authorizes the run.

### Stage 4: Counterbalanced Interleaved Execution & Root-Cause Physics
- **Counterbalanced Interleaving:** Never run Method A in Batch 1 and Baseline B in Batch 2 (calibration drift confounding). Submit a single tightly batched **Latin-square + mirror-reversed interleaved** job (`--check-interleaved-balance`) and verify near-zero batch-order correlation (`r ~ 0`).
- **Observable Completeness:** Never rely solely on computational-basis $|0\rangle^{\otimes n}$ Z-basis fidelity. Include multi-basis $\{X, Y, Z\}$ phase-sensitive inputs ($|+\rangle, |+i\rangle$), non-Clifford/adaptive branches where dynamic feedback is claimed, and application observables (e.g., Hamiltonian Pauli MAE, strictly distinguishing synthetic vs. physical weights).
- **Root-Cause & Scheduler Transparency:** Redact raw runtime job IDs to `job_id_sha256` before archiving. Disclose backend scheduling (ASAP vs. ALAP/explicit `Delay`, DD, twirling) and report live hardware failure physics candidly (e.g., global `if_else` controller stall `tau_sync`, ancilla `|ZZ|` spectator crosstalk, chip-gated readout).

### Stage 5: Clustered Statistical Analysis & Post-Run Audit
- Follow [references/qpu-statistical-protocol.md](./references/qpu-statistical-protocol.md) for workload-clustered bootstrap CIs, exact Wilcoxon + Holm–Bonferroni (`p_H2` primary vs. `p_H_all`), crossed random-effects ICCs, finite-shot ideal ceilings, and covariance-aware SEs.
- Re-audit final results before passing to Gate 5:
  ```powershell
  python -B ${PLUGIN_ROOT}\scripts\qpu_preflight_auditor.py experiments\<run>\RESULTS.json --mode results --hardware-modality superconducting --check-interleaved-balance --out qa\qpu_results_audit.json
  ```

## References
- [references/qpu-statistical-protocol.md](./references/qpu-statistical-protocol.md) — Counterbalanced interleaving, workload-clustered Holm–Bonferroni inference, ICC, finite-shot ceilings, and phase/non-Clifford controls
