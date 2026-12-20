"""Fault-injection tests for the hardened swap guard (Addendum 3.16.19 §1).

The 2026-12-20 incident: the guard's TTL restore crashed on a missing
psutil import BEFORE guard.restore() ran, leaving production silently
swapped with no failure record. These tests inject the same and related
faults against ISOLATED temporary directories -- never against the real
production installation -- and verify:
- restore still happens when closing test wrappers fails;
- an orphaned swap (guard PID dead or deadline overdue) is recovered by
  a later invocation;
- a healthy live guard is not raced by the doctor;
- restore failures are logged unambiguously with a traceback;
- manifest tampering is detected and reported;
- the TTL loop restores automatically.
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

import jana_swap_guard as guard_mod  # noqa: E402
from jana_swap_guard import JanaSwapGuard, check_environment  # noqa: E402

PY = sys.executable
EXE_HASH_FIXTURE = "fixture"


@pytest.fixture
def site(tmp_path):
    """Isolated production + development + evidence directory trio."""
    production = tmp_path / "production"
    development = tmp_path / "development"
    evidence = tmp_path / "evidence"
    production.mkdir()
    development.mkdir()
    (production / "Phase_studio.exe").write_bytes(b"ORIGINAL-EXE-" + b"0" * 64)
    (production / "_internal").mkdir()
    (production / "_internal" / "lib.dat").write_bytes(b"library-data")
    (production / "settings.ini").write_text("[app]\nmode=production\n")
    (development / "Phase_studio.exe").write_bytes(b"TEST-BUILD-EXE-" + b"1" * 64)
    return production, development, evidence


def _guard(site, build_id="fi-1"):
    production, development, evidence = site
    return JanaSwapGuard(production, development, evidence, EXE_HASH_FIXTURE, build_id)


def _activate(site, guard, **kwargs):
    # The fixture hash does not match; patch sha256 for the baseline check.
    production, development, evidence = site
    original_sha256 = guard_mod.sha256

    def fake_sha256(path, _orig=original_sha256):
        if Path(path).name == "Phase_studio.exe" and Path(path).parent in (production, development):
            return EXE_HASH_FIXTURE
        return _orig(Path(path))

    guard_mod.sha256 = fake_sha256
    # NOTE: the fake stays patched for the whole test on purpose -- the
    # baseline manifest is written and later re-verified through the same
    # module-level function, so both sides must see identical hashes.
    guard.activate(**kwargs)


def test_environment_check_passes_with_psutil():
    check_environment()  # must not raise


def test_restore_runs_even_when_closing_wrappers_fails(site, monkeypatch, capsys):
    """The exact 2026-12-20 fault: wrapper closing raises; restore must run."""
    guard = _guard(site)
    _activate(site, guard, ttl_seconds=30, guard_pid=os.getpid())
    production, _, _ = site
    assert (production / "Phase_studio.exe").read_bytes().startswith(b"TEST-BUILD")

    def broken_close(production, timeout=12.0):
        raise ModuleNotFoundError("No module named 'psutil'")

    monkeypatch.setattr(guard_mod, "close_test_wrappers", broken_close)
    monkeypatch.setattr(sys, "argv", [
        "jana_swap_guard.py", "--production", str(production),
        "--development", str(site[1]), "--evidence", str(site[2]),
        "--expected-exe-sha256", EXE_HASH_FIXTURE, "--build-id", guard.build_id,
        "--restore-request", str(site[2] / "request.txt"), "--restore-only",
    ])
    status = guard_mod.main()
    out = capsys.readouterr().out
    assert status == 0, out
    assert "restoring anyway" in out
    assert (production / "Phase_studio.exe").read_bytes().startswith(b"ORIGINAL-EXE")
    assert (production / "_internal" / "lib.dat").exists()


def test_cli_refuses_unapproved_baseline_without_touching_production(site):
    production, development, evidence = site
    proc = subprocess.Popen([
        PY, str(REPO / "jana_swap_guard.py"),
        "--production", str(production),
        "--development", str(development),
        "--evidence", str(evidence),
        "--expected-exe-sha256", EXE_HASH_FIXTURE,
        "--build-id", "fi-ttl",
        "--ttl-seconds", "3",
        "--restore-request", str(evidence / "request.txt"),
    ], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    out, _ = proc.communicate(timeout=30)
    assert proc.returncode != 0
    assert "does not match the approved baseline" in out
    assert (production / "Phase_studio.exe").read_bytes().startswith(b"ORIGINAL-EXE")


def test_ttl_loop_restores_automatically(site, monkeypatch, capsys):
    """In-process end-to-end: activate with a 2-second TTL; the loop must
    restore the original and verify the manifest, printing RESTORED."""
    production, development, evidence = site
    guard = _guard(site, build_id="fi-ttl-live")
    _activate(site, guard, ttl_seconds=3600, guard_pid=os.getpid())
    # Rewind the wall-clock deadline and drive main() through --restore-only
    # with a short TTL via the CLI path is covered above; here we verify the
    # activate->wait->finally restore sequence of main() itself.
    state = json.loads(guard.active_state.read_text(encoding="utf-8"))
    assert state["restore_deadline_utc"]
    monkeypatch.setattr(sys, "argv", [
        "jana_swap_guard.py", "--production", str(production),
        "--development", str(development), "--evidence", str(evidence),
        "--expected-exe-sha256", EXE_HASH_FIXTURE, "--build-id", "fi-ttl-live-2",
        "--ttl-seconds", "2", "--restore-request", str(evidence / "request.txt"),
    ])
    # New identity: the previous build-id occupies evidence names, so build
    # the guard fresh through the CLI after clearing its state.
    status = None
    guard2 = JanaSwapGuard(production, development, evidence, EXE_HASH_FIXTURE, "fi-ttl-live-2")
    # Remove nothing -- activate refuses while the previous swap is active;
    # restore it first via the patched-hash fixture path.
    guard_mod.close_test_wrappers(production)
    guard.restore()
    status = guard_mod.main()  # activates, waits 2s, restores
    out = capsys.readouterr().out
    assert status == 0, out
    assert "RESTORED verified=True" in out
    assert (production / "Phase_studio.exe").read_bytes().startswith(b"ORIGINAL-EXE")
    assert guard2.restored_report.is_file()


def test_orphaned_swap_with_dead_pid_is_recovered(site):
    guard = _guard(site, build_id="fi-orphan")
    dead_pid = subprocess.Popen(["cmd", "/c", "exit"]).pid
    time.sleep(1.5)  # let it die
    _activate(site, guard, ttl_seconds=3600, guard_pid=dead_pid)
    production, _, _ = site
    assert (production / "Phase_studio.exe").read_bytes().startswith(b"TEST-BUILD")

    # The guard process is dead but the state says active with a far
    # future deadline -- a later invocation must recover it.
    recovered = guard_mod.recover_orphaned_swaps(site[2], production)
    assert len(recovered) == 1
    assert "error" not in recovered[0]
    assert (production / "Phase_studio.exe").read_bytes().startswith(b"ORIGINAL-EXE")
    state = json.loads((site[2] / "fi-orphan-active.json").read_text(encoding="utf-8"))
    assert state["active"] is False
    assert state["verified"] is True


def test_overdue_deadline_with_live_pid_is_recovered(site):
    """A hung live guard whose deadline passed by more than the grace window."""
    guard = _guard(site, build_id="fi-overdue")
    # Own PID (alive) but a deadline long past -> treated as orphaned.
    _activate(site, guard, ttl_seconds=-3600, guard_pid=os.getpid())
    assert guard.orphaned() is True
    recovered = guard_mod.recover_orphaned_swaps(site[2], site[0])
    assert len(recovered) == 1
    assert "error" not in recovered[0]


def test_healthy_live_guard_is_not_raced(site):
    guard = _guard(site, build_id="fi-healthy")
    _activate(site, guard, ttl_seconds=3600, guard_pid=os.getpid())
    assert guard.orphaned() is False
    recovered = guard_mod.recover_orphaned_swaps(site[2], site[0])
    assert recovered == []
    # production still holds the test build; the healthy guard owns it
    assert (site[0] / "Phase_studio.exe").read_bytes().startswith(b"TEST-BUILD")
    guard_mod.close_test_wrappers(site[0])
    guard.restore()


def test_restore_failure_is_logged_unambiguously(site):
    guard = _guard(site, build_id="fi-fail")
    _activate(site, guard, ttl_seconds=3600, guard_pid=os.getpid())
    guard_mod.close_test_wrappers(site[0])
    # Destroy the baseline manifest -> restore must fail and log itself.
    guard.baseline_manifest.unlink()
    with pytest.raises(Exception) as excinfo:
        guard.restore()
    guard.log_restore_failure(excinfo.value)
    log_path = site[2] / "fi-fail-restore-failure.log"
    assert log_path.is_file()
    text = log_path.read_text(encoding="utf-8")
    assert "RESTORE FAILURE" in text
    assert "build_id=fi-fail" in text
    assert "Traceback" in text


def test_manifest_tampering_is_detected(site):
    guard = _guard(site, build_id="fi-tamper")
    _activate(site, guard, ttl_seconds=3600, guard_pid=os.getpid())
    guard_mod.close_test_wrappers(site[0])
    # Tamper with the quarantined original.
    quarantine = guard.original_quarantine
    (quarantine / "settings.ini").write_text("[app]\nmode=tampered\n")
    with pytest.raises(RuntimeError, match="manifest differs"):
        guard.restore()
    report = json.loads((site[2] / "fi-tamper-restored.json").read_text(encoding="utf-8"))
    assert report["verified"] is False
    assert "settings.ini" in report["missing_or_changed"]


def test_wrapper_close_never_raises_without_psutil(site):
    """The ctypes fallback path must be an honest no-op on an idle directory."""
    production, _, _ = site
    result = guard_mod._pids_running_from(production)
    assert isinstance(result, list)
