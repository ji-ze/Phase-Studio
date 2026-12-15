"""Small, dependency-free helpers for launching and interoperating with
external Windows processes (Superflip, EDMA, the Jana2020 wrapper).

Deliberately has no PySide6/matplotlib/numpy/gemmi dependency: both
phase_studio.app (the full GUI, heavy imports) and phase_studio.jana_superflip
(which keeps its own import footprint light for the single-pass Jana2020
wrapper path) import from here, so this module must stay importable with
nothing beyond the standard library.
"""

from __future__ import annotations

import locale
import os
import sys


def text_encoding() -> str:
    """Best text encoding for this platform's console/subprocess I/O."""
    if os.name == "nt":
        return "mbcs"
    return locale.getpreferredencoding(False) or "utf-8"


def allow_external_process_foreground(process_id: int) -> bool:
    """Let a newly launched Windows process use normal native foreground rules.

    This grants permission once; it neither activates a window nor polls for
    one. Other platforms deliberately keep their default window-manager
    behaviour. Never raises: a failure here should never interrupt the
    calling workflow.
    """
    if sys.platform != "win32" or int(process_id) <= 0:
        return False
    try:
        import ctypes

        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        return bool(user32.AllowSetForegroundWindow(int(process_id)))
    except Exception:
        return False


def sanitized_native_env() -> dict:
    """Minimal environment block for launching Jana2020 native tools.

    Empirically (2026-12-15, Phase Studio dev copy, Jana2020 superflip.exe
    2020-xx build): the legacy Fortran tools deadlock at 100% CPU inside
    their startup when the *inherited* environment block has the shape of a
    large interactive/desktop session (hundreds of variables, ~8.7 kB+ and
    other size bands). The deadlock is silent: the child never writes a
    byte to stdout and never exits. A fixed, small whitelist of standard
    variables (PATH, TEMP, ...) reproduces none of the deadlocks across all
    tested block sizes, because the trigger lives in the *combination* of
    variable count and block layout, not in any single value these tools
    actually read. Callers must pass this dict explicitly as ``env=`` to
    ``subprocess.Popen`` (or ``app.run_command``); do NOT let these tools
    inherit the full GUI environment.

    This is exposure *reduction*, not a hard guarantee: the underlying
    trigger belongs to the legacy tool binary. Independent protection
    against any residual hang is a mandatory wall-clock timeout at every
    native-tool launch site (see ``NATIVE_TOOL_TIMEOUT_SECONDS``).
    """
    keys = (
        "PATH", "PATHEXT", "TEMP", "TMP", "SYSTEMROOT", "SYSTEMDRIVE",
        "COMSPEC", "WINDIR", "OS", "NUMBER_OF_PROCESSORS",
        "HOMEDRIVE", "HOMEPATH", "USERPROFILE", "LOCALAPPDATA", "APPDATA",
        "USERNAME", "COMPUTERNAME", "JANA2020DIR",
    )
    env = {k: os.environ[k] for k in keys if k in os.environ}
    return env


# Independent hang guard for Jana2020 native tools (Superflip, EDMA): a
# wall-clock ceiling enforced by run_command's deadline loop / the wrapper's
# reader loop. Sanitizing the environment removes the one KNOWN trigger
# (environment-block-shaped RTL startup deadlock, IR-20261215-02), but a
# legacy binary can hang for other reasons, so every native-tool launch
# must also carry this bounded-time backstop. Override per call site for
# genuinely longer runs; pass ``timeout=None`` only deliberately.
NATIVE_TOOL_TIMEOUT_SECONDS = 3600


def no_console_popen_kwargs() -> dict:
    """Extra ``subprocess`` keyword arguments that keep a console child
    process from flashing up its own console window on Windows.

    Phase Studio's GUI executables are built windowed (``console=False``), so
    the process has no console of its own. When such a process starts a
    console-subsystem child (EDMA, Superflip), Windows allocates a brand new
    console *with a visible window* for it -- redirecting stdout/stderr to a
    pipe does not prevent that. ``CREATE_NO_WINDOW`` allocates the console
    without a window, which is what makes the child silent while leaving its
    redirected streams, exit code and termination behaviour untouched.

    ``STARTUPINFO``/``SW_HIDE`` is set as well: ``CREATE_NO_WINDOW`` covers
    the console-subsystem case, and the show-window flag covers a child that
    turns out to be a GUI-subsystem executable instead.

    Returns an empty dict on every non-Windows platform, so callers can
    always splat the result and stay cross-platform.
    """
    if sys.platform != "win32":
        return {}
    import subprocess

    startupinfo = subprocess.STARTUPINFO()
    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startupinfo.wShowWindow = subprocess.SW_HIDE
    return {
        "creationflags": subprocess.CREATE_NO_WINDOW,
        "startupinfo": startupinfo,
    }


def ensure_visible_console(title: str = "") -> bool:
    """Give this process one visible console window and bind stdout/stderr to it.

    Used only by the wrapper-only Jana2020 workflows (Superflip only,
    Superflip + SharpED), where the console IS the user's live execution
    feedback because no Phase Studio main window opens.

    The wrapper is built windowed, so it normally has no console at all. That
    is why the console the user used to see was empty: it belonged to the
    Superflip child process, whose stdout/stderr were redirected into a pipe
    for logging, leaving its window with nothing to print. Allocating a
    console here -- and launching the child hidden with its output teed back
    into this console -- keeps exactly one visible window and puts the real
    output in it.

    Returns True when a console is available afterwards. Never raises: losing
    the console must never take down a calculation.
    """
    if sys.platform != "win32":
        return False
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32  # type: ignore[attr-defined]
        if not kernel32.GetConsoleWindow():
            if not kernel32.AllocConsole():
                return False
        if title:
            try:
                kernel32.SetConsoleTitleW(str(title))
            except Exception:
                pass
    except Exception:
        return False

    # A windowed build starts with sys.stdout/sys.stderr as None (or detached),
    # so bind them to the console device explicitly; otherwise every print()
    # into the freshly allocated console would silently do nothing.
    for name, device, mode in (
        ("stdout", "CONOUT$", "w"),
        ("stderr", "CONOUT$", "w"),
    ):
        stream = getattr(sys, name, None)
        try:
            if stream is not None and stream.fileno() >= 0:
                continue
        except Exception:
            pass
        try:
            handle = open(device, mode, buffering=1, encoding=text_encoding(), errors="replace")
            setattr(sys, name, handle)
        except Exception:
            pass
    return True
