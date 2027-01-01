#!/usr/bin/env python3
"""Verify a portable candidate offline. Never publish or replace release assets."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from zipfile import BadZipFile, ZipFile

ROOT = Path(__file__).resolve().parents[1]


def git(*args: str) -> bytes:
    # Do not silently retrieve missing objects in a partial clone.
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="",
               GIT_NO_REPLACE_OBJECTS="1", GIT_TERMINAL_PROMPT="0")
    return subprocess.check_output(["git", "-C", str(ROOT), *args], env=env)


def read_inputs(source: Path, target: str) -> str:
    commit = git("rev-parse", "--verify", "HEAD^{commit}").decode("ascii").strip()
    if not re.fullmatch(r"[a-f0-9]{40}", commit) or target != commit:
        raise ValueError("--target must be the full commit ID of the current checkout")

    # Use only ordinary tracked blobs. Ignore untracked files and local edits to
    # payload files. Both packaging tools must match this commit as well.
    manifest = {}
    for entry in git("ls-tree", "-r", "-z", commit).split(b"\0"):
        if entry:
            header, name = entry.split(b"\t", 1)
            mode, kind, oid = header.split()
            if mode in (b"100644", b"100755") and kind == b"blob":
                manifest[name] = oid.decode("ascii")

    def blob(name: str) -> bytes:
        oid = manifest.get(name.encode("ascii"))
        if not oid:
            raise ValueError(f"Missing ordinary tracked file: {name}")
        return git("cat-file", "blob", oid)

    for name in ("scripts/release.py", "scripts/build_portable.py"):
        tool = ROOT / name
        if tool.is_symlink() or tool.read_bytes().replace(b"\r\n", b"\n") != blob(name).replace(b"\r\n", b"\n"):
            raise ValueError("Packaging tools must match the pinned commit")

    import build_portable as builder

    for name in builder.RUNTIME_PYTHON_FILES + builder.ROOT_DATA_FILES + builder.ROOT_DOCUMENTS:
        (source / name).write_bytes(blob(name))
    return builder.normalize_version(builder.read_project_version(source))


def prepare(target: str, tag: str | None, destination: Path | None) -> dict:
    with tempfile.TemporaryDirectory() as work:
        source = Path(work) / "source"
        source.mkdir()
        version = read_inputs(source, target)
        if tag is not None and tag != f"v{version}":
            raise ValueError("Tag does not match the committed SDK version")

        import build_portable as builder

        payload = Path(work) / "payload"
        builder.stage_files(source, payload, version)
        archive = Path(work) / f"AgentKVM2USB-v{version}-windows-portable.zip"
        builder.write_reproducible_zip(payload, archive)
        with ZipFile(archive) as check:
            if check.testzip() is not None or not check.namelist():
                raise ValueError("Invalid candidate ZIP")
        data = archive.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        receipt = {"sourceCommit": target, "tag": f"v{version}", "asset": archive.name,
                   "sha256": digest, "publicationAuthorized": False}
        if destination is not None:
            # mkdir is exclusive. Never remove an existing destination, even
            # when it is empty. The receipt is written last as completion marker.
            destination.mkdir(mode=0o700)
            output = destination / archive.name
            with output.open("xb") as stream:
                stream.write(data)
            if builder.sha256_file(output) != digest:
                raise ValueError("Staged ZIP digest mismatch")
            with (destination / (archive.name + ".sha256")).open("xb") as stream:
                stream.write(f"{digest}  {archive.name}\n".encode("ascii"))
            with (destination / "candidate.json").open("xb") as stream:
                stream.write((json.dumps(receipt, sort_keys=True) + "\n").encode("ascii"))
        return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--target", required=True, help="Full 40-character HEAD commit ID.")
    parser.add_argument("--tag", help="Must match the committed SDK version.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="Verify and discard local output.")
    mode.add_argument("--stage-dir", type=Path, help="New local directory for an unapproved candidate.")
    args = parser.parse_args()
    print(json.dumps(prepare(args.target, args.tag, args.stage_dir), sort_keys=True))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, ValueError, BadZipFile, subprocess.CalledProcessError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(1)
