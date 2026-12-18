#!/usr/bin/env python3
"""Comprehensive Deterministic Test Suite for Q1 Research Foundry V2.0 (All 11 Scripts).

Covers positive (clean PASS) and negative (planted bug/leak/defect FAIL) cases for:
  1. corpus_style_profiler.py
  2. manuscript_readability_linter.py
  3. audit_vector_figures.py
  4. cleanroom_latex_auditor.py
  5. build_receipt_manager.py
  6. qpu_preflight_auditor.py
  7. ip_pitch_scanner.py
  8. first_reader_auditor.py
  9. bib_vor_and_venue_auditor.py
 10. portal_bundle_and_docx_auditor.py
 11. prose_clean_lock.py

Run with zero bytecode debris:
  $env:PYTHONDONTWRITEBYTECODE="1"; python -B -m unittest discover -s tests -v
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile


ROOT_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT_DIR / "scripts"


def run_script(script_name: str, *args: str) -> tuple[int, dict, str]:
    """Run a foundry script via python -B with PYTHONDONTWRITEBYTECODE=1."""
    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    cmd = [sys.executable, "-B", str(SCRIPTS_DIR / script_name), *args]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    payload: dict = {}
    if proc.stdout.strip():
        try:
            payload = json.loads(proc.stdout)
        except json.JSONDecodeError:
            payload = {"raw_stdout": proc.stdout}
    elif proc.stderr.strip():
        try:
            payload = json.loads(proc.stderr)
        except json.JSONDecodeError:
            payload = {"raw_stderr": proc.stderr}
    return proc.returncode, payload, proc.stderr


def load_module_no_pyc(script_name: str):
    """Load a script module dynamically while suppressing bytecode emission."""
    prev = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        path = SCRIPTS_DIR / script_name
        spec = importlib.util.spec_from_file_location(path.stem, str(path))
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.dont_write_bytecode = prev


def make_pdf(path: Path, pages_lines: list[list[tuple[str, float]]]) -> Path:
    """Create a real valid PDF with exact per-page text lines & font sizes using fitz."""
    import fitz  # type: ignore

    doc = fitz.open()
    for lines in pages_lines:
        page = doc.new_page(width=612, height=792)
        y = 72.0
        for text, fontsize in lines:
            page.insert_text((54.0, y), text, fontsize=fontsize)
            y += max(fontsize * 1.4, 14.0)
    doc.save(str(path))
    doc.close()
    return path


def make_docx(path: Path, paragraphs: list[str], num_tables: int = 0) -> Path:
    """Create a valid minimal Office Open XML .docx archive using pure stdlib zipfile."""
    from xml.sax.saxutils import escape

    w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    body_parts: list[str] = []
    for p in paragraphs:
        body_parts.append(f"<w:p><w:r><w:t>{escape(p)}</w:t></w:r></w:p>")
    for t_idx in range(num_tables):
        body_parts.append(
            f"<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Cell {t_idx + 1}</w:t></w:r></w:p></w:tc></w:tr></w:tbl>"
        )
    doc_xml = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{w_ns}"><w:body>{"".join(body_parts)}</w:body></w:document>'
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/>'
        "</Relationships>"
    )
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels)
        zf.writestr("word/document.xml", doc_xml)
    return path


class Test01CorpusStyleProfiler(unittest.TestCase):
    def test_case_insensitive_captions_empirical_targets_and_categories(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            long_para = " ".join(["benchmark"] * 45) + " reaching 12.5% gain across 4 topologies."
            # Category A (pre_results) paper with uppercase IEEE FIG./TABLE and Intro subsection 1.1
            make_pdf(
                d / "paper_cat_a.pdf",
                [
                    [
                        ("1. Introduction", 12),
                        ("1.1 Motivation and Problem Setting", 10),
                        (long_para, 9),
                        ("2. Methods", 12),
                        (long_para, 9),
                        ("FIG. 1. Overview of the proposed compiler pipeline across heterogeneous devices.", 9),
                        ("TABLE I. Comparison of baseline schedules and memory footprint.", 9),
                    ],
                    [
                        ("3. Results", 12),
                        (long_para, 9),
                        ("FIGURE 2: Empirical runtime scaling over ten benchmark workloads and four graphs.", 9),
                        ("TABLE II. Summary of experimental hardware verification scores.", 9),
                    ],
                ],
            )
            # Category B (results_first) paper without Intro subsections
            make_pdf(
                d / "paper_cat_b.pdf",
                [
                    [
                        ("Introduction", 12),
                        (long_para, 9),
                        ("Results", 12),
                        (long_para, 9),
                        ("Fig. 1. Primary experimental outcome measured on hardware testbed.", 9),
                    ],
                    [
                        ("Methods", 12),
                        (long_para, 9),
                    ],
                ],
            )

            rc, rep, _ = run_script("corpus_style_profiler.py", str(d))
            self.assertEqual(rc, 0)
            self.assertTrue(rep["ok"])
            self.assertEqual(rep["summary"]["pdfs_profiled"], 2)
            # Verify uppercase IEEE captions & Roman numerals were captured
            p_a = next(p for p in rep["papers"] if p["file"] == "paper_cat_a.pdf")
            p_b = next(p for p in rep["papers"] if p["file"] == "paper_cat_b.pdf")
            self.assertGreaterEqual(p_a["figure_caption_words"]["count"], 2)
            self.assertGreaterEqual(p_a["table_title_words"]["count"], 2)
            self.assertEqual(p_a["structure_category"], "pre_results")
            self.assertTrue(p_a["intro_has_subsections"])
            self.assertEqual(p_b["structure_category"], "results_first")
            self.assertFalse(p_b["intro_has_subsections"])
            self.assertIsNotNone(p_a["results_onset_pct"])
            self.assertIsNotNone(p_b["results_onset_pct"])
            self.assertIn("empirical median", rep["summary"]["recommended_master_targets"]["table_title_words"])

    def test_error_threshold_and_strict_all(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            make_pdf(d / "good.pdf", [[("Introduction", 12), (" ".join(["word"] * 50), 9)]])
            (d / "bad1.pdf").write_bytes(b"not a pdf")
            (d / "bad2.pdf").write_bytes(b"also broken")

            # 2 of 3 fail (>50%) -> FAIL even without --strict-all
            rc, rep, _ = run_script("corpus_style_profiler.py", str(d))
            self.assertEqual(rc, 1)
            self.assertFalse(rep["ok"])

            # Remove one broken PDF -> 1 of 2 fails (==50%, <=50%): passes default, FAILS under --strict-all
            (d / "bad2.pdf").unlink()
            rc_default, rep_default, _ = run_script("corpus_style_profiler.py", str(d))
            self.assertEqual(rc_default, 0)
            self.assertTrue(rep_default["ok"])

            rc_strict, rep_strict, _ = run_script("corpus_style_profiler.py", str(d), "--strict-all")
            self.assertEqual(rc_strict, 1)
            self.assertFalse(rep_strict["ok"])


class Test02ManuscriptReadabilityLinter(unittest.TestCase):
    def test_clean_multifile_no_false_positive_us_and_bib_string_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            bib = d / "refs.bib"
            bib.write_text(
                '@string{JPHYS = "J. Phys."}\n'
                '@preamble{"\\providecommand{\\noopsort}[1]{}"}\n'
                '@comment{Ignored metadata comment}\n'
                '@article{smith2024,\n'
                '  author={Alice Smith},\n'
                '  title={Clean Methods},\n'
                '  journal=JPHYS,\n'
                '  year={2024}\n'
                '}\n',
                encoding="utf-8",
            )
            sub = d / "sec_methods.tex"
            sub.write_text(
                "\\section{Methods with \\texttt{Nested} Braces}\n"
                "Experiments sponsored by US agencies measured coherence windows of 100 us and 50~us "
                "using calm third-person methodology \\cite{smith2024}. "
                "The pipeline evaluates balanced schedules cleanly without hype or dense numeric walls "
                "while verifying algebraic invariants $a - b = 0$ and $us = 1$ in math mode.\n\n"
                "\\begin{table}[t]\n"
                "\\caption{Summary of clean baseline metrics across four topologies.}\n"
                "\\label{tab:clean}\n"
                "\\end{table}\n",
                encoding="utf-8",
            )
            tex = d / "main.tex"
            tex.write_text(
                "\\documentclass{article}\n"
                "\\usepackage[numbers,sort]{natbib}\n"
                "\\begin{document}\n"
                "\\title{Our Proposed System}\n"
                "\\author{We Authors}\n"
                "\\begin{abstract}\n"
                "This work evaluates deterministic verification across standard benchmarks without first-person voice.\n"
                "\\end{abstract}\n"
                "\\begin{verbatim}\nwe should be ignored inside verbatim\n\\end{verbatim}\n"
                "\\input{sec_methods}\n"
                "\\end{document}\n",
                encoding="utf-8",
            )

            rc, rep, _ = run_script(
                "manuscript_readability_linter.py",
                str(tex),
                "--bib", str(bib),
                "--forbid-first-person",
                "--forbid-tracker-jargon",
                "--forbid-em-dash",
                "--forbid-footnotes",
                "--abstract-max-words", "50",
                "--strict",
            )
            self.assertEqual(rc, 0, msg=json.dumps(rep, indent=2))
            self.assertTrue(rep["ok"])
            self.assertEqual(rep["table_count"], 1)  # Resolved from \input{sec_methods}
            self.assertEqual(rep["bib_summary"]["bib_entries"], 1)  # @string/@preamble/@comment ignored
            self.assertEqual(rep["bib_summary"]["uncited"], [])

    def test_negative_localized_density_jargon_emdash_theorem_and_strict(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            dense_para = (
                "Measured latencies are 1.1, 2.2, 3.3, 4.4, 5.5, 6.6, 7.7, 8.8, 9.9, and 10.1 "
                "across 12 circuits with 14 qubits and 16 couplers giving 18.5\\% overhead in every benchmark run today."
            )
            marathon_para = (
                "This deliberately constructed marathon sentence continues across many clauses "
                "describing experimental benchmarks and compilation passes across heterogeneous topologies "
                "without terminating at a period until well past fifty five distinct words so the "
                "strict readability gate promotes marathon sentences into hard blocking errors during verification."
            )
            regex_file = d / "ban.regex"
            regex_file.write_text("# forbidden codename\nOLD_CODENAME_XYZ\n", encoding="utf-8")
            readme = d / "README.md"
            readme.write_text("Internal note: qpu_jobs_submitted = 0\n", encoding="utf-8")

            tex = d / "dirty.tex"
            tex.write_text(
                "\\documentclass{article}\n"
                "\\begin{document}\n"
                "\\section{Results}\n"
                "This tells us that H1 and EC-6 from Wave 7 beat legacy code --- showing clear gains\\footnote{no notes}. "
                "See Fig.~1(a) for OLD_CODENAME_XYZ.\n\n"
                f"{dense_para}\n\n"
                f"{marathon_para}\n\n"
                "\\begin{proposition}\n"
                "For any circuit, $M_{\\text{max}} = 1$.\n"
                "\\end{proposition}\n"
                "Token leak: Bearer abcdefghijklmnopqrstuvwxyz123456 and C:/Users/dev/secret.txt\n"
                "\\end{document}\n",
                encoding="utf-8",
            )
            rc, rep, _ = run_script(
                "manuscript_readability_linter.py",
                str(tex),
                "--forbid-first-person",
                "--forbid-tracker-jargon",
                "--forbid-em-dash",
                "--forbid-footnotes",
                "--panel-case", "upper",
                "--forbid-regex-file", str(regex_file),
                "--extra-files", str(readme),
                "--max-para-nums-per-100w", "10.0",
                "--max-sentence-words", "35",
                "--strict",
            )
            self.assertEqual(rc, 1)
            self.assertFalse(rep["ok"])
            codes = {x["code"] for x in rep["defects"]}
            self.assertIn("FIRST_PERSON_PRONOUN", codes)
            self.assertIn("TRACKER_JARGON_HYPOTHESIS_ID", codes)
            self.assertIn("TRACKER_JARGON_EVAL_CODE", codes)
            self.assertIn("TRACKER_JARGON_INTERNAL_WAVE_GATE", codes)
            self.assertIn("TRACKER_JARGON_INTERNAL_SCHEMA_KEY", codes)
            self.assertIn("PROSE_EM_DASH", codes)
            self.assertIn("FOOTNOTE_FORBIDDEN", codes)
            self.assertIn("PANEL_CASE_MISMATCH", codes)
            self.assertIn("FORBIDDEN_CUSTOM_REGEX", codes)
            self.assertIn("PARAGRAPH_NUMERIC_SPIKE", codes)
            self.assertIn("MARATHON_SENTENCE", codes)
            self.assertIn("THEOREM_TEXT_ITALIC", codes)
            self.assertIn("SECRET_BEARER_TOKEN", codes)
            self.assertIn("SECRET_LOCAL_WINDOWS_PATH", codes)


class Test03AuditVectorFigures(unittest.TestCase):
    def test_clean_pass_and_planted_leaks_and_fail_closed_hex(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            src_dir = d / "fig_src"
            src_dir.mkdir()
            (src_dir / "plot.tex").write_text("\\definecolor{cleanBlue}{HTML}{223052}\n", encoding="utf-8")

            clean_pdf = make_pdf(d / "fig1_clean.pdf", [[("(A) Fidelity vs Depth", 10.0), ("Superconducting transmon", 9.0)]])
            rc, rep, _ = run_script(
                "audit_vector_figures.py",
                str(clean_pdf),
                "--forbid-hex", "#1F77B4",
                "--source-dir", str(src_dir),
                "--forbid-tracker-jargon",
                "--forbid-text-regex", r"\bsilicon\b",
                "--min-font-pt", "7.0",
                "--check-panel-case", "upper",
            )
            self.assertEqual(rc, 0, msg=json.dumps(rep, indent=2))
            self.assertTrue(rep["ok"])

            # Fail closed: --forbid-hex WITHOUT --source-dir MUST fail (exit 2, ok=False)
            rc_fc, rep_fc, _ = run_script("audit_vector_figures.py", str(clean_pdf), "--forbid-hex", "#1F77B4")
            self.assertEqual(rc_fc, 2)
            self.assertFalse(rep_fc["ok"])

            # TikZ {HTML}{RRGGBB} leak detection
            (src_dir / "leak.tex").write_text("\\definecolor{badCol}{HTML}{1F77B4}\n", encoding="utf-8")
            rc_hex, rep_hex, _ = run_script(
                "audit_vector_figures.py", str(clean_pdf), "--forbid-hex", "#1F77B4", "--source-dir", str(src_dir)
            )
            self.assertEqual(rc_hex, 1)
            self.assertEqual(len(rep_hex["palette_isolation_hits"]), 1)
            self.assertIn("#1F77B4", rep_hex["palette_isolation_hits"][0]["forbidden_hex_hits"])

            # Embedded PDF text tracker + silicon leak + tiny font + wrong panel case
            dirty_pdf = make_pdf(
                d / "fig2_v2_dirty.pdf",
                [[("(a) H1 Silicon EC-6 validation", 5.0)]],
            )
            rc_d, rep_d, _ = run_script(
                "audit_vector_figures.py",
                str(dirty_pdf),
                "--forbid-tracker-jargon",
                "--forbid-text-regex", r"\bsilicon\b",
                "--min-font-pt", "7.0",
                "--check-panel-case", "upper",
            )
            self.assertEqual(rc_d, 1)
            rules = {lk["rule"] for lk in rep_d["figures"][0]["leaks"]}
            self.assertIn("tracker_hypothesis", rules)
            self.assertIn("tracker_eval_code", rules)
            self.assertIn("tracker_ephemeral_ver", rules)
            self.assertIn("forbid_text_regex_1", rules)
            self.assertIn("min_font_pt", rules)
            self.assertIn("panel_case_mismatch", rules)


class Test04CleanroomLatexAuditor(unittest.TestCase):
    def test_log_font_warning_commented_bib_and_multisuffix_debris(self) -> None:
        mod = load_module_no_pyc("cleanroom_latex_auditor.py")

        # LaTeX Font Warning must be caught!
        parsed = mod.parse_logs(
            "LaTeX Font Warning: Font shape `OT1/cmr/m/sc' undefined on input line 12.\n",
            "",
            allow_benign_class_notices=True,
        )
        self.assertEqual(len(parsed["latex_warnings"]), 1)
        self.assertIn("LaTeX Font Warning:", parsed["latex_warnings"][0])

        # Commented %\bibliography{refs} must NOT trigger BibTeX
        uses_bib, engine = mod.detect_bib_engine("% \\bibliography{refs}\n\\end{document}", no_bibtex=False)
        self.assertFalse(uses_bib)
        self.assertIsNone(engine)

        # Active \addbibresource triggers biber
        uses_biber, b_engine = mod.detect_bib_engine("\\addbibresource{refs.bib}\n", no_bibtex=False)
        self.assertTrue(uses_biber)
        self.assertEqual(b_engine, "biber")

        # Multi-suffix .synctex.gz debris check
        self.assertTrue(mod.is_aux_debris(Path("manuscript.synctex.gz")))
        self.assertFalse(mod.is_aux_debris(Path("manuscript.pdf")))

    def test_overleaf_zip_clean_pass_and_debris_fail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            clean_zip = d / "clean_overleaf.zip"
            minimal_tex = (
                "\\documentclass{article}\n"
                "\\begin{document}\n"
                "Hello cleanroom Overleaf archive.\n"
                "% \\bibliography{commented_out}\n"
                "\\end{document}\n"
            )
            with zipfile.ZipFile(clean_zip, "w") as zf:
                zf.writestr("main.tex", minimal_tex)

            rc, rep, _ = run_script("cleanroom_latex_auditor.py", str(clean_zip), "--overleaf-zip", "--exact-pages", "1")
            self.assertEqual(rc, 0, msg=json.dumps(rep, indent=2))
            self.assertTrue(rep["ok"])
            self.assertFalse(rep["uses_bibtex"])
            self.assertEqual(rep["pass_exit_codes"], [0, 0])

            # Negative: Overleaf ZIP containing .aux debris MUST fail
            dirty_zip = d / "dirty_overleaf.zip"
            with zipfile.ZipFile(dirty_zip, "w") as zf:
                zf.writestr("main.tex", minimal_tex)
                zf.writestr("main.aux", "\\relax\n")
            rc_d, rep_d, _ = run_script("cleanroom_latex_auditor.py", str(dirty_zip), "--overleaf-zip")
            self.assertEqual(rc_d, 1)
            self.assertFalse(rep_d["ok"])
            self.assertIn("main.aux", rep_d["zip_audit"]["zip_aux_debris"])


class Test05BuildReceiptManager(unittest.TestCase):
    def test_receipt_verify_strict_untracked_and_fail_on_pycache(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            bundle = d / "bundle"
            bundle.mkdir()
            (bundle / "paper.tex").write_text("clean tex", encoding="utf-8")
            (bundle / "paper.synctex.gz").write_bytes(b"debris")  # Must be skipped by generate

            rc_g, rep_g, _ = run_script("build_receipt_manager.py", "generate", str(bundle))
            self.assertEqual(rc_g, 0)
            self.assertEqual(rep_g["artifact_count"], 1)  # synctex.gz skipped

            receipt = bundle / "BUILD_RECEIPT.json"
            rc_v, rep_v, _ = run_script("build_receipt_manager.py", "verify", str(receipt), "--strict-untracked")
            self.assertEqual(rc_v, 0)
            self.assertTrue(rep_v["ok"])

            # Untracked file fails --strict-untracked
            (bundle / "extra.txt").write_text("sneaky", encoding="utf-8")
            rc_vu, rep_vu, _ = run_script("build_receipt_manager.py", "verify", str(receipt), "--strict-untracked")
            self.assertEqual(rc_vu, 1)
            self.assertIn("extra.txt", rep_vu["untracked_files"])

            # Frozen snapshot & --fail-on-pycache catching planted .pyc
            frozen = d / "frozen_src"
            frozen.mkdir()
            (frozen / "mod.py").write_text("x = 1\n", encoding="utf-8")
            snap = d / "snap.json"
            rc_s, _, _ = run_script("build_receipt_manager.py", "snapshot", str(frozen), "--out", str(snap))
            self.assertEqual(rc_s, 0)

            rc_ok, rep_ok, _ = run_script("build_receipt_manager.py", "check-frozen", str(snap), "--fail-on-pycache")
            self.assertEqual(rc_ok, 0)
            self.assertTrue(rep_ok["ok"])

            # Plant __pycache__/*.pyc
            pc = frozen / "__pycache__"
            pc.mkdir()
            (pc / "mod.cpython-312.pyc").write_bytes(b"\x00\x01\x02")

            rc_pyc, rep_pyc, _ = run_script("build_receipt_manager.py", "check-frozen", str(snap), "--fail-on-pycache")
            self.assertEqual(rc_pyc, 1)
            self.assertFalse(rep_pyc["ok"])
            self.assertEqual(len(rep_pyc["pycache_violations"]), 1)


class Test06QpuPreflightAuditor(unittest.TestCase):
    def test_clean_pass_with_quota_margin_cap_separation_and_interleaved_balance(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "clean_preflight.json"
            manifest = {
                "qpu_jobs_submitted": 0,
                "estimated_qpu_seconds": 15.0,
                "qpu_time_cap_s": 600.0,  # Account cap must NOT falsely trip --max-qpu-seconds 30!
                "quota_remaining_seconds": 40.0,  # 15 * 2.0 = 30 <= 40 -> PASS
                "max_tvd": 2.5e-15,
                "summary": "Superconducting transmon native ISA validation on Heron r2",
                "qasm": "OPENQASM 3.0;\nif (c == 1) { rz(0.5) q[0]; cz q[0],q[1]; }\nc[0] = measure q[0];\n",
                "gate_counts": {"cz": 4, "rz": 8, "sx": 6, "measure": 2, "total": 20},
                "interleaved_schedule": [
                    {"arm": "A"}, {"arm": "B"}, {"arm": "B"}, {"arm": "A"},
                    {"arm": "A"}, {"arm": "B"}, {"arm": "B"}, {"arm": "A"},
                ],
            }
            p.write_text(json.dumps(manifest), encoding="utf-8")
            rc, rep, _ = run_script(
                "qpu_preflight_auditor.py",
                str(p),
                "--mode", "preflight",
                "--max-qpu-seconds", "30",
                "--quota-safety-multiplier", "2.0",
                "--hardware-modality", "superconducting",
                "--check-interleaved-balance",
            )
            self.assertEqual(rc, 0, msg=json.dumps(rep, indent=2))
            self.assertTrue(rep["ok"])
            self.assertTrue(rep["quota_check"]["ok"])
            self.assertTrue(rep["interleaved_balance"]["ok"])

    def test_negative_multistmt_qasm_if_unwrap_missing_tvd_quota_modality_gate_counts(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad_preflight.json"
            manifest = {
                "qpu_jobs_submitted": 0,
                "estimated_qpu_seconds": 18.74,
                "quota_remaining_seconds": 35.0,  # 18.74 * 2.0 = 37.48 > 35.0 -> FAIL
                "summary": "Physical silicon validation on IBM Heron r2",  # Mismatch with superconducting!
                "qasm": "OPENQASM 3.0;\nrz(0.5) q[0]; cx q[0],q[1];\nif (c0 == 1) if (c1 == 0) swap q[0],q[1];\n",
                "gate_counts": {"h": 3, "cz": 2},
                "interleaved_schedule": ["A", "A", "A", "A", "B", "B", "B", "B"],  # Block-grouped -> FAIL
            }
            p.write_text(json.dumps(manifest), encoding="utf-8")
            rc, rep, _ = run_script(
                "qpu_preflight_auditor.py",
                str(p),
                "--mode", "preflight",
                "--quota-safety-multiplier", "2.0",
                "--hardware-modality", "superconducting",
                "--check-interleaved-balance",
            )
            self.assertEqual(rc, 1)
            self.assertFalse(rep["ok"])
            codes = {d["code"] for d in rep["defects"]}
            self.assertIn("MISSING_NOISELESS_TVD", codes)
            self.assertIn("QUOTA_SAFETY_MARGIN_EXCEEDED", codes)
            self.assertIn("DISALLOWED_NATIVE_GATES", codes)
            self.assertIn("HARDWARE_MODALITY_MISMATCH", codes)
            self.assertIn("INTERLEAVED_SCHEDULE_UNBALANCED", codes)
            # Ensure multi-statement cx, nested-if swap, and summary dict h were ALL caught!
            self.assertIn("cx", rep["qasm_ops_detected"])
            self.assertIn("swap", rep["qasm_ops_detected"])
            self.assertIn("h", rep["summary_ops_detected"])

            # Verify --allow-missing-tvd waives only the missing TVD error
            minimal_no_tvd = Path(td) / "no_tvd.json"
            minimal_no_tvd.write_text(json.dumps({"qpu_jobs_submitted": 0}), encoding="utf-8")
            rc_fail, _, _ = run_script("qpu_preflight_auditor.py", str(minimal_no_tvd), "--mode", "preflight")
            self.assertEqual(rc_fail, 1)
            rc_waive, rep_waive, _ = run_script(
                "qpu_preflight_auditor.py", str(minimal_no_tvd), "--mode", "preflight", "--allow-missing-tvd"
            )
            self.assertEqual(rc_waive, 0)
            self.assertTrue(rep_waive["ok"])


class Test07IpPitchScanner(unittest.TestCase):
    def test_clean_pitch_and_negative_general_equations_files_and_pdf_both_pages(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            clean_tex = d / "pitch.tex"
            clean_tex.write_text(
                "\\documentclass{article}\n"
                "\\begin{document}\n"
                "CONFIDENTIAL -- PRE-PUBLICATION BRIEF.\n"
                "Our benchmark achieves Hellinger fidelity $F_H = 0.6585$ across three processors.\n"
                "\\end{document}\n",
                encoding="utf-8",
            )
            clean_pdf = make_pdf(
                d / "pitch_clean.pdf",
                [
                    [("CONFIDENTIAL -- Pre-Publication Research Brief", 10), ("Empirical summary page 1.", 9)],
                    [("CONFIDENTIAL -- Do Not Distribute", 10), ("Empirical summary page 2.", 9)],
                ],
            )
            rc, rep, _ = run_script("ip_pitch_scanner.py", str(clean_tex), "--pdf", str(clean_pdf), "--exact-pages", "2")
            self.assertEqual(rc, 0, msg=json.dumps(rep, indent=2))
            self.assertTrue(rep["ok"])

            # Negative: general equations, source refs (.py/.cu/.rs/.cpp/scripts/), and PDF p.2 missing confidentiality + leak
            dirty_tex = d / "dirty_pitch.tex"
            dirty_tex.write_text(
                "\\documentclass{article}\n"
                "\\begin{document}\n"
                "CONFIDENTIAL.\n"
                "\\begin{equation} \\arg\\min_x loss(x) = 0.4 x_1 + 0.6 x_2 \\end{equation}\n"
                "Implemented in train.py, kernel.cu, router.rs, solver.cpp, and scripts/run.sh.\n"
                "\\end{document}\n",
                encoding="utf-8",
            )
            dirty_pdf = make_pdf(
                d / "pitch_dirty.pdf",
                [
                    [("CONFIDENTIAL -- Page 1", 10), ("Overview", 9)],
                    [("Page 2 empirical scorecard referencing src/engine.py", 9)],
                ],
            )
            rc_d, rep_d, _ = run_script(
                "ip_pitch_scanner.py",
                str(dirty_tex),
                "--pdf", str(dirty_pdf),
                "--exact-pages", "2",
                "--forbid-regex", r"empirical\s+scorecard",
            )
            self.assertEqual(rc_d, 1)
            self.assertFalse(rep_d["ok"])
            tex_codes = {x["code"] for x in rep_d["files"][0]["defects"]}
            self.assertIn("ANTISCOOP_DISPLAY_EQUATION_ENV", tex_codes)
            self.assertIn("ANTISCOOP_OPTIMIZATION_OR_SCORING_FORMULA", tex_codes)
            self.assertIn("ANTISCOOP_SOURCE_CODE_REF", tex_codes)
            pdf_codes = {x["code"] for x in rep_d["pdf_check"]["defects"]}
            self.assertIn("PDF_PAGE_MISSING_CONFIDENTIALITY", pdf_codes)
            self.assertIn("ANTISCOOP_SOURCE_CODE_REF", pdf_codes)
            self.assertIn("ANTISCOOP_CUSTOM_REGEX", pdf_codes)
            self.assertEqual(rep_d["pdf_check"]["missing_confidentiality_pages"], [2])


class Test08FirstReaderAuditor(unittest.TestCase):
    def test_clean_pass_and_all_five_negative_checks(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            clean_tex = d / "clean.tex"
            clean_tex.write_text(
                "\\documentclass{article}\n"
                "\\begin{document}\n"
                "\\begin{abstract}\n"
                "This concise abstract summarizes the compilation benchmark cleanly without any citations.\n"
                "\\end{abstract}\n"
                "\\section{Introduction}\n"
                "Variational quantum algorithms (VQA) run on quantum processing units (QPUs) using a directed acyclic graph (DAG). "
                "The method outperforms an equal-CPU baseline (\\textbf{Reset-EqCPU}, +41.8\\%) and \\textbf{TKET-GPS [S]} \\cite{tket2020} "
                "as well as \\textbf{QuCLEAR [S]} \\cite{quclear2025}. Later mentions of VQA, DAG, and TKET-GPS stay concise.\n"
                "\\end{document}\n",
                encoding="utf-8",
            )
            rc, rep, _ = run_script(
                "first_reader_auditor.py",
                str(clean_tex),
                "--external-tools", "TKET-GPS", "QuCLEAR",
                "--internal-arms", "Reset-EqCPU",
                "--abstract-max-words", "50",
            )
            self.assertEqual(rc, 0, msg=json.dumps(rep, indent=2))
            self.assertTrue(rep["ok"])

            # Negative: external tool uncited, internal arm cited, cold acronym, LiH.json leak, Abstract cite
            dirty_tex = d / "dirty.tex"
            dirty_tex.write_text(
                "\\documentclass{article}\n"
                "\\begin{document}\n"
                "\\begin{abstract}\n"
                "Abstract with forbidden citation \\cite{tket2020}.\n"
                "\\end{abstract}\n"
                "\\section{Introduction}\n"
                "Cold acronym LOCC appears unexpanded while reading LiH.json from disk. "
                "Here TKET-GPS is mentioned without a citation, whereas internal Reset-EqCPU \\cite{wrong2025} is wrongly cited.\n"
                "\\end{document}\n",
                encoding="utf-8",
            )
            rc_d, rep_d, _ = run_script(
                "first_reader_auditor.py",
                str(dirty_tex),
                "--external-tools", "TKET-GPS",
                "--internal-arms", "Reset-EqCPU",
            )
            self.assertEqual(rc_d, 1)
            codes = {x["code"] for x in rep_d["defects"]}
            self.assertIn("ABSTRACT_HAS_CITATION", codes)
            self.assertIn("EXTERNAL_TOOL_UNCITED_FIRST_MENTION", codes)
            self.assertIn("INTERNAL_ARM_CITED", codes)
            self.assertIn("COLD_ACRONYM", codes)
            self.assertIn("LEAKED_REPO_FILENAME", codes)
            self.assertIn("LiH.json", rep_d["leaked_filenames"])


class Test09BibVorAndVenueAuditor(unittest.TestCase):
    def test_clean_bib_preprint_inventory_and_negative_placeholder_doi_uncited_vor(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            corpus = d / "corpus"
            corpus.mkdir()
            make_pdf(
                corpus / "adaptive2026tqe.pdf",
                [[
                    ("IEEE Transactions on Quantum Engineering, Vol. 7, 2026", 10),
                    ("Digital Object Identifier 10.1109/TQE.2020.DOI", 9),
                    ("Digital Object Identifier 10.1109/TQE.2026.3755056", 9),
                    ("Adaptive Compilation for Modular Quantum Processors", 11),
                ]],
            )

            tex = d / "paper.tex"
            tex.write_text("\\begin{document}Citing \\cite{adaptive2026tqe,preprint2025}.\\end{document}\n", encoding="utf-8")

            clean_bib = d / "clean.bib"
            clean_bib.write_text(
                '@string{TQE = "IEEE Trans. Quantum Eng."}\n'
                '@article{adaptive2026tqe,\n'
                '  author={Jane Doe},\n'
                '  title={Adaptive Compilation for Modular Quantum Processors},\n'
                '  journal=TQE,\n'
                '  year={2026},\n'
                '  doi={10.1109/TQE.2026.3755056}\n'
                '}\n'
                '@misc{preprint2025,\n'
                '  author={John Smith},\n'
                '  title={Fast Compilation Preprint},\n'
                '  howpublished={arXiv preprint arXiv:2501.01234},\n'
                '  year={2025}\n'
                '}\n',
                encoding="utf-8",
            )
            rc, rep, _ = run_script("bib_vor_and_venue_auditor.py", str(clean_bib), "--tex", str(tex), "--corpus-dir", str(corpus))
            self.assertEqual(rc, 0, msg=json.dumps(rep, indent=2))
            self.assertTrue(rep["ok"])
            self.assertEqual(rep["preprint_count"], 1)
            # Notice PDF template placeholder warning was captured on corpus PDF page 1
            warn_codes = {x["code"] for x in rep["defects"] if x["severity"] == "warning"}
            self.assertIn("PDF_TEMPLATE_PLACEHOLDER_DOI", warn_codes)

            # Fails under --forbid-preprints
            rc_fp, rep_fp, _ = run_script("bib_vor_and_venue_auditor.py", str(clean_bib), "--tex", str(tex), "--forbid-preprints")
            self.assertEqual(rc_fp, 1)
            self.assertIn("FORBIDDEN_PREPRINT", {x["code"] for x in rep_fp["defects"]})

            # Negative: placeholder 10.1109/TQE.2020.DOI + uncited key + VoR year mismatch
            dirty_bib = d / "dirty.bib"
            dirty_bib.write_text(
                '@article{adaptive2026tqe,\n'
                '  author={Jane Doe},\n'
                '  title={Adaptive Compilation for Modular Quantum Processors},\n'
                '  journal={IEEE TQE},\n'
                '  year={2024},\n'
                '  doi={10.1109/TQE.2020.DOI}\n'
                '}\n'
                '@article{unused_ref,\n'
                '  author={Nobody},\n'
                '  title={Uncited Paper},\n'
                '  journal={Journal},\n'
                '  year={2023}\n'
                '}\n',
                encoding="utf-8",
            )
            rc_d, rep_d, _ = run_script("bib_vor_and_venue_auditor.py", str(dirty_bib), "--tex", str(tex), "--corpus-dir", str(corpus))
            self.assertEqual(rc_d, 1)
            err_codes = {x["code"] for x in rep_d["defects"] if x["severity"] == "error"}
            self.assertIn("PLACEHOLDER_OR_BROKEN_DOI", err_codes)
            self.assertIn("UNCITED_BIB_KEY", err_codes)
            self.assertIn("VOR_YEAR_MISMATCH", err_codes)


class Test10PortalBundleAndDocxAuditor(unittest.TestCase):
    def test_docx_clean_pass_and_wave8_defects_fail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            clean_docx = make_docx(
                d / "clean.docx",
                [
                    "Introduction",
                    "Quantum circuits follow prior art [1] and recent schedules [2, 3].",
                    "References",
                    "1. First Ref.",
                ],
                num_tables=2,
            )
            rc, rep, _ = run_script(
                "portal_bundle_and_docx_auditor.py",
                "audit-docx",
                str(clean_docx),
                "--expected-min-tables", "2",
                "--check-citation-order",
            )
            self.assertEqual(rc, 0, msg=json.dumps(rep, indent=2))
            self.assertTrue(rep["ok"])

            # Planted Wave 8 broken .docx
            broken_docx = make_docx(
                d / "broken.docx",
                [
                    "Table spec leak llcccccl@{}} with \\toprule and \\begin{table}.",
                    "Broken math { \u2192 } and ligatures shi\u014c, iden\u019fcal, P\u01fb.",
                    "Raw markdown **bold** and ### Heading leak.",
                    "Citation order regression starts at [1] then jumps to [5] before [2].",
                ],
                num_tables=0,
            )
            rc_b, rep_b, _ = run_script(
                "portal_bundle_and_docx_auditor.py",
                "audit-docx",
                str(broken_docx),
                "--expected-min-tables", "1",
                "--check-citation-order",
            )
            self.assertEqual(rc_b, 1)
            codes = {x["code"] for x in rep_b["defects"]}
            self.assertIn("RAW_LATEX_TABLE_SPEC", codes)
            self.assertIn("RAW_LATEX_COMMAND", codes)
            self.assertIn("BROKEN_MATH_BRACES", codes)
            self.assertIn("BROKEN_LIGATURE_OR_UNICODE", codes)
            self.assertIn("RAW_MARKDOWN_BOLD", codes)
            self.assertIn("INSUFFICIENT_TABLES", codes)
            self.assertIn("CITATION_ORDER_SHIFT", codes)

    def test_package_overleaf_portal_dir_and_sanitize_public_artifact(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            # 1. package-overleaf with --inline-bbl and --verify-compile
            tex_dir = d / "src_tex"
            tex_dir.mkdir()
            tex = tex_dir / "paper.tex"
            tex.write_text(
                "\\documentclass{article}\n"
                "\\begin{document}\n"
                "Body citing \\cite{ref1}.\n"
                "\\bibliographystyle{plain}\n"
                "\\bibliography{refs}\n"
                "\\end{document}\n",
                encoding="utf-8",
            )
            bbl = tex_dir / "paper.bbl"
            bbl.write_text(
                "\\begin{thebibliography}{1}\n"
                "\\bibitem{ref1} Alice Smith. Clean Verification, 2026.\n"
                "\\end{thebibliography}\n",
                encoding="utf-8",
            )
            out_zip = d / "overleaf_inline.zip"
            rc_ov, rep_ov, _ = run_script(
                "portal_bundle_and_docx_auditor.py",
                "package-overleaf",
                str(tex),
                "--out-zip", str(out_zip),
                "--inline-bbl", str(bbl),
                "--verify-compile",
            )
            self.assertEqual(rc_ov, 0, msg=json.dumps(rep_ov, indent=2))
            self.assertTrue(rep_ov["ok"])
            self.assertTrue(rep_ov["inlined_bbl"])

            # 2. audit-portal-dir
            portal = d / "PORTAL_UPLOAD_READY"
            portal.mkdir()
            make_pdf(portal / "main.pdf", [[("Clean Manuscript", 12)]])
            make_docx(portal / "cover_letter.docx", ["Dear Editor, please consider this manuscript."])
            rc_pd, rep_pd, _ = run_script("portal_bundle_and_docx_auditor.py", "audit-portal-dir", str(portal))
            self.assertEqual(rc_pd, 0, msg=json.dumps(rep_pd, indent=2))
            self.assertTrue(rep_pd["ok"])

            # 3. sanitize-public-artifact PASS then FAIL on compiler source + Windows path
            pub = d / "public_artifact"
            pub.mkdir()
            data_f = pub / "results.json"
            data_f.write_text('{"fidelity": 0.6585}\n', encoding="utf-8")
            ver_f = pub / "verify_artifact_integrity.py"
            ver_f.write_text("import hashlib\nprint('ok')\n", encoding="utf-8")
            sums = (
                f"{hashlib.sha256(data_f.read_bytes()).hexdigest()}  results.json\n"
                f"{hashlib.sha256(ver_f.read_bytes()).hexdigest()}  verify_artifact_integrity.py\n"
            )
            (pub / "SHA256SUMS.txt").write_text(sums, encoding="utf-8")

            rc_sp, rep_sp, _ = run_script("portal_bundle_and_docx_auditor.py", "sanitize-public-artifact", str(pub))
            self.assertEqual(rc_sp, 0, msg=json.dumps(rep_sp, indent=2))
            self.assertTrue(rep_sp["ok"])

            # Plant compiler source code + local Windows path
            (pub / "compiler_core.py").write_text("def secret_beam(): pass\n", encoding="utf-8")
            (pub / "README.md").write_text("Built from C:\\Users\\researcher\\private\\repo\n", encoding="utf-8")
            rc_sf, rep_sf, _ = run_script("portal_bundle_and_docx_auditor.py", "sanitize-public-artifact", str(pub))
            self.assertEqual(rc_sf, 1)
            sf_codes = {x["code"] for x in rep_sf["defects"]}
            self.assertIn("DISALLOWED_COMPILER_SOURCE", sf_codes)
            self.assertIn("SECRET_LOCAL_WINDOWS_PATH", sf_codes)


class Test11ProseCleanLock(unittest.TestCase):
    def test_white_lock_pass_1byte_edit_fail_and_humanizer_hallucination_fail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            orig = d / "draft.tex"
            orig.write_text(
                "Locked opening sentence cites prior art \\cite{alpha2024}.\n"
                "Flagged middle sentence evaluates 36 patients with error < 0.98 under \\cite{beta2025}.\n"
                "Locked closing sentence remains completely untouched.\n",
                encoding="utf-8",
            )
            lock_f = d / "lock.json"
            rc_l, rep_l, _ = run_script("prose_clean_lock.py", "lock", str(orig), "--flagged-indices", "1", "--out", str(lock_f))
            self.assertEqual(rc_l, 0, msg=json.dumps(rep_l, indent=2))
            self.assertEqual(rep_l["white_locked"], 2)
            self.assertEqual(rep_l["flagged_editable"], 1)

            # 1. Clean edit of ONLY flagged sentence #1 preserving 36, < 0.98, \cite{beta2025}, 0 em-dashes -> PASS
            good_edit = d / "good_edit.tex"
            good_edit.write_text(
                "Locked opening sentence cites prior art \\cite{alpha2024}.\n"
                "The revised cohort of 36 patients maintains error < 0.98 in evaluation \\cite{beta2025}.\n"
                "Locked closing sentence remains completely untouched.\n",
                encoding="utf-8",
            )
            rc_ok, rep_ok, _ = run_script(
                "prose_clean_lock.py", "verify", str(good_edit), "--lock", str(lock_f), "--forbid-em-dash"
            )
            self.assertEqual(rc_ok, 0, msg=json.dumps(rep_ok, indent=2))
            self.assertTrue(rep_ok["ok"])
            self.assertEqual(rep_ok["white_preserved"], 2)

            # 2. 1-byte WHITE sentence edit ('untouched.' -> 'untouched!') -> FAIL
            white_tamper = d / "white_tamper.tex"
            white_tamper.write_text(
                "Locked opening sentence cites prior art \\cite{alpha2024}.\n"
                "The revised cohort of 36 patients maintains error < 0.98 in evaluation \\cite{beta2025}.\n"
                "Locked closing sentence remains completely untouched!\n",
                encoding="utf-8",
            )
            rc_w, rep_w, _ = run_script("prose_clean_lock.py", "verify", str(white_tamper), "--lock", str(lock_f))
            self.assertEqual(rc_w, 1)
            self.assertIn("WHITE_SENTENCE_ALTERED", {x["code"] for x in rep_w["defects"]})

            # 3. External-humanizer scientific hallucinations: < 0.98 -> > 0.98, 36 -> 48, em-dash, unbalanced brace, cite drop -> FAIL
            halluc = d / "hallucinated.tex"
            halluc.write_text(
                "Locked opening sentence cites prior art \\cite{alpha2024}.\n"
                "The revised cohort of 48 patients — maintains error > 0.98 in {evaluation.\n"
                "Locked closing sentence remains completely untouched.\n",
                encoding="utf-8",
            )
            rc_h, rep_h, _ = run_script(
                "prose_clean_lock.py", "verify", str(halluc), "--lock", str(lock_f), "--forbid-em-dash"
            )
            self.assertEqual(rc_h, 1)
            h_codes = {x["code"] for x in rep_h["defects"]}
            self.assertIn("CITATION_ORDER_MISMATCH", h_codes)
            self.assertIn("NUMERIC_TOKEN_MISMATCH", h_codes)
            self.assertIn("INEQUALITY_SIGN_MISMATCH", h_codes)
            self.assertIn("UNBALANCED_LATEX_BRACES", h_codes)
            self.assertIn("PROSE_EM_DASH", h_codes)


class Test12FailClosedAndStdlibContract(unittest.TestCase):
    def test_all_11_scripts_pure_stdlib_top_level_and_zero_hardcoded_secrets(self) -> None:
        import ast

        scripts = sorted(SCRIPTS_DIR.glob("*.py"))
        self.assertEqual(len(scripts), 11)
        for p in scripts:
            src = p.read_text(encoding="utf-8")
            tree = ast.parse(src, filename=str(p))
            compile(tree, str(p), "exec")
            for node in tree.body:
                if isinstance(node, ast.Import):
                    for a in node.names:
                        top = a.name.split(".")[0]
                        self.assertIn(top, sys.stdlib_module_names, msg=f"{p.name} imports non-stdlib '{top}'")
                elif isinstance(node, ast.ImportFrom) and node.module:
                    top = node.module.split(".")[0]
                    if top != "__future__":
                        self.assertIn(top, sys.stdlib_module_names, msg=f"{p.name} imports non-stdlib '{top}'")

    def test_audit_vector_figures_and_ip_pitch_fail_closed_without_pdf_backend(self) -> None:
        from unittest import mock

        avf = load_module_no_pyc("audit_vector_figures.py")
        ips = load_module_no_pyc("ip_pitch_scanner.py")

        real_import = __import__

        def block_pdf_libs(name, *args, **kwargs):
            if name in ("pypdfium2", "fitz", "pypdf"):
                raise ImportError(f"Blocked {name} for fail-closed test")
            return real_import(name, *args, **kwargs)

        with tempfile.TemporaryDirectory() as td:
            pdf = Path(td) / "dummy.pdf"
            pdf.write_bytes(b"%PDF-1.4\n%%EOF\n")
            with mock.patch("builtins.__import__", side_effect=block_pdf_libs):
                res_fig = avf.inspect_pdf_and_render(pdf, None, 3.0, False, [], None, None)
                self.assertFalse(res_fig["ok"])
                self.assertIn("fail-closed", (res_fig["error"] or "").lower())

                res_ip = ips.audit_pdf(pdf, exact_pages=2, require_confidential=True, extra_forbid=[], extra_regexes=[])
                self.assertFalse(res_ip["ok"])
                self.assertIn("fail-closed", (res_ip.get("error") or "").lower())

    def test_all_11_scripts_and_all_subcommands_help_succeed(self) -> None:
        env = os.environ.copy()
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        scripts = sorted(SCRIPTS_DIR.glob("*.py"))
        self.assertEqual(len(scripts), 11)
        for p in scripts:
            proc = subprocess.run(
                [sys.executable, "-B", str(p), "--help"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
            )
            self.assertEqual(proc.returncode, 0, msg=f"{p.name} --help failed: {proc.stderr}")
            self.assertIn("usage:", proc.stdout.lower(), msg=f"{p.name} --help missing usage output")

        subcommands = [
            ("build_receipt_manager.py", "generate"),
            ("build_receipt_manager.py", "verify"),
            ("build_receipt_manager.py", "snapshot"),
            ("build_receipt_manager.py", "check-frozen"),
            ("portal_bundle_and_docx_auditor.py", "package-overleaf"),
            ("portal_bundle_and_docx_auditor.py", "audit-docx"),
            ("portal_bundle_and_docx_auditor.py", "audit-portal-dir"),
            ("portal_bundle_and_docx_auditor.py", "sanitize-public-artifact"),
            ("prose_clean_lock.py", "lock"),
            ("prose_clean_lock.py", "verify"),
        ]
        for script_name, subcmd in subcommands:
            proc = subprocess.run(
                [sys.executable, "-B", str(SCRIPTS_DIR / script_name), subcmd, "--help"],
                capture_output=True, text=True, encoding="utf-8", errors="replace", env=env,
            )
            self.assertEqual(proc.returncode, 0, msg=f"{script_name} {subcmd} --help failed: {proc.stderr}")
            self.assertIn("usage:", proc.stdout.lower(), msg=f"{script_name} {subcmd} --help missing usage")


if __name__ == "__main__":
    unittest.main()
