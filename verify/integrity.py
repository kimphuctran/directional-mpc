#!/usr/bin/env python3
"""Create/check a complete SHA-256 inventory. No third-party dependencies."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path, PurePosixPath
import re

MANIFEST = "SHA256SUMS"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def inventory(root: Path) -> dict[str, str]:
    entries = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError(f"Symlinks are not permitted in evidence: {path}")
        if path.is_file() and path != root / MANIFEST:
            relative = path.relative_to(root).as_posix()
            if any(c in relative for c in "\r\n\\"):
                raise ValueError(f"Unsupported filename in evidence: {relative!r}")
            entries[relative] = sha256(path)
    return entries


def write_manifest(root: Path) -> dict[str, str]:
    root = root.resolve()
    entries = inventory(root)
    if not entries:
        raise ValueError("Refusing an empty evidence inventory")
    (root / MANIFEST).write_text(
        "".join(f"{digest}  {name}\n" for name, digest in entries.items()),
        encoding="utf-8",
    )
    return entries


def verify_manifest(root: Path) -> dict[str, str]:
    root = root.resolve()
    expected = {}
    for line in (root / MANIFEST).read_text(encoding="utf-8").splitlines():
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
        if not match:
            raise ValueError(f"Malformed checksum line: {line!r}")
        digest, name = match.groups()
        path = PurePosixPath(name)
        if path.is_absolute() or ".." in path.parts or path.as_posix() != name:
            raise ValueError(f"Unsafe checksum path: {name!r}")
        if name == MANIFEST or name in expected:
            raise ValueError(f"Duplicate/self checksum path: {name!r}")
        expected[name] = digest
    if not expected:
        raise ValueError("Empty checksum manifest")
    actual = inventory(root)
    missing = sorted(expected.keys() - actual.keys())
    extra = sorted(actual.keys() - expected.keys())
    changed = sorted(name for name in expected.keys() & actual.keys()
                     if expected[name] != actual[name])
    if missing or extra or changed:
        raise ValueError(f"Integrity failure: missing={missing}, extra={extra}, changed={changed}")
    return actual


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("write", "check"))
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    try:
        entries = (write_manifest if args.operation == "write" else verify_manifest)(args.directory)
    except (OSError, ValueError) as exc:
        print(str(exc))
        return 1
    print(f"SHA-256 {args.operation}: {len(entries)} files verified/inventoried")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
