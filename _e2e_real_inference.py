"""REAL SharpED API inference end-to-end capture (user-authorized paid run).

Runs the genuine Wizard phase-recycling launch on a fresh copy of the real Zn
single-crystal data with run_sharped=True (next_cycle_modelfile
'deblurred_xplor' -> the SharpED deblur stage really calls the API).
Captures:
  09  execution window during the Superflip stage (pending viewer)
  10  execution window during the SharpED API inference stage
  11  execution window after the completed round (real predicted structure)
  12  the Jana2020 result selector with the REAL SharpED candidate
"""
import json
import shutil
import sys
import time
import traceback
from pathlib import Path
from unittest.mock import patch

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
sys.path.insert(0, str(BASE / "tests"))

SHOTS = BASE / "_e2e_shots"
ORIG_ZN = Path(r"C:\Users\GolemDev\JanaExamples\Zn\data")
JOB = Path(r"C:\Users\GolemDev\Documents\SharpED_SQUEEZE_Audit\phase_studio_test\manual_test_208\e2e_Zn_single_crystal\phase_studio_full_run_Zn_sharped")

summary = {"shots": {}, "final_status": None, "results": None, "dialogs": []}


def settle(app, rounds=6):
    for _ in range(rounds):
        app.processEvents()
    time.sleep(0.2)
    for _ in range(rounds):
        app.processEvents()


def grab(app, widget, name):
    settle(app)
    out = SHOTS / name
    ok = widget.grab().save(str(out))
    summary["shots"][name] = {"saved": bool(ok), "bytes": out.stat().st_size if ok else 0}
    print(f"[grab] {name}: {ok}", flush=True)


def main() -> int:
    from PySide6.QtWidgets import QApplication, QDialog, QLabel

    app = QApplication.instance() or QApplication([sys.argv[0]])
    from phase_studio.ui_style import apply_phase_studio_style
    apply_phase_studio_style(app)

    # ---- modal-dialog patch: grab + reject (result selector etc.) ----
    next_name: dict = {"value": None}
    orig_exec = QDialog.exec

    def grabbing_exec(self, *args, **kwargs):
        name = next_name["value"] or f"dialog_{len(summary['dialogs']) + 1:02d}_{type(self).__name__}.png"
        next_name["value"] = None
        try:
            grab(app, self, name)
        except Exception:
            traceback.print_exc()
        summary["dialogs"].append({"class": type(self).__name__, "shot": name})
        return 0

    QDialog.exec = grabbing_exec

    import phase_studio.jana_superflip as js
    from phase_studio.credentials import CredentialStore, WindowsCredentialBackend
    from phase_studio.sharped_server_client import DEFAULT_SERVER_URL

    # ---- fresh OAuth token from the just-completed sign-in ----
    store = CredentialStore(backend=WindowsCredentialBackend())
    token = store.get(DEFAULT_SERVER_URL)
    if not token:
        print("FATAL: no usable OAuth token in the credential store", flush=True)
        return 2
    print("[token] OAuth token available (len %d)" % len(token), flush=True)

    # ---- fresh copy of the real Zn data ----
    if JOB.exists():
        shutil.rmtree(JOB)
    JOB.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(ORIG_ZN, JOB)
    print("[data] fresh copy at", JOB, flush=True)

    from phase_studio.autosolve_window import AutosolveWindow

    driver_state: dict = {"execution": None, "backend": None}

    def _all_label_texts(widget):
        texts = []
        for lbl in widget.findChildren(QLabel):
            t = lbl.text()
            if t:
                texts.append(t)
        return "\n".join(texts)

    def driver_exec(*args, **kwargs):
        t0 = time.monotonic()
        grabbed = set()
        while time.monotonic() - t0 < 900.0:
            app.processEvents()
            if driver_state["execution"] is None:
                for w in QApplication.topLevelWidgets():
                    if isinstance(w, AutosolveWindow):
                        driver_state["execution"] = w
                    elif type(w).__name__ == "IterativeSuperflipPipelineQtGUI":
                        driver_state["backend"] = w
            ex, be = driver_state["execution"], driver_state["backend"]
            if ex is not None:
                # 09: Superflip stage pending (t >= 5 s)
                if "superflip" not in grabbed and time.monotonic() - t0 >= 5.0:
                    grab(app, ex, "09_execution_pending_superflip_real.png")
                    grabbed.add("superflip")
                # 10: SharpED inference stage pending
                if "sharped" not in grabbed and time.monotonic() - t0 > 12.0:
                    body = _all_label_texts(ex)
                    if ("SharpED processing" in body) or ("Waiting for the completed server result" in body):
                        grab(app, ex, "10_execution_pending_sharped_inference.png")
                        grabbed.add("sharped")
                        next_name["value"] = "12_jana_result_selector_real_sharped.png"
            if be is not None:
                status = str(getattr(be, "_run_status", ""))
                alive = bool(getattr(be, "worker", None) and be.worker.is_alive())
                if ("superflip" in grabbed or time.monotonic() - t0 > 30.0) and not alive \
                        and status not in {"RUNNING", "STARTING", ""} and time.monotonic() - t0 > 20.0:
                    # 11: completed round with the real predicted structure
                    grab(app, ex, "11_execution_completed_real_sharped.png")
                    grabbed.add("done")
                    summary["final_status"] = status
                    summary["results"] = len(getattr(be, "results", []) or [])
                    break
            time.sleep(0.05)
        ex = driver_state["execution"]
        be = driver_state["backend"]
        if ex is not None:
            if "superflip" not in grabbed:
                grab(app, ex, "09_execution_pending_superflip_real.png")
            if "done" not in grabbed:
                grab(app, ex, "11_execution_completed_real_sharped.png")
        summary["final_status"] = str(getattr(be, "_run_status", "")) if be else ""
        summary["results"] = len(getattr(be, "results", []) or []) if be else 0
        # give any late modal (selector) a moment, then stop cleanly
        for _ in range(40):
            app.processEvents()
            time.sleep(0.05)
        if be is not None:
            try:
                if getattr(be, "worker", None) and be.worker.is_alive():
                    be.request_immediate_stop()
                    for _ in range(60):
                        app.processEvents()
                        time.sleep(0.05)
            except Exception:
                traceback.print_exc()
        return 0

    orig_app_exec = QApplication.exec
    QApplication.exec = staticmethod(driver_exec)
    try:
        code = js.launch_phase_studio_from_jana(
            JOB / "Zn.inflip",
            js.JanaRunOptions(
                action="recycle", cycles=1,
                next_cycle_modelfile="deblurred_xplor",
                use_deblurred_map=True, autosolve_option="B",
                api_token=token, model="UNIVERSAL", elements="Zn Cl N C",
            ),
            auto_start=True,
            diagnostic_log=lambda msg: print("[jana]", msg, flush=True),
        )
        print("[launch] code:", code, flush=True)
    finally:
        QApplication.exec = orig_app_exec

    for w in list(QApplication.topLevelWidgets()):
        if isinstance(w, AutosolveWindow) or type(w).__name__ == "IterativeSuperflipPipelineQtGUI":
            try:
                w.close()
            except Exception:
                pass
    (SHOTS / "_real_inference_summary.json").write_text(json.dumps(summary, indent=1), encoding="utf8")
    print("[summary]", json.dumps(summary), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
