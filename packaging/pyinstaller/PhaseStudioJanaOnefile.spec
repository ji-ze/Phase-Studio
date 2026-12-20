# -*- mode: python ; coding: utf-8 -*-
"""Production ONEFILE build for the Jana2020 integration (Addendum 3.16.18 §1).

Executes the shared root superflip.spec with developer_build=True and
onefile_build=True: the SAME entry point (phase_studio/jana_superflip.py),
Analysis, hidden imports, portable-runtime staging, updater datas
(profile jana2020-onedir) and version resource as the ONEDIR developer
distribution (dist/PhaseStudio-Jana2020-<version>/), packaged as a single
dist/Phase_studio.exe.

Dispatcher contract (verified by tests/test_208_startup_routing.py and the
frozen acceptance): launched by Jana2020 with a .inflip argument the exe
opens the Jana Workflow Wizard; with no arguments it opens the full Phase
Studio GUI (standalone without Jana context); unrecognized arguments are
rejected without any GUI fallback.

Differences from _test_jana_onefile.spec (test-only), recorded for the
audit: none of its two mitigations are applied here -- the updater helper
is bundled for real (build/updater/PhaseStudioUpdater.exe must exist) and
the version resource comes from packaging/pyinstaller/windows_version.py,
which parses the provenance-suffixed VERSION (2.0.8-development) since
commit 65dfe99.
"""
import sys
from pathlib import Path

developer_build = True
onefile_build = True

_root = Path(SPECPATH).resolve().parent.parent  # repo root (spec lives in packaging/pyinstaller)
sys.path.insert(0, str(_root / "packaging" / "pyinstaller"))

SPECPATH = str(_root)
_spec_text = (_root / "superflip.spec").read_text(encoding="utf8")
exec(compile(_spec_text, str(_root / "superflip.spec"), "exec"))
