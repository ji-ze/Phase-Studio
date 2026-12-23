"""Phase Studio 2.0.8 — final acceptance capture (Addendum 3.15.10 §9).

Ten screenshots of the actually implemented 2.0.8 interface. All remote
state is controlled: offline model catalogue, fixture .inflip files and
the saved test-fixture backend for execution/result selection. No paid
SharpED inference, no native Superflip/EDMA execution. The reflection
analysis dialog uses real authorized measured data (saved work HKL) so
CC1/2 and resolution statistics are genuine computations, not mocks.

Usage: python packaging/tools/capture_208_final.py [all|wizard|powder|account|pending|completed|selector|viewdata|analysis|comparison|feedback]
"""
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.pop("SHARPED_API_TOKEN", None)

from PySide6.QtCore import QPoint, QRect, QSettings, QSize
from PySide6.QtWidgets import QApplication, QDialog

from phase_studio.ui_style import apply_phase_studio_style
from phase_studio import jana_superflip as js
from phase_studio import app as a

OUT = ROOT / "build/acceptance-208-final"
OUT.mkdir(parents=True, exist_ok=True)

REAL_WORK_HKL = Path(
    "C:/Users/GolemDev/Documents/SharpED_SQUEEZE_Audit/audit/a8_scratch/2241373_work.hkl")


def canonical_fixture(powder: bool) -> Path:
    import importlib.util
    pyc = ROOT / "tests/__pycache__/test_wizard_text_clipping.cpython-314-pytest-9.2.0.pyc"
    spec = importlib.util.spec_from_file_location("twtc", pyc)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    path = m.write_inflip(Path(tempfile.mkdtemp()))
    if powder:
        path.write_text(
            path.read_text(encoding="utf-8").replace(
                "dataformat amplitude", "dataformat intensity fwhm"),
            encoding="utf-8")
    return path


def settle(app, n=25):
    for _ in range(n):
        app.processEvents()


def save(widget, name, width=None, height=None):
    if width and height:
        widget.resize(width, height)
    settle(QApplication.instance())
    path = OUT / (name + ".png")
    assert widget.grab().save(str(path)), f"failed to save {path}"
    print("saved", path)


def build_wizard(app, powder):
    src = canonical_fixture(powder)
    with patch.object(QDialog, "exec", lambda self: QDialog.Rejected):
        w = js._JanaWorkflowWizard([], src)
        w.run()
    w.dialog.show()
    if powder:
        loaded = a.build_hkl_load_result(
            a.build_hkl_analysis_request_from_inflip(src, work_dir=src.parent))
        assert loaded.format_verified, "fixture powder load not verified"
        w.input_reflections = loaded.reflections
        w.hkl_load_result = loaded
    else:
        # (2.0.8 current code) the reflection-filter policy validation reads
        # hkl_load_result.data_mode whenever input readiness is Validated, so
        # the mono fixture must load its reflections exactly like powder.
        loaded = a.build_hkl_load_result(
            a.build_hkl_analysis_request_from_inflip(src, work_dir=src.parent))
        assert loaded.format_verified, "fixture mono load not verified"
        w.input_reflections = loaded.reflections
        w.hkl_load_result = loaded
    w._ensure_models_loaded = lambda **kw: None
    w._ensure_workflow_requirements = lambda **kw: True
    w.model.clear()
    w.model.addItems(["PEAK A (model prediction)", "SEED (cyclic CF)"])
    w.model_cache["loaded"] = True
    w.model_cache["inflight"] = False
    w.model_catalog["values"] = ("PEAK A (model prediction)", "SEED (cyclic CF)")
    w.model_status.setText("2 models · controlled offline catalogue")
    w.connection_status.setText("Connected · offline fixture")
    w.cycles.setValue(3)
    w._sync_powder_availability()
    settle(app)
    if powder:
        assert w.powder_group.isVisibleTo(w.dialog), "powder section not visible"
        w.powder_enabled_checkbox.setChecked(True)
    else:
        assert not w.powder_group.isVisibleTo(w.dialog), "powder section visible for single crystal"
    return w


def main(mode):
    app = QApplication.instance() or QApplication([])
    apply_phase_studio_style(app)
    tmp_settings = Path(tempfile.mkdtemp())
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_settings))

    if mode in ("all", "wizard"):
        w = build_wizard(app, powder=False)
        save(w.dialog, "01_Jana_single_crystal", 1000, 980)
        w.dialog.close()
        w.dialog.deleteLater()
    if mode in ("all", "powder"):
        w = build_wizard(app, powder=True)
        save(w.dialog, "02_Jana_powder", 1000, 980)
        w.dialog.close()
        w.dialog.deleteLater()
    if mode in ("all", "account"):
        w = build_wizard(app, powder=False)
        w.sharped_toggle.setChecked(True)
        settle(app)
        top_left = w.sharped_group.mapTo(w.dialog, QPoint(0, 0))
        height = w.sharped_group.height()
        image = w.dialog.grab().toImage()
        crop = image.copy(QRect(
            QPoint(0, max(0, top_left.y() - 16)),
            QSize(w.dialog.width(), height + 32)))
        path = OUT / "03_SharpED_account.png"
        assert crop.save(str(path)), f"failed to save {path}"
        print("saved", path)
        w.dialog.close()
        w.dialog.deleteLater()

    if mode in ("all", "pending", "completed", "selector", "comparison"):
        import test_jana_completion as fixture
        win, results = fixture.build_window(a, launch_mode="standalone", cycles=3)
        # Feed results through the real completion path so metrics history,
        # default selection and structure viewers are genuinely populated.
        fixture.run_to_completion(win, results, app)
        win._active_run_id = "acceptance-208-final-offline-replay"

        if mode in ("all", "comparison"):
            # Standalone keeps the full three-panel Structure Comparison.
            save(win, "09_Standalone_structure_comparison", 1450, 900)
        if mode in ("all", "pending", "completed", "selector"):
            # Jana Wizard launch: single SharpED viewer, space-group banner.
            win.jana_wizard_context = a.JanaWizardContext(
                launched_from_jana_wizard=True,
                launch_mode="phase_recycling",
                wizard_map_source="deblurred",
            )
            win._apply_jana_comparison_mode()
            win._append_execution_log(
                "Offline replay: fixture cycle maps/models; no new inference.",
                subsystem="Workflow")
            if mode in ("all", "pending"):
                # A genuine pending state: only round-1 results exist while
                # round 2 is running (the fixture preloads all three).
                win.results = [r for r in results if getattr(r, "cycle", 1) == 1]
                win._set_run_status("Running")
                try:
                    win._apply_cycle_progress_state(
                        a.CycleProgressState(2, 3, "SharpED round", 4, 7))
                except Exception as exc:
                    print("cycle progress state unavailable:", exc)
                win._set_overall_progress_text("Round 2 of 3 · SharpED round in progress")
                win._update_structure_views()
                save(win, "04_Jana_execution_pending", 1450, 900)
            if mode in ("all", "completed"):
                win.results = results  # full fixture results for the completed state
                win._set_run_status("Complete")
                try:
                    win._apply_cycle_progress_state(
                        a.CycleProgressState(3, 3, "Finalizing round", 7, 7, complete=True))
                except Exception as exc:
                    print("cycle progress state unavailable:", exc)
                win._set_overall_progress_text("3 of 3 Superflip + SharpED rounds completed")
                win._update_structure_views()
                save(win, "05_Jana_execution_completed", 1450, 900)
            if mode in ("all", "selector"):
                opened = []
                with patch.object(QDialog, "exec", lambda d: opened.append(d) or QDialog.Rejected):
                    win.open_result_selector("jana")
                if opened:
                    dlg = opened[0]
                    try:
                        dlg._rotate_timer.stop()
                        dlg._auto_rotate_button.setChecked(False)
                    except Exception as exc:
                        print("selector extras unavailable:", exc)
                    dlg.show()
                    settle(app)
                    save(dlg, "06_Jana_result_selection", 1450, 900)
                    dlg.close()
        win.timer.stop()
        win.close()

    if mode in ("all", "feedback"):
        import test_jana_completion as fixture
        mf_window, mf_results = fixture.build_window(a, launch_mode="standalone", cycles=2)
        mf_results[1].intensity_correction_avg_change_percent = -3.25
        mf_window.results = mf_results
        mf_window.last_run_config.map_feedback_intensity_enabled = True
        opened = []
        with patch.object(QDialog, "exec", lambda d: opened.append(d) or QDialog.Rejected):
            mf_window.open_result_selector("standalone")
        if opened:
            dlg = opened[0]
            dlg._apply_source("superflip")
            try:
                dlg._rotate_timer.stop()
                dlg._auto_rotate_button.setChecked(False)
            except Exception as exc:
                print("selector extras unavailable:", exc)
            headers = [
                dlg._views["superflip"].table.horizontalHeaderItem(i).text()
                for i in range(dlg._views["superflip"].table.columnCount())
            ]
            assert "Feedback" in headers, "standalone Map Feedback column missing"
            dlg.show()
            settle(app)
            save(dlg, "10_Standalone_map_feedback", 1450, 900)
            dlg.close()
        mf_window.timer.stop()
        mf_window.close()

    if mode in ("all", "viewdata", "analysis"):
        import test_jana_completion as fixture
        win, _results = fixture.build_window(a)
        work = Path(tempfile.mkdtemp())
        if REAL_WORK_HKL.is_file():
            # Real authorized measured data (unmerged, genuine repeats):
            # CC1/2 and resolution-at-I/sigma(I) are computed, not mocked.
            request = a.HklAnalysisRequest(
                mode="hkl", hkl_text=str(REAL_WORK_HKL), jana_text="", ref_text="",
                work_text=str(work), configured_mode=a.REFLECTION_DATA_MODE_INTENSITY,
                metadata=a.CrystalMetadata(
                    cell=__import__("gemmi").UnitCell(
                        6.83470, 11.12320, 13.15130, 90.4790, 93.2687, 102.3556),
                    spacegroup=__import__("gemmi").SpaceGroup("P -1"),
                    spacegroup_hm="P -1",
                    composition="C30 H24 N6 O12 Si2 Cl2",
                    source="Authorized saved measurement (2241373 work list)",
                ))
        else:
            src = win.last_run_config.jana_inflip if win.last_run_config else None
            if src is None or not Path(src).exists():
                src = canonical_fixture(True)
            request = a.build_hkl_analysis_request_from_inflip(src, work_dir=work)
        load = a.build_hkl_load_result(request)
        if mode in ("all", "viewdata"):
            v = win._build_hkl_validation_dialog(load)
            save(v, "07_Standalone_view_data", 1120, 800)
            v.close()
        if mode in ("all", "analysis"):
            # The runtime 'Advanced Analysis' button opens analyze_data_dialog.
            from phase_studio.input_analysis_ui import analyze_data_dialog
            from phase_studio.hkl_diagnostics import cached_analysis
            analysis = cached_analysis(request)
            v = analyze_data_dialog(win, analysis)
            settle(app)
            save(v, "08_Standalone_advanced_analysis", 1120, 800)
            v.close()
        win.timer.stop()
        win.close()


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "all"
    modes = ("all", "wizard", "powder", "account", "pending", "completed",
             "selector", "viewdata", "analysis", "comparison", "feedback")
    if arg in modes:
        main(arg)
    else:
        print("unknown mode:", arg)
        sys.exit(2)
