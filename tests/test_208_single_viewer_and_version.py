"""Permanent 2.0.8 regression guards: single SharpED viewer in Jana-origin
execution (Addendum 3.15.13) and the user-facing display version.

The Jana Wizard's execution window must show exactly ONE full-width
SharpED structure viewer -- no Superflip "Charge-flipping solution"
panel, no duplicate/orphaned viewer controls, a centered pending state
before inference completes -- while internal Superflip computation and
the standalone comparison viewers stay untouched. User-facing surfaces
show the display version ("2.0.8"); full development provenance stays in
About/diagnostics via the central version authority.
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


class SingleSharpedViewerAndDisplayVersion(unittest.TestCase):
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
        from phase_studio.autosolve_window import AutosolveWindow
        self.engine = engine
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.patches = [patch.object(engine.IterativeSuperflipPipelineQtGUI, method, lambda self: None)
                        for method in ("save_settings", "load_settings", "refresh_sharped_models")]
        for item in self.patches:
            item.start()
        self.backend = engine.IterativeSuperflipPipelineQtGUI()
        self.backend._active_run_id = "current-test-run"
        self.backend.jana_wizard_context = engine.JanaWizardContext(launched_from_jana_wizard=True, launch_mode="phase_recycling")
        self.backend.autosolve_is_jana = lambda: True
        self.window = AutosolveWindow(self.backend, "A", workflow_name="Superflip + SharpED")
        self.window._refresh_timer.stop()
        self.window._rotate_timer.stop()
        self.window.auto_rotate_button.setChecked(False)
        self.window.show()
        self.window.resize(1400, 950)
        self.settle()

    def tearDown(self):
        from PySide6.QtCore import QCoreApplication, QEvent
        self.window.close()
        self.backend.review_edma_executor.cancel_all()
        self.backend.close()
        self.window.deleteLater()
        self.backend.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.qtapp.processEvents()
        for item in reversed(self.patches):
            item.stop()
        self.temp.cleanup()

    def settle(self):
        for _ in range(8):
            self.qtapp.processEvents()
        self.window.structure_canvas.draw()

    def _result(self):
        from phase_studio.map_quality import MapQualityMetrics
        def cif(name, coordinates):
            path = self.root / name
            path.write_text("data_test\n_cell_length_a 60\n_cell_length_b 60\n_cell_length_c 60\n"
                "_cell_angle_alpha 90\n_cell_angle_beta 90\n_cell_angle_gamma 90\n_space_group_name_H-M_alt 'P 1'\n"
                "loop_\n_atom_site_label\n_atom_site_type_symbol\n_atom_site_fract_x\n_atom_site_fract_y\n_atom_site_fract_z\n"
                + "\n".join(f"C{i+1} C {x/60:.9f} {y/60:.9f} {z/60:.9f}" for i,(x,y,z) in enumerate(coordinates)), encoding="utf8")
            return path
        dense = cif("dense.cif", [(10+x*1.4,10+y*1.4,10+z*1.4) for x in range(5) for y in range(4) for z in range(3)])
        elongated = cif("elongated.cif", [(10+i*1.4,10+(i%2)*.3,10) for i in range(24)])
        maps = [self.root / name for name in ("sf.xplor", "db.xplor")]
        for path in maps:
            path.write_text("closed map identity fixture", encoding="utf8")
        result = self.engine.CycleResult(cycle=1, model_source="none", model_in=None, model_metric=None,
            superflip_map=maps[0],superflip_edma_cif=dense,superflip_metric=None,
            deblur_map=maps[1],deblur_edma_cif=elongated,deblur_metric=None,
            sharped_model="SEED (cyclic CF)",superflip_quality=MapQualityMetrics(),deblur_quality=MapQualityMetrics(),
            superflip_edma_sigma=.5,deblur_edma_sigma=.5,run_id="current-test-run")
        self.backend.results = [result]
        return result

    def test_jana_execution_has_single_sharped_viewer_and_version(self):
        """One full-width SharpED viewer, centered pending state, no orphaned
        Superflip controls; user-facing title and badge show 2.0.8."""
        from phase_studio import autosolve_review as guided
        from phase_studio.version import display_version

        # Window title uses the display version, not the provenance string.
        self.assertEqual(self.window.windowTitle(), "Phase Studio 2.0.8 — Superflip + SharpED")
        self.assertEqual(display_version(), "2.0.8")

        result = self._result()
        pending_cif = self.root / "pending.cif"
        saved = result.deblur_edma_cif
        result.deblur_edma_cif = pending_cif
        self.window._refresh_tick(); self.settle()
        # Exactly one viewer -- the SharpED "Initial atomic model" panel --
        # with a centered pending state; never a Superflip structure.
        self.assertEqual(len(self.window.structure_axes), 1)
        self.assertEqual(len(self.window._structure_interactive_axes), 0)
        self.assertNotIn(guided.ROLE_OBSERVED, self.window.review_columns)
        self.assertIn(guided.ROLE_PREDICTED, self.window.review_columns)
        texts = " ".join(text.get_text() for text in self.window.structure_axes[0].texts)
        self.assertIn("Waiting for", texts)
        # No leftover Superflip viewer navigation controls exist anywhere.
        self.assertEqual(set(self.window._cycle_combos), {guided.ROLE_PREDICTED})
        self.assertEqual(len(self.window.formula_labels), 1)
        self.assertEqual(len(self.window.edma_threshold_labels), 1)

        # Completed round: the correct SharpED-derived structure loads for
        # the round, is framed, and the controls are enabled.
        result.deblur_edma_cif = saved
        self.window._refresh_tick(); self.settle()
        self.assertEqual(len(self.window._structure_interactive_axes), 1)
        axis = self.window._structure_interactive_axes[0]
        self.assertEqual(self.window._axis_roles[axis], guided.ROLE_PREDICTED)
        self.assertEqual(self.window._last_panels[guided.ROLE_PREDICTED].cycle, 1)
        self.assertTrue(self.window.review_columns[guided.ROLE_PREDICTED]["fullscreen"].isEnabled())
        # Internal Superflip computation artifacts are untouched and remain
        # the source handed to SharpED.
        self.assertTrue(Path(result.superflip_map).is_file())
        self.assertTrue(Path(result.superflip_edma_cif).is_file())
        self.assertEqual(result.superflip_map.read_text(), "closed map identity fixture")

    def test_user_facing_version_is_display_version_and_about_keeps_provenance(self):
        """Central version authority: user-facing badge shows 2.0.8 while
        the full development provenance stays in About and VERSION."""
        from PySide6.QtWidgets import QLabel
        from phase_studio.ui_branding import create_phase_studio_brand_header
        from phase_studio.version import VERSION, display_version

        self.assertEqual(VERSION, "2.0.8-development")
        self.assertEqual(display_version(), "2.0.8")
        self.assertEqual(display_version("2.0.8"), "2.0.8")
        # The shared brand header badge (main window, wizard, result
        # selector, execution window) shows the display version.
        header = create_phase_studio_brand_header()
        badge = header.findChild(QLabel, "versionBadge")
        self.assertIsNotNone(badge)
        self.assertEqual(badge.text(), "2.0.8")
        self.assertIn(display_version(), badge.toolTip())
        self.assertNotIn("-development", badge.toolTip())
        # The About dialog keeps the full provenance string in its
        # collapsible build diagnostics (default collapsed).
        about_source = Path(__file__).resolve().parents[1] / "phase_studio" / "about_ui.py"
        text = about_source.read_text(encoding="utf8")
        self.assertIn("version.VERSION", text)
        header.deleteLater()

    def test_application_header_menu_label_shows_display_version(self):
        """The wizard/main-window header menu (install_application_header_menu)
        replaced the blue badge with a gray label; that label must show the
        display version, never the internal -development provenance."""
        from PySide6.QtWidgets import QDialog, QLabel
        from phase_studio.ui_branding import create_phase_studio_brand_header
        from phase_studio.update_ui import install_application_header_menu
        from phase_studio.version import VERSION, display_version

        header = create_phase_studio_brand_header()
        dialog = QDialog()
        controls = install_application_header_menu(
            header, dialog, about=lambda: None, mode="jana", automatic=False)
        label = header.findChild(QLabel, "applicationVersionLabel")
        self.assertIsNotNone(label)
        self.assertEqual(label.text(), "v" + display_version())
        self.assertNotIn("-development", label.text())
        # User-facing surfaces (accessibility, tooltip) show the display
        # version; provenance stays in About diagnostics, the run log and
        # --build-id only.
        self.assertIn(display_version(), label.accessibleName())
        self.assertNotIn("-development", label.accessibleName())
        self.assertIn(display_version(), label.toolTip())
        self.assertNotIn("-development", label.toolTip())
        # The interactive blue badge is replaced by the controls row.
        badge = header.findChild(QLabel, "versionBadge")
        self.assertTrue(badge.isHidden() or badge is None)
        controls.deleteLater()
        dialog.deleteLater()
        header.deleteLater()


if __name__ == "__main__":
    unittest.main()
