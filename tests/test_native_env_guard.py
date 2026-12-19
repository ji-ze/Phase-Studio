"""Regression tests for the Jana2020 native-tool environment deadlock fix.

Two layers are guarded:

1. ``sanitized_native_env()`` — the fixed whitelist environment passed to
   Jana2020 native tools (Superflip, EDMA). These legacy Fortran binaries can
   deadlock at 100 % CPU during startup depending on the shape of the
   *inherited* environment block (IR-20261215-02): a full interactive/session
   environment lands in a deterministic hang band, so the tools must never
   inherit it.
2. The independent wall-clock timeout guard — sanitization is exposure
   reduction, NOT a formal guarantee (hangs for intermediate env layouts are
   stochastic), so every native-tool launch site must also pass a bounded
   ``timeout``.

The last test (deterministic hang oracle) needs the real ``superflip.exe``
from Jana2020 and is skipped when it is not installed. Its input file is a
self-contained synthetic Phase Studio test fixture (no user data).

Run inside the PhaseStudio checkout with the project venv:
    python -m pytest tests/test_native_env_guard.py -v
or against another checkout:
    PHASESTUDIO_SRC=C:/path/to/checkout python -m pytest test_native_env_guard.py -v
"""
import ast
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

SRC = Path(os.environ.get("PHASESTUDIO_SRC", Path(__file__).resolve().parents[1]))
if SRC.is_dir() and str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from phase_studio.process_utils import NATIVE_TOOL_TIMEOUT_SECONDS, sanitized_native_env

# Self-contained synthetic superflip input (Phase Studio test fixture,
# 1 structure factor, 1 cycle — no external map needed).
INFLIP = (
    "title native env guard regression\n"
    "perform CF\n"
    "outputfile job.m81 job.m80\n"
    "outputformat jana\n"
    "outputbase job\n"
    "writem40 job_tmp.m40\n"
    "dimension 3\n"
    "cell 10 10 10 90 90 90\n"
    "spacegroup P 1\n"
    "centro no\n"
    "symmetry\n"
    "x1 x2 x3\n"
    "endsymmetry\n"
    "composition C2\n"
    "maxcycles 1\n"
    "randomseed 12345\n"
    "dataformat intensity\n"
    "fbegin\n"
    "1 0 0 10\n"
    "endf\n"
)

WHITELIST = {
    "PATH", "PATHEXT", "TEMP", "TMP", "SYSTEMROOT", "SYSTEMDRIVE", "COMSPEC",
    "WINDIR", "OS", "NUMBER_OF_PROCESSORS", "HOMEDRIVE", "HOMEPATH",
    "USERPROFILE", "LOCALAPPDATA", "APPDATA", "USERNAME", "COMPUTERNAME",
    "JANA2020DIR",
}


def _block_bytes(env):
    return sum(len(k.encode()) + 1 + len(v.encode()) + 1 for k, v in env.items()) + 1


def test_sanitized_env_is_pure_whitelist():
    env = sanitized_native_env()
    assert env, "sanitized env is empty"
    assert set(env) <= WHITELIST
    # values are inherited verbatim (no fabrication)
    for key, value in env.items():
        assert value == os.environ[key]
    assert env.get("PATH"), "PATH must survive sanitization"
    assert _block_bytes(env) < 8000, "sanitized env should stay far below the hang bands"


def test_sanitized_env_leaks_no_session_variables():
    env = sanitized_native_env()
    for key in os.environ:
        if key not in WHITELIST:
            assert key not in env, f"non-whitelisted variable leaked: {key}"


def test_child_sees_correct_temp_and_systemroot(tmp_path):
    code = (
        "import os,sys;"
        "sys.stdout.write(os.environ.get('TEMP','')+'|'+"
        "os.environ.get('SYSTEMROOT','')+'|'+os.environ.get('PATH','x')[:1])"
    )
    r = subprocess.run([sys.executable, "-c", code], env=sanitized_native_env(),
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    assert r.stdout.startswith(os.environ.get("TEMP", "")), "TEMP not passed through"
    assert os.environ.get("SYSTEMROOT", "") in r.stdout, "SYSTEMROOT not passed through"
    assert r.stdout.endswith("|" + os.environ.get("PATH", "x")[0]), "PATH not passed through"


def test_native_timeout_constant_is_bounded():
    assert isinstance(NATIVE_TOOL_TIMEOUT_SECONDS, int)
    assert 60 <= NATIVE_TOOL_TIMEOUT_SECONDS <= 86400, "timeout guard must exist and stay sane"


def test_app_run_command_launch_sites_carry_env_and_timeout():
    """AST guard: every run_command() call in app.py passes env= and timeout=."""
    app_py = SRC / "phase_studio" / "app.py"
    if not app_py.exists():
        pytest.skip("phase_studio/app.py not found in SRC")
    tree = ast.parse(app_py.read_text(encoding="utf-8"))
    sites = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            name = getattr(func, "id", None) or getattr(func, "attr", None)
            if name == "run_command":
                sites.append(node)
    assert sites, "no run_command call sites found — AST drift?"
    for call in sites:
        kwargs = {k.arg for k in call.keywords}
        assert "env" in kwargs, f"run_command call without env= (line {call.lineno})"
        assert "timeout" in kwargs, f"run_command call without timeout= (line {call.lineno})"


def test_jana_superflip_wrapper_uses_sanitized_env():
    mod_py = SRC / "phase_studio" / "jana_superflip.py"
    if not mod_py.exists():
        pytest.skip("phase_studio/jana_superflip.py not found in SRC")
    text = mod_py.read_text(encoding="utf-8")
    assert "sanitized_native_env" in text, "wrapper must build child env from the whitelist"
    assert "dict(os.environ)" not in text, "wrapper must not inherit the full session env"
    assert "child_env" in text


def test_run_command_timeout_kills_hanging_child(tmp_path):
    """Independent guard: a never-exiting child is killed and reported."""
    from phase_studio import app as ps_app
    t0 = time.time()
    with pytest.raises(RuntimeError, match="timed out|terminated"):
        ps_app.run_command(
            [sys.executable, "-c", "import time; time.sleep(600)"],
            cwd=tmp_path, log_path=tmp_path / "g.log", log=lambda m: None,
            allow_foreground=True, hide_console=True, timeout=3,
        )
    assert time.time() - t0 < 30, "timeout guard did not fire quickly"


def _superflip_exe():
    for candidate in (r"C:/Jana2020/SUPERFLIP/superflip.exe",):
        if Path(candidate).exists():
            return Path(candidate)
    return None


def test_superflip_deterministic_hang_is_bounded_by_timeout(tmp_path):
    """End-to-end oracle: the KNOWN deadlock trigger (full session env padded
    into the deterministic hang band) is converted from an infinite hang into
    a bounded RuntimeError by the timeout guard.

    The RTL startup deadlock is env-SHAPE dependent and spotty (neighbouring
    block totals hang or complete depending on the variable layout), and the
    ambient session env GROWS during a full test run (PATH prepends,
    PYSIDE6_OPTION_PYTHON_ENUM, QT_QPA_FONTDIR, ...), so one hard-coded pad
    target is not stable: with a grown env the fixed target falls out of the
    hang band and the oracle degrades to "DID NOT RAISE". The scan below
    tries a ladder of block totals with the session env and uses the first
    one that actually deadlocks superflip; if none does on this machine, the
    oracle is inconclusive and skips rather than fails."""
    exe = _superflip_exe()
    if exe is None:
        pytest.skip("Jana2020 superflip.exe not installed")
    from phase_studio import app as ps_app
    (tmp_path / "job.inflip").write_text(INFLIP, encoding="utf-8")
    env_base = dict(os.environ)
    env_base.pop("ZZ_GUARD_TEST_PAD", None)
    current = _block_bytes(env_base)
    ladder = [t for t in (9100, 9000, 9050, 9150, 9200, 9300) if t > current + 22]
    t0 = time.time()
    for target in ladder:
        env = dict(env_base)
        env["ZZ_GUARD_TEST_PAD"] = "x" * (target - current - len("ZZ_GUARD_TEST_PAD") - 2)
        try:
            ps_app.run_command(
                [str(exe), "job.inflip"],
                cwd=tmp_path, log_path=tmp_path / "sf.log", log=lambda m: None,
                allow_foreground=True, hide_console=True, env=env, timeout=10,
            )
        except RuntimeError as exc:
            if "timed out" in str(exc):
                assert time.time() - t0 < 60, "deadlock was not bounded by the timeout guard"
                return
            raise
    pytest.skip(
        "no env block total in the scan ladder deadlocked superflip.exe on "
        "this machine/session (hang band is shape-dependent); oracle inconclusive"
    )


def test_superflip_completes_with_sanitized_env(tmp_path):
    """Positive control: same input, sanitized env — completes promptly."""
    exe = _superflip_exe()
    if exe is None:
        pytest.skip("Jana2020 superflip.exe not installed")
    from phase_studio import app as ps_app
    (tmp_path / "job.inflip").write_text(INFLIP, encoding="utf-8")
    t0 = time.time()
    ps_app.run_command(
        [str(exe), "job.inflip"],
        cwd=tmp_path, log_path=tmp_path / "sf.log", log=lambda m: None,
        allow_foreground=True, hide_console=True,
        env=sanitized_native_env(), timeout=120,
    )
    assert time.time() - t0 < 100, "sanitized-env run unexpectedly slow"
