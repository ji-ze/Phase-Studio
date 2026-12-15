"""A closing execution window must not turn a late cycle into a workflow error."""

from types import SimpleNamespace

from phase_studio.app import ExecutionLogRecord, RunDiagnosticLog


def test_late_worker_logging_after_window_close_is_safe(tmp_path):
    cfg = SimpleNamespace(
        run_id="run_0001", work_dir=tmp_path, jana_inflip=None,
        superflip_exe="superflip.exe", edma_exe="EDMA.exe",
        sharped_api_token="", sharped_base_url="", cycles=1,
    )
    diagnostic = RunDiagnosticLog(tmp_path / "log.txt", cfg)
    diagnostic.provenance.manifest["cycles"]["1"] = {
        "reflection_input": {"records": 1, "path": "input.hkl"},
        "initialization_source": "none", "result": {}, "status": "completed",
    }
    diagnostic.close()

    diagnostic.cycle_summary(1)
    diagnostic.write(ExecutionLogRecord("late worker event"))
    diagnostic.close()

    assert "late worker event" not in (tmp_path / "log.txt").read_text(encoding="utf-8")
