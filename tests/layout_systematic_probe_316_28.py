"""(Addendum 3.16.28 §7) systematic layout probe: sizes x DPI x states.

Reproducible automated exploration of a large combination space for the two
most layout-sensitive surfaces (Result Selection, Jana Wizard). The probe is
driven by tests/test_layout_systematic_316_28.py once per DPI scale via
QT_SCALE_FACTOR, mirroring the capture-tool subprocess pattern.

Checks real widget geometries at every size -- footer accessibility, layout
stability (no oscillation), the narrow-mode transition rule, scrollbar
discipline -- never screenshot-derived pixel values (3.16.28 §1/§8/§10).
"""
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
if os.name == 'nt':
    os.environ['QT_QPA_FONTDIR'] = str(
        Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'Fonts')
# Resolve the repository's own phase_studio package first: the venv also
# exposes the PhaseStudio_source copy, and importing that stale build shows a
# modal error report that blocks an unattended offscreen run.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

_failures = []
_checks = 0


def check(name: str, condition: bool, detail: str = "") -> None:
    global _checks
    _checks += 1
    if condition:
        return
    _failures.append(f"{name}: {detail}" if detail else name)
    print(f"FAIL - {name}" + (f" [{detail}]" if detail else ""))


def settle(app, rounds: int = 3) -> None:
    """Flush deferred singleShot(0) layout passes (3.16.28 §6).

    Three rounds are enough for the deferred distribution timer to fire and
    the resulting layout to stabilise; more only re-drives the matplotlib
    preview redraw and multiplies the sweep's cost without new information.
    """
    for _ in range(rounds):
        app.processEvents()


def sweep_result_selection(app, appmod, tjc) -> None:
    from PySide6.QtCore import QPoint, QRect
    from PySide6.QtWidgets import QDialog

    print(f"[probe] building result-selection window from "
          f"{Path(tjc.__file__).resolve().parent.parent.name}", flush=True)
    win, cycle_results = tjc.build_window(appmod, launch_mode="standalone", cycles=3)
    # build_window returns the cycle results separately; the selector reads
    # win.results (same wiring as every test_jana_completion consumer).
    win.results = cycle_results
    print("[probe] window built", flush=True)
    opened = []
    with patch.object(appmod.ResultSelectionDialog, "exec",
                      lambda dialog: opened.append(dialog) or QDialog.Rejected):
        win.open_result_selector("standalone")
    print("[probe] selector opened", flush=True)
    dialog = opened[0]
    dialog.show()
    settle(app)

    def footer_inside() -> tuple[bool, str]:
        # frameGeometry must be re-read after every resize: the dialog clamps
        # to its minimum size and moves on the (offscreen) screen.
        frame = dialog.frameGeometry()
        action = QRect(dialog._action_button.mapToGlobal(QPoint(0, 0)), dialog._action_button.size())
        close = QRect(dialog._close_button.mapToGlobal(QPoint(0, 0)), dialog._close_button.size())
        detail = f"action={action.getRect()} close={close.getRect()} frame={frame.getRect()}"
        ok = (dialog._action_button.isVisible() and dialog._close_button.isVisible()
              and frame.contains(action) and frame.contains(close))
        return ok, detail

    widths = [480, 560, 640, 720, 760, 799, 800, 801, 900, 1024, 1180, 1280, 1420,
              1600, 1920]
    heights = [520, 640, 760, 900, 1027]
    for index, width in enumerate(widths):
        print(f"[probe] result-selection column {index + 1}/{len(widths)} "
              f"at width {width}", flush=True)
        for height in heights:
            label = f"RS {width}x{height}"
            dialog.resize(width, height)
            settle(app)
            ok, detail = footer_inside()
            check(f"{label}: footer actions visible and inside the frame", ok, detail)

            # Layout stability: a second settle pass must not move anything
            # (3.16.28 §8 "no layout oscillation on resize").
            before = (dialog._splitter.orientation(), dialog._splitter.sizes(),
                      dialog._footer.geometry().getRect())
            settle(app)
            after = (dialog._splitter.orientation(), dialog._splitter.sizes(),
                     dialog._footer.geometry().getRect())
            check(f"{label}: layout stable after a second settle pass", before == after,
                  f"{before} -> {after}")

            # The narrow-mode transition derives from the dialog width, not a
            # screenshot: stacked below 800 px, side-by-side at/above it
            # (result_selection.py: _update_narrow_layout compares
            # self.width() against _NARROW_BODY_WIDTH).
            check(f"{label}: splitter orientation follows the width rule",
                  (dialog._splitter.orientation().name == "Vertical")
                  == (dialog.width() < dialog._NARROW_BODY_WIDTH),
                  f"dialog_width={dialog.width()} "
                  f"orientation={dialog._splitter.orientation().name}")

            table = dialog._views[dialog._active_source].table
            if table.isVisible() and table.parentWidget().isVisible():
                check(f"{label}: candidate table keeps zero horizontal scrollbar",
                      table.horizontalScrollBar().maximum() == 0,
                      f"max={table.horizontalScrollBar().maximum()}")

            summary = dialog._summary_line
            if summary.isVisible():
                fm = summary.fontMetrics()
                check(f"{label}: summary line never clipped below one text line",
                      summary.height() >= fm.height(),
                      f"label_h={summary.height()} line_h={fm.height()}")
    dialog.close()
    win.close()
    del win


def sweep_wizard(app, js, qt) -> None:
    from PySide6.QtCore import QSettings, QRect
    from PySide6.QtGui import QScreen
    from PySide6.QtWidgets import QDialog
    from phase_studio.credentials import CredentialStore
    from test_wizard_text_clipping import write_inflip
    import phase_studio.app as engine

    scale = float(os.environ.get('QT_SCALE_FACTOR', '1'))
    base = Path(tempfile.mkdtemp())
    settings_root = base / 'settings'
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(settings_root))
    factory = lambda org, app: QSettings(str(base / (app + '.ini')), QSettings.IniFormat)
    original = js._qt_imports
    js._qt_imports = lambda: original() | {'QSettings': factory}
    js.credential_store = CredentialStore(backend=None)
    engine.QSettings = factory
    engine.IterativeSuperflipPipelineQtGUI.refresh_sharped_models = lambda self: None
    jana = base / 'Jana'
    (jana / 'SUPERFLIP').mkdir(parents=True)
    for name in ('superflip.exe', 'EDMA.exe'):
        (jana / 'SUPERFLIP' / name).write_bytes(b'UI fixture, never executed')
    js.application_dir = lambda: jana
    inflip = write_inflip(base)
    catalog = SimpleNamespace(default_model=js.SHARPED_ITERATIVE_MODEL,
                              models=[js.SHARPED_ONE_CYCLE_MODEL, js.SHARPED_ITERATIVE_MODEL,
                                      'Manual model'])
    with patch.object(QScreen, 'availableGeometry',
                      return_value=QRect(0, 0, int(2560 / scale), int(1400 / scale))), \
         patch.object(QDialog, 'exec', lambda self: QDialog.Rejected), \
         patch.object(js.SharpEDServerClient, 'get_models', return_value=catalog):
        wizard = js._JanaWorkflowWizard([], inflip)
        wizard.run()
        wizard.dialog.show()
        settle(app)

        widths = [700, 800, 900, 1024, 1200]
        heights = [600, 700, 846, 900, 1086]
        for powder in (False, True):
            state = "powder ON" if powder else "powder OFF"
            if powder:
                wizard.powder_enabled_checkbox.setChecked(True)
            else:
                wizard.powder_enabled_checkbox.setChecked(False)
            settle(app)
            for width in widths:
                for height in heights:
                    label = f"Wizard {state} {width}x{height}"
                    wizard.dialog.resize(width, height)
                    settle(app)
                    dialog = wizard.dialog
                    check(f"{label}: cancel button stays visible",
                          wizard.cancel_button.isVisible())
                    check(f"{label}: footer stays fully inside the dialog",
                          wizard.footer.geometry().bottom() < dialog.height(),
                          f"footer_bottom={wizard.footer.geometry().bottom()} "
                          f"dialog_h={dialog.height()}")
                    check(f"{label}: no horizontal scrollbar in the content",
                          wizard.scroll_area.horizontalScrollBar().maximum() == 0)
                    # (3.16.28 §8) when the content cannot fit, controlled
                    # vertical scrolling must be offered -- never clipping.
                    content_short = wizard.content.height() > wizard.scroll_area.viewport().height()
                    if content_short:
                        check(f"{label}: vertical scrollbar available when content overflows",
                              wizard.scroll_area.verticalScrollBar().maximum() > 0,
                              f"content_h={wizard.content.height()} "
                              f"viewport_h={wizard.scroll_area.viewport().height()}")
        # (3.16.27 §2) collapsing the powder section must not keep the
        # expanded height when the user has not pinned a manual size.
        wizard.powder_enabled_checkbox.setChecked(False)
        settle(app)
        collapsed_height = wizard.dialog.height()
        wizard.powder_enabled_checkbox.setChecked(True)
        settle(app)
        expanded_height = wizard.dialog.height()
        wizard.powder_enabled_checkbox.setChecked(False)
        settle(app)
        recollapsed_height = wizard.dialog.height()
        check("wizard: collapsing powder does not keep the expanded height",
              collapsed_height <= expanded_height and abs(recollapsed_height - collapsed_height) <= 2,
              f"collapsed={collapsed_height} expanded={expanded_height} "
              f"recollapsed={recollapsed_height}")
        wizard.dialog.close()


def main() -> int:
    import faulthandler
    faulthandler.dump_traceback_later(240, exit=True)
    from PySide6.QtGui import QFontDatabase
    from PySide6.QtWidgets import QApplication
    from phase_studio.ui_style import apply_phase_studio_style

    app = QApplication.instance() or QApplication([sys.argv[0]])
    for name in ('segoeui.ttf', 'segoeuib.ttf', 'seguisym.ttf'):
        QFontDatabase.addApplicationFont(
            str(Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts' / name))
    apply_phase_studio_style(app)

    import phase_studio.app as appmod
    import phase_studio.jana_superflip as js
    import test_jana_completion as tjc

    # Isolated QSettings: the probe must never touch real user preferences.
    from PySide6.QtCore import QSettings
    settings_root = Path(tempfile.mkdtemp()) / 'settings'
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(settings_root))

    sweep_result_selection(app, appmod, tjc)
    sweep_wizard(app, js, app)

    if _failures:
        print(f"{len(_failures)} of {_checks} systematic layout checks FAILED:")
        for failure in _failures:
            print(f"  - {failure}")
        return 1
    print(f"All {_checks} systematic layout checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
