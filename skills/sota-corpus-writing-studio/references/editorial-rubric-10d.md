# Ten-Dimension Senior-Professor Editorial Rubric (V2.0)

Used by `foundry-editorial-critic` to grade any Master Manuscript or venue submission before Gate 5/6 sign-off. Every dimension MUST score `>= 9.0 / 10` with `0` open P0/P1 defects to earn `EDITORIAL_PASS`. Calibrate strictly against an **external Q1 referee bar**—never inflate internal scores!

| # | Dimension | Hard Gate / Pass Standard |
| :---: | :--- | :--- |
| **1** | **Table Title Brevity & Hygiene** | All titles `6–14w` (cap `<= 16w`); `0` Franken-tables; `0` `\scriptsize`/`\resizebox`; clean `\footnotesize` footers; Table I is System Capability & Contract Matrix. |
| **2** | **Figure Caption Brevity & Panel Key** | All captions `18–35w` (cap `<= 38w`); crisp 1-sentence headline + venue-matched panel key (`(A)–(D)` or `(a)–(d)`). |
| **3** | **Figure/Table Prose Synergy** | Every figure, table, and algorithm has a dedicated adjacent walkthrough paragraph (`75–130w`) guiding the reader's eye. |
| **4** | **Float Placement, Page Flow & Typography** | Floats land on `delta in {0,+1}` of walkthrough; `0` cross-section spills; `0` sparse interior pages; `0` orphan headings (`\needspace`); float-free References; upright `\mathrm{}` in theorems; `\linenumbers` starts on `Abstract.`. |
| **5** | **Anti-Overwhelm Pacing & Localized Numeric Budget** | Global `<= 9.5 nums/100w`; **every paragraph** `<= 12.0 nums/100w` (aim `<= 11.5`) and `<= 180w` (aim `75–150w`); `0` marathon sentences (`> 50w`, aim `<= 45w`); `0` prose em-dashes (`—`/`---`/` - `). |
| **6** | **First-Reader Clarity, Intuition & Notation** | Intuition precedes math; `first_reader_auditor.py` PASS: every acronym/symbol expanded on first body use, every external tool cited on first body mention, `0` citations on internal control arms, `0` citations in Abstract (`<= 200w`), `0` leaked repo filenames. |
| **7** | **Empirical Venue Flow, Section Budgets & Display-Item Cap** | Pre-drafting `SOTA_CORPUS_WRITING_BLUEPRINT.md` verified against `>= 5–15` published target-venue PDFs: exact section order, per-section word/page budgets, and what-goes-where contract; Category A `Results` onset `50%–70%` (`1–5` main tables); Category B (Nature/*npj*) onboarded with Architecture/Model in `Results` Subsection 1 BEFORE empirical numbers (`~4,500–5,500w`, `4–7` main display items, `0–2` main tables, secondary tables in SI); `0` cold p. 2–3 raw benchmark dumps; `0` bolted-on `\appendix` dumps. |
| **8** | **Zero-Tracker, Zero-Defence & Tradeoff Honesty** | `0` hype words, `0` internal tracker/legacy/patent tokens (`H0..H9`, `EC-*`, `EXP-*`, `v2`, `qpu_jobs_submitted`), timeless title, candid physical/statistical phase boundaries, `0` first-person pronouns where required. |
| **9** | **Visual Craft & 1:1 Print-Scale Quality** | `100%` 3x PNG-verified figures at native print width (`>= 7.0 pt` floor); `0` clipped text, overlapping legends, or embedded tracker/modality leaks; `0%` sibling-paper hex overlap. |
| **10** | **VoR BibTeX, Self-Containedness & Porting Docs** | `bib_vor_and_venue_auditor.py` PASS (`0` placeholder DOIs, `100%` BibTeX utilization, `[numbers,sort]`, live-verified preprints); `0` broken `Table S-`/`Fig. S-` pointers; `0` venue self-branding leaks; crisp `README.md`. |

## Iterative Defect Protocol
- **Round 1:** Run `manuscript_readability_linter.py --strict`, `first_reader_auditor.py`, and `bib_vor_and_venue_auditor.py`; inspect `100%` of `.tex` lines AND `100%` of rendered page PNGs via `read_file`. Classify every defect as `P0` (layout spill, leaked tracker/filename, wrong venue structure, broken claim), `P1` (localized `> 12 nums/100w` spike, marathon sentence, cold-dropped acronym, missing walkthrough, uncited first-mention tool), or `P2` (minor table/punctuation polish).
- **Round 2+:** Re-read revised `.tex` and re-inspect ALL modified PNGs; confirm `0` open P0/P1 defects and `>= 9.0/10` on all 10 dimensions before issuing `EDITORIAL_PASS`.
