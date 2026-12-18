# Cold Gate 6 Adversarial Referee Rubrics (7 Fatal P0 Triggers)

Every cold Gate 6 referee panel MUST explicitly audit and issue a binary `PASS / P0_FAIL` verdict on all **7 fatal rejection classes** historically missed by internal Gate 4/5 checks:

## 1. Referee 1 (`foundry-systems-referee`) Attack Checklist
1. **Single-Engine Code-to-Paper Traceability (`G6-SYS-1`):**
   - Trace EVERY table and figure claiming to evaluate "Method X (Algorithm 1)" back to the exact executable module, CLI invocation, and commit hash.
   - **P0 Fail Condition:** Different tables quietly run different algorithm versions (e.g., v1 in SOTA tables, unbenchmarked v2 in hardware/deployment tables) or omit claimed subroutines (e.g., 0/180 circuits actually ran claimed decoupling/regularization).
2. **Equation-to-Oracle Exactness (`G6-SYS-2`):**
   - Write and run a small-$n$ exhaustive brute-force oracle (`python -B`) evaluating BOTH (a) the exact LaTeX equation from the manuscript and (b) the executable Python function in `src/`.
   - **P0 Fail Condition:** Equation is unimplemented (filename says `dp.py` but code runs a greedy heuristic), indexing/boundary/sign mismatch exists, or executable output diverges from exact oracle optimum beyond tolerance.
3. **Analytical Parameter-Lock Audit (`G6-SYS-3`):**
   - Extract every constant plugged into analytical propositions/crossover curves (e.g., `|S_spec|`, `tau_sync`, memory ceiling, noise rate) and compare bit-for-bit against the experimental configuration JSON.
   - **P0 Fail Condition:** Closed-form prediction matches empirical crossover ONLY by plugging in a different parameter value than the actual experiment used.
4. **Symmetric Contract & Baseline Fairness (`G6-SYS-4`):**
   - Inspect every baseline invocation for hidden handicaps: hardware/calibration awareness (`Target` vs. blind `CouplingMap`), unoptimized post-processing tails, matched-budget non-novel controls (`[C-Surr]` classical/equal-CPU arms inside the identical decision gate), and dirty/non-trivial input state contracts (programmatically test non-`|0>` / out-of-distribution inputs!).
   - **P0 Fail Condition:** Proposed method violates its stated state/input contract or beats a deliberately handicapped/missing baseline.

## 2. Referee 2 (`foundry-stats-referee`) Attack Checklist
5. **Data, Split & Threshold Leakage Audit (`G6-STAT-1`):**
   - Inspect raw input feature quantization (`100 / n_class`), duplicate rows across splits, pre-split scaling/imputation, pooled vs. geographical external validation (TRIPOD+AI Type 3), `discovery_locked` OOF vs. test-set operating threshold selection, and `H-01` cross-snapshot double-lowering.
   - **P0 Fail Condition:** Any target/test-label leakage or synthetic-duplicate inflation driving headline gains.
6. **Observable Completeness & Clustered Multiplicity (`G6-STAT-2`):**
   - Verify observables actually probe the claimed mechanism (multi-basis `{X,Y,Z}` phase sensitivity, non-Clifford/adaptive branches, clinical sensitivity at operating threshold—never computational-basis or accuracy alone).
   - Independently aggregate to independent clusters (`n = W` workloads/hospitals/subjects), compute $\mathrm{ICC}_W$, exact cluster Wilcoxon (`k / 2^W`), Holm–Bonferroni (`p_H_primary` vs. `p_H_all`), finite-shot ideal ceilings, and covariance-aware SEs. Verify headline metrics use absolute $\Delta$ / RoM (never near-zero-denominator MoR explosions) and distinct evidence classes are never pooled.
   - **P0 Fail Condition:** Headline statistical significance collapses (`p_HB >= 0.05`) under proper cluster aggregation without candid scope qualification, or key mechanism is never measured by the chosen observable.

## 3. Referee 3 (`foundry-editorial-critic`) Attack Checklist
7. **Cold External-Bar Readability, Venue Fit, Section Budget & Visual Craft (`G6-ED-1`):**
   - Run `manuscript_readability_linter.py --strict`, `first_reader_auditor.py`, `bib_vor_and_venue_auditor.py`, and `audit_vector_figures.py`; verify compliance with the empirical target-venue structural blueprint (section order, per-section word/page budgets, `results_onset_pct`, separate Figure/Table counts, and Category B `Results` Subsection 1 Architecture/Model onboarding); inspect 100% of rendered PDF page PNGs; score all 10D rubric dimensions against a hostile top-venue bar.
   - **P0 Fail Condition:** Any dimension `< 9.0/10`, cold raw benchmark tables dumped on p. 2–3 before system-model/architecture onboarding, wrong venue family layout, main display-item/table bloat (`> 2` main tables or `> 8` total display items in Nature/*npj* or `> 2x` corpus median without justification), main body materially violating target-venue word ceiling, localized `> 12 nums/100w` wall, tracker/legacy/modality leak, uncited first-mention tool, or broken figure fact.

## Cold Referee Report Format (`qa/gate6_<role>_referee.md`)
1. **Cold Verdict:** `ACCEPT | MINOR REVISION | MAJOR REVISION | REJECT` (calibrated honestly to target Q1 venue).
2. **Binary Trigger Scorecard:** Explicit `PASS` / `P0_FAIL` on each assigned trigger above with executed command evidence.
3. **Ranked Defects (`P0` Blocking / `P1` Major / `P2` Minor):** File, line/page, equation/table, reproducible proof, and concrete remediation requirement.
