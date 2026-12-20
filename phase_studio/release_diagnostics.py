"""Explicit offline frozen-UI acceptance; never runs scientific executables."""
import json
import os
from pathlib import Path
import tempfile
import time
import traceback
from types import SimpleNamespace
from unittest.mock import patch


def run_release_ui_check(output_path):
    os.environ['PHASE_STUDIO_STARTUP_PROBE'] = '1'
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QApplication, QDialog, QLabel
    from phase_studio import jana_superflip as js, update_ui
    from phase_studio.credentials import CredentialStore
    from phase_studio.sharped_access import SharpEDAccessDialog
    from phase_studio.ui_style import apply_phase_studio_style
    from phase_studio.version import VERSION, display_version
    report = {'version': VERSION, 'offline': True, 'inference_submitted': False}
    app = QApplication.instance() or QApplication([])
    apply_phase_studio_style(app)
    try:
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            source = base / 'release-check.inflip'
            source.write_text('title offline_release_fixture\nperform CF\noutputformat xplor\n'
                'dimension 3\ncell 10 11 12 90 90 90\nspacegroup P1\ncomposition C2\n'
                'dataformat intensity\nfbegin\n1 0 0 10\n0 1 0 20\nendf\n', encoding='utf8')
            original = source.read_bytes()
            programs = base / 'Jana' / 'SUPERFLIP'
            programs.mkdir(parents=True)
            for name in ('superflip.exe', 'EDMA.exe'):
                (programs / name).write_bytes(b'Offline fixture; never execute')
            factory = lambda org, name: QSettings(str(base / (name + '.ini')), QSettings.IniFormat)
            state = update_ui.UpdateState(factory('PhaseStudio', 'updates'), base / 'updates.lock')
            state.set_enabled(False)
            app._phase_studio_updates = update_ui.UpdateService(app, state=state, automatic_allowed=False)
            store = CredentialStore(backend=None)
            imports = js._qt_imports
            models = [js.SHARPED_ONE_CYCLE_MODEL, js.SHARPED_ITERATIVE_MODEL]
            with patch.object(js, '_qt_imports', lambda: imports() | {'QSettings': factory}), \
                    patch.object(js, 'credential_store', store), \
                    patch.object(js, 'application_dir', lambda: programs.parent), \
                    patch.object(QDialog, 'exec', lambda self: QDialog.Rejected), \
                    patch.object(js.SharpEDServerClient, 'get_models',
                        lambda self: SimpleNamespace(models=models, default_model=models[0], provenance='offline')):
                wizard = js._JanaWorkflowWizard([], source)
                wizard.run()
                wizard.dialog.show()
                for _ in range(25): app.processEvents()
                assert wizard.reflections_value.text() == '2 HKL records · 2 unique indices'
                geometry = wizard.dialog.geometry()
                # 2.0.8: the Wizard opens directly on the single processing
                # page; the automatic model fetch starts at construction and
                # the 2.0.5 workflow tiles no longer exist.
                deadline = time.monotonic() + 5
                while wizard.model_cache['inflight']:
                    app.processEvents()
                    wizard.refresh_timer.timeout.emit()
                    assert time.monotonic() < deadline
                wizard.cycles.setValue(1)
                assert wizard.model.currentText() == models[0]
                assert not hasattr(wizard, 'observed_threshold')
                assert wizard._observed_filter_threshold() == 0
                assert wizard.stack.currentWidget() is wizard.page2
                assert wizard.primary_button.text() == 'Run phasing'
                wizard._ensure_workflow_requirements = lambda **kwargs: False
                wizard.primary_button.click()
                for _ in range(10): app.processEvents()
                assert wizard.stack.currentWidget() is wizard.page2
                wizard.cycles.setValue(3)
                assert wizard.model.currentText() == models[1]
                wizard.primary_button.click()
                for _ in range(10): app.processEvents()
                assert wizard.stack.currentWidget() is wizard.page2
                assert wizard.dialog.geometry() == geometry
                assert wizard.update_menu.menu().actions()
                wizard.update_menu.menu().actions()[-1].trigger()
                for _ in range(15): app.processEvents()
                from phase_studio.about_ui import AboutDialog, legal_directory
                about = wizard.dialog._phase_studio_about
                # (Addendum 3.16.20 §11) the About badge shows only the clean
                # display version; the full runtime identity is asserted in
                # the collapsible build-diagnostics row below.
                assert isinstance(about, AboutDialog) and display_version() in about.version_label.text()
                assert VERSION in about.build_details.text()
                assert 'Jana2020' in " ".join(
                    label.text() for label in about.mode_label.findChildren(QLabel))
                assert all((legal_directory()/name).is_file() for name in
                           ('LICENSE', 'AUTHORS.md', 'CITATION.cff', 'THIRD_PARTY_NOTICES.md'))
                about.close()
                access = SharpEDAccessDialog(wizard.dialog, store=store)
                access.show()
                app.processEvents()
                assert access.isVisible()
                access.close()
                assert js.resolve_active_jana_superflip(programs) == programs / 'superflip.exe'
                assert not (programs / 'superflip_original.exe').exists()
                assert source.read_bytes() == original
                report.update(ok=True, parsed_records=2, navigation=True, model_policy=True,
                    account_dialog=True, update_menu=True, about_dialog=True, one_cycle_skip=False,
                    single_cycle_feedback=True, multi_cycle_feedback=True,
                    original_superflip_required=False,
                    context='Isolated synthetic project and executable-path fixtures; no native Jana acceptance')
                wizard.dialog.close()
    except Exception as error:
        report.update(ok=False, error_type=type(error).__name__,
                      error_detail="".join(traceback.format_exception(type(error), error, error.__traceback__))[-4000:])
    output = Path(output_path).expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding='utf8')
    return 0 if report.get('ok') else 1
