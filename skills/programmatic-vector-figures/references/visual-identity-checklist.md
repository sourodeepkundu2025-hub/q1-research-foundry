# Programmatic Figure & Visual-Identity Checklist

## 1. Pre-Render Data, Algebra & Sizing Checks
- [ ] Every bar, point, error bar, gate count, edge weight, and callout loads live from frozen JSON/CSV artifacts (zero hardcoded hand-copied values).
- [ ] Built-in pre-render assertions pass before writing PDF (exact unitary/symplectic/Choi replay, conservation laws, or mean-vs.-max consistency).
- [ ] Figure canvas is generated natively at exact 1:1 print width (`17.40 cm` double-column / `8.40 cm` single-column or journal exact spec) with final rendered font size `>= 7.0 pt` (`--min-font-pt 7.0`).
- [ ] Matplotlib exports use `pdf.fonttype = 42` (embedded TrueType, crisp vector text) and omit redundant in-plot suptitles (captions live in LaTeX).
- [ ] Units, denominators, and uncertainty bars (95% workload-clustered CI, median +/- IQR, ideal finite-shot ceiling) match manuscript tables verbatim.

## 2. Zero-Leak Text Layer & Sibling-Paper Visual Isolation
- [ ] Zero secret tokens, local workstation paths, `TODO` markers, promotional hype (`!`, `flagship`, `dominance`), internal tracker IDs (`H0..H9`, `EC-*`, `C04..C16`, `EXP-*`, `v2`), legacy codenames, or wrong physical modalities (e.g., `"Silicon"` on superconducting hardware) appear in PDF text streams OR filenames (`--forbid-tracker-jargon`, `--forbid-text-regex`).
- [ ] Panel labels match exact target venue convention (`--check-panel-case upper` for `(A)–(D)` or `lower` for `(a)–(d)`).
- [ ] Illustrative conceptual diagrams vs. exact live hardware patches / anonymized patient cohorts are labeled unambiguously.
- [ ] When a lab/repo hosts sibling papers, assign disjoint color palettes (`0%` shared hex codes verified via `audit_vector_figures.py --forbid-hex ... --source-dir ...`, checking both `#RRGGBB` and TikZ `{HTML}{RRGGBB}`), distinct geometric grammar (e.g., editorial rounded vs. sharp `0pt` Swiss-grid), and distinct Fig. 1 composition.
- [ ] Ensure high readability under color-vision deficiency (CVD-safe contrast, distinct line styles/markers) and WCAG legibility.

## 3. Mandatory 3x PNG Visual Audit (via `read_file`)
- [ ] Inspect 100% of rendered `scale=3.0` PNGs via `read_file`.
- [ ] Zero overlapping axis tick labels, value annotations, arrows, or legend entries.
- [ ] Zero clipped text or markers at top/bottom/left/right bounding boxes.
- [ ] Every math symbol matches manuscript notation verbatim (`R_term`, `F_rem`, `Delta TVD`, etc.).
- [ ] Zero `.aux`, `.log`, `.out`, or `.pyc` debris left in `tikz_src/`, `scripts/`, or `figures/`.
