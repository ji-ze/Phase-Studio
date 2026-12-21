"""2.0.8 Addendum 3.15.12 permanent regression: the P0 functional gates.

Parametrized checks (GUI offscreen, synthetic controlled fixtures, no
native tools, no paid inference):
- P0.2: the Jana2020 result selector is SharpED-only. When no SharpED-derived
  candidate is available (run_sharped disabled, or charge-flipping-only
  results), the selector refuses to open with an actionable error report
  instead of silently falling back to a Superflip solution; the standalone
  selector keeps both families.
- P0.3: powder overlap repartitioning with zero map-ratio mixing is a
  scientific no-op and blocks the wizard run with an actionable message;
  any positive ratio passes the gate.
- P0.4: full SharpED account management lives in the header overflow menu
  (About stays the final action); the connection row keeps a compact,
  flat, hidden-by-default error-only "Fix account…" link.
- P0.6: the space-group provenance element is integrated INTO the dark RUN
  OVERVIEW header itself; no separate strip exists below the header.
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

import test_jana_completion as fixture


class WizardGateTests(unittest.TestCase):
    """P0.3/P0.4 gates in the Jana wizard."""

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
        cls.js = js
        cls.tmp = tempfile.TemporaryDirectory()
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
        cls.tmp.cleanup()

    def setUp(self):
        self.wizard.powder_enabled_checkbox.setChecked(True)

    def test_mix_gate(self):
        # (Addendum 3.16.13) map contribution is presented as 0-100 %;
        # build_options converts back to the preserved backend range 0-1.
        for mix, expect_blocked in ((0.0, True), (0.1, False), (50.0, False), (100.0, False)):
            with self.subTest(mix=mix):
                self.wizard.powder_mix_spin.setValue(mix)
                message = self.wizard._check_run_validity()
                if expect_blocked:
                    self.assertIsNotNone(message)
                    self.assertIn('Map contribution is 0', message)
                    self.assertIn('explicitly disable powder intensity repartitioning', message)
                else:
                    self.assertIsNone(message)

    def test_disabled_repartitioning_ignores_mix_gate(self):
        self.wizard.powder_mix_spin.setValue(0.0)
        self.wizard.powder_enabled_checkbox.setChecked(False)
        try:
            self.assertIsNone(self.wizard._check_run_validity())
        finally:
            self.wizard.powder_enabled_checkbox.setChecked(True)

    def test_overflow_menu_account_entry_before_about(self):
        actions = [action.text() for action in self.wizard.update_menu.menu().actions()]
        self.assertIn('Manage SharpED account…', actions)
        self.assertIn('About Phase Studio', actions)
        self.assertEqual(actions[-1], 'About Phase Studio')
        self.assertLess(actions.index('Manage SharpED account…'), actions.index('About Phase Studio'))

    def test_connection_link_follows_account_state(self):
        button = self.wizard.sharped_account_button
        # (Addendum 3.16.25 §6) the signed-out state shows no inline
        # 'Sign in…' link: the primary button ('Sign in to run…') and the
        # header overflow menu already provide it. The link is
        # error/attention-only.
        self.assertFalse(button.isVisibleTo(self.wizard.dialog))
        cases = (
            ('Stored credentials', 'OK', 'Connected', False),
            ('No credentials', 'Server unreachable', 'Offline', True),
            ('Stored credentials', 'Rejected', 'Invalid token', True),
        )
        from phase_studio import sharped_access
        for credentials, connection, status, expected_visible in cases:
            with self.subTest(status=status), \
                    patch.object(sharped_access, 'account_state',
                                 return_value=(credentials, connection, status)):
                self.wizard._update_account_presentation()
                self.assertEqual(button.isVisibleTo(self.wizard.dialog), expected_visible)

    def test_signed_out_status_is_one_short_word(self):
        # (Addendum 3.16.25 §6) 'Not signed in' without the discovery note;
        # 'Connected' without the authorization suffix. The detail stays in
        # the tooltip. The status must not wrap to three lines at normal
        # width.
        from phase_studio import sharped_access
        for status, expected in (
                ('Not connected', 'Not signed in'),
                ('Connected', 'Connected'),
                ('Credentials available — not yet verified', 'Not verified')):
            with self.subTest(status=status), \
                    patch.object(sharped_access, 'account_state',
                                 return_value=('Securely stored', 'Connected · Authorization verified', status)):
                self.wizard._update_account_presentation()
                self.assertEqual(self.wizard.connection_status.text(), expected)
                self.assertIn('discovery', self.wizard.connection_status.toolTip())


class JanaSelectorGateTests(unittest.TestCase):
    """P0.2: no charge-flipping fallback in the Jana2020 handoff."""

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
        from phase_studio import app as engine
        cls.engine = engine
        cls.backend, cls.results = fixture.build_window(engine)
        cls.backend.results = cls.results

    @classmethod
    def tearDownClass(cls):
        cls.backend.close()
        cls.backend.deleteLater()

    def _open_jana(self):
        from PySide6.QtWidgets import QDialog
        opened = []
        reports = []
        def inspect(dialog):
            opened.append(dialog)
            return QDialog.Rejected
        def record_error(*args, **kwargs):
            reports.append((args, kwargs))
        with patch.object(self.engine.ResultSelectionDialog, 'exec', inspect), \
                patch.object(self.backend, '_show_error_report', side_effect=record_error):
            accepted = self.backend.open_result_selector('jana')
        return accepted, opened, reports

    def test_jana_gate(self):
        original = self.backend._result_candidates
        try:
            # Charge-flipping-only candidate set: the Jana selector must
            # refuse (actionable error, no dialog). Standalone keeps the
            # charge-flipping family available.
            superflip_only = [candidate for candidate in original() if candidate.source == 'superflip']
            self.backend._result_candidates = lambda **kwargs: list(superflip_only)
            for gate in ('superflip_only', 'run_sharped_false'):
                with self.subTest(gate=gate):
                    if gate == 'run_sharped_false':
                        self.backend._result_candidates = lambda **kwargs: list(original())
                        self.backend.last_run_config.run_sharped = False
                    else:
                        self.backend.last_run_config.run_sharped = True
                    accepted, opened, reports = self._open_jana()
                    self.assertFalse(accepted)
                    self.assertEqual(opened, [])
                    # The refusal produced an actionable error report.
                    self.assertTrue(reports)
                    self.assertIn('SharpED', str(reports[0][0][0].title))
            self.backend.last_run_config.run_sharped = True
            self.backend._result_candidates = lambda **kwargs: list(superflip_only)
            from PySide6.QtWidgets import QDialog
            def standalone_inspect(dialog):
                self.assertIn('superflip', dialog._views)
                return QDialog.Rejected
            with patch.object(self.engine.ResultSelectionDialog, 'exec', standalone_inspect):
                # The dialog opens with the charge-flipping family present;
                # the rejected exec means no handoff, which is fine here.
                self.backend.open_result_selector('standalone')
        finally:
            self.backend._result_candidates = original
            self.backend.last_run_config.run_sharped = True

    def test_spacegroup_element_integrated_into_run_overview_header(self):
        win = self.backend
        self.assertFalse(hasattr(win, 'spacegroup_status_banner'))
        win._apply_jana_comparison_mode()
        label = win.spacegroup_status_label
        self.assertTrue(label.isVisibleTo(win))
        header = label.parentWidget()
        self.assertEqual(header.objectName(), 'dashboardHeader')
        # The dark header's first title label is the RUN OVERVIEW banner title.
        from PySide6.QtWidgets import QLabel
        titles = [l.text() for l in header.findChildren(QLabel)]
        self.assertTrue(any(t == 'RUN OVERVIEW' for t in titles))


if __name__ == '__main__':
    unittest.main(verbosity=2)
