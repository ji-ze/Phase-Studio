"""2.0.8 Addendum 3.16.25 P0: the powder run banner follows Map contribution.

Regression found during the 2026-12-21 user-testing screenshot session:
changing the powder map contribution did not refresh the footer
run-validation banner nor the primary Run button. The banner kept the stale
"Invalid repartitioning parameters" message (and Run stayed disabled) after
the user raised Map contribution from the blocking 0 % default, and only an
unrelated control (the Enabled toggle) refreshed the state.

Root cause (code review): the banner refresh was wired to
``powder_start_cycle_spin`` and the hidden ``powder_wavelength_spin`` only;
``powder_mix_spin`` and ``powder_mix_slider`` never triggered it. The slider
sync sets the spin with blocked signals, so both controls must be wired
directly.
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))


class PowderBannerRefreshTests(unittest.TestCase):
    """The footer banner and Run button track every Map contribution edit."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtCore import QSettings
        cls.settings = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.settings.cleanup)
        QSettings.setDefaultFormat(QSettings.IniFormat)
        QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, cls.settings.name)
        from PySide6.QtWidgets import QApplication
        from phase_studio.ui_style import apply_phase_studio_style
        cls.qtapp = QApplication.instance() or QApplication([])
        apply_phase_studio_style(cls.qtapp)
        from PySide6.QtWidgets import QDialog
        from test_wizard_text_clipping import write_inflip
        from phase_studio import jana_superflip as js
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        root = Path(cls.tmp.name)
        binaries = root / 'Jana' / 'SUPERFLIP'
        binaries.mkdir(parents=True)
        for binary in ('superflip.exe', 'EDMA.exe'):
            (binaries / binary).write_bytes(b'fixture')
        inflip = write_inflip(root)
        inflip.write_text(inflip.read_text(encoding='utf8').replace(
            'dataformat amplitude', 'dataformat intensity fwhm'), encoding='utf8')
        with patch.object(js, 'application_dir', lambda: binaries), \
                patch.object(QDialog, 'exec', return_value=QDialog.Rejected):
            wizard = js._JanaWorkflowWizard([], inflip)
            wizard.run()
        wizard.dialog.show()
        for _ in range(20):
            cls.qtapp.processEvents()
        wizard.cycles.setValue(3)
        wizard.workflow_state['key'] = js.WORKFLOW_SUPERFLIP_SHARPED
        wizard.model_cache['loaded'] = True
        models = ['PEAK A (model prediction)', 'SEED (cyclic CF)']
        wizard.model_catalog['values'] = tuple(models)
        wizard.model_catalog['provenance'] = 'offline'
        wizard.model.addItems(models)
        wizard.model_policy_error = ''
        wizard._sync_powder_availability()
        wizard.stack.setCurrentWidget(wizard.page2)
        for _ in range(10):
            cls.qtapp.processEvents()
        wizard.powder_wavelength_spin.setValue(1.5406)
        cls.wizard = wizard

    @classmethod
    def tearDownClass(cls):
        cls.wizard.dialog.close()

    def _assert_blocking_state(self):
        banner = self.wizard.run_validation_label.text()
        self.assertIn('Invalid repartitioning parameters', banner)
        self.assertFalse(self.wizard.primary_button.isEnabled())

    def _assert_recovered_state(self):
        banner = self.wizard.run_validation_label.text()
        self.assertNotIn('Invalid repartitioning parameters', banner)
        self.assertTrue(self.wizard.primary_button.isEnabled())

    def setUp(self):
        self.wizard.powder_enabled_checkbox.setChecked(True)
        self.wizard.powder_mix_spin.setValue(0.0)
        for _ in range(10):
            self.qtapp.processEvents()

    def test_banner_refreshes_on_map_contribution_spin(self):
        # 0 % blocks the run (scientific no-op guard, 3.15.12 P0.3).
        self._assert_blocking_state()
        self.wizard.powder_mix_spin.setValue(25.0)
        for _ in range(10):
            self.qtapp.processEvents()
        # The banner and the Run button must follow the edit immediately,
        # without toggling any unrelated control.
        self._assert_recovered_state()

    def test_banner_refreshes_on_map_contribution_slider(self):
        self._assert_blocking_state()
        # A slider drag syncs the spin with blocked signals, so the refresh
        # must also be wired to the slider itself.
        self.wizard.powder_mix_slider.setValue(50)
        for _ in range(10):
            self.qtapp.processEvents()
        self.assertEqual(self.wizard.powder_mix_spin.value(), 50.0)
        self._assert_recovered_state()

    def test_banner_blocks_again_when_contribution_returned_to_zero(self):
        self.wizard.powder_mix_spin.setValue(25.0)
        for _ in range(10):
            self.qtapp.processEvents()
        self._assert_recovered_state()
        self.wizard.powder_mix_spin.setValue(0.0)
        for _ in range(10):
            self.qtapp.processEvents()
        self._assert_blocking_state()


if __name__ == '__main__':
    unittest.main()
