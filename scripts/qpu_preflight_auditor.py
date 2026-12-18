#!/usr/bin/env python3
"""Blind QPU Pre-Flight & Physical Results Safety/Hygiene Auditor (V2.0).

Audits QPU pre-flight manifests, ISA circuit JSONs, and physical execution
results JSONs with ZERO dependency on author compiler code:
  1. Zero secrets / CRNs / API tokens / private paths / unredacted runtime IDs.
  2. Strict pre-flight gate check (qpu_jobs_submitted == 0 before Gate 4 PASS),
     separate account cap (qpu_time_cap_s) vs estimated/consumed runtime, and
     quota safety margin (estimated_qpu_seconds * quota_safety_multiplier <= quota_remaining_seconds).
  3. Multi-statement QASM3 parser (splits on ';', strips '//' & '/*...*/',
     recursively unwraps nested 'if (...)' blocks) PLUS gate_counts/ops summary dict audit.
  4. Fail-closed noiseless replay TVD check in preflight/isa modes unless --allow-missing-tvd.
  5. Optional --hardware-modality mismatch check (e.g. blocks 'silicon' under superconducting).
  6. Optional --check-interleaved-balance counterbalanced schedule audit.
  7. SHA-256 digest and NaN/Inf absence check.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sys
from typing import Any, Dict, List, Optional, Set, Tuple


SECRET_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("cloud_crn", re.compile(r"crn:v1:", re.IGNORECASE)),
    ("api_key", re.compile(r"api[_-]?key\s*[:=]", re.IGNORECASE)),
    ("token_field", re.compile(r'"(?:token|apikey|api_key|secret)"\s*:\s*"[^"]{8,}"', re.IGNORECASE)),
    ("runtime_job_id", re.compile(r'"(?:runtime_)?job_id"\s*:\s*"(?!REDACTED|SANITISED|SANITIZED|NONE)[A-Za-z0-9_-]{8,}"', re.IGNORECASE)),
    ("github_pat", re.compile(r"\b(?:ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})\b")),
    ("openai_key", re.compile(r"\bsk-[A-Za-z0-9]{24,}\b")),
    ("bearer_token", re.compile(r"\bBearer\s+[A-Za-z0-9._-]{16,}\b")),
    ("qiskit_cred_file", re.compile(r"qiskit-ibm\.json", re.IGNORECASE)),
    ("windows_user_path", re.compile(r"[A-Za-z]:(?:\\{1,2}|/)Users(?:\\{1,2}|/)", re.IGNORECASE)),
)

QASM_IF_PREFIX_RE = re.compile(r"^\s*if\s*\([^)]*\)\s*")
QASM_ELSE_PREFIX_RE = re.compile(r"^\s*else\b\s*")
QASM_ASSIGN_MEASURE_RE = re.compile(r"=\s*measure\b|\bmeasure\b[^;]*->")
QASM_OP_RE = re.compile(r"^\s*([a-zA-Z_][a-zA-Z0-9_]*)\b")
QASM_KEYWORDS = frozenset({
    "OPENQASM", "include", "qubit", "bit", "qreg", "creg", "gate", "barrier",
    "if", "else", "for", "while", "reset", "delay", "input", "output", "const",
    "defcal", "cal", "def", "return", "let", "box", "stretch", "duration",
})

GATE_SUMMARY_CONTAINER_KEYS = frozenset({
    "gate_counts", "ops", "op_counts", "native_gate_counts", "gate_summary", "counts_by_gate",
})
GATE_SUMMARY_META_KEYS = frozenset({
    "total", "total_gates", "1q", "2q", "single_qubit", "two_qubit", "depth", "two_qubit_depth",
    "barrier", "delay", "reset", "num_qubits", "qubits", "width", "size",
})

RUNTIME_SECONDS_KEYS = frozenset({
    "estimated_qpu_seconds", "est_qpu_seconds", "qpu_seconds_consumed", "qpu_seconds",
    "estimated_qpu_time_s", "actual_qpu_seconds",
})
ESTIMATED_SECONDS_KEYS = frozenset({
    "estimated_qpu_seconds", "est_qpu_seconds", "estimated_qpu_time_s",
})
QUOTA_REMAINING_KEYS = frozenset({
    "quota_remaining_seconds", "remaining_qpu_seconds", "qpu_quota_remaining_s", "account_quota_remaining_s",
})
TVD_KEYS = frozenset({
    "max_tvd", "noiseless_tvd", "tvd_vs_ideal", "direct_tvd", "max_direct_tvd", "replay_max_tvd", "tvd",
})

MODALITY_CONFLICTS: Dict[str, Tuple[Tuple[str, re.Pattern[str]], ...]] = {
    "superconducting": (
        ("silicon", re.compile(r"\bsilicon\b", re.IGNORECASE)),
        ("trapped_ion", re.compile(r"\btrapped[- ]ion\b", re.IGNORECASE)),
        ("neutral_atom", re.compile(r"\bneutral[- ]atom\b", re.IGNORECASE)),
        ("photonic", re.compile(r"\bphotonic\b", re.IGNORECASE)),
    ),
    "trapped_ion": (
        ("superconducting", re.compile(r"\b(?:superconducting|transmon)\b", re.IGNORECASE)),
        ("silicon", re.compile(r"\bsilicon\b", re.IGNORECASE)),
        ("neutral_atom", re.compile(r"\bneutral[- ]atom\b", re.IGNORECASE)),
        ("photonic", re.compile(r"\bphotonic\b", re.IGNORECASE)),
    ),
    "neutral_atom": (
        ("superconducting", re.compile(r"\b(?:superconducting|transmon)\b", re.IGNORECASE)),
        ("silicon", re.compile(r"\bsilicon\b", re.IGNORECASE)),
        ("trapped_ion", re.compile(r"\btrapped[- ]ion\b", re.IGNORECASE)),
        ("photonic", re.compile(r"\bphotonic\b", re.IGNORECASE)),
    ),
    "photonic": (
        ("superconducting", re.compile(r"\b(?:superconducting|transmon)\b", re.IGNORECASE)),
        ("silicon", re.compile(r"\bsilicon\b", re.IGNORECASE)),
        ("trapped_ion", re.compile(r"\btrapped[- ]ion\b", re.IGNORECASE)),
        ("neutral_atom", re.compile(r"\bneutral[- ]atom\b", re.IGNORECASE)),
    ),
    "silicon": (
        ("superconducting", re.compile(r"\b(?:superconducting|transmon)\b", re.IGNORECASE)),
        ("trapped_ion", re.compile(r"\btrapped[- ]ion\b", re.IGNORECASE)),
        ("neutral_atom", re.compile(r"\bneutral[- ]atom\b", re.IGNORECASE)),
        ("photonic", re.compile(r"\bphotonic\b", re.IGNORECASE)),
    ),
}


def write_json_atomic(path: Path, payload: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(payload, encoding="utf-8", errors="replace")
    os.replace(tmp, path)


def scan_nan_inf(obj: Any, path: str = "$") -> List[str]:
    bad: List[str] = []
    if isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            bad.append(path)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            bad.extend(scan_nan_inf(v, f"{path}.{k}"))
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            bad.extend(scan_nan_inf(item, f"{path}[{idx}]"))
    return bad


def collect_numeric_field(obj: Any, keys: Set[str]) -> List[Tuple[str, float]]:
    found: List[Tuple[str, float]] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in keys and isinstance(v, (int, float)) and not isinstance(v, bool):
                found.append((k, float(v)))
            else:
                found.extend(collect_numeric_field(v, keys))
    elif isinstance(obj, list):
        for item in obj:
            found.extend(collect_numeric_field(item, keys))
    return found


def parse_qasm_string_ops(qasm: str) -> Set[str]:
    """Extract all gate/operation identifiers from a QASM2/QASM3 string (multi-statement & nested if-safe)."""
    ops: Set[str] = set()
    # Strip /* ... */ block comments
    cleaned = re.sub(r"/\*.*?\*/", "", qasm, flags=re.S)
    # Strip // line comments
    cleaned = "\n".join(line.split("//", 1)[0] for line in cleaned.splitlines())
    # Split statements across ';', '{', '}' while keeping if(...) headers attached to next statement
    # Normalize braces into ';' boundaries after unwrapping block headers
    tokens = re.split(r"[;{}]", cleaned)
    for raw_stmt in tokens:
        stmt = raw_stmt.strip()
        if not stmt:
            continue
        # Recursively unwrap nested if (...) and else prefixes
        while True:
            prev = stmt
            stmt = QASM_IF_PREFIX_RE.sub("", stmt).strip()
            stmt = QASM_ELSE_PREFIX_RE.sub("", stmt).strip()
            if stmt == prev:
                break
        if not stmt:
            continue
        if QASM_ASSIGN_MEASURE_RE.search(stmt):
            ops.add("measure")
            continue
        m = QASM_OP_RE.match(stmt)
        if m:
            tok = m.group(1)
            if tok not in QASM_KEYWORDS:
                ops.add(tok)
    return ops


def collect_qasm_and_summary_ops(obj: Any) -> Tuple[Set[str], Set[str]]:
    """Collect operations from BOTH QASM strings and gate_counts/ops summary dicts."""
    qasm_ops: Set[str] = set()
    summary_ops: Set[str] = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            k_low = str(k).lower()
            if isinstance(v, str) and ("OPENQASM" in v or "qasm" in k_low) and ";" in v:
                qasm_ops.update(parse_qasm_string_ops(v))
            elif k_low in GATE_SUMMARY_CONTAINER_KEYS and isinstance(v, dict):
                for gk, gv in v.items():
                    if isinstance(gv, (int, float)) and not isinstance(gv, bool) and gv > 0:
                        gname = str(gk).strip()
                        if gname and gname.lower() not in GATE_SUMMARY_META_KEYS:
                            summary_ops.add(gname)
                    elif isinstance(gv, (dict, list)):
                        sub_q, sub_s = collect_qasm_and_summary_ops(gv)
                        qasm_ops.update(sub_q)
                        summary_ops.update(sub_s)
            else:
                sub_q, sub_s = collect_qasm_and_summary_ops(v)
                qasm_ops.update(sub_q)
                summary_ops.update(sub_s)
    elif isinstance(obj, list):
        for item in obj:
            sub_q, sub_s = collect_qasm_and_summary_ops(item)
            qasm_ops.update(sub_q)
            summary_ops.update(sub_s)
    return qasm_ops, summary_ops


def scan_modality_mismatches(obj: Any, modality: str, path: str = "$") -> List[Dict[str, str]]:
    conflicts = MODALITY_CONFLICTS.get(modality, ())
    hits: List[Dict[str, str]] = []
    if isinstance(obj, str):
        for label, pat in conflicts:
            m = pat.search(obj)
            if m:
                hits.append({"path": path, "conflict": label, "match": m.group(0)})
    elif isinstance(obj, dict):
        for k, v in obj.items():
            hits.extend(scan_modality_mismatches(v, modality, f"{path}.{k}"))
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            hits.extend(scan_modality_mismatches(item, modality, f"{path}[{idx}]"))
    return hits


def find_schedule_sequence(obj: Any) -> Optional[List[str]]:
    """Find an execution schedule sequence of arm/method labels inside the manifest."""
    schedule_keys = ("interleaved_schedule", "schedule", "execution_order", "circuits", "runs", "trials", "jobs")
    arm_keys = ("arm", "method", "compiler", "variant", "condition", "label")

    if isinstance(obj, dict):
        for sk in schedule_keys:
            if sk in obj and isinstance(obj[sk], list) and obj[sk]:
                seq = obj[sk]
                if all(isinstance(x, str) for x in seq):
                    return [str(x) for x in seq]
                extracted: List[str] = []
                for item in seq:
                    if isinstance(item, dict):
                        for ak in arm_keys:
                            if ak in item and isinstance(item[ak], str):
                                extracted.append(item[ak])
                                break
                if len(extracted) == len(seq) and extracted:
                    return extracted
        for v in obj.values():
            found = find_schedule_sequence(v)
            if found is not None:
                return found
    elif isinstance(obj, list):
        for item in obj:
            found = find_schedule_sequence(item)
            if found is not None:
                return found
    return None


def audit_interleaved_schedule(data: Any) -> Dict[str, Any]:
    seq = find_schedule_sequence(data)
    if not seq:
        return {"ok": False, "reason": "missing_schedule", "detail": "No interleaved schedule list found (fail-closed)."}
    counts = Counter(seq)
    arms = sorted(counts.keys())
    if len(arms) < 2:
        return {
            "ok": False,
            "reason": "insufficient_arms",
            "arms": dict(counts),
            "detail": f"Interleaved schedule must contain >=2 distinct arms; found {arms}.",
        }
    min_c, max_c = min(counts.values()), max(counts.values())
    counts_balanced = (min_c == max_c)

    n = len(seq)
    expected_mid = (n - 1) / 2.0
    mean_positions: Dict[str, float] = {}
    max_pos_skew = 0.0
    for arm in arms:
        positions = [i for i, a in enumerate(seq) if a == arm]
        mp = sum(positions) / len(positions)
        mean_positions[arm] = round(mp, 3)
        skew = abs(mp - expected_mid)
        if skew > max_pos_skew:
            max_pos_skew = skew

    transitions = sum(1 for i in range(1, n) if seq[i] != seq[i - 1])
    skew_tol = max(1.0, 0.15 * n)
    # Require >= len(arms) transitions (pure AAAABBBB has only len(arms)-1 transitions!)
    interleaved_ok = (transitions >= len(arms)) and (max_pos_skew <= skew_tol)
    ok = counts_balanced and interleaved_ok
    return {
        "ok": ok,
        "total_entries": n,
        "arm_counts": dict(counts),
        "counts_balanced": counts_balanced,
        "transitions": transitions,
        "min_required_transitions": len(arms),
        "mean_positions": mean_positions,
        "expected_midpoint": round(expected_mid, 3),
        "max_position_skew": round(max_pos_skew, 3),
        "position_skew_tolerance": round(skew_tol, 3),
    }


def audit_manifest(
    json_path: Path,
    mode: str,
    max_qpu_seconds: Optional[float],
    quota_safety_multiplier: float,
    max_tvd: float,
    allow_missing_tvd: bool,
    allowed_gates: Set[str],
    hardware_modality: Optional[str],
    check_interleaved_balance: bool,
) -> Dict[str, Any]:
    raw_bytes = json_path.read_bytes()
    raw_text = raw_bytes.decode("utf-8")
    data = json.loads(raw_text)

    defects: List[Dict[str, Any]] = []

    # 1. Secret / leak scan
    for name, pat in SECRET_PATTERNS:
        if pat.search(raw_text):
            defects.append({"code": f"SECRET_LEAK_{name.upper()}", "detail": "Matched restricted credential/path pattern"})

    # 2. NaN / Inf scan
    nan_paths = scan_nan_inf(data)
    if nan_paths:
        defects.append({"code": "NAN_OR_INF", "detail": nan_paths[:15]})

    # 3. Fail-closed pre-flight zero-submission & time-cap checks (separate from qpu_time_cap_s!)
    if mode == "preflight":
        submitted = collect_numeric_field(data, {"qpu_jobs_submitted", "jobs_submitted"})
        if not submitted:
            defects.append({
                "code": "PREFLIGHT_MISSING_SUBMISSION_FIELD",
                "detail": "Pre-flight manifest must explicitly declare 'qpu_jobs_submitted': 0 (fail-closed).",
            })
        for k, val in submitted:
            if val != 0:
                defects.append({"code": "PREFLIGHT_SUBMITTED_NONZERO", "detail": f"{k}={val} (must be 0 in preflight)"})

    if max_qpu_seconds is not None:
        qpu_secs = collect_numeric_field(data, set(RUNTIME_SECONDS_KEYS))
        if not qpu_secs:
            defects.append({
                "code": "MISSING_QPU_SECONDS_FIELD",
                "detail": f"--max-qpu-seconds={max_qpu_seconds} enforced, but no runtime QPU-seconds field was found (fail-closed).",
            })
        for k, val in qpu_secs:
            if val > max_qpu_seconds:
                defects.append({"code": "QPU_SECONDS_OVER_CAP", "detail": f"{k}={val} > cap {max_qpu_seconds}"})

    # Quota safety multiplier check whenever BOTH estimated runtime & remaining quota exist
    est_secs = collect_numeric_field(data, set(ESTIMATED_SECONDS_KEYS))
    quota_rem = collect_numeric_field(data, set(QUOTA_REMAINING_KEYS))
    quota_check: Optional[Dict[str, Any]] = None
    if est_secs and quota_rem:
        max_est = max(v for _, v in est_secs)
        min_quota = min(v for _, v in quota_rem)
        buffered = round(max_est * quota_safety_multiplier, 4)
        margin_ok = buffered <= min_quota
        quota_check = {
            "estimated_qpu_seconds": max_est,
            "quota_safety_multiplier": quota_safety_multiplier,
            "buffered_qpu_seconds": buffered,
            "quota_remaining_seconds": min_quota,
            "ok": margin_ok,
        }
        if not margin_ok:
            defects.append({
                "code": "QUOTA_SAFETY_MARGIN_EXCEEDED",
                "detail": f"estimated({max_est}s) * {quota_safety_multiplier} = {buffered}s > quota_remaining({min_quota}s)",
            })

    # 4. Fail-closed noiseless TVD verification check
    tvd_vals = collect_numeric_field(data, set(TVD_KEYS))
    observed_max_tvd = max((v for _, v in tvd_vals), default=None)
    if observed_max_tvd is None:
        if mode in ("preflight", "isa") and not allow_missing_tvd:
            defects.append({
                "code": "MISSING_NOISELESS_TVD",
                "detail": f"Mode '{mode}' requires a noiseless replay TVD field (fail-closed; pass --allow-missing-tvd to waive).",
            })
    elif observed_max_tvd > max_tvd:
        defects.append({"code": "NOISELESS_TVD_EXCEEDED", "detail": f"observed={observed_max_tvd} > threshold={max_tvd}"})

    # 5. Native ISA gate-set check (QASM3 strings + gate_counts/ops summary dicts)
    qasm_ops, summary_ops = collect_qasm_and_summary_ops(data)
    all_ops = qasm_ops | summary_ops
    disallowed_ops = sorted(op for op in all_ops if op not in allowed_gates) if all_ops else []
    if disallowed_ops:
        defects.append({"code": "DISALLOWED_NATIVE_GATES", "detail": disallowed_ops})

    # 6. Hardware modality mismatch check
    modality_hits: List[Dict[str, str]] = []
    if hardware_modality:
        modality_hits = scan_modality_mismatches(data, hardware_modality)
        if modality_hits:
            defects.append({
                "code": "HARDWARE_MODALITY_MISMATCH",
                "detail": f"Declared modality '{hardware_modality}' conflicts with {len(modality_hits)} string(s): {modality_hits[:5]}",
            })

    # 7. Counterbalanced interleaved schedule audit
    interleaved_report: Optional[Dict[str, Any]] = None
    if check_interleaved_balance:
        interleaved_report = audit_interleaved_schedule(data)
        if not interleaved_report["ok"]:
            defects.append({
                "code": "INTERLEAVED_SCHEDULE_UNBALANCED",
                "detail": interleaved_report,
            })

    ok = len(defects) == 0
    return {
        "ok": ok,
        "file": str(json_path),
        "mode": mode,
        "bytes": len(raw_bytes),
        "sha256": hashlib.sha256(raw_bytes).hexdigest(),
        "observed_max_tvd": observed_max_tvd,
        "quota_check": quota_check,
        "qasm_ops_detected": sorted(qasm_ops),
        "summary_ops_detected": sorted(summary_ops),
        "all_ops_detected": sorted(all_ops),
        "hardware_modality": hardware_modality,
        "modality_mismatches": modality_hits[:10],
        "interleaved_balance": interleaved_report,
        "defect_count": len(defects),
        "defects": defects,
    }


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Blind auditor for QPU pre-flight, ISA, and hardware result JSON manifests (V2.0).")
    ap.add_argument("json_file", type=Path, help="Path to preflight, ISA, or physical results JSON file.")
    ap.add_argument("--mode", choices=("preflight", "isa", "results"), default="preflight")
    ap.add_argument("--max-qpu-seconds", type=float, default=None, help="Hard cap on estimated or consumed QPU seconds.")
    ap.add_argument("--quota-safety-multiplier", type=float, default=2.0, help="Required safety margin multiplier against quota_remaining_seconds (default 2.0).")
    ap.add_argument("--max-tvd", type=float, default=1e-10, help="Maximum permitted noiseless replay TVD (default 1e-10).")
    ap.add_argument("--allow-missing-tvd", action="store_true", help="Waive fail-closed missing TVD error in preflight/isa modes.")
    ap.add_argument(
        "--allowed-gates",
        nargs="+",
        default=["cz", "ecr", "rz", "sx", "x", "id", "measure"],
        help="Allowed native hardware ISA gates when QASM strings or gate_counts dicts are present.",
    )
    ap.add_argument(
        "--hardware-modality",
        choices=("superconducting", "trapped_ion", "neutral_atom", "photonic", "silicon"),
        default=None,
        help="Enforce hardware modality consistency (e.g. blocks 'silicon' under superconducting).",
    )
    ap.add_argument("--check-interleaved-balance", action="store_true", help="Verify counterbalanced interleaved execution schedule balance.")
    ap.add_argument("--out", type=Path, default=None, help="Optional JSON output report.")
    args = ap.parse_args(argv)

    if not args.json_file.is_file():
        print(json.dumps({"ok": False, "error": f"File not found: {args.json_file}"}), file=sys.stderr)
        return 2

    try:
        report = audit_manifest(
            args.json_file.resolve(),
            mode=args.mode,
            max_qpu_seconds=args.max_qpu_seconds,
            quota_safety_multiplier=args.quota_safety_multiplier,
            max_tvd=args.max_tvd,
            allow_missing_tvd=args.allow_missing_tvd,
            allowed_gates=set(args.allowed_gates),
            hardware_modality=args.hardware_modality,
            check_interleaved_balance=args.check_interleaved_balance,
        )
    except (UnicodeDecodeError, json.JSONDecodeError, OSError) as exc:
        print(json.dumps({"ok": False, "error": f"Invalid UTF-8 or JSON manifest: {exc}"}), file=sys.stderr)
        return 2
    payload = json.dumps(report, indent=2)
    if args.out:
        write_json_atomic(args.out, payload)
    print(payload)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
