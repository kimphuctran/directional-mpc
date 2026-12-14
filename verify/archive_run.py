#!/usr/bin/env python3
"""Collect completed or failed run evidence, retaining early CI failures."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import tarfile
import tempfile

from integrity import sha256, verify_manifest, write_manifest


def omit_tracked_upstream_inputs(run: Path, original_manifest_verified: bool) -> None:
    """Change only the temporary export copy; retain evidence and source identity."""
    lock_path = run / "provenance" / "source.lock.json"
    if not lock_path.is_file():
        return
    # A missing original manifest is possible after an early interrupted setup.
    # Reject symlinks before reads, licence copying or removal could follow them.
    for path in run.rglob("*"):
        if path.is_symlink():
            raise ValueError(f"Symlinks are not permitted in exported evidence: {path}")
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    files = lock.get("files")
    if not isinstance(files, dict):
        raise ValueError("Source lock must contain a tracked-file mapping")
    targets = []
    for relative in files:
        if not isinstance(relative, str) or any(c in relative for c in "\r\n\\\0"):
            raise ValueError(f"Unsafe source-lock path: {relative!r}")
        path = PurePosixPath(relative)
        if not path.parts or path.is_absolute() or ".." in path.parts or path.as_posix() != relative:
            raise ValueError(f"Unsafe source-lock path: {relative!r}")
        target = run / "source" / Path(*path.parts)
        if target.exists() and not target.is_file():
            raise ValueError(f"Tracked source input is not a regular file: {relative}")
        targets.append((relative, target))

    export_path = run / "EXPORT.json"
    preserved_manifest = run / "provenance" / "original-full-run.SHA256SUMS"
    if export_path.exists() or preserved_manifest.exists():
        raise ValueError("Run is already an export; collect from the original run directory")

    licence_source = run / "source" / "native" / "daqp" / "LICENSE"
    licence_path = run / "provenance" / "third-party-licenses" / "DAQP_LICENSE.txt"
    licence = {"status": "not_available"}
    if licence_source.is_file():
        licence_path.parent.mkdir(parents=True, exist_ok=True)
        if licence_path.exists():
            raise ValueError("DAQP licence destination already exists in the original run")
        shutil.copyfile(licence_source, licence_path)
        licence = {"status": "preserved", "path": licence_path.relative_to(run).as_posix(),
                   "sha256": sha256(licence_path)}

    original_manifest = run / "SHA256SUMS"
    original = {"status": "not_available", "verified_before_copy": False}
    if original_manifest.is_file():
        original = {"status": "preserved", "verified_before_copy": original_manifest_verified,
                    "path": preserved_manifest.relative_to(run).as_posix(),
                    "sha256": sha256(original_manifest),
                    "role": "Historical inventory of the original complete run, including omitted inputs; not the export inventory."}
        original_manifest.rename(preserved_manifest)

    omitted, absent = [], []
    for relative, target in targets:
        if target.is_file():
            target.unlink()
            omitted.append("source/" + relative)
        else:
            absent.append("source/" + relative)
    description = {
        "schema_version": 1,
        "export_type": "generated_evidence_without_tracked_upstream_inputs",
        "source_repository": lock.get("repository"),
        "source_commit": lock.get("commit"),
        "source_lock": "provenance/source.lock.json",
        "omitted_tracked_source_files": sorted(omitted),
        "omitted_tracked_source_count": len(omitted),
        "tracked_source_files_already_absent": sorted(absent),
        "retained": "Generated results, article figures, compiled binaries, logs, status and provenance remain in the export.",
        "daqp_licence": licence,
        "original_run_manifest": original,
        "export_run_manifest": {"path": "SHA256SUMS", "role": "Inventory of files actually present in this exported run."},
        "outer_manifest": {"path": "../SHA256SUMS", "role": "Inventory of the complete exported bundle, including optional CI logs."},
        "source_retrieval": "Fetch the source_repository and check out source_commit; verify files against source_lock.",
        "original_run_modified": False,
    }
    export_path.write_text(json.dumps(description, indent=2) + "\n", encoding="utf-8")
    write_manifest(run)
    verify_manifest(run)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--label", required=True)
    parser.add_argument("--extra-dir", type=Path)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", args.label):
        parser.error("--label must contain only letters, digits, underscores or hyphens")
    output = args.output_dir.resolve()
    run_directory = args.run_dir.resolve()
    if output == run_directory or run_directory in output.parents:
        parser.error("--output-dir must be outside --run-dir so sealed evidence stays unchanged")
    output.mkdir(parents=True, exist_ok=True)
    target = output / f"directional-mpc-{args.label}.tar.gz"
    if target.exists():
        parser.error(f"Refusing to overwrite {target}")
    with tempfile.TemporaryDirectory(prefix="directional-mpc-collect-") as temporary:
        root = Path(temporary) / f"directional-mpc-{args.label}"
        root.mkdir()
        original_manifest_verified = False
        if args.run_dir.is_dir():
            # Do not silently bless evidence changed after the runner sealed it.
            if (args.run_dir / "SHA256SUMS").is_file():
                verify_manifest(args.run_dir)
                original_manifest_verified = True
            shutil.copytree(args.run_dir, root / "run", symlinks=True)
            if original_manifest_verified:
                verify_manifest(root / "run")
        else:
            (root / "run").mkdir()
        if not (root / "run" / "run.json").is_file():
            (root / "run" / "run.json").write_text(json.dumps({
                "schema_version": 1, "execution_status": "not_run",
                "scope": {"smoke": "not_run", "numerical": "not_run", "hardware": "not_run"},
                "reason": "Runner did not produce status; consult CI bootstrap/install logs.",
                "collected_at_utc": datetime.now(timezone.utc).isoformat()
            }, indent=2) + "\n")
        omit_tracked_upstream_inputs(root / "run", original_manifest_verified)
        if args.extra_dir and args.extra_dir.is_dir():
            shutil.copytree(args.extra_dir, root / "ci-logs", symlinks=True)
        shutil.copyfile(root / "run" / "run.json", output / f"{args.label}-run.json")
        for name in ("SUMMARY.md", "independent-check.json"):
            source = root / "run" / name
            if source.is_file():
                shutil.copyfile(source, output / f"{args.label}-{name}")
        write_manifest(root)
        verify_manifest(root)
        with tarfile.open(target, "w:gz") as archive:
            archive.add(root, arcname=root.name)
    (output / (target.name + ".sha256")).write_text(f"{sha256(target)}  {target.name}\n")
    print(f"Archived {target.name}: {target.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
