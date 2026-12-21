"""Deterministic morning-checkpoint rendering contracts."""

import json
from pathlib import Path

from render_project_b_report import render


def test_directory_build_without_sha_does_not_crash_or_invent_hash():
    data = {
        "last_verified_at": "2026-12-21T00:00:00+00:00",
        "stale": False,
        "stage": "development",
        "release_ready": False,
        "branch": "development",
        "head": "abc123",
        "directive": {"path": "directive.md", "sha256": "known"},
        "queue": "queue.md",
        "new_since_previous_morning_report": [],
        "verified_evidence": [],
        "builds": {
            "delivery": {"path": "C:/package", "manifest": "BUILD_MANIFEST.json"},
            "onefile": {"path": "C:/package/app.exe", "sha256": "abc"},
        },
        "open_p0": [],
        "explicitly_not_claimed": [],
    }
    report = render(data)
    assert "- delivery: `C:/package`\n  SHA-256: nevztahuje se na adresář" in report
    assert "- onefile: `C:/package/app.exe`\n  SHA-256: `abc`" in report
    assert "SHA-256: `None`" not in report


def test_current_checkpoint_renders_without_stale_production_hash():
    root = Path(__file__).resolve().parents[1]
    data = json.loads((root / "docs/evidence/PROJECT_B_CURRENT_CHECKPOINT.json").read_text(encoding="utf-8"))
    report = render(data)
    production_block = report.split("- production: `", 1)[1].split("\n- delivery:", 1)[0]
    assert data["builds"]["production"]["sha256"] in production_block
    assert data["builds"]["production"]["prior_verified_onedir_sha256"] not in production_block
    assert "nevztahuje se na adresář" in report
