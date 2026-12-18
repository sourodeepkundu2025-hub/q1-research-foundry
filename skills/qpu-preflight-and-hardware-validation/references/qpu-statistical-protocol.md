# Physical QPU Statistical, Interleaving & Control Protocol

Pooling $W$ workloads across $Q$ physical chips as $N = W \times Q$ i.i.d. observations artificially narrows 95% CIs by `29%–39%` whenever workload hardness correlates across devices ($\mathrm{ICC}_W \in [0.49, 0.82]$). Always run cluster-aware inference and control for hardware drift.

## 1. Counterbalanced Interleaved Scheduling
- Arrange comparator arms inside a **Latin-square + mirror-reversed** execution schedule within one batched submission so every arm shares identical temporal calibration drift.
- Verify schedule balance (`qpu_preflight_auditor.py --check-interleaved-balance`) and report the empirical batch-order correlation residual ($r$, $p$) confirming temporal drift did not drive observed gains.
- Label illustrative topology diagrams vs. exact live pinned physical qubit patches transparently (never conflate an illustrative 10q diagram with disjoint live hardware patches).

## 2. Required Statistical Estimands & Multiplicity Control
1. **Primary Endpoint — Absolute Improvement ($\Delta F_H$, $\Delta\mathrm{MAE}$, or $|\Delta E|$):** Report pooled mean difference $\overline{F}_A - \overline{F}_B$ with workload-clustered 95% CI.
2. **Secondary Relative Endpoint — Ratio of Pooled Means (RoM):**
   $$\mathrm{RoM} = \frac{\overline{F}_A - \overline{F}_B}{\overline{F}_B}$$
   Distinguish RoM explicitly from **Mean of Paired Ratios (MoR)** $\frac{1}{N}\sum_i (F_{A,i}-F_{B,i})/F_{B,i}$, which explodes when baselines approach zero fidelity. Never headline MoR or fragile ratios (e.g., near-zero ESP ratios).
3. **Workload-Clustered Inference & Holm–Bonferroni Multiplicity:**
   - Aggregate paired deltas to independent workload clusters ($n = W$), resample clusters with replacement (`20,000` bootstrap replicates, fixed seed), and compute exact two-sided cluster-level Wilcoxon signed-rank and sign tests ($k / 2^W$).
   - Apply **Holm–Bonferroni** adjustment explicitly separating pre-registered primary contrasts ($p_{H,\mathrm{primary}}$) from the full exploratory family ($p_{H,\mathrm{all}}$); qualify borderline/NS adjusted $p$-values candidly.
4. **Crossed Random-Effects Variance Decomposition ($\Delta F_{ij} = \mu + u_i + v_j + \epsilon_{ij}$):**
   - Report $\mathrm{ICC}_W$ (workload clustering) and $\mathrm{ICC}_Q$ (device variation).
5. **Exact Finite-Shot Ceilings & Covariance-Aware SEs:**
   - Draw multinomial Monte Carlo samples at the exact physical shot budget from each circuit's noiseless distribution to compute ideal finite-shot ceilings $F_{H,\mathrm{ideal}}$ and bias-adjusted ratios $F_H / F_{H,\mathrm{ideal}}$.
   - For multi-term observables (e.g., Hamiltonian energy sums), compute exact shot-noise covariance-aware standard errors—never naive independent-term quadrature when Pauli terms share measurement bases.

## 3. Observable Completeness & Scope Honesty
- Pair computational-basis $|0\rangle^{\otimes n}$ distributions with non-computational states ($|+\rangle, |+i\rangle$), multi-basis $\{X, Y, Z\}$ tomography/marginals, non-Clifford/adaptive controls (when claiming dynamic compilation), and application expectation errors.
- Separate classical compiler scalability width (e.g., `156q`) explicitly from physical hardware validation width (e.g., `10q`), and disclose synthetic vs. physical Hamiltonian weights unambiguously.
