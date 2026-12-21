# -*- coding: utf-8 -*-
"""Addendum 3.16.24 - the Build-ID dirty flag must mean TRACKED divergence.

``git status --porcelain`` also lists untracked files, so evidence logs,
screenshot directories and other non-source artefacts that deliberately
stay uncommitted made every build report ``dirty`` even though the frozen
application content was exactly HEAD. The flag must describe the source
content of the executable, i.e. ignore untracked files.
"""
import subprocess
import unittest
from unittest import mock

from phase_studio import build_identity


class _FakeResult:
    def __init__(self, stdout="", returncode=0):
        self.stdout = stdout
        self.returncode = returncode


class BuildIdentityDirtyScopeTests(unittest.TestCase):
    def setUp(self):
        build_identity._git_dirty.cache_clear()

    def tearDown(self):
        build_identity._git_dirty.cache_clear()

    def test_git_dirty_ignores_untracked_files(self):
        # Untracked artefacts alone must NOT mark the build dirty: with
        # --untracked-files=no git reports nothing for them.
        seen = {}

        def fake_run(cmd, **kwargs):
            seen["cmd"] = cmd
            if "--untracked-files=no" in cmd:
                return _FakeResult(stdout="")
            return _FakeResult(stdout="?? docs/evidence/log.txt\n?? scratch.py\n")

        with mock.patch.object(build_identity.subprocess, "run", side_effect=fake_run):
            dirty = build_identity._git_dirty()
        self.assertFalse(dirty)
        self.assertIn("--untracked-files=no", seen["cmd"])

    def test_git_dirty_flags_tracked_divergence(self):
        # A modified or staged tracked file is a genuine dirty build.
        def fake_run(cmd, **kwargs):
            return _FakeResult(stdout=" M phase_studio/app.py\n")

        with mock.patch.object(build_identity.subprocess, "run", side_effect=fake_run):
            self.assertTrue(build_identity._git_dirty())

    def test_packaging_spec_dirty_flag_ignores_untracked(self):
        # Static contract: the spec writes _build_meta.py DIRTY and must
        # use the same tracked-only scope as the runtime probe.
        from pathlib import Path
        spec = Path(__file__).resolve().parent.parent / "superflip.spec"
        text = spec.read_text(encoding="utf-8")
        self.assertIn('["status", "--porcelain", "--untracked-files=no"]', text)


if __name__ == "__main__":
    unittest.main()
