"""Hash-guarded, auto-restoring temporary Jana2020 SharpED test swap.

The original production directory is renamed, never edited in place. The test
build is a separate copy. restore() puts the untouched original back and checks
its complete relative-path/SHA-256 manifest. The CLI restores on a request file,
on errors, or at TTL expiry.

Hardening (Addendum 3.16.19 §1), after the 2026-12-20 incident where the
TTL restore crashed on a missing psutil import BEFORE guard.restore() ran
and production stayed silently swapped:
- environment preflight (psutil or the ctypes fallback) BEFORE any production
  change;
- the restore in the finally-block is attempted even when closing test
  wrappers fails (wrapper closing is best-effort, never fatal);
- restore failures are logged unambiguously to <build-id>-restore-failure.log
  with a full traceback, and the guard exits non-zero;
- the active state records the wall-clock restore deadline and the guard PID,
  so a later invocation can recover an orphaned swap whose guard process
  died without restoring;
- doctor mode (--doctor) scans the evidence directory for orphaned or
  expired swaps and restores them; it is a no-op when everything is clean.
"""
from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import time
import traceback


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def tree_manifest(root: Path) -> dict[str, str]:
    return {
        path.relative_to(root).as_posix(): sha256(path)
        for path in sorted(root.rglob("*")) if path.is_file()
    }


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def check_environment() -> None:
    """Preflight: verify every dependency the restore path needs.

    Raises RuntimeError naming the missing dependency BEFORE any production
    change is attempted. The restore path must never depend on an import
    that was not verified here or that has a ctypes fallback.
    """
    try:
        import psutil  # noqa: F401
        return
    except ImportError:
        pass
    # ctypes fallback must at least be able to enumerate processes.
    if not hasattr(ctypes.windll.kernel32, "CreateToolhelp32Snapshot"):
        raise RuntimeError(
            "Swap-guard environment check failed: neither psutil nor the "
            "Win32 process-API fallback is available; refusing to touch production"
        )


def _pid_alive(pid: int) -> bool:
    if pid is None:
        return False
    try:
        handle = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
        if not handle:
            return False
        try:
            code = wintypes.DWORD()
            if ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
                return code.value == 259  # STILL_ACTIVE
            return False
        finally:
            ctypes.windll.kernel32.CloseHandle(handle)
    except Exception:
        return False


class JanaSwapGuard:
    def __init__(self, production: Path, development: Path, evidence: Path,
                 expected_exe_sha256: str, build_id: str) -> None:
        self.production = Path(production)
        self.development = Path(development)
        self.evidence = Path(evidence)
        self.expected_exe_sha256 = expected_exe_sha256.lower()
        self.build_id = re.sub(r"[^A-Za-z0-9_.-]", "_", build_id)
        self.original_quarantine = production / f".ps208-original-{self.build_id}"
        self.test_archive = evidence / f"{self.build_id}-test-build"
        self.baseline_manifest = evidence / f"{self.build_id}-baseline-manifest.json"
        self.active_state = evidence / f"{self.build_id}-active.json"
        self.restored_report = evidence / f"{self.build_id}-restored.json"
        self.failure_log = evidence / f"{self.build_id}-restore-failure.log"

    def _write(self, path: Path, payload: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(path.suffix + ".tmp")
        temporary.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(temporary, path)

    def read_active_state(self) -> dict | None:
        if not self.active_state.is_file():
            return None
        try:
            return json.loads(self.active_state.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return None

    def activate(self, *, ttl_seconds: int = 1200, guard_pid: int | None = None) -> None:
        if self.active_state.exists() or self.original_quarantine.exists() or self.test_archive.exists():
            raise RuntimeError(f"Swap identity is already in use or was not restored: {self.build_id}")
        exe = self.production / "Phase_studio.exe"
        if not exe.is_file() or sha256(exe) != self.expected_exe_sha256:
            raise RuntimeError("Production EXE does not match the approved baseline; swap refused")
        if not (self.development / "Phase_studio.exe").is_file():
            raise RuntimeError("Development Phase_studio.exe is missing; swap refused")
        self.evidence.mkdir(parents=True, exist_ok=True)
        manifest = tree_manifest(self.production)
        self._write(self.baseline_manifest, {
            "created_utc": now(), "production": str(self.production), "files": manifest,
        })
        self.original_quarantine.mkdir()
        try:
            for child in list(self.production.iterdir()):
                if child != self.original_quarantine:
                    child.rename(self.original_quarantine / child.name)
            for child in self.development.iterdir():
                target = self.production / child.name
                if child.is_dir():
                    shutil.copytree(child, target)
                else:
                    shutil.copy2(child, target)
            actual = sha256(self.production / "Phase_studio.exe")
            if actual != sha256(self.development / "Phase_studio.exe"):
                raise RuntimeError("Copied development EXE failed SHA-256 verification")
            self._write(self.active_state, {
                "active": True, "build_id": self.build_id, "activated_utc": now(),
                "production": str(self.production), "original_quarantine": str(self.original_quarantine),
                "development_sha256": actual,
                "restore_deadline_utc": (datetime.now(timezone.utc) + timedelta(seconds=ttl_seconds)).isoformat(),
                "guard_pid": guard_pid,
            })
        except Exception:
            self.test_archive.mkdir(parents=True, exist_ok=True)
            for child in list(self.production.iterdir()):
                if child != self.original_quarantine:
                    child.rename(self.test_archive / child.name)
            for child in list(self.original_quarantine.iterdir()):
                child.rename(self.production / child.name)
            self.original_quarantine.rmdir()
            raise

    def restore(self) -> dict:
        if self.restored_report.is_file() and not self.original_quarantine.exists():
            return json.loads(self.restored_report.read_text(encoding="utf-8"))
        if not self.original_quarantine.is_dir():
            raise RuntimeError(f"Untouched original directory is unavailable: {self.original_quarantine}")
        self.test_archive.mkdir(parents=True, exist_ok=True)
        for child in list(self.production.iterdir()):
            if child != self.original_quarantine:
                child.rename(self.test_archive / child.name)
        for child in list(self.original_quarantine.iterdir()):
            child.rename(self.production / child.name)
        self.original_quarantine.rmdir()
        expected = json.loads(self.baseline_manifest.read_text(encoding="utf-8"))["files"]
        actual = tree_manifest(self.production)
        verified = actual == expected
        report = {
            "restored": True, "verified": verified, "restored_utc": now(),
            "production": str(self.production), "expected_files": len(expected),
            "actual_files": len(actual),
            "missing_or_changed": sorted(set(expected) ^ set(actual)) + sorted(
                path for path in set(expected) & set(actual) if expected[path] != actual[path]
            ),
            "test_archive": str(self.test_archive),
        }
        self._write(self.restored_report, report)
        if self.active_state.exists():
            state = json.loads(self.active_state.read_text(encoding="utf-8"))
            state.update({"active": False, "restored_utc": now(), "verified": verified})
            self._write(self.active_state, state)
        if not verified:
            raise RuntimeError("Production directory was restored but its manifest differs; investigate before reuse")
        return report

    def log_restore_failure(self, error: BaseException) -> None:
        """Unambiguous restore-failure record: timestamp, traceback, paths."""
        try:
            self.evidence.mkdir(parents=True, exist_ok=True)
            quarantine_exists = self.original_quarantine.is_dir()
            error_traceback = "".join(traceback.format_exception(
                type(error), error, getattr(error, "__traceback__", None))) if error is not None else "no error object"
            entry = (f"{now()} RESTORE FAILURE build_id={self.build_id} "
                     f"production={self.production}\n"
                     f"active_state={self.active_state} exists={self.active_state.exists()} "
                     f"quarantine={self.original_quarantine} exists={quarantine_exists}\n"
                     f"{error_traceback}\n")
            with self.failure_log.open("a", encoding="utf-8") as handle:
                handle.write(entry)
        except Exception:
            pass

    def orphaned(self, *, grace_seconds: int = 120) -> bool:
        """True when this swap is active but its guard is gone or overdue.

        A live guard process restores at TTL itself; if the recorded PID is
        still alive and the wall-clock deadline has not passed by more than
        the grace window we leave it alone (avoids racing a healthy guard).
        A guard whose PID is dead, unknown, or whose deadline passed more
        than `grace_seconds` ago while still active is treated as orphaned.
        """
        state = self.read_active_state()
        if not state or not state.get("active"):
            return False
        pid = state.get("guard_pid")
        if pid is None:
            return True
        if not _pid_alive(int(pid)):
            return True
        deadline = state.get("restore_deadline_utc")
        if deadline:
            try:
                expired_at = datetime.fromisoformat(deadline)
                if datetime.now(timezone.utc) > expired_at + timedelta(seconds=grace_seconds):
                    return True
            except ValueError:
                return True
        return False


def _pids_running_from(production: Path) -> list[int]:
    """PIDs of Phase_studio.exe processes running from the production dir.

    psutil when available; otherwise a Win32 API fallback. Never raises.
    """
    exe_lower = str((production / "Phase_studio.exe").resolve()).lower()
    try:
        import psutil
        result = []
        for process in psutil.process_iter(["name", "exe"]):
            try:
                if ((process.info["name"] or "").lower() == "phase_studio.exe"
                        and (process.info["exe"] or "").lower() == exe_lower):
                    result.append(process.pid)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        return result
    except ImportError:
        pass
    try:
        class PROCESSENTRY32W(ctypes.Structure):
            _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                        ("th32ProcessID", wintypes.DWORD), ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
                        ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                        ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long),
                        ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]

        k32 = ctypes.windll.kernel32
        snapshot = k32.CreateToolhelp32Snapshot(0x2, 0)  # TH32CS_SNAPPROCESS
        if not snapshot or snapshot == -1:
            return []
        try:
            entry = PROCESSENTRY32W()
            entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
            candidates = []
            ok = k32.Process32FirstW(snapshot, ctypes.byref(entry))
            while ok:
                if entry.szExeFile.lower() == "phase_studio.exe":
                    candidates.append(int(entry.th32ProcessID))
                ok = k32.Process32NextW(snapshot, ctypes.byref(entry))
            matched = []
            for pid in candidates:
                handle = k32.OpenProcess(0x1000, False, pid)
                if not handle:
                    continue
                try:
                    buf = ctypes.create_unicode_buffer(1024)
                    size = wintypes.DWORD(1024)
                    if (k32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size))
                            and buf.value.lower() == exe_lower):
                        matched.append(pid)
                finally:
                    k32.CloseHandle(handle)
            return matched
        finally:
            k32.CloseHandle(snapshot)
    except Exception:
        return []


def close_test_wrappers(production: Path, timeout: float = 12.0) -> None:
    """Close only Phase_studio.exe processes running from the temporary build.

    Best-effort by design: a failure here must never prevent the restore
    (Addendum 3.16.19 §1). Uses WM_CLOSE first, then terminates leftovers.
    """
    pids = _pids_running_from(production)
    if not pids:
        return
    user32 = ctypes.windll.user32
    k32 = ctypes.windll.kernel32
    callback_type = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    pid_set = set(pids)

    def close_window(hwnd, _):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pid_set and user32.IsWindowVisible(hwnd):
            user32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE
        return True

    user32.EnumWindows(callback_type(close_window), 0)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not _pids_running_from(production):
            return
        time.sleep(0.5)
    for pid in _pids_running_from(production):
        handle = k32.OpenProcess(0x0001, False, pid)  # PROCESS_TERMINATE
        if handle:
            try:
                k32.TerminateProcess(handle, 1)
            finally:
                k32.CloseHandle(handle)


def recover_orphaned_swaps(evidence: Path, production: Path) -> list[dict]:
    """Restore every orphaned swap recorded under the evidence directory."""
    recovered = []
    if not Path(evidence).is_dir():
        return recovered
    for state_path in sorted(Path(evidence).glob("*-active.json")):
        try:
            state = json.loads(state_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        if not state.get("active"):
            continue
        build_id = state.get("build_id") or state_path.stem.removesuffix("-active")
        guard = JanaSwapGuard(production, production, Path(evidence), "0" * 64, build_id)
        recorded_quarantine = state.get("original_quarantine")
        if recorded_quarantine:
            guard.original_quarantine = Path(recorded_quarantine)
        if not guard.orphaned():
            continue
        try:
            close_test_wrappers(guard.production)
        except Exception:
            pass
        try:
            report = guard.restore()
            recovered.append({"build_id": build_id, "report": report})
        except Exception as error:
            guard.log_restore_failure(error)
            recovered.append({"build_id": build_id, "error": f"{type(error).__name__}: {error}"})
    return recovered


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--production", type=Path, required=True)
    parser.add_argument("--development", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--expected-exe-sha256", required=True)
    parser.add_argument("--build-id", required=True)
    parser.add_argument("--ttl-seconds", type=int, default=1200)
    parser.add_argument("--restore-request", type=Path, required=True)
    parser.add_argument("--restore-only", action="store_true")
    parser.add_argument("--doctor", action="store_true",
                        help="recover orphaned or overdue swaps recorded in the evidence directory")
    args = parser.parse_args()

    check_environment()

    if args.doctor:
        recovered = recover_orphaned_swaps(args.evidence, args.production)
        print(json.dumps({"doctor": True, "recovered": recovered}, ensure_ascii=False), flush=True)
        return 1 if any("error" in item for item in recovered) else 0

    guard = JanaSwapGuard(args.production, args.development, args.evidence,
                          args.expected_exe_sha256, args.build_id)

    if args.restore_only:
        try:
            close_test_wrappers(args.production)
        except Exception as error:
            print(f"WARNING: closing test wrappers failed ({error}); restoring anyway", flush=True)
        try:
            print(json.dumps(guard.restore(), ensure_ascii=False), flush=True)
            return 0
        except Exception as error:
            guard.log_restore_failure(error)
            print(f"RESTORE FAILED: {error} (logged to {guard.failure_log})", flush=True)
            return 1

    guard.activate(ttl_seconds=args.ttl_seconds, guard_pid=os.getpid())
    deadline = time.monotonic() + args.ttl_seconds
    state = guard.read_active_state() or {}
    state["restore_deadline_monotonic"] = deadline
    state["restore_request"] = str(args.restore_request)
    guard._write(guard.active_state, state)
    print(f"ACTIVE {guard.build_id}; restore at TTL or request file: {args.restore_request}", flush=True)
    status = 0
    try:
        while time.monotonic() < deadline and not args.restore_request.exists():
            time.sleep(1)
    except BaseException as error:
        status = 1
        print(f"Guard loop aborted ({type(error).__name__}); restoring now", flush=True)
    finally:
        # THE restore must always be attempted, even when closing the test
        # wrappers fails, and must be logged unambiguously when it fails.
        try:
            close_test_wrappers(args.production)
        except Exception as error:
            print(f"WARNING: closing test wrappers failed ({error}); restoring anyway", flush=True)
        try:
            report = guard.restore()
            print(f"RESTORED verified={report['verified']} files={report['actual_files']}", flush=True)
        except Exception as error:
            guard.log_restore_failure(error)
            print(f"RESTORE FAILED: {error} (logged to {guard.failure_log})", flush=True)
            status = 1
    return status


if __name__ == "__main__":
    raise SystemExit(main())
