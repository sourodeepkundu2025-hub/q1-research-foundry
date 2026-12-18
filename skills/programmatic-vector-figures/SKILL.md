---
name: programmatic-vector-figures
description: "Generate 1:1 print-width TikZ and Matplotlib vector figures from frozen JSON traces with 0% sibling hex overlap and 3x PNG audits. Trigger: vector figures, tikz, figure audit."
---

# Programmatic Vector Figures & Visual Identity

Eliminate manual diagram transcription errors, print-shrunk typography, leaked internal tracker labels, and sibling-paper visual sameness across any scientific or engineering field. Pairs bidirectionally with `research-architecture-figures` in `personal-core` (`research-architecture-figures` owns conceptual/graphical-abstract layout and publisher AI-artwork policies; this skill owns deterministic JSON-driven vector generation and automated PDF/PNG auditing).

## Core Rules

1. **100% Programmatic Generation From Frozen Artifacts:**
   - Generate every architecture plate, circuit wire schematic (`quantikz2`/`yquant`/`TikZ`), tableau, clinical patient-journey chart, coupling graph, Gantt schedule, and data plot from frozen JSON/CSV traces via a reproducible Python generator (`python -B`, `MPLBACKEND=Agg`, `pdf.fonttype=42`).
   - Run built-in algebraic/numeric assertions inside the generator BEFORE emitting each `.pdf` (e.g., exact unitary/symplectic/Choi replay, row-sum conservation, or policy-mean vs. single-seed-max parity).
   - **Show Real Domain Structures Early:** Quantum/systems papers MUST show actual gate-level circuit wires or hardware topologies; clinical/ML papers MUST show concrete pipeline mechanics or anonymized case journeys—not generic empty flowchart boxes.
2. **Native 1:1 Print-Width Sizing & Venue Typography:**
   - Render directly at exact target print width (`17.40 cm` double-column / `8.40 cm` single-column, or venue exact width) with **`>= 7.0 pt` final print font floor** (avoid scaling down wide canvases that crush text to `4–5 pt`).
   - Emit titleless Matplotlib figures (LaTeX owns captions) with exact venue panel labels (`upper`: `(A)–(D)` for *Frontiers*/Nature uppercase; `lower`: `(a)–(d)` for IEEE/ACM/*Quantum*).
   - Clean all `.aux`, `.log`, and `.out` debris from `tikz_src/` immediately after compiling standalone TikZ PDFs.
3. **Zero-Tracker, Zero-Modality-Leak & 0% Sibling-Paper Palette Isolation:**
   - Never print internal campaign IDs (`H0..H4`, `EC-*`, `C04..C16`, `EXP-*`, `v2`), wrong hardware modalities (`"Silicon"` on superconducting chips), or promotional `!` inside figure PDFs or filenames.
   - For sibling papers in a shared lab/monorepo, enforce **0% hex overlap** (`--forbid-hex` **with** `--source-dir`, catching both `#RRGGBB` and TikZ `\definecolor{...}{HTML}{RRGGBB}`) and distinct geometric grammar (e.g., rounded editorial vs. sharp `0pt` Swiss-grid).
4. **Deterministic Audit & Mandatory 3x PNG Visual Inspection:**
   ```powershell
   $env:PYTHONDONTWRITEBYTECODE="1"
   python -B ${PLUGIN_ROOT}\scripts\audit_vector_figures.py manuscript\<bundle>\figures --png-dir <scratch>\fig_previews --scale 3.0 --forbid-tracker-jargon --min-font-pt 7.0 --check-panel-case lower --source-dir scripts --forbid-hex #HEX1 #HEX2 --forbid-text-regex "(?i)\bsilicon\b" --out qa\figure_audit.json
   ```
   *(Omit `--forbid-hex`/`--source-dir` only when no sibling palette blocklist applies; note `--forbid-hex` fails closed if `--source-dir` is missing or invalid.)*
   - Visually inspect **100%** of rendered 3x PNG previews via `read_file` for zero clipped labels, zero overlapping legends, exact math symbols, and crisp alignment.
5. **Deliver a Figure Caption & Walkthrough Sheet:**
   - Deliver to `foundry-manuscript-professor`: exact sequential filename, SHA-256, print width, a concise **18–32 word caption** (headline + terse panel key), and 3–4 visual walkthrough bullets explaining the panel reading order.

## References
- [references/visual-identity-checklist.md](./references/visual-identity-checklist.md) — Pre-render assertions, 1:1 print-width & font rules, sibling-paper palette isolation, embedded text-layer checks, and 3x PNG audit checklist
