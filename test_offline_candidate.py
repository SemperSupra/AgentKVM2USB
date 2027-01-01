"""Fresh local Git fixture, inert payloads, and no remote or hardware dependency."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

from scripts import build_portable as builder


class OfflineCandidate(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name) / "fixture"
        (self.root / "scripts").mkdir(parents=True)
        for script in ("release.py", "build_portable.py"):
            shutil.copyfile(Path(__file__).parent / "scripts" / script, self.root / "scripts" / script)
        for name in builder.RUNTIME_PYTHON_FILES + builder.ROOT_DATA_FILES + builder.ROOT_DOCUMENTS:
            (self.root / name).write_bytes(b"fixture\n")
        (self.root / "epiphan_sdk.py").write_bytes(b'VERSION = "1.2.3"\n')
        self.git("init", "--quiet")
        self.git("add", ".")
        self.git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                 "-c", "commit.gpgSign=false", "commit", "-qm", "Inert candidate fixture")
        self.sha = self.git("rev-parse", "HEAD")
        self.stage = self.root / "out"

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.root, text=True).strip()

    def invoke(self, *args, success=False):
        result = subprocess.run([sys.executable, "-B", "scripts/release.py", *args],
                                text=True, capture_output=True, cwd=self.root)
        if success:
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)
        self.assertNotEqual(result.returncode, 0)

    def test_dry_run_and_stage_are_bound_to_git_blobs(self):
        (self.root / "README.md").write_bytes(b"local edit")
        (self.root / "extra.py").write_bytes(b"local file")
        before = self.git("status", "--porcelain")
        receipt = self.invoke("--target", self.sha, "--dry-run", success=True)
        self.assertEqual(before, self.git("status", "--porcelain"))
        self.assertEqual(receipt["sourceCommit"], self.sha)
        self.assertFalse(receipt["publicationAuthorized"])
        self.assertEqual(receipt["tag"], "v1.2.3")
        staged = self.invoke("--target", self.sha, "--tag", "v1.2.3",
                             "--stage-dir", "out", success=True)
        self.assertEqual(receipt, staged)
        self.assertEqual(json.loads((self.stage / "candidate.json").read_bytes()), receipt)
        archive = self.stage / receipt["asset"]
        self.assertEqual(hashlib.sha256(archive.read_bytes()).hexdigest(), receipt["sha256"])
        self.assertEqual(archive.with_suffix(".zip.sha256").read_text(),
                         f"{receipt['sha256']}  {archive.name}\n")
        with ZipFile(archive) as check:
            self.assertEqual(check.read("README.md"), b"fixture\n")
            self.assertNotIn("extra.py", check.namelist())

    def test_refuses_existing_destination(self):
        self.stage.mkdir()
        (self.stage / "candidate.json").write_bytes(b"preserve")
        self.invoke("--target", self.sha, "--stage-dir", "out")
        self.assertEqual((self.stage / "candidate.json").read_bytes(), b"preserve")
        self.assertEqual(len(list(self.stage.iterdir())), 1)

    def test_rejects_mutable_targets_and_legacy_publish_options(self):
        for target in ("main", "HEAD", self.sha[:8], "0" * 40):
            self.invoke("--target", target, "--stage-dir", "out")
        for args in (("--skip-build",), ("--repository", "example/project"), ("--draft",),
                     ("--tag", "v1.2.4"), ("--dry-run",), ("--prerelease",)):
            self.invoke("--target", self.sha, "--stage-dir", "out", *args)
        self.invoke("--target", self.sha)
        self.assertFalse(self.stage.exists())

    def test_requires_matching_packaging_tools(self):
        with (self.root / "scripts/build_portable.py").open("a") as out:
            out.write("\n# uncommitted edit\n")
        self.invoke("--target", self.sha, "--stage-dir", "out")
        self.assertFalse(self.stage.exists())
