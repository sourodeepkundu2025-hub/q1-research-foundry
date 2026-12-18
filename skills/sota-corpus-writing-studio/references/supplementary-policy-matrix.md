# Multi-Domain Supplementary Material & Layout Matrix

Grounded in empirical venue audits (PMC JATS XML + publisher PDFs + official class guides). Always verify 15–20 recent articles in your exact subfield via `corpus_style_profiler.py` before locking layout.

## 1. Venue-Level Policy Matrix
| Target Venue / Family | Empirical Section & Page Norm | Separate SI PDF Needed? | Key Placement & Formatting Notes |
| :--- | :--- | :---: | :--- |
| **Master Edition (Venue-Neutral)** | Unconstrained (~18–24 airy 2-col pp), Category A Pre-Results | **No (`0` pp)** | Single self-contained source of truth; `0` `\appendix` dumps; port outward from here. |
| **Springer Nature *Scientific Reports*** (`sn-jnl`) | Flexible (`sn-jnl.cls` imposes no rigid layout); `~83%` of 2024–2026 subfield articles use Category A Pre-Results (median Results onset `~57%`) | **Optional lean (`<= 4–6` pp, `<= 15–20%`)** | Keep all core algorithms, proofs, related work, and centerpiece figures in Main Text; SI holds extended breakdown tables only; Abstract `<= 200w`, `0` cites. |
| ***npj* / *Nature Communications* / *Nature*** | `~4,500–5,500w` main text (flag `> 6,000w`), `4–7` main display items (`4–6` figs + **`0–2` main tables; corpus median `0–1`**); Category B (`Intro [8–15%] -> Results Subsec. 1 = Architecture/Model Onboarding [15–25%] -> Results Subsecs. 2+ = Empirical Findings [35–45%] -> Discussion [8–14%] -> Methods [20–35%]`) | **Yes (lean `4–8` pp SI PDF)** | Port from Master at submission time only; NEVER dump raw benchmark tables on p. 2–3 before Architecture/Model onboarding; move exhaustive parameter/taxonomy/ablation tables to `Supplementary Tables S1–Sk` + Source Data CSVs; Abstract `~150w` unreferenced. |
| ***Frontiers* Family** (`FrontiersinVancouver.cls`) | Original Research (~8,000–12,000w), `0` Intro `\subsection`s (`14/15` articles), uppercase `(A)–(D)` panels, rich `~2,000w` Discussion, Vancouver numbering | **Optional (Supplementary Material ZIP/PDF)** | Dual-bundle: Archival 2-col Master + unmodified upstream `FrontiersinVancouver.cls` with 100% text & figure SHA-256 parity. |
| **IEEE Journals (TQE, Access, TMI, TSE, TPAMI)** (`IEEEtran`) | Category A (`Results` starts `50%–70%` after Intro/Model/Theory/Design/Setup); flexible regular paper or **IEEE TCAD `<= 14p` incl. bio**; `1–5` compact main tables (corpus median `1–3`) | **No (`0` pp)** (TCAD: optional Xplore SI only if tight) | Inline core methods/summary tables/bios (offload exhaustive per-sweep grids to Archive/Appendix instead of `10–14` main tables); keep `10pt` floor; avoid font/margin hacks. |
| **ACM Journals & Conferences** (`acmart`: TQC, ASPLOS, ISCA, SIGCOMM) | Continuous 2-col or `acmsmall`, Category A | **No (`0` pp)** | CCS Concepts & Keywords; keep all core proofs/algorithms inline; `\clearpage` before References if floats drift. |
| ***Quantum* / *EPJ QT* / *IOP QST*** | Flexible full-length research paper, Category A | **No (`0` pp)** | Inline all proofs, algorithms, and summary tables; add required back-matter declarations & ORCID/Data Availability. |
| **ML Conferences (NeurIPS, ICML, ICLR)** | Strict 8–9p main body + unlimited Appendix / Checklist | **Integrated Appendix** | Core theorem statements, key ablations, and main tables in pages 1–9; full proofs and extended hyperparameters in structured Appendix. |
| **Elsevier Journals (MedIA, Neural Netw., JSS)** | Flexible research article, Category A; strict generative-AI artwork ban | **Optional e-Component** | Programmatic vector figures only; follow Highlights / Graphical Abstract rules (`research-architecture-figures`). |

## 2. Item-by-Item Placement Rule
| Content Class | Zero-SI Venues & Master | Lean-SI Venues (*Sci. Rep.* / *npj* / *Frontiers*) | Public Results-Only Archive (GitHub / Zenodo) |
| :--- | :--- | :--- | :--- |
| Core architecture, mechanism, headline empirical figures (top 6–8) | **Main Text** | **Main Text** | Generator scripts (if open) or vector outputs |
| Core proofs, Algorithm 1, fairness/ablation summary tables | **Main Text** | **Main Text** (extended derivations in lean SI if capped) | Pure-stdlib `reproduce_tables.py` |
| Extended per-instance/per-circuit breakdowns (30–200+ rows) | Summarized in Main; raw in Archive | **Lean SI** (compact) + Archive | **Canonical Home** (`CSV`/`JSON` + `SHA256SUMS.txt`) |
| Raw bitstring counts, calibration snapshots, full provenance logs | **Archive Only** | **Archive Only** (+ Source Data) | **Canonical Home** (`0` secrets, hashed job IDs) |
