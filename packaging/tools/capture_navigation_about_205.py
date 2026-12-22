"""Real Qt interaction/captures; remote states are explicit controlled fixtures.

2.0.8 adaptation: the Jana workflow wizard is a single processing page (no
workflow tiles, no map-feedback page3, no back navigation). The primary button
runs the preflight directly; map-feedback completion checkboxes no longer
exist and only the powder repartitioning control remains.
"""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT/'tests')]
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ['PHASE_STUDIO_STARTUP_PROBE'] = '1'
os.environ.pop('SHARPED_API_TOKEN', None)
from PySide6.QtCore import QPoint, QSettings, QRect, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QScreen
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog
from phase_studio import jana_superflip as js, update_ui
from phase_studio.about_ui import AboutDialog, RELEASES_URL, show_about_dialog
from phase_studio.credentials import CredentialStore
from phase_studio.sharped_access import SharpEDAccessDialog
from phase_studio.ui_style import apply_phase_studio_style
from test_wizard_text_clipping import write_inflip

scale = float(os.environ.get('QT_SCALE_FACTOR', '1'))
out = ROOT/'build/acceptance-navigation-about-2.0.5'/f'scale-{scale}'
out.mkdir(parents=True, exist_ok=True)
app = QApplication([])
apply_phase_studio_style(app)
area = QRect(0, 0, int(1920/scale), int(1040/scale))
records = {}


def settle():
    for _ in range(30): app.processEvents()


def capture(name, widget):
    settle()
    assert widget.grab().save(str(out/(name+'.png')))
    records[name] = dict(rect=widget.geometry().getRect(), dpr=widget.devicePixelRatioF(),
                         fixture='Synthetic input; controlled remote catalogue/account states; no inference')


with tempfile.TemporaryDirectory() as temporary, patch.object(QScreen, 'availableGeometry', return_value=area):
    base = Path(temporary)
    factory = lambda org, name: QSettings(str(base/(name+'.ini')), QSettings.IniFormat)
    state = update_ui.UpdateState(factory('PhaseStudio', 'updates'), base/'update.lock')
    state.set_enabled(False)
    app._phase_studio_updates = update_ui.UpdateService(app, state=state, automatic_allowed=False)
    source = write_inflip(base)
    original = source.read_bytes()
    jana = base/'Jana'
    (jana/'SUPERFLIP').mkdir(parents=True)
    for name in ('superflip.exe', 'EDMA.exe'):
        (jana/'SUPERFLIP'/name).write_bytes(b'Offline path fixture; never executed')
    store = CredentialStore(backend=None)
    imports = js._qt_imports
    response = dict(provenance='offline', fail=False,
                    models=[js.SHARPED_ONE_CYCLE_MODEL, js.SHARPED_ITERATIVE_MODEL, 'Long manual model fixture'])

    def models(_client):
        if response['fail']: raise TimeoutError('Controlled catalogue timeout')
        return SimpleNamespace(models=list(response['models']), default_model=response['models'][0],
                               provenance=response['provenance'])

    def pump(w):
        deadline = time.monotonic()+5
        while w.model_cache['inflight']:
            settle();w.refresh_timer.timeout.emit();QTest.qWait(5)
            assert time.monotonic() < deadline
        settle()

    with patch.object(js, '_qt_imports', lambda: imports()|{'QSettings': factory}), \
            patch.object(js, 'credential_store', store), \
            patch.object(js, 'application_dir', lambda: jana), \
            patch.object(js.SharpEDServerClient, 'get_models', models), \
            patch.object(QDialog, 'exec', lambda self: QDialog.Rejected):
        w = js._JanaWorkflowWizard([], source)
        w.run();w.dialog.show();settle()
        assert not hasattr(w,'observed_threshold')
        assert w._observed_filter_threshold() == 0
        assert '432 HKL records' in w.reflections_value.text()
        capture('01-workflow', w.dialog)
        # 2.0.8: the wizard opens directly on the single processing page and
        # the automatic model fetch is already in flight from construction;
        # the 2.0.5 workflow tiles no longer exist.
        pump(w)
        assert w.stack.currentWidget() is w.page2
        w.cycles.setValue(1);settle()
        assert w.primary_button.text() == 'Run phasing'
        # (3.16.17-B) the old processing_progress strip was removed in the
        # wizard compaction. (Addendum 3.16.25 §2) the redundant subtitle
        # "Configure charge flipping and SharpED processing." is gone for
        # the Superflip + SharpED workflow: the heading alone carries the
        # section and must not keep reserved vertical space.
        assert w.context_subtitle_label.text() == ''
        assert not w.context_subtitle_label.isVisible()
        assert w.model.currentText() == js.SHARPED_ONE_CYCLE_MODEL
        capture('02-one-cycle-peak', w.dialog)
        for count in (2, 3):
            w.cycles.setValue(count)
            assert w.primary_button.text() == 'Run phasing'
            assert w.model.currentText() == js.SHARPED_ITERATIVE_MODEL
        capture('03-three-cycle-seed', w.dialog)
        w.model.setCurrentIndex(2);w.model.activated.emit(2)
        w.model.setFocus();QTest.keyClick(w.model, Qt.Key_Home)
        QTest.keyClick(w.model, Qt.Key_End)
        assert w.model.currentIndex() == 2
        QTest.mouseClick(w.model, Qt.LeftButton, pos=QPoint(w.model.width()-8, w.model.height()//2))
        settle();assert w.model.view().isVisible()
        w.model.hidePopup()
        w.model.setEnabled(False);settle()
        QTest.mouseClick(w.model, Qt.LeftButton, pos=QPoint(w.model.width()-8, w.model.height()//2))
        assert not w.model.view().isVisible()
        w.model.setEnabled(True)
        w.refresh_models_button.click();pump(w)
        assert w.model.currentIndex() == 2 and w.model_user_picked['value']
        capture('04-manual-override', w.dialog)
        w.restore_automatic_model_button.click()
        # (Addendum 3.16.27 §3) the offline-catalogue fixture must stay out
        # of the normal production interface -- the status line names the
        # count only, never the fixture origin. The origin remains uniquely
        # identifiable for test evidence via the catalogue provenance record
        # and diagnostics, never presented as a live online run.
        assert 'Controlled offline catalogue' not in w.model_status.text()
        assert w.model_catalog['provenance'] == 'offline'
        capture('05-offline-catalogue-fixture', w.dialog)
        response['provenance'] = 'live';w.refresh_models_button.click();pump(w)
        # (Addendum 3.16.25 §2) a clean live catalogue line is permanently
        # hidden after a successful load -- no 'N models · Live server
        # catalogue' text, no reserved row.
        assert w.model_status.text() == '' and not w.model_status.isVisible()
        assert w.connection_status.text() == 'Not signed in'
        capture('13-live-catalogue-fixture', w.dialog)
        response['fail'] = True;w.refresh_models_button.click();pump(w)
        # (Addendum 3.16.14) failed refresh with previously loaded entries is
        # degraded-but-usable: provenance honestly 'cached', NO blocking
        # policy error (only a completely empty catalogue blocks the run).
        assert w.model_catalog['provenance'] == 'cached' and not w.model_policy_error
        assert 'Cached catalogue' in w.model_status.text()
        capture('14-cached-catalogue-fixture', w.dialog)
        response['fail'] = False;response['provenance'] = 'offline'
        w.refresh_models_button.click();pump(w)
        token = 'mock-access-only-not-a-real-key'
        store.set(token, remember=False);w.api_token.setText(token)
        assert w.account_state['credentials'] == 'Available for the current session'
        assert w.account_state['connection'] == 'Not checked'
        capture('06-unverified-credentials-fixture', w.dialog)
        fingerprint = hashlib.sha256(token.encode()).hexdigest()
        for status, expected in (('Authentication expired', 'Expired'), ('Authentication rejected', 'Explicitly rejected'), ('Connection unavailable', 'Unavailable'),
                                 ('Connected', 'Authorization verified')):
            store._access_verification = {js.DEFAULT_SERVER_URL: (fingerprint, status)}
            w._update_account_presentation()
            assert expected in w.account_state['connection']
        capture('07-verified-authorization-fixture', w.dialog)
        # Actual existing account dialog, owned by this Wizard; no browser/login.
        # 2.0.8: account management goes through the requirement remediation
        # entry point, which still shows the real SharpEDAccessDialog.
        store._access_verification = {js.DEFAULT_SERVER_URL: (fingerprint, 'Connected')}
        def inspect_account(dialog):
            assert isinstance(dialog, SharpEDAccessDialog) and dialog.parentWidget() is w.dialog
            dialog.show();settle();assert dialog.isVisible()
            dialog.reject()
            return QDialog.Rejected
        with patch('phase_studio.sharped_access.credential_store', store), patch.object(QDialog, 'exec', inspect_account):
            w._manage_sharped_access()
        # (Addendum 3.16.25 §6) the connected state shows the short
        # 'Connected'; the verification detail lives in the tooltip.
        assert w.connection_status.text() == 'Connected'
        # 2.0.8: the primary button drives the run preflight from the single
        # processing page; with the requirement probe refusing, the click is
        # inert and there is no page3 or back navigation any more.
        checks = []
        w._ensure_workflow_requirements = lambda **kw: checks.append(kw) or False
        w.cycles.setValue(1)
        w.primary_button.click()
        for _ in range(20): app.processEvents()
        assert checks == [{'needs_sharped': True}] and w.stack.currentWidget() is w.page2
        w.cycles.setValue(3)
        w.primary_button.click()
        for _ in range(20): app.processEvents()
        assert len(checks) == 2 and w.stack.currentWidget() is w.page2
        capture('08-processing-run-preflight', w.dialog)
        # Real powder parser/metadata path, using a separate synthetic input.
        powder = base/'powder.inflip'
        powder.write_text('title powder_fixture\nperform CF\ndimension 3\ncell 10 11 12 90 90 90\n'
            'spacegroup P1\ncomposition C2\ndataformat intensity fwhm\nfbegin\n1 0 0 10 0.1\nendf\n')
        p = js._JanaWorkflowWizard([], powder);p.run();p.dialog.show();pump(p)
        p.cycles.setValue(3);settle()
        assert p.feedback_is_powder
        assert p.powder_enabled_checkbox.isEnabled()
        p.powder_enabled_checkbox.setChecked(True);settle()
        capture('09-powder-feedback', p.dialog)
        p.dialog.close()
        w.update_menu.menu().actions()[-1].trigger();settle()
        about = w.dialog._phase_studio_about
        from PySide6.QtWidgets import QLabel
        assert isinstance(about, AboutDialog)
        assert any('Jana2020 integration' in label.text() for label in about.findChildren(QLabel))
        # (Addendum 3.16.15 §2) About must expose the compact Build ID
        # (commit + variant) so a screenshot identifies the running build.
        from phase_studio.build_identity import build_id
        # (Addendum 3.16.20 §11) build identity row is two-line:
        # 'Runtime version: <full>\nBuild  <commit · variant>' -- full
        # identity stays out of the always-visible About surfaces.
        build_labels = about.findChildren(QLabel, 'buildIdentity')
        assert len(build_labels) == 1
        build_text = build_labels[0].text()
        assert build_text.startswith('Runtime version: ')
        assert '\nBuild  ' in build_text and ' · ' in build_text
        assert build_id().split(' · ')[-1] in build_text
        assert area.contains(about.frameGeometry())
        assert show_about_dialog(w.dialog, jana=True) is about
        capture('10-about-jana', about)
        with patch.object(QDesktopServices, 'openUrl', return_value=True) as open_url:
            from PySide6.QtWidgets import QPushButton
            next(b for b in about.findChildren(QPushButton) if b.text() == 'Official releases').click()
            open_url.assert_called_once_with(QUrl(RELEASES_URL))
        geometry = about.geometry()
        # 2.0.8: the About dialog uses tab sections instead of expandable
        # cards; switch to the License tab and open the real document viewer.
        about.tabs.setCurrentIndex(1);settle()
        viewer = about.open_document('LICENSE');settle()
        assert (ROOT/'LICENSE').read_bytes() == viewer.raw_bytes
        viewer.close();settle()
        assert about.geometry() == geometry and area.contains(about.frameGeometry())
        about.tabs.setCurrentIndex(0);QTest.keyClick(about, Qt.Key_Escape);settle()
        assert not about.isVisible()
        about = show_about_dialog(w.dialog, jana=False);settle()
        assert any('Standalone application' in label.text() for label in about.findChildren(QLabel))
        capture('11-about-standalone', about)
        next(b for b in about.findChildren(QPushButton) if b.text() == 'Close').click();settle()
        assert not about.isVisible()
        about = show_about_dialog(w.dialog, jana=True);settle();about.close();settle()
        assert not about.isVisible()
        with patch('phase_studio.about_ui.version.VERSION', '9.8.7'):
            dynamic = AboutDialog(w.dialog, jana=False)
            assert '9.8.7' in dynamic.citation
            dynamic.deleteLater()
        menu = w.update_menu.menu();menu.popup(w.update_menu.mapToGlobal(w.update_menu.rect().bottomLeft()))
        capture('12-ellipsis-menu', menu);menu.close()
        w.dialog.close()
        # Exercise actual run() serialization, not only helpers or checkboxes.
        # 2.0.8: one-cycle single crystal (PEAK model, feedback disabled) and
        # the powder branch with repartitioning enabled; both end with the
        # recycle action from the single processing page.
        for powder_case in (False, True):
            run_w = js._JanaWorkflowWizard([], powder if powder_case else source)
            def execute(dialog):
                dialog.show();settle()
                pump(run_w)
                assert run_w._observed_filter_threshold() == 0
                run_w.cycles.setValue(3)
                if powder_case:
                    assert run_w.feedback_is_powder and run_w.powder_enabled_checkbox.isEnabled()
                    # The synthetic powder fixture carries no wavelength;
                    # automatic detection legitimately finds none, so the
                    # measured value is entered the way a user would.
                    run_w.powder_wavelength_spin.setValue(1.5418)
                    run_w.powder_mix_spin.setValue(50.0)
                    run_w.powder_enabled_checkbox.setChecked(True)
                run_w._ensure_workflow_requirements = lambda **kw: True
                run_w.primary_button.click();settle()
                assert run_w.result['action'] == 'recycle'
                assert not run_w.dialog.isVisible()
                return QDialog.Accepted
            with patch.object(QDialog, 'exec', execute):
                options = run_w.run()
            assert options.cycles == 3 and options.model == js.SHARPED_ITERATIVE_MODEL
            assert options.enable_powder_repartition == powder_case
            assert not any((options.enable_missing_completion, options.enable_intensity_correction))
            records['three-cycle-powder' if powder_case else 'three-cycle-single-crystal'] = dict(
                cycles=options.cycles, action=options.action, model=options.model, powder=options.enable_powder_repartition)
        assert source.read_bytes() == original
(out/'acceptance.json').write_text(json.dumps(records, indent=2), encoding='utf8')
print('PASS navigation, serialization, catalogue/account separation, About and screenshots at', scale)
