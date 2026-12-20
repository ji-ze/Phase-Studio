"""(Addendum 3.16.20 §5) Run Overview pending state: while a round runs and
no structure exists yet, the future-viewer space shows the real scientific
workflow steps derived from the pipeline's own stage reports; the viewer
returns in place once the first structure exists. No fake progress: step
states come only from CycleProgressState emissions."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


class RunOverviewStepsPanel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        from phase_studio.ui_style import apply_phase_studio_style
        cls._owns_application = QApplication.instance() is None
        cls.qtapp = QApplication.instance() or QApplication([])
        apply_phase_studio_style(cls.qtapp)

    @classmethod
    def tearDownClass(cls):
        if cls._owns_application:
            import shiboken6
            cls.qtapp.processEvents()
            shiboken6.delete(cls.qtapp)
            cls.qtapp = None

    def setUp(self):
        from phase_studio import app as engine
        self.engine = engine
        self.temp = tempfile.TemporaryDirectory()
        self.patches = [patch.object(engine.IterativeSuperflipPipelineQtGUI, method, lambda self: None)
                        for method in ("save_settings", "load_settings", "refresh_sharped_models")]
        for item in self.patches:
            item.start()
        self.window = engine.IterativeSuperflipPipelineQtGUI()
        self.window._active_run_id = "current-test-run"
        self.qtapp.processEvents()

    def tearDown(self):
        from PySide6.QtCore import QCoreApplication, QEvent
        self.window.close()
        self.window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.qtapp.processEvents()
        for item in reversed(self.patches):
            item.stop()
        self.temp.cleanup()

    def _state(self, **overrides):
        base = dict(
            cycle_index=1, cycle_total=3, stage_name="Superflip", stage_index=2,
            stage_total=5, detail="charge flipping", busy=False, complete=False,
            stage_names=("Preparing cycle", "Superflip", "SharpED",
                         "EDMA · Superflip map", "Finalizing cycle"),
        )
        base.update(overrides)
        return self.engine.CycleProgressState(**base)

    def _step_names(self):
        rows = self.window.run_steps_rows
        names = []
        for index in range(rows.count()):
            widget = rows.itemAt(index).widget()
            labels = widget.findChildren(type(self.window.run_steps_round_label))
            # (Addendum 3.16.20 §5) step markers are drawn pixmaps; their
            # machine-readable state lives in the 'step_state' property.
            texts = [str(label.property("step_state") or label.text())
                     for label in labels]
            names.append(texts)
        return names

    def test_pending_run_shows_real_workflow_steps(self):
        window = self.window
        window._run_status = "RUNNING"
        window._apply_cycle_progress_state(self._state())
        window._update_structure_views()
        self.qtapp.processEvents()
        self.assertTrue(window.run_steps_overview.isVisibleTo(window))
        self.assertFalse(window.structure_canvas.isVisibleTo(window))
        self.assertFalse(window._structure_review_row.isVisibleTo(window))
        rows = self._step_names()
        self.assertEqual(len(rows), 5)
        self.assertIn("Reflection data preparation", rows[0])
        self.assertIn("Superflip charge flipping", rows[1])
        self.assertIn("Charge flipping", rows[1])  # active detail shown
        self.assertIn("SharpED map enhancement", rows[2])
        self.assertIn("EDMA peak analysis · charge-flipping map", rows[3])
        self.assertIn("Finalizing results", rows[4])
        # Round counter reflects the real round.
        self.assertEqual(window.run_steps_round_label.text(), "Round 1 of 3")
        # Stage 1 completed, stage 2 active: reflected in the marker states.
        self.assertTrue(rows[0][0].startswith("completed"))
        self.assertTrue(rows[1][0].startswith("active"))
        self.assertTrue(rows[4][0].startswith("pending"))

    def test_first_structure_returns_viewer_in_place(self):
        window = self.window
        window._run_status = "RUNNING"
        window._apply_cycle_progress_state(self._state())
        window._update_structure_views()
        self.qtapp.processEvents()
        self.assertTrue(window.run_steps_overview.isVisibleTo(window))
        # First SharpED structure becomes available (a minimal valid site).
        import numpy as np
        atom = self.engine.AtomSite("Pb1", "Pb", np.array([0.1, 0.2, 0.3]))
        window.deblur_atoms_for_plot = [atom]
        window._update_structure_views()
        self.qtapp.processEvents()
        self.assertFalse(window.run_steps_overview.isVisibleTo(window))
        self.assertTrue(window.structure_canvas.isVisibleTo(window))
        self.assertTrue(window._structure_review_row.isVisibleTo(window))

    def test_terminal_state_hides_steps(self):
        window = self.window
        window._run_status = "RUNNING"
        window._apply_cycle_progress_state(self._state())
        window._update_structure_views()
        self.qtapp.processEvents()
        self.assertTrue(window.run_steps_overview.isVisibleTo(window))
        window._run_status = "ERROR"
        window._update_structure_views()
        self.qtapp.processEvents()
        self.assertFalse(window.run_steps_overview.isVisibleTo(window))


    def test_stale_stage_events_do_not_regress_status(self):
        """(Addendum 3.16.20 §6) a late Superflip reader line arriving after
        the pipeline advanced to the SharpED stage must not pull the status
        line back to 'Superflip'."""
        window = self.window
        window._run_status = "RUNNING"
        window._apply_cycle_progress_state(self._state())
        window._apply_cycle_progress_state(self._state(
            stage_index=3, stage_name="SharpED", detail="preparing upload", busy=True))
        # Stale event from Superflip's reader thread (stage 2 < stage 3).
        window._apply_cycle_progress_state(self._state(
            stage_index=2, stage_name="Superflip", detail="running", busy=True))
        self.qtapp.processEvents()
        self.assertIn("SharpED", window.current_cycle_detail.text())
        self.assertNotIn("Superflip", window.current_cycle_detail.text())
        self.assertIn("SharpED map enhancement",
                      [row[1] for row in self._step_names()])
        # The steps panel keeps the authoritative (newest) active stage.
        markers = [row[0] for row in self._step_names()]
        self.assertTrue(markers[1].startswith("completed"))


    def test_no_fake_completion_before_pipeline_reports(self):
        window = self.window
        window._run_status = "RUNNING"
        window._apply_cycle_progress_state(self._state(stage_index=1, stage_name="Preparing cycle", detail=""))
        window._update_structure_views()
        self.qtapp.processEvents()
        rows = self._step_names()
        # Nothing is completed while the first stage is still active.
        for row in rows:
            self.assertNotIn("completed", row[0])


if __name__ == "__main__":
    unittest.main()
