"""Click-driven coverage for full-GUI and Jana Wizard workflow preflight."""

import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scientific_tool_fixtures import program_bytes, isolate_discovery

results_log = []


def check(name, condition):
    ok = bool(condition)
    results_log.append((name, ok))
    print(("PASS" if ok else "FAIL") + " - " + name)


def make_exe(directory, name):
    path = Path(directory) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(program_bytes(name))
    return path


class _Models:
    models = ("cokoala 4.0",)
    default_model = "cokoala 4.0"


class _Client:
    def __init__(self, **_kwargs):
        pass

    def get_models(self, *_args, **_kwargs):
        return _Models()


def main():
    from PySide6.QtCore import QSettings, QTimer
    from PySide6.QtWidgets import QApplication, QDialog, QFileDialog, QPushButton

    settings_root = Path(tempfile.mkdtemp())
    QSettings.setDefaultFormat(QSettings.IniFormat)
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(settings_root))
    app = QApplication.instance() or QApplication([sys.argv[0]])

    import phase_studio.app as appmod
    import phase_studio.jana_superflip as jana
    imports = jana._qt_imports
    jana._qt_imports = lambda: imports() | {'QSettings': lambda org, name:
        QSettings(str(settings_root / (name + '.ini')), QSettings.IniFormat)}

    # Keep constructor-time catalog refreshes out of this preflight test.
    appmod.IterativeSuperflipPipelineQtGUI.refresh_sharped_models = lambda self: None

    tools = Path(tempfile.mkdtemp())
    empty = Path(tempfile.mkdtemp())
    superflip = make_exe(tools, "superflip.exe")
    edma = make_exe(tools, "EDMA.exe")

    started_threads = []

    class _MemorySettings:
        def __init__(self):
            self.values = {}

        def value(self, key, default=None):
            return self.values.get(key, default)

        def setValue(self, key, value):
            self.values[key] = value

        def remove(self, key):
            self.values.pop(key, None)

        def sync(self):
            pass

    class _Thread:
        def __init__(self, *args, **kwargs):
            self.args = args
            self.kwargs = kwargs
            self.started = False
            started_threads.append(self)

        def start(self):
            self.started = True

        def is_alive(self):
            return self.started

    original_thread = appmod.threading.Thread
    appmod.threading.Thread = _Thread

    def config(*, sf="", ed="", sharped=False, token="", edma_stage=False):
        return SimpleNamespace(
            superflip_exe=str(sf),
            edma_exe=str(ed),
            sharped_base_url=appmod.DEFAULT_SERVER_URL,
            sharped_api_token=token,
            reconstruction_mode="superflip",
            run_sharped=sharped,
            run_edma_superflip=edma_stage,
            run_edma_deblurred=False,
            run_edma_recycle_final=False,
            work_dir=Path(tempfile.mkdtemp()) / "run",
            input_source_mode=appmod.INPUT_MODE_EXTERNAL,
            jana_inflip=None,
        )

    def click_run_with_dialog(window, cfg, expected_title, action_text="Back"):
        if expected_title == "Connect to SharpED" and action_text == "Skip for now":
            action_text = "Back"
        observed = {"title": "", "buttons": []}
        window.get_config = lambda: cfg
        window._validate_run_config = lambda _cfg: ([], "")
        window._preflight_jana_dir = empty
        window._preflight_client_factory = _Client

        def interact():
            dialog = QApplication.activeModalWidget()
            if dialog is None:
                return
            observed["title"] = dialog.windowTitle()
            buttons = dialog.findChildren(QPushButton)
            observed["buttons"] = [button.text() for button in buttons]
            chosen = next((button for button in buttons if button.text() == action_text), None)
            if chosen is not None:
                chosen.click()

        QTimer.singleShot(0, interact)
        window.run_btn.click()
        app.processEvents()
        check(expected_title + " dialog is reached from Run phasing",
              expected_title in observed["title"])
        return observed

    window = appmod.IterativeSuperflipPipelineQtGUI()
    window.timer.stop()
    window.settings = _MemorySettings()
    check("opening Phase Studio does not run preflight",
          QApplication.activeModalWidget() is None and window.worker is None)

    observed = click_run_with_dialog(window, config(), "Set up Superflip")
    check("Superflip remediation has all four requested actions",
          all(label in observed["buttons"] for label in (
              "Locate existing Superflip", "Official download page", "View licence information", "Back"
          )))
    check("skipping missing Superflip does not start the worker", window.worker is None)

    observed = click_run_with_dialog(
        window, config(sf=superflip, edma_stage=True), "Set up EDMA"
    )
    check("EDMA remediation has all four requested actions",
          all(label in observed["buttons"] for label in (
              "Locate existing EDMA", "Official download page", "View licence information", "Back"
          )))
    check("skipping missing EDMA does not start the worker", window.worker is None)

    observed = click_run_with_dialog(
        window, config(sf=superflip, sharped=True), "Connect to SharpED"
    )
    check("SharpED remediation has the requested account/token actions",
          all(label in observed["buttons"] for label in (
              "Sign in with Jana2020", "Use an access key instead ▾", "Back"
          )))
    check("skipping a missing SharpED token does not start the worker", window.worker is None)

    # A DNS/network failure has a different remedy: a token cannot repair it,
    # so the dialog must not offer account/token controls.
    import phase_studio.requirements as requirements
    import phase_studio.requirements_ui as requirements_ui
    network_dialog = {"buttons": [], "text": ""}

    def close_network_dialog():
        dialog = QApplication.activeModalWidget()
        if dialog is None:
            return
        network_dialog["buttons"] = [button.text() for button in dialog.findChildren(QPushButton) if button.isVisible()]
        network_dialog["text"] = " ".join(label.text() for label in dialog.findChildren(appmod.QLabel))
        close = next((button for button in dialog.findChildren(QPushButton) if button.text() == "Back"), None)
        if close is not None:
            close.click()

    QTimer.singleShot(0, close_network_dialog)
    requirements_ui.show_requirement_remediation_dialog(
        window,
        requirements.RequirementStatus(
            requirements.RequirementKind.SHARPED,
            requirements.RequirementState.SERVER_UNREACHABLE,
        ),
        "configured-token",
    )
    check("SharpED network remediation does not offer a token as the fix",
          "Try again" in network_dialog["buttons"]
          and "Connect using access key" not in network_dialog["buttons"]
          and "Back" in network_dialog["buttons"])
    check("SharpED network remediation names the network problem and offers Close",
          "Back" in network_dialog["buttons"]
          and "internet connection" in network_dialog["text"])

    original_picker = QFileDialog.getOpenFileName
    QFileDialog.getOpenFileName = lambda *_args, **_kwargs: (str(superflip), "")
    before = len(started_threads)
    repaired_cfg = config()
    click_run_with_dialog(window, repaired_cfg, "Set up Superflip", "Locate existing Superflip")
    QFileDialog.getOpenFileName = original_picker
    check("a successful Browse repair returns to execution",
          len(started_threads) == before + 1 and started_threads[-1].started)
    check("Browse repair updates the current RunConfig",
          Path(repaired_cfg.superflip_exe) == superflip.resolve())
    check("Browse repair updates Advanced Setup",
          Path(window.inputs["superflip_exe"].value()) == superflip.resolve())
    persisted_superflip = window.settings.value("inputs/superflip_exe")
    check("Browse repair persists through the existing settings store",
          Path(str(persisted_superflip)) == superflip.resolve())
    window.close()

    # A fully valid three-requirement configuration stays silent and proceeds.
    window2 = appmod.IterativeSuperflipPipelineQtGUI()
    window2.timer.stop()
    window2.settings = _MemorySettings()
    valid_cfg = config(sf=superflip, ed=edma, sharped=True, token="configured-token", edma_stage=True)
    window2.get_config = lambda: valid_cfg
    window2._validate_run_config = lambda _cfg: ([], "")
    window2._preflight_jana_dir = empty
    window2._preflight_client_factory = _Client
    modal_seen = {"value": False}
    QTimer.singleShot(0, lambda: modal_seen.__setitem__("value", QApplication.activeModalWidget() is not None))
    before = len(started_threads)
    window2.run_btn.click()
    app.processEvents()
    check("valid requirements show no remediation dialog", not modal_seen["value"])
    check("valid requirements proceed to the workflow worker",
          len(started_threads) == before + 1 and started_threads[-1].started)
    check("preflight passes its already-fetched SharpED default to this run",
          valid_cfg.sharped_model == "cokoala 4.0")
    window2.close()

    # Setting a token in the dedicated dialog persists it, re-checks the
    # server, and resumes the same Run phasing request.
    window3 = appmod.IterativeSuperflipPipelineQtGUI()
    window3.timer.stop()
    window3.settings = _MemorySettings()
    token_cfg = config(sf=superflip, sharped=True)
    window3.get_config = lambda: token_cfg
    window3._validate_run_config = lambda _cfg: ([], "")
    window3._preflight_jana_dir = empty
    window3._preflight_client_factory = _Client

    def set_token():
        dialog = QApplication.activeModalWidget()
        if dialog is None:
            return
        dialog.manual_button.click()
        token_edit = dialog.findChild(appmod.QLineEdit, "requirementTokenEdit")
        if token_edit is not None:
            token_edit.setText("configured-token")
        button = next(
            (item for item in dialog.findChildren(QPushButton) if item.text() == "Connect using access key"), None,
        )
        if button is not None:
            button.click()

    before = len(started_threads)
    QTimer.singleShot(0, set_token)
    window3.run_btn.click()
    app.processEvents()
    check("Set token re-checks SharpED and resumes execution",
          len(started_threads) == before + 1 and started_threads[-1].started)
    check("Set token updates the current configuration and Setup field",
          token_cfg.sharped_api_token == "configured-token"
          and window3.inputs["sharped_api_token"].text() == "configured-token")
    check("Access key is session-only and absent from plaintext settings",
          window3.settings.value("inputs/sharped_api_token") is None
          and appmod.credential_store.get() == "configured-token")
    window3.close()

    # Build Wizard widgets without entering its top-level blocking event loop.
    original_exec = QDialog.exec
    def build_wizard(workflow):
        QDialog.exec = lambda self: QDialog.Rejected
        wizard = jana._JanaWorkflowWizard([], None)
        wizard.run()
        QDialog.exec = original_exec
        wizard._ensure_models_loaded = lambda: None
        wizard.model_cache["loaded"] = True
        wizard.model_catalog["provenance"] = "offline"
        models = [jana.SHARPED_ONE_CYCLE_MODEL, jana.SHARPED_ITERATIVE_MODEL]
        wizard.model_catalog['values'] = tuple(models)
        wizard.model.clear()
        wizard.model.addItems(models)
        wizard.shared_settings = _MemorySettings()
        wizard.workflow_state["key"] = workflow
        wizard._workflow_changed()
        wizard._preflight_jana_dir = empty
        wizard._preflight_client_factory = _Client
        wizard.shared_settings.remove("inputs/superflip_exe")
        wizard.shared_settings.remove("inputs/sharped_api_token")
        wizard.shared_settings.sync()
        return wizard

    def capture_wizard_dialog(wizard, click):
        observed = {"title": ""}

        def interact():
            dialog = QApplication.activeModalWidget()
            if dialog is None:
                return
            observed["title"] = dialog.windowTitle()
            skip = next(
                (button for button in dialog.findChildren(QPushButton)
                 if button.text() in {"Skip for now", "Back"}), None,
            )
            if skip is not None:
                skip.click()

        QTimer.singleShot(0, interact)
        click()
        app.processEvents()
        return observed["title"]

    wizard = build_wizard(jana.WORKFLOW_SUPERFLIP_ONLY)
    title = capture_wizard_dialog(wizard, wizard.primary_button.click)
    check("Superflip-only Wizard button reaches preflight before execution",
          "Set up Superflip" in title and wizard.result["action"] == "cancel")
    wizard.refresh_timer.stop()
    wizard.dialog.deleteLater()

    for cycles in (1, 3):
        wizard = build_wizard(jana.WORKFLOW_SUPERFLIP_SHARPED)
        wizard.cycles.setValue(cycles)
        wizard.api_token.setText("configured-token")
        # 2.0.8: the Wizard is single-page; the primary button runs the
        # preflight (requirements remediation) directly, so a single click
        # with the capture helper is the whole navigation.
        title = capture_wizard_dialog(wizard, wizard.primary_button.click)
        check(f"Superflip + SharpED ({cycles} cycles) reaches preflight before execution",
              "Set up Superflip" in title and wizard.result["action"] == "cancel")
        wizard.refresh_timer.stop()
        wizard.dialog.deleteLater()

    wizard = build_wizard(jana.WORKFLOW_PHASE_RECYCLING)
    wizard.shared_settings.setValue("inputs/superflip_exe", str(superflip))
    wizard.shared_settings.sync()
    wizard.api_token.clear()
    wizard._check_run_validity = lambda: ""
    wizard.stack.setCurrentWidget(wizard.page2)
    wizard.primary_button.setText("Run phasing")
    title = capture_wizard_dialog(wizard, wizard.primary_button.click)
    check("Phase recycling Wizard button reaches preflight before auto-start",
          "Connect to SharpED" in title and wizard.result["action"] == "cancel")
    wizard.refresh_timer.stop()
    wizard.dialog.deleteLater()

    wizard = build_wizard(jana.WORKFLOW_PHASE_RECYCLING)
    called = {"value": False}
    wizard._ensure_workflow_requirements = lambda **_kwargs: called.__setitem__("value", True)
    # "Open full configuration" was removed (2.0.0): Professional mode is now
    # the one authoritative entry to the full Phase Studio GUI.
    wizard.edit_button.click()
    check("Full configuration does not run Wizard preflight",
          not called["value"] and wizard.result["action"] == "edit")
    wizard.refresh_timer.stop()
    wizard.dialog.deleteLater()

    # Automatic third-party downloads require a named, explicit license
    # decision. Closing or cancelling never counts as consent.
    from phase_studio.requirements_ui import confirm_third_party_download

    consent_buttons = []
    def choose_consent(label):
        dialog = QApplication.activeModalWidget()
        if dialog is None:
            return
        consent_buttons.extend(button.text() for button in dialog.findChildren(QPushButton))
        button = next((item for item in dialog.findChildren(QPushButton)
                       if item.text() == label), None)
        if button is not None:
            button.click()

    QTimer.singleShot(0, lambda: choose_consent("Cancel"))
    check("download license cancellation is not consent",
          not confirm_third_party_download(window, "Superflip"))
    check("download consent offers all three explicit actions",
          all(label in consent_buttons for label in (
              "View license information", "Cancel", "Agree and download"
          )))
    QTimer.singleShot(0, lambda: choose_consent("Agree and download"))
    check("Agree and download is explicit consent",
          confirm_third_party_download(window, "EDMA"))

    QDialog.exec = original_exec
    appmod.threading.Thread = original_thread
    app.processEvents()

    failures = [name for name, ok in results_log if not ok]
    print()
    if failures:
        print(f"{len(failures)} of {len(results_log)} checks FAILED:")
        for name in failures:
            print("  - " + name)
        return 1
    print(f"All {len(results_log)} checks passed.")
    return 0


if __name__ == "__main__":
    with isolate_discovery():
        raise SystemExit(main())
