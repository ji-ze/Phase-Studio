# -*- mode: python ; coding: utf-8 -*-
"""Deliverable ONEFILE build without the bundled updater (Addendum 3.16.29 §11).

Executes the shared root superflip.spec exactly like
PhaseStudioJanaOnefile.spec (developer_build=True, onefile_build=True), but
sets updater_build=False: the PhaseStudioUpdater.exe helper and its
distribution marker are NOT bundled. Purpose: the optimized ONEFILE EXE
deliverable (target size ~65 MB) for review builds that do not ship the
in-app self-update path. The production spec and the updater itself are
unchanged -- this is a build-profile switch for this deliverable only.
"""
import sys
from pathlib import Path

developer_build = True
onefile_build = True
updater_build = False  # (Addendum 3.16.29 §11) omit the ~13 MB updater helper

_root = Path(SPECPATH).resolve().parent.parent  # repo root (spec lives in packaging/pyinstaller)
sys.path.insert(0, str(_root / "packaging" / "pyinstaller"))

SPECPATH = str(_root)
_spec_text = (_root / "superflip.spec").read_text(encoding="utf8")
exec(compile(_spec_text, str(_root / "superflip.spec"), "exec"))
