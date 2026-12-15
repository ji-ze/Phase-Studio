"""PS-BUG-01 regression tests: run_process() timeout enforcement.

The deadline in run_process was only checked inside `except queue.Empty`,
so a child that produces output continuously never hit the timeout check:
with timeout=0.25 s a flooding child ran to completion (user repro: 1.18 s,
rc 0, no timeout). These tests pin the fix (deadline checked every loop
iteration, independent of output availability) plus queue/reader-thread
hygiene. The timeout is a NATIVE TOOL EXECUTION BUDGET, not a scientific
convergence criterion; long legitimate runs pass a larger `timeout`.
"""
from __future__ import annotations

import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SRC))

import phase_studio.jana_superflip as js  # noqa: E402


@pytest.fixture()
def isolated_run_process(monkeypatch, tmp_path):
    """run_process without wrapper console side effects (logic under test only)."""
    monkeypatch.setattr(js, "ensure_visible_console", lambda *a, **k: True)
    monkeypatch.setattr(js, "allow_external_process_foreground", lambda *a, **k: True)
    logs = []

    def log(line: str) -> None:
        logs.append(line)

    return log, logs, tmp_path


PY = sys.executable


def test_silent_process_timeout_enforced(isolated_run_process):
    log, logs, tmp = isolated_run_process
    t0 = time.monotonic()
    with pytest.raises(RuntimeError, match="timed out"):
        js.run_process([PY, "-c", "import time; time.sleep(10)"], tmp, log, timeout=0.5)
    elapsed = time.monotonic() - t0
    assert elapsed < 5.0, f"timeout took {elapsed:.2f}s for a silent child"


def test_continuous_output_timeout_enforced(isolated_run_process):
    """User's exact repro class: a line every ~10 ms must still time out."""
    log, logs, tmp = isolated_run_process
    flood = (
        "import time\n"
        "for i in range(600):\n"
        "    print('line %d' % i, flush=True)\n"
        "    time.sleep(0.01)\n"
    )
    t0 = time.monotonic()
    with pytest.raises(RuntimeError, match="timed out"):
        js.run_process([PY, "-c", flood], tmp, log, timeout=0.25)
    elapsed = time.monotonic() - t0
    assert elapsed < 3.0, f"timeout took {elapsed:.2f}s while output flowed"
    assert len(logs) > 5, "child was producing output when the deadline hit"


def test_occasional_output_timeout_enforced(isolated_run_process):
    log, logs, tmp = isolated_run_process
    occasional = (
        "import time\n"
        "for i in range(20):\n"
        "    print('tick %d' % i, flush=True)\n"
        "    time.sleep(0.4)\n"
    )
    t0 = time.monotonic()
    with pytest.raises(RuntimeError, match="timed out"):
        js.run_process([PY, "-c", occasional], tmp, log, timeout=0.6)
    assert time.monotonic() - t0 < 4.0


def test_stdout_closed_before_exit_times_out(isolated_run_process):
    log, logs, tmp = isolated_run_process
    closer = (
        "import os, sys, time\n"
        "sys.stdout.write('bye\\n'); sys.stdout.flush()\n"
        "os.close(1)\n"
        "time.sleep(8)\n"
    )
    t0 = time.monotonic()
    with pytest.raises(RuntimeError):
        js.run_process([PY, "-c", closer], tmp, log, timeout=1.0)
    assert time.monotonic() - t0 < 6.0


def test_grandchild_holding_pipe_times_out(isolated_run_process):
    """Parent exits immediately; a grandchild keeps stdout open and floods.
    EOF must not be inferred from parent exit, and the deadline must fire."""
    log, logs, tmp = isolated_run_process
    parent = (
        "import subprocess, sys\n"
        "code = \"import time\\nfor i in range(400):\\n print('flood', flush=True); time.sleep(0.01)\\n\"\n"
        "subprocess.Popen([sys.executable, '-c', code])\n"
    )
    t0 = time.monotonic()
    with pytest.raises(RuntimeError, match="timed out"):
        js.run_process([PY, "-c", parent], tmp, log, timeout=0.5)
    assert time.monotonic() - t0 < 4.0


def test_reader_thread_and_queue_cleanup_after_timeout(isolated_run_process):
    log, logs, tmp = isolated_run_process
    flood = (
        "import time\n"
        "for i in range(1000):\n"
        "    print('cleanup %d' % i, flush=True)\n"
        "    time.sleep(0.005)\n"
    )
    baseline = threading.active_count()
    with pytest.raises(RuntimeError, match="timed out"):
        js.run_process([PY, "-c", flood], tmp, log, timeout=0.3)
    deadline = time.monotonic() + 5.0
    while threading.active_count() > baseline and time.monotonic() < deadline:
        time.sleep(0.1)
    assert threading.active_count() <= baseline, (
        "reader thread did not exit after the child was killed"
    )


def test_timeout_is_configurable_for_long_runs(isolated_run_process):
    """A legitimate slow child must be able to outlive the default budget."""
    log, logs, tmp = isolated_run_process
    t0 = time.monotonic()
    code = js.run_process([PY, "-c", "import time; time.sleep(1.2); print('ok')"],
                          tmp, log, timeout=10)
    elapsed = time.monotonic() - t0
    assert code == 0
    assert 1.0 < elapsed < 8.0
    assert logs[-1] == "Process finished with code 0"
