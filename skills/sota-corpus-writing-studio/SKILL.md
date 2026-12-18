---
name: sota-corpus-writing-studio
description: "Draft venue-neutral Master papers calibrated to empirical SOTA corpora with VoR BibTeX, first-reader checks, and 10D critique. Trigger: master manuscript, sota corpus, writing."
---

# SOTA-Corpus Senior-Professor Writing Studio

Produce ONE unhurried, venue-neutral two-column **Master Edition** calibrated empirically against real published papers before porting to any page-restricted venue. Works across any Q1 field (ML/AI, biomedical/clinical, quantum, systems, EDA, robotics, SE).

## 5-Step Empirical Writing Workflow

### Step 1: Empirical Venue Structure & Two-Tier SOTA Corpus Profile
Never trust generic template folklore (e.g., assuming a journal forces Results on Page 3). Coordinate upstream with `venue-and-paper-schema-miner` and `research-paper-form-extractor` in `personal-core`:
1. Audit **5–20 real published VoR articles** from the exact target journal & subfield (via open-access PMC JATS XML or publisher PDFs) to verify actual section order (`Category A: Pre-Results` vs. `Category B: Results-First`), per-section word-count & page-fraction budgets ("what belongs where"), median `results_onset_pct`, empirical main-body word count, separate **main Figure and main Table counts**, Intro subsection norms, and Discussion/Methods length.
2. Profile on-disk SOTA PDFs (`corpus/pdfs` + `.gitignore`d `corpus/user_supplied_pdfs`) to compute empirical targets:
   ```powershell
   python -B ${PLUGIN_ROOT}\scripts\corpus_style_profiler.py corpus\pdfs --limit 20 --strict-all --out reports\sota_corpus_profile.json
   ```
3. Lock the **Empirical Venue Structural Blueprint** in `reports/SOTA_CORPUS_WRITING_BLUEPRINT.md` BEFORE drafting:
   - **Category A (IEEE, ACM, PRX/PRA/PRR, EPJ QT, IOP QST, *Quantum*, *Frontiers*, *Elsevier*, Master):** `Introduction` (`8%–15%`) -> `Background / Related Work / System Model` (`15%–25%`) -> `Theory / Proposed Architecture / Methods` (`20%–30%`) -> `Experimental Setup` (`5%–10%`) -> **`Results / Evaluation` starts at `50%–70%` of body (NEVER p. 2–3!)** -> `Discussion / Conclusion` (`8%–15%`). Keep main tables compact (`1–5` summary tables; corpus median `1–3`; offload raw sweeps to Appendices/SI/Archive).
   - **Category B (Nature Portfolio: *npj QI*, *Nature*, *Nature Comm.*, *Comm. Phys.*):** Official house style places top-level `Results` after `Introduction` (`Methods` at the end), **BUT NEVER dump raw benchmark tables on p. 2–3!** Dedicate **`Results` Subsection 1** (and Subsection 2 for multi-layer systems) exclusively to **System Architecture, Model & Analytical Framework** (Fig. 1–2 + governing laws) BEFORE empirical benchmark subsections (`~35%–50%` onset); keep main body `~4,500–5,500w` (hard review flag `> 6,000w`) and **`4–7` main display items (`4–6` figs + `0–2` compact main tables; published *npj QI* median = `0–1` table)**, moving secondary tables to Supplementary Information.

### Step 2: Senior-Professor Readability, Zero-Tracker & First-Reader Laws
1. **Crisp Captions & Clean Tables:** Table titles `6–14w` (cap `<= 16w`) with `\footnotesize` footers; figure captions `18–35w` (cap `<= 38w`, 1-sentence headline + terse panel key); `0` `\scriptsize`/`\resizebox` Franken-tables. Table I is ALWAYS a System Capability & Contract Matrix (never a multi-page failed-prototype autopsy).
2. **Adjacent Walkthroughs & Localized Numeric Discipline:** Place a calm 75–130w walkthrough beside every figure, table, and algorithm. Enforce BOTH global (`<= 9.5 nums/100w`) AND per-paragraph (`<= 12.0 nums/100w`, `<= 180w` cap, aim `<= 150w`) density limits plus `<= 50w` sentences (aim `<= 45w`).
3. **Zero-Tracker, Zero-Legacy & Zero-Defence Archival Law:** Purge `100%` of internal trackers (`H0..H9`, `EC-*`, `C04..C16`, `EXP-*`, `KILL-*`, `NEG-*`, `BAN-*`, `Wave *`, `v1/v2`, `qpu_jobs_submitted`), prior patent/codename lineage, repo filenames (`*.json`, `*.py`, `src/...`), and defensive rebuttal phrasing across `.tex`, `.bib`, `README.md`, and figures. Present negative/boundary regimes authoritatively as physical or statistical phase boundaries.
4. **First-Reader & First-Mention Citation Rules:** Cite every named external tool on its **exact first body mention** (re-verify after section reorders); NEVER cite the paper's own internal control arms; keep `0` citations in the Abstract (`<= 200w`); expand every uppercase acronym and symbol on first body use.
5. **Typography, VoR BibTeX & Timeless Titles:** Use third-person voice where required (`--forbid-first-person`), `natbib [numbers,sort]` (never `sort&compress`), `100%` BibTeX utilization verified against page-1 PDF VoR headers (`bib_vor_and_venue_auditor.py`), upright `\mathrm{...}` inside theorems (not italic `\text{}`), `\linenumbers` after blank line so line 1 starts on `Abstract.`, `0` sparse interior pages (avoid gratuitous `\FloatBarrier`/`\clearpage`), and **Timeless Archival Titles** (no chip-generation qubit counts or hype).

### Step 3: Empirical Supplementary Policy & Anti-Goodharting Prose Hygiene
- Consult [references/supplementary-policy-matrix.md](./references/supplementary-policy-matrix.md): keep all core proofs, algorithms, related work, and centerpiece figures in Main Text (`0p` SI for Master/most journals; lean `<= 15–20%` SI only when required by Nature Portfolio / *Sci. Rep.* / *npj*).
- **Turnitin / Prose Humanization Handoff (`academic-prose-humanizer`):** NEVER rewrite clean unflagged (WHITE) sentences! Lock WHITE sentences with `prose_clean_lock.py lock` first, ban staccato sentence crushing (`~24w` natural academic prose reuses canonical terms instead of synonym-cycling) and prose em-dashes (`—`/`---`/` - `), and ALWAYS run `prose_clean_lock.py verify --forbid-em-dash` afterward to catch number/sign/negation/citation corruptions.

### Step 4: Deterministic Readability, First-Reader, VoR BibTeX & Clean-Room Gates
```powershell
$env:PYTHONDONTWRITEBYTECODE="1"
python -B ${PLUGIN_ROOT}\scripts\manuscript_readability_linter.py manuscript\master\master.tex --venue-neutral --forbid-first-person --forbid-tracker-jargon --forbid-em-dash --max-para-nums-per-100w 12.0 --max-para-words 180 --abstract-max-words 200 --bib manuscript\master\references.bib --extra-files manuscript\master\README.md --strict --out qa\readability_lint.json
python -B ${PLUGIN_ROOT}\scripts\first_reader_auditor.py manuscript\master\master.tex --external-tools ToolA ToolB --internal-arms ControlArm --abstract-max-words 200 --out qa\first_reader_audit.json
python -B ${PLUGIN_ROOT}\scripts\bib_vor_and_venue_auditor.py manuscript\master\references.bib --tex manuscript\master\master.tex --corpus-dir corpus\pdfs --out qa\bib_vor_audit.json
python -B ${PLUGIN_ROOT}\scripts\cleanroom_latex_auditor.py manuscript\master\master.tex --copy-pdf --png-dir <scratch>\master_pages --out qa\cleanroom_audit.json
```

### Step 5: 2-Round 10D Senior-Professor Critique -> Gate 5 & Cold Gate 6
Hand the compiled PDF + `.tex` to `foundry-editorial-critic` using [references/editorial-rubric-10d.md](./references/editorial-rubric-10d.md) until ALL 10 dimensions reach `>= 9.0/10` (`0` open defects), then route to `blind-gate5-manuscript-auditor` and `cold-adversarial-referee-gate`.

## References
- [references/editorial-rubric-10d.md](./references/editorial-rubric-10d.md) — 10-dimension senior-professor rubric (including zero-tracker, localized density, first-reader clarity, and VoR BibTeX checks)
- [references/supplementary-policy-matrix.md](./references/supplementary-policy-matrix.md) — Cross-domain Main Text vs. Lean SI vs. Archive matrix across Nature, Frontiers, IEEE, ACM, ML, and physics venues
