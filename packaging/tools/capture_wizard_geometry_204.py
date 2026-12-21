"""Actual offline Wizard navigation, logical geometry assertions and ten captures."""
import os
import sys
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ['PHASE_STUDIO_STARTUP_PROBE'] = '1'
os.environ.pop('SHARPED_API_TOKEN', None)
from PySide6.QtCore import QSettings, QRect, Qt, QPoint
from PySide6.QtGui import QScreen, QFontDatabase, QPainter
from PySide6.QtWidgets import QApplication, QDialog, QToolTip, QLabel
from PySide6.QtTest import QTest
from phase_studio import jana_superflip as js, app as engine
from phase_studio.credentials import CredentialStore
from phase_studio.version import VERSION, display_version
from phase_studio.ui_style import apply_phase_studio_style
from test_wizard_text_clipping import write_inflip

qt = QApplication([])
for name in ('segoeui.ttf', 'segoeuib.ttf', 'seguisym.ttf'):
    QFontDatabase.addApplicationFont(str(Path(os.environ.get('WINDIR', 'C:/Windows')) / 'Fonts' / name))
apply_phase_studio_style(qt)
scale = float(os.environ.get('QT_SCALE_FACTOR', '1'))
out = Path(os.environ.get('PHASE_STUDIO_GEOMETRY_OUTPUT', str(ROOT / ('build/acceptance-wizard-geometry-'+VERSION))))
out.mkdir(parents=True, exist_ok=True)
records = []
capture_enabled = os.environ.get("PHASE_STUDIO_GEOMETRY_CAPTURE", "1") == "1"


def settle():
    for _ in range(35):
        qt.processEvents()


def measure(w, name, expected=None, shot=None):
    settle()
    rect = w.dialog.geometry()
    if expected is not None:
        assert rect == expected, (name, rect, expected)
    assert w.scroll_area.horizontalScrollBar().maximum() == 0, name
    assert w.cancel_button.isVisible(), name
    assert w.footer.geometry().bottom() < w.dialog.height(), name
    records.append(dict(name=name, rect=rect.getRect(), frame=w.dialog.frameGeometry().getRect(),
                        header=w.brand_header.height(), banner=w.context_banner.height(),
                        footer=w.footer.height(), scroll=w.scroll_area.verticalScrollBar().maximum()))
    if shot and capture_enabled:
        QToolTip.hideText()
        assert w.dialog.grab().save(str(out / (shot + '.png')))
    return QRect(rect)


with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp)
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, tmp)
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
    before = inflip.read_bytes()
    catalog = SimpleNamespace(default_model=js.SHARPED_ITERATIVE_MODEL,
                              models=[js.SHARPED_ONE_CYCLE_MODEL, js.SHARPED_ITERATIVE_MODEL, 'Manual model'])
    with patch.object(QScreen, 'availableGeometry', return_value=QRect(0, 0, int(2560 / scale), int(1400 / scale))), \
         patch.object(QDialog, 'exec', lambda self: QDialog.Rejected), \
         patch.object(js.SharpEDServerClient, 'get_models', return_value=catalog):
        w = js._JanaWorkflowWizard([], inflip)
        w.run()
        w.dialog.show()
        settle()
        rect = measure(w, 'initial', shot='01-workflow' if scale == 1 else '09-dpi-125' if scale == 1.25 else None)
        # The compact default is measured within the common preferred cap;
        # the explicit tile/footer visibility checks below remain mandatory.
        # (3.16.17-B) compact wizard: width 720-960 (preferred 880), height
        # floor 450 (user spec: 450-550) instead of the old 960-1040/520+.
        assert 450 <= rect.height() <= min(js._JanaWorkflowWizard.WIZARD_PREFERRED_HEIGHT, int(1400/scale))
        assert js._JanaWorkflowWizard.WIZARD_MIN_WIDTH <= rect.width() <= js._JanaWorkflowWizard.WIZARD_MAX_WIDTH
        assert w.scroll_area.verticalScrollBar().maximum() == 0, (
            w.scroll_area.verticalScrollBar().maximum(), w.content.height(),
            w.scroll_area.viewport().height(), w.page1.minimumSizeHint().height(),
            w.content_layout.contentsMargins(), w.stack.height())
        assert w.update_menu.isVisible() and w.brand_header.isAncestorOf(w.update_menu)
        assert not w.footer.isAncestorOf(w.update_menu)
        from phase_studio.version import VERSION, display_version
        assert w.update_menu.text() == ''
        assert w.header_controls.version_label.text() == 'v' + display_version()
        assert [a.text() for a in w.update_menu.menu().actions() if not a.isSeparator()] == [
            'Check for updates', 'Notify me when new versions are available', 'Manage SharpED account…', 'About Phase Studio']
        # 2.0.8 single-page Wizard: the workflow action tiles this tool used to
        # exercise (original/superflip_sharped/autosolve/professional_mode)
        # were removed; their activation/debounce/disabled semantics no longer
        # exist. Page-2 always-visible configuration coverage lives below and
        # in tests/test_jana_wizard_redesign.py.
        independent = []
        def exec_analysis(dialog):
            dialog.show()
            settle()
            independent.append(dict(title=dialog.windowTitle(), rect=dialog.geometry().getRect()))
            assert dialog.geometry() != rect
            dialog.close()
            return QDialog.Rejected
        for button,name in [(w.validate_hkl_button,'after-hkl-validation'),(w.analyze_completeness_button,'after-hkl-completeness')]:
            button.click()
            for _ in range(1600):
                settle();QTest.qWait(5)
                if getattr(w,'_diagnostic_dialog',None) is not None:break
            diagnostic=w._diagnostic_dialog
            assert diagnostic.isVisible() and diagnostic.parentWidget() is w.dialog
            assert QApplication.activeModalWidget() is diagnostic
            assert w.backing_window_holder['win'] is None
            exec_analysis(diagnostic)
            measure(w,name,rect)
        with patch.object(QDialog, 'exec', exec_analysis):
            from phase_studio.hkl_diagnostics_ui import _detail_dialog, presentation_report
            request = engine.build_hkl_analysis_request_from_inflip(inflip, work_dir=base / 'advanced')
            advanced = _detail_dialog(w.dialog, presentation_report(engine.build_hkl_load_result(request)))
            advanced.exec()
            measure(w, 'after-hkl-advanced', rect)
        assert len(independent) == 3, independent
        w.files_toggle.setChecked(True)
        measure(w, 'input-expanded', rect, '02-input-expanded' if scale == 1 else None)
        w.reference_file.setText('preserved-reference.cif')
        w.model_file.setText('preserved-initial.xplor')
        w.files_toggle.setChecked(False)
        measure(w, 'input-collapsed', rect)
        w.workflow_state['key'] = js.WORKFLOW_SUPERFLIP_SHARPED
        w._workflow_changed()
        w._ensure_models_loaded = lambda **kwargs: None
        # 2.0.8: the single-page Wizard starts on the configuration page, so
        # the old page1->page2 transition and its tooltip-dismiss check have
        # no equivalent left to drive here.
        w.refresh_results.put(('ok', catalog))
        w.refresh_timer.timeout.emit()
        measure(w, 'configuration', rect, '03-configuration' if scale == 1 else None)
        assert w.stack.currentWidget() is w.page2
        w.sharped_toggle.setChecked(True)
        measure(w, 'sharped-expanded', rect, '04-sharped-expanded' if scale == 1 else None)
        w.sharped_toggle.setChecked(False)
        w.refresh_results.put(('ok', catalog))
        w.refresh_timer.timeout.emit()
        measure(w, 'model-refresh', rect)
        status = w.model_status.text()
        # (Addendum 3.16.25 §2) route the pathological catalogue warning
        # through the single writer: a clean live catalogue HIDES the status
        # row, so a bare setText on the hidden label would change nothing and
        # the wrap protection would not be exercised. The writer re-shows the
        # row exactly as a real catalogue error does.
        w._set_model_status('Temporary model-catalogue warning. ' * 120)
        measure(w, 'long-model-status', rect)
        assert w.scroll_area.verticalScrollBar().maximum() > 0
        w._set_model_status(status)
        measure(w, 'restored-model-status', rect)
        assert w.scroll_area.verticalScrollBar().maximum() == 0
        w.model.setCurrentText('Manual model')
        w.model.activated.emit(w.model.currentIndex())
        w.cycles.setValue(5)
        assert w.model.currentText() == 'Manual model'
        w.refresh_results.put(('ok', catalog))
        w.refresh_timer.timeout.emit()
        measure(w, 'manual-model-after-refresh', rect)
        assert w.model.currentText() == 'Manual model'
        # 2.0.8 single-page Wizard: there is no page3 feedback page any more;
        # the powder feedback controls live on page2 and are exercised BEFORE
        # the primary button accepts the dialog.
        w.powder_enabled_checkbox.setChecked(True)
        # (Addendum 3.16.20 §2) auto-mode fits BOTH ways now, and the fixed
        # footer notice is taller than the old button-only chrome: enabling
        # repartitioning may GROW the window a few px to include the inline
        # field warning (this fixture has no verified powder HKL column
        # format, so the parameter controls stay collapsed). Capture the
        # grown rect, keep it stable, then assert disabling SHRINKS back --
        # the old grow-only layout left the grown height as dead space.
        measure(w, 'feedback-enabled', None, '07-powder-feedback' if scale == 1 else None)
        enabled_rect = w.dialog.geometry()
        assert enabled_rect.height() >= rect.height()
        w.powder_wavelength_spin.setValue(1.5406)
        measure(w, 'feedback-manual-wavelength', enabled_rect)
        w.powder_enabled_checkbox.setChecked(False)
        measure(w, 'feedback-disabled', rect, '05-feedback-disabled' if scale == 1 else None)
        # 2.0.8: the back button stays constructed but hidden -- there is no
        # page to go back to in the single-page flow.
        assert not w.back_button.isVisibleTo(w.dialog)
        assert w.cycles.value() == 5 and w.model.currentText() == 'Manual model'
        assert w.reference_file.text() == 'preserved-reference.cif'
        assert w.model_file.text() == 'preserved-initial.xplor'
        if scale == 1:
            w.update_menu.menu().popup(w.update_menu.mapToGlobal(w.update_menu.rect().bottomLeft()))
            settle()
            assert w.update_menu.menu().isVisible()
            measure(w, 'version-menu', rect, '08-version-menu')
            # A popup is a separate native surface, not a child of grab().
            # Composite the actual two Qt surfaces at their logical position.
            menu = w.update_menu.menu()
            point = QPoint(w.dialog.width() - menu.width() - 8, w.brand_header.height() - 5)
            menu.move(w.dialog.mapToGlobal(point))
            pixmap = w.dialog.grab()
            painter = QPainter(pixmap)
            painter.drawPixmap(point, menu.grab())
            painter.end()
            if capture_enabled:
                assert pixmap.save(str(out / '08-version-menu.png'))
            w.update_menu.menu().hide()
        w.dialog.resize(920, 700)
        w.dialog.move(80, 60)
        # (Addendum 3.16.20 §2) simulate the USER resize: a real
        # window-system resize is spontaneous and marks the height as
        # user-chosen (locked against later auto fits); the harness's
        # programmatic resize() is not spontaneous, so set the same marker
        # or the reopen below would legitimately re-fit the saved height.
        w._dialog_height_user_chosen = True
        resized = measure(w, 'user-resized')
        # 2.0.8: the primary button accepts the dialog with the recycle
        # action; there is no separate feedback page to measure afterwards.
        # The run preflight needs a SharpED token configured at all (the
        # model catalogue itself is the patched offline fixture above).
        w.api_token.setText('offline-fixture-token')
        w.primary_button.click()
        settle()
        assert w.result['action'] == 'recycle'
        assert not w.dialog.isVisible()
        w.dialog.done(QDialog.Rejected)
        settle()
        saved = w.settings.value('wizard/windowGeometry')
        assert saved
        w2 = js._JanaWorkflowWizard([], inflip)
        w2.run()
        w2.dialog.show()
        settle()
        assert w2.dialog.geometry() == resized, (w2.dialog.geometry(), resized)
        w2.dialog.close()
        with patch.object(QScreen, 'availableGeometry', return_value=QRect(0, 0, int(1366 / scale), int(768 / scale))):
            narrow = js._JanaWorkflowWizard([], inflip)
            narrow.run()
            narrow.dialog.show()
            small = measure(narrow, 'constrained', shot='10-dpi-150-constrained' if scale == 1.5 else None)
            assert narrow.dialog.frameGeometry().left() >= 0
            assert narrow.dialog.frameGeometry().top() >= 0
            assert narrow.dialog.frameGeometry().right() < int(1366 / scale)
            assert narrow.dialog.frameGeometry().bottom() < int(768 / scale)
            narrow._ensure_models_loaded = lambda **kwargs: None
            narrow.workflow_state['key'] = js.WORKFLOW_SUPERFLIP_SHARPED
            narrow._workflow_changed()
            measure(narrow, 'constrained-configuration', small)
            narrow.sharped_toggle.setChecked(True)
            measure(narrow, 'constrained-expanded', small)
            # 2.0.8: accepting from the constrained layout still yields the
            # recycle action without leaving the available screen area.
            # A fresh wizard instance needs its own offline catalogue
            # fixture before the run validation can accept it.
            narrow.refresh_results.put(('ok', catalog))
            narrow.refresh_timer.timeout.emit()
            narrow.api_token.setText('offline-fixture-token')
            narrow.primary_button.click()
            settle()
            assert narrow.result['action'] == 'recycle'
            narrow.dialog.close()
        assert inflip.read_bytes() == before
        # (Addendum 3.16.25 §6) two footer heights are legitimate: with the
        # validation banner visible (a catalogue/account check in flight,
        # e.g. 'Checking model availability…' on a fresh wizard) and with
        # the banner hidden in the settled signed-out state. The brand
        # header and the context banner must stay identical in every state
        # and the footer must never vary beyond these two heights.
        assert len({(r['header'], r['banner']) for r in records}) == 1, records
        assert len({r['footer'] for r in records}) <= 2, records
        (out / ('geometry-' + str(scale) + '.json')).write_text(json.dumps(records, indent=2), encoding='utf8')
        (out / ('independent-' + str(scale) + '.json')).write_text(json.dumps(independent, indent=2), encoding='utf8')
print('PASS real navigation, disclosure, model completion, feedback, resize, persistence and constrained screen', scale)
