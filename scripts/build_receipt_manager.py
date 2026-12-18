#!/usr/bin/env python3
"""SHA-256 Build Receipt & Frozen Directory-Tree Immutability Manager (V2.0).

Supports four deterministic operations:
  - generate     : Compute SHA-256 and byte counts for a target directory's deliverables
                   (skipping all synced aux/multi-suffix debris incl. .synctex.gz) and
                   write an atomic BUILD_RECEIPT.json manifest.
  - verify       : Verify every recorded relative/absolute file hash inside a
                   BUILD_RECEIPT.json (supports --strict-untracked to fail on extra files).
  - snapshot     : Hash one or more frozen directory trees (e.g., src/, experiments/,
                   sibling manuscripts) to lock an immutability baseline before a wave.
  - check-frozen : Compare live directory trees against a saved frozen snapshot;
                   fails loudly on any added, deleted, or modified byte, and under
                   --fail-on-pycache fails on ANY .pyc/.pyo/__pycache__ inside frozen trees.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional, Set, Tuple


SKIP_EXTS = frozenset({
    ".aux", ".log", ".bbl", ".blg", ".out", ".toc", ".lof", ".lot",
    ".fls", ".fdb_latexmk", ".synctex.gz", ".nav", ".snm", ".vrb",
    ".loa", ".spl", ".dvi", ".ps", ".bcf", ".run.xml", ".pyc", ".pyo",
})


def is_skipped_path(path: Path) -> bool:
    if "__pycache__" in path.parts:
        return True
    if path.suffix.lower() in SKIP_EXTS:
        return True
    suffix_chain = "".join(path.suffixes).lower()
    return any(suffix_chain.endswith(ext) for ext in SKIP_EXTS if ext.count(".") > 1)


def find_pycache_debris(root: Path) -> List[str]:
    hits: List[str] = []
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if p.is_dir() and p.name == "__pycache__":
            hits.append(rel + "/")
        elif p.is_file() and (p.suffix.lower() in (".pyc", ".pyo") or "__pycache__" in p.parts):
            hits.append(rel)
    return hits


def sha256_file(path: Path) -> Tuple[str, int]:
    h = hashlib.sha256()
    size = 0
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
            size += len(chunk)
    return h.hexdigest(), size


def write_json_atomic(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8", errors="replace")
    os.replace(tmp, path)


def hash_tree(root: Path, ignore_pycache: bool = True) -> Dict[str, Any]:
    files: Dict[str, Dict[str, Any]] = {}
    tree_hasher = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if ignore_pycache and ("__pycache__" in p.parts or p.suffix.lower() in (".pyc", ".pyo")):
            continue
        digest, size = sha256_file(p)
        files[rel] = {"sha256": digest, "bytes": size}
        tree_hasher.update(f"{rel}:{size}:{digest}\n".encode("utf-8"))
    return {
        "root": str(root.resolve()),
        "file_count": len(files),
        "tree_sha256": tree_hasher.hexdigest(),
        "files": files,
    }


def extract_receipt_entries(obj: Any, base_dir: Path, repo_root: Optional[Path]) -> List[Tuple[str, str, Optional[int]]]:
    """Recursively extract (path_str, sha256, optional_bytes) entries from flexible receipt schemas."""
    entries: List[Tuple[str, str, Optional[int]]] = []
    if isinstance(obj, dict):
        if "sha256" in obj and isinstance(obj["sha256"], str) and len(obj["sha256"]) == 64:
            p = obj.get("path") or obj.get("file") or obj.get("relpath")
            if isinstance(p, str):
                b = obj.get("bytes") if (isinstance(obj.get("bytes"), int) and not isinstance(obj.get("bytes"), bool)) else None
                entries.append((p, obj["sha256"].lower(), b))
                return entries
        for k, v in obj.items():
            if isinstance(v, dict) and isinstance(v.get("sha256"), str) and len(v["sha256"]) == 64 and not any(
                fld in v for fld in ("path", "file", "relpath")
            ):
                b = v.get("bytes") if (isinstance(v.get("bytes"), int) and not isinstance(v.get("bytes"), bool)) else None
                entries.append((k, v["sha256"].lower(), b))
            elif isinstance(v, str) and len(v) == 64 and all(c in "0123456789abcdefABCDEF" for c in v) and (
                "." in k or "/" in k or "\\" in k
            ):
                entries.append((k, v.lower(), None))
            else:
                entries.extend(extract_receipt_entries(v, base_dir, repo_root))
    elif isinstance(obj, list):
        for item in obj:
            entries.extend(extract_receipt_entries(item, base_dir, repo_root))
    return entries


def resolve_candidate(raw_path: str, base_dir: Path, repo_root: Optional[Path]) -> Optional[Path]:
    p = Path(raw_path)
    if p.is_absolute() and p.is_file():
        return p.resolve()
    for anchor in ([base_dir, repo_root] if repo_root else [base_dir]):
        cand = (anchor / raw_path).resolve()
        if cand.is_file():
            return cand
    return None


def cmd_generate(args: argparse.Namespace) -> int:
    target = args.dir.resolve()
    if not target.is_dir():
        print(json.dumps({"ok": False, "error": f"Directory not found: {target}"}), file=sys.stderr)
        return 2
    out = args.out.resolve() if args.out else (target / "BUILD_RECEIPT.json")
    artifacts: Dict[str, Dict[str, Any]] = {}
    for p in sorted(target.rglob("*")):
        if not p.is_file() or p.resolve() == out.resolve():
            continue
        if is_skipped_path(p):
            continue
        rel = p.relative_to(target).as_posix()
        digest, size = sha256_file(p)
        artifacts[rel] = {"sha256": digest, "bytes": size}
    receipt = {
        "schema": "q1-research-foundry-receipt-v1",
        "created_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "bundle_dir": target.name,
        "artifact_count": len(artifacts),
        "artifacts": artifacts,
    }
    write_json_atomic(out, receipt)
    print(json.dumps({"ok": True, "receipt": str(out), "artifact_count": len(artifacts)}, indent=2))
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    receipt_path = args.receipt.resolve()
    if not receipt_path.is_file():
        print(json.dumps({"ok": False, "error": f"Receipt not found: {receipt_path}"}), file=sys.stderr)
        return 2
    try:
        data = json.loads(receipt_path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError, OSError) as exc:
        print(json.dumps({"ok": False, "error": f"Invalid UTF-8 or JSON receipt: {exc}"}), file=sys.stderr)
        return 2
    base_dir = receipt_path.parent
    repo_root = args.repo_root.resolve() if args.repo_root else None
    if repo_root is None:
        for parent in receipt_path.parents:
            if (parent / ".git").exists():
                repo_root = parent
                break

    entries = extract_receipt_entries(data, base_dir, repo_root)
    mismatches: List[Dict[str, Any]] = []
    verified = 0
    seen: Set[Tuple[str, str]] = set()
    resolved_tracked: Set[Path] = {receipt_path}
    for raw_p, expected_sha, expected_bytes in entries:
        if (raw_p, expected_sha) in seen:
            continue
        seen.add((raw_p, expected_sha))
        resolved = resolve_candidate(raw_p, base_dir, repo_root)
        if resolved is None:
            mismatches.append({"path": raw_p, "error": "missing_file"})
            continue
        resolved_tracked.add(resolved)
        actual_sha, actual_bytes = sha256_file(resolved)
        if actual_sha != expected_sha or (expected_bytes is not None and actual_bytes != expected_bytes):
            mismatches.append({
                "path": raw_p,
                "expected_sha256": expected_sha,
                "actual_sha256": actual_sha,
                "expected_bytes": expected_bytes,
                "actual_bytes": actual_bytes,
            })
        else:
            verified += 1

    untracked: List[str] = []
    if args.strict_untracked:
        for p in sorted(base_dir.rglob("*")):
            if not p.is_file() or is_skipped_path(p):
                continue
            rp = p.resolve()
            if rp not in resolved_tracked:
                untracked.append(p.relative_to(base_dir).as_posix())

    ok = len(seen) > 0 and len(mismatches) == 0 and len(untracked) == 0
    print(
        json.dumps(
            {
                "ok": ok,
                "receipt": str(receipt_path),
                "checked": len(seen),
                "verified": verified,
                "mismatches": mismatches,
                "untracked_files": untracked,
            },
            indent=2,
        )
    )
    return 0 if ok else 1


def cmd_snapshot(args: argparse.Namespace) -> int:
    trees: Dict[str, Any] = {}
    for raw in args.dirs:
        d = Path(raw).resolve()
        if not d.is_dir():
            print(json.dumps({"ok": False, "error": f"Directory not found: {d}"}), file=sys.stderr)
            return 2
        trees[str(d)] = hash_tree(d)
    snap = {
        "schema": "q1-research-foundry-frozen-snapshot-v1",
        "created_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "trees": trees,
    }
    write_json_atomic(args.out.resolve(), snap)
    summary = {k: {"files": v["file_count"], "tree_sha256": v["tree_sha256"][:16]} for k, v in trees.items()}
    print(json.dumps({"ok": True, "snapshot": str(args.out.resolve()), "trees": summary}, indent=2))
    return 0


def cmd_check_frozen(args: argparse.Namespace) -> int:
    snap_path = args.snapshot.resolve()
    if not snap_path.is_file():
        print(json.dumps({"ok": False, "error": f"Snapshot not found: {snap_path}"}), file=sys.stderr)
        return 2
    try:
        snap = json.loads(snap_path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError, OSError) as exc:
        print(json.dumps({"ok": False, "error": f"Invalid UTF-8 or JSON snapshot: {exc}"}), file=sys.stderr)
        return 2
    drifts: List[Dict[str, Any]] = []
    pycache_violations: List[Dict[str, Any]] = []
    checked = 0
    for dir_str, expected in snap.get("trees", {}).items():
        d = Path(dir_str)
        checked += 1
        if not d.is_dir():
            drifts.append({"tree": dir_str, "error": "directory_missing"})
            continue
        actual = hash_tree(d, ignore_pycache=True)
        if actual["tree_sha256"] != expected["tree_sha256"]:
            exp_files = expected.get("files", {})
            act_files = actual.get("files", {})
            added = sorted(set(act_files) - set(exp_files))
            removed = sorted(set(exp_files) - set(act_files))
            changed = sorted(k for k in (set(act_files) & set(exp_files)) if act_files[k]["sha256"] != exp_files[k]["sha256"])
            drifts.append({"tree": dir_str, "added": added[:20], "removed": removed[:20], "changed": changed[:20]})
        if args.fail_on_pycache:
            pyc_hits = find_pycache_debris(d)
            if pyc_hits:
                pycache_violations.append({"tree": dir_str, "pycache_files": pyc_hits[:50], "count": len(pyc_hits)})

    ok = checked > 0 and len(drifts) == 0 and len(pycache_violations) == 0
    print(
        json.dumps(
            {
                "ok": ok,
                "trees_checked": checked,
                "fail_on_pycache": args.fail_on_pycache,
                "drifts": drifts,
                "pycache_violations": pycache_violations,
            },
            indent=2,
        )
    )
    return 0 if ok else 1


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Generate/verify SHA-256 build receipts and frozen tree snapshots (V2.0).")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_gen = sub.add_parser("generate")
    p_gen.add_argument("dir", type=Path)
    p_gen.add_argument("--out", type=Path, default=None)
    p_gen.set_defaults(func=cmd_generate)

    p_ver = sub.add_parser("verify")
    p_ver.add_argument("receipt", type=Path)
    p_ver.add_argument("--repo-root", type=Path, default=None)
    p_ver.add_argument("--strict-untracked", action="store_true", help="Fail if untracked files exist in the receipt directory.")
    p_ver.set_defaults(func=cmd_verify)

    p_snap = sub.add_parser("snapshot")
    p_snap.add_argument("dirs", nargs="+")
    p_snap.add_argument("--out", type=Path, required=True)
    p_snap.set_defaults(func=cmd_snapshot)

    p_chk = sub.add_parser("check-frozen")
    p_chk.add_argument("snapshot", type=Path)
    p_chk.add_argument("--fail-on-pycache", action="store_true", help="Fail if any .pyc/.pyo/__pycache__ exists in frozen trees.")
    p_chk.set_defaults(func=cmd_check_frozen)

    args = ap.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
