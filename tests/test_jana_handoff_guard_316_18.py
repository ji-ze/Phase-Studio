"""Addendum 3.16.18 §2: no silent charge-flipping fallback in the Jana2020 handoff.

Targeted regression protection of the ACTUAL handoff, not just selector
visibility: with both families present and no handoff-ready SharpED
candidate, the Jana-context dialog must stay on the SharpED family, keep
the primary action disabled, state the unavailability explicitly and
refuse accept(); a restored superflip selection must not reactivate; the
standalone application keeps both families and can hand off / export a
charge-flipping solution.
"""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from dataclasses import replace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PySide6.QtWidgets import QApplication, QDialog
import gemmi

from phase_studio import app as engine
from phase_studio.map_quality import (
    ValidationProfile, profile_definition, recommend_best_result,
)
from phase_studio.result_selection import (
    ResultSelectionDialog, candidate_selection, create_result_preview_host,
)
import test_jana_completion as fixture


class JanaHandoffGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.owns_app = QApplication.instance() is None
        cls.qtapp = QApplication.instance() or QApplication([])
        from phase_studio.ui_style import apply_phase_studio_style
        apply_phase_studio_style(cls.qtapp)
        cls.settings = patch.multiple(engine.IterativeSuperflipPipelineQtGUI,
            load_settings=lambda self: None, save_settings=lambda self: None,
            refresh_sharped_models=lambda self: None)
        cls.settings.start()
        cls.backend, results = fixture.build_window(engine, sharped_maps=True)
        # SharED artifacts unusable, charge-flipping artifacts intact.
        cls.backend.results = [
            replace(r,
                deblur_map=Path(r.deblur_map).with_name('missing_sf.xplor'),
                deblur_edma_cif=Path(r.deblur_edma_cif).with_name('missing_sf.cif'))
            for r in results]
        cls.candidates = engine.result_candidates_from_results(cls.backend.results)
        cls.superflip = [c for c in cls.candidates if c.source == 'superflip']
        cls.sharped = [c for c in cls.candidates if c.source == 'deblurred']
        cls.assertTrue(cls.superflip, 'fixture must produce charge-flipping candidates')
        # The fixture state genuinely matches the guarded scenario.
        assert any(candidate_selection(c, jana=True).ready for c in cls.superflip), \
            'fixture charge-flipping candidates must be handoff-ready'
        assert not any(candidate_selection(c, jana=True).ready for c in cls.sharped), \
            'fixture SharED candidates must not be handoff-ready'

    @classmethod
    def tearDownClass(cls):
        cls.backend.close()
        cls.backend.deleteLater()
        cls.settings.stop()
        if cls.owns_app:
            import shiboken6
            cls.qtapp.processEvents()
            shiboken6.delete(cls.qtapp)

    def _dialog(self, *, jana_context, initial_source=None):
        profile = ValidationProfile.REFERENCE_FREE
        d = ResultSelectionDialog(
            self.backend, self.superflip, self.sharped, profile, profile_definition(profile),
            recommend_best_result(profile, self.superflip),
            recommend_best_result(profile, self.sharped),
            superflip_tab_available=True, sharped_tab_available=True,
            initial_source=initial_source or ('deblurred' if jana_context else 'superflip'),
            map_feedback_intensity_enabled=False,
            jana_context=jana_context,
            preview_host=create_result_preview_host(
                self.backend, gemmi.UnitCell(10, 11, 12, 90, 90, 90), 30, -60),
            parse_structure=engine.parse_cif_atoms, reference_atoms=[],
            source_title=lambda s: s,
        )
        self.addCleanup(d.close)
        self.addCleanup(d.deleteLater)
        return d

    def test_jana_context_never_switches_to_charge_flipping(self):
        d = self._dialog(jana_context=True)
        d.refresh_feedback()
        self.assertEqual(d.active_source, 'deblurred')
        self.assertFalse(d._automatic_fallback)
        # The primary action stays disabled: nothing may be handed off.
        self.assertFalse(d._action_button.isEnabled())
        # The unavailability is stated explicitly.
        self.assertIn('No completed SharpED structure is available',
                      d._warning_callout.text())

    def test_jana_accept_refuses_any_handoff(self):
        d = self._dialog(jana_context=True)
        # Force the worst case by hand: even a superflip selection that some
        # caller pushed in cannot be accepted in the Jana context.
        d._active_source = 'superflip'
        d._views['superflip'].table.selectRow(0)
        candidate = d.selected_candidate
        self.assertEqual(candidate.source, 'superflip')
        d.accept()
        self.assertIsNone(getattr(d, '_accepted_selection', None), 'accept() must not seal a handoff')
        self.assertEqual(d.result(), 0, 'dialog must not be accepted/closed by the guard')
        self.assertIn('cannot be passed to Jana2020', d._warning_callout.text())

    def test_jana_restore_does_not_reactivate_charge_flipping(self):
        d = self._dialog(jana_context=True)
        d.restore_selection({'source': 'superflip', 'mode': 'molecule', 'rotate': True,
                              'candidates': {'superflip': self.superflip[0].candidate_id}})
        self.assertEqual(d.active_source, 'deblurred')

    def test_standalone_keeps_both_families_and_exports(self):
        d = self._dialog(jana_context=False)
        self.assertIn('superflip', d._views)
        self.assertIn('deblurred', d._views)
        # Standalone: the ready charge-flipping solution stays selectable and
        # exportable.
        self.assertEqual(d.active_source, 'superflip')
        self.assertTrue(d.selection_snapshot.ready)
        self.assertTrue(d._action_button.isEnabled())
        view = d._views['superflip']
        view.table.selectRow(0)
        d._render_preview(view.selected)
        d._sync_action_button()
        d.accept()
        self.assertIsNotNone(getattr(d, '_accepted_selection', None))
        self.assertEqual(d._accepted_selection.candidate.source, 'superflip')


if __name__ == '__main__':
    unittest.main()
