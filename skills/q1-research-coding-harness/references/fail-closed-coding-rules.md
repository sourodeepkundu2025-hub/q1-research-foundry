# Fail-Closed Research Coding, Leakage & Determinism Rules

## 1. Seven Hardened Safety-Gate Rules (`F-1`–`F-7`)
1. **`F-1` Fail-Closed Dependencies:** Never silently catch `ImportError` for a required audit/PDF backend and return `ok: true` with empty leaks or `pages: 0`. Fail closed (`ok: false`, exit `1` or `2`) and assert exact expected counts (e.g., `page_count == 1` on single-page figures).
2. **`F-2` Cross-Platform Path & Secret Regex:** Python raw string `r"\\\\"` matches two literal backslashes and misses single `\` and `/`. Always match all three forms: `r"[A-Za-z]:(?:\\{1,2}|/)Users(?:\\{1,2}|/)"` and unit-test `C:\Users\`, `C:\\Users\\`, and `C:/Users/`.
3. **`F-3` Fail-Closed Gate Keys & Complete AST Parsing:** Missing required safety keys (`qpu_jobs_submitted`, `estimated_qpu_seconds`, `max_tvd`) MUST fail closed, never pass vacuously. DSL/QASM parsers must split multi-statement lines (`;`), strip comments, and recursively unwrap conditional blocks (`if (...)`). Catch `UnicodeDecodeError`/`JSONDecodeError` cleanly with exit code `2`.
4. **`F-4` Docstring-to-Implementation Parity & Zero Project Hardcoding:** Every check claimed in a docstring or rule file must be backed by planted negative-mutation tests; never hardcode one paper's symbols or filenames into reusable plugin scripts.
5. **`F-5` Multi-Suffix Debris, Atomic Gated Writes & UTF-8 Subprocesses:** Check `"".join(p.suffixes).lower()` (not `p.suffix`, which misses `.synctex.gz`). Write outputs via `.tmp` + `os.replace` and gate artifact copies on `ok == True`. Pass `encoding="utf-8", errors="replace"` to every `subprocess.run` on Windows.
6. **`F-6` Split Static vs. Shell Verifiers:** Static read-only agents (`[read_file, search_web]`) cannot run tests, `py_compile`, or debris globs—always pair them with a shell-capable auditor (`foundry-gate5-auditor`) and post-run `build_receipt_manager.py check-frozen --fail-on-pycache`.
7. **`F-7` Single Source of Truth & `bool`-is-`int` Guard:** Sync default thresholds and CLI flags verbatim across code, `SKILL.md`, agents, and `README.md`. Guard integer checks with `isinstance(x, int) and not isinstance(x, bool)`.

## 2. Data, Split & Experimental Leakage Checklist
- **Raw Quantization Audit:** Inspect feature distributions for exact rational multiples of class counts (`100 / n_class`), which expose ground-truth frequency maps masquerading as input features.
- **Duplicate Inflation Control:** Hash feature rows before splitting; demote contaminated/synthetic datasets strictly to leak-freedom negative controls (`AUROC ~ 0.50`).
- **Strict Split Isolation (`D_fit ⊥ D_pol ⊥ D_cal ⊥ D_ext`):** Fit scalers, feature selectors, calibrators, conformal quantiles, and operating thresholds (e.g., Youden index) strictly inside `D_dev` OOF folds—NEVER on external/held-out `y_ext` (`discovery_locked`).
- **No Double-Lowering (`H-01`):** When evaluating profile-blind algorithms across multiple hardware or environment snapshots, pass raw undirected inputs into each held-out evaluator and write a dedicated regression test.
- **Evidence-Class Non-Pooling:** Keep abstract simulation, exact analytical/density-matrix replay, physical hardware runs, and analytical scaling envelopes in separate labeled tables/estimands.

## 3. Windows / PowerShell 5.1 & Headless Test Discipline
- Set `$env:PYTHONDONTWRITEBYTECODE="1"` and always invoke `python -B`.
- Pass inline Python via single-quoted here-string: `@' ... '@ | python -B -` (avoids PowerShell 5.1 quote stripping). Chain commands with `;` and inspect `$LASTEXITCODE`.
- Set `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` (prevents global Anaconda plugin hangs), `MPLBACKEND=Agg` (prevents headless Tk crashes), and `PYTHONPATH=src` (overrides stale non-editable site-packages copies).
- Benchmark runtime using **5-repeat warm-import median +/- IQR** on strictly matched cohorts; prefer vectorized/stabilizer exact evaluators over slow approximations where applicable.
- Run bounded `/autoresearch` loops with one mechanism per hypothesis (`H1..H5`), logging every trial (including reverts) in `HYPOTHESIS_LOG.jsonl`, and gate promotions offline via `evaluate_workflow_candidate.py`.
- Verify zero-dependency reproducibility with a pure-stdlib `reproduce_tables.py --check-only` checking `0` row mismatches against raw JSONs.
