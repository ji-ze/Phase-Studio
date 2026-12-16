"""Permanent regression tests: native Superflip/EDMA discovery honours the
persisted, preflight-validated user preference (Addendum 3.15.13, P0).

Confirmed defect (user's manual inspection, 2026-12-16): in a development
launch without PHASE_STUDIO_TEST_JANA_ROOT, the wizard preflight accepted
and persisted a valid native superflip.exe, but every execution path
(handoff, run_superflip_once, logging) resolved the executable purely from
application_dir() and raised FileNotFoundError -- the validated preference
was ignored and the same valid executable was requested again.

The fix: resolve_active_jana_superflip / resolve_jana_edma fall back to the
saved, still-valid preference when the Jana launcher root cannot be
inferred. Production behaviour is unchanged: an authoritative executable
under the Jana root still wins over any saved preference.
"""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

app = QApplication.instance() or QApplication([sys.argv[0]])


class PreferenceDiscoveryTests(unittest.TestCase):
    """QSettings construction inside jana_superflip is intercepted via the
    module's _qt_imports hook (the established isolation pattern from
    test_jana_startup_isolation) and redirected to per-test INI files. The
    real user registry is never read or written."""

    @classmethod
    def setUpClass(cls):
        import phase_studio.jana_superflip as js
        cls.js = js
        cls.settings_dir = tempfile.TemporaryDirectory()
        cls.saved_env = os.environ.pop("PHASE_STUDIO_TEST_JANA_ROOT", None)
        cls._original_imports = js._qt_imports
        original_imports = cls._original_imports
        settings_root = cls.settings_dir.name

        def imports():
            base = dict(original_imports())

            class IniQSettings(QSettings):
                def __init__(self, org, name):
                    super().__init__(
                        str(Path(settings_root) / f"{name}.ini"), QSettings.IniFormat)
            base["QSettings"] = IniQSettings
            return base
        js._qt_imports = imports

    @classmethod
    def tearDownClass(cls):
        cls.js._qt_imports = cls._original_imports
        if cls.saved_env is not None:
            os.environ["PHASE_STUDIO_TEST_JANA_ROOT"] = cls.saved_env
        cls.settings_dir.cleanup()

    def setUp(self):
        self.settings = self.js._qt_imports()["QSettings"]("PhaseStudio", "PhaseStudio")
        self.settings.clear()
        self.settings.sync()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.native_dir = Path(self.tmp.name) / "Jana2020" / "SUPERFLIP"
        self.native_dir.mkdir(parents=True)
        self.native = self.native_dir / "superflip.exe"
        self.native.write_bytes(b"native superflip payload")
        self.dev_dir = Path(self.tmp.name) / "dev_tree"
        self.dev_dir.mkdir()

    def _save(self, key, value):
        self.settings.setValue(key, value)
        self.settings.sync()

    def test_saved_preference_rescues_development_launch(self):
        self._save("inputs/superflip_exe", str(self.native))
        resolved = self.js.resolve_active_jana_superflip(self.dev_dir)
        self.assertEqual(resolved, self.native.resolve())

    def test_stale_preference_still_raises_actionable_error(self):
        self._save("inputs/superflip_exe", str(self.native_dir / "missing.exe"))
        with self.assertRaises(FileNotFoundError) as ctx:
            self.js.resolve_active_jana_superflip(self.dev_dir)
        self.assertIn("PHASE_STUDIO_TEST_JANA_ROOT", str(ctx.exception))

    def test_preference_naming_the_launcher_is_rejected(self):
        launcher = self.native_dir / "Phase_studio.exe"
        launcher.write_bytes(b"launcher")
        self._save("inputs/superflip_exe", str(launcher))
        with self.assertRaises(FileNotFoundError):
            self.js.resolve_active_jana_superflip(self.dev_dir)

    def test_marked_wrapper_preference_is_rejected(self):
        marker = {
            "product": "Phase Studio",
            "version": "2.0.8-development",
            "wrapper": "superflip.exe",
            "original_superflip": "superflip_original.exe",
            "payload_hash": __import__("hashlib").sha256(
                self.native.read_bytes()).hexdigest(),
        }
        (self.native_dir / "phase_studio_integration.json").write_text(
            json.dumps(marker), encoding="utf-8")
        self._save("inputs/superflip_exe", str(self.native))
        with self.assertRaises(FileNotFoundError):
            self.js.resolve_active_jana_superflip(self.dev_dir)

    def test_authoritative_jana_root_still_wins_over_preference(self):
        other = self.native_dir / "superflip.exe"
        self._save("inputs/superflip_exe", str(other))
        jana_root = Path(self.tmp.name) / "Jana2020"
        # PHASE_STUDIO_TEST_JANA_ROOT points the dev launch at the real
        # installation root; its executable outranks any saved preference.
        os.environ["PHASE_STUDIO_TEST_JANA_ROOT"] = str(jana_root)
        try:
            resolved = self.js.resolve_active_jana_superflip(self.dev_dir)
        finally:
            os.environ.pop("PHASE_STUDIO_TEST_JANA_ROOT", None)
        self.assertEqual(resolved, other.resolve())

    def test_edma_falls_back_to_saved_preference(self):
        edma = self.native_dir / "EDMA.exe"
        edma.write_bytes(b"native edma payload")
        empty_root = Path(self.tmp.name) / "empty_jana_root"
        empty_root.mkdir()
        self._save("inputs/edma_exe", str(edma))
        resolved = self.js.resolve_jana_edma(empty_root)
        self.assertEqual(resolved, edma.resolve())
        # A root that carries the program ignores the preference.
        resolved_native = self.js.resolve_jana_edma(Path(self.tmp.name) / "Jana2020")
        self.assertEqual(resolved_native, edma.resolve())


if __name__ == "__main__":
    unittest.main()
