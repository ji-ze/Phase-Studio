"""Phase Studio 2.0.8 — offline UI acceptance capture (Addendum 3.15.9, item 2).

Six screenshots of the actually implemented 2.0.8 interface. All remote
state is controlled: offline model catalogue, fixture .inflip files, and
the saved test-fixture backend for execution/result-selection. No paid
SharpED inference, no native Superflip/EDMA execution.

Usage: python packaging/tools/capture_208.py [all|wizard|powder|execution|selector|viewdata|analysis]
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

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication, QDialog

from phase_studio.ui_style import apply_phase_studio_style
from phase_studio import jana_superflip as js
from phase_studio import app as a


def canonical_fixture(powder: bool) -> Path:
    """Reuse the wizard test fixture (test_wizard_text_clipping.write_inflip,
    now only available as a compiled test module) with its canonical
    Jana2020 .inflip header; powder variant swaps in FWHM dataformat."""
    import importlib.util
    import tempfile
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

OUT = ROOT / "build/acceptance-208-development"
OUT.mkdir(parents=True, exist_ok=True)

POWDER_INFLIP = """title 2.0.8 powder acceptance fixture
perform CF
outputformat xplor
dimension 3
cell 10.0 12.0 14.0 90.0 90.0 90.0
spacegroup P1
composition C6
dataformat intensity fwhm
fbegin
1 0 0 120.0 5.0 0.010
0 1 0 88.0 4.0 0.011
0 0 1 64.0 3.5 0.012
1 1 0 45.0 3.0 0.013
endf
"""

SINGLE_INFLIP = """title 2.0.8 single-crystal acceptance fixture
perform CF
outputformat xplor
dimension 3
cell 10.0 12.0 14.0 90.0 90.0 90.0
spacegroup P1
composition C6
dataformat amplitude phase dummy
fbegin
1 0 0 120.0 0.10 2.0
0 1 0 88.0 0.20 3.0
0 0 1 64.0 0.30 2.5
1 1 0 45.0 0.05 4.0
endf
"""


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


def wizard_shot(app, name, powder):
    src = canonical_fixture(powder)
    with patch.object(QDialog, "exec", lambda self: QDialog.Rejected):
        w = js._JanaWorkflowWizard([], src)
        w.run()
    w.dialog.show()
    if powder:
        # Mirror the verified-load path from tests/test_map_feedback_applicability.py:
        # a genuine build_hkl_load_result over the fixture, never a guessed mode.
        loaded = a.build_hkl_load_result(
            a.build_hkl_analysis_request_from_inflip(src, work_dir=src.parent))
        assert loaded.format_verified, "fixture powder load not verified"
        w.input_reflections = loaded.reflections
        w.hkl_load_result = loaded
    else:
        w.hkl_load_result = None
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
    save(w.dialog, name, 1000, 980)
    w.dialog.close()
    w.dialog.deleteLater()


def main(mode):
    app = QApplication.instance() or QApplication([])
    apply_phase_studio_style(app)
    tmp_settings = Path(tempfile.mkdtemp())
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_settings))

    if mode in ("all", "wizard"):
        wizard_shot(app, "01_wizard_single_crystal", powder=False)
    if mode in ("all", "powder"):
        wizard_shot(app, "02_wizard_powder", powder=True)
    if mode in ("all", "viewdata", "analysis"):
        import test_jana_completion as fixture
        win, _results = fixture.build_window(a)
        src = win.last_run_config.jana_inflip if win.last_run_config else None
        if src is None or not Path(src).exists() or "cell " not in Path(src).read_text(encoding="utf-8", errors="replace"):
            src = canonical_fixture(True)
        work = Path(tempfile.mkdtemp())
        request = a.build_hkl_analysis_request_from_inflip(src, work_dir=work)
        load = a.build_hkl_load_result(request)
        if mode in ("all", "viewdata"):
            v = win._build_hkl_validation_dialog(load)
            save(v, "05_view_data", 1120, 800)
            v.close()
        if mode in ("all", "analysis"):
            from phase_studio.hkl_diagnostics import cached_analysis
            v = win._build_hkl_completeness_dialog(cached_analysis(request))
            save(v, "06_analyze_data", 1120, 900)
            v.close()
        win.timer.stop()
        win.close()
    if mode in ("all", "execution", "selector"):
        import test_jana_completion as fixture
        win, results = fixture.build_window(a)
        win.results = results
        win._active_run_id = "acceptance-208-offline-replay"
        win._set_run_status("Complete")
        try:
            win._apply_cycle_progress_state(
                a.CycleProgressState(3, 3, "Finalizing round", 7, 7, complete=True))
        except Exception as exc:  # pragma: no cover - diagnostic capture
            print("cycle progress state unavailable:", exc)
        win._append_execution_log(
            "Offline replay: fixture cycle 3 map/model pairs; no new inference.",
            subsystem="Workflow")
        win._set_overall_progress_text("3 of 3 Superflip + SharpED rounds completed")
        if mode in ("all", "execution"):
            save(win, "03_execution_screen", 1450, 900)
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
                save(dlg, "04_result_selection", 1450, 900)
                dlg.close()
        win.timer.stop()
        win.close()


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "all"
    for m in ("all", "wizard", "powder", "execution", "selector", "viewdata", "analysis"):
        if arg == m:
            main(m)
            break
    else:
        print("unknown mode:", arg)
        sys.exit(2)
