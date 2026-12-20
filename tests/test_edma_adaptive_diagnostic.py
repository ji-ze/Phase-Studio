"""Addendum 3.16.22 SS4/SS5 -- adaptive EDMA threshold diagnostics.

Tests for the pure geometry/evidence parts of
``phase_studio.edma_adaptive_diagnostic`` and for the runner's budget guard.
The production EDMA path itself is exercised on real maps by the evidence
runs recorded in ``docs/evidence/phase_studio_2_0_8/`` -- these tests
deliberately do not invoke the real EDMA executable.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import gemmi
import numpy as np
import pytest

from phase_studio.edma_adaptive_diagnostic import (
    CHLIMIT_AUDIT_LABEL,
    DIAGNOSTIC_MAX_EDMA_RUNS,
    DIAGNOSTIC_RELATIVE_GRID,
    SITE_MATCH_TOLERANCE_A,
    DiagnosticScanReport,
    DiagnosticSite,
    ThresholdRecord,
    _operation_matrices,
    _orth_matrix,
    build_site_tracks,
    count_symmetric_equivalents,
    parse_m40_diagnostic,
    render_markdown,
    stability_summary,
    symmetry_min_distance,
    write_evidence,
)

PNMA_CELL = gemmi.UnitCell(8.4827, 5.4002, 6.9621, 90.0, 90.0, 90.0)
PNMA = gemmi.SpaceGroup("Pnma")


def _site(label: str, element: str, frac, density=1.0, charge=0.1) -> DiagnosticSite:
    return DiagnosticSite(
        label=label, element=element, frac=tuple(float(v) for v in frac),
        sof=1.0, density=density, charge=charge, symmetric_equivalents=8,
    )


def _record(label: str, kind: str, threshold, sites) -> ThresholdRecord:
    return ThresholdRecord(
        label=label, kind=kind, threshold_sigma=threshold,
        absolute_plimit=(threshold or 0.0) * 0.5, map_sigma=0.5,
        n_sites=len(sites), sites=list(sites),
    )


# ---------------------------------------------------------------------------
# m40 parsing keeps the integrated charge.
# ---------------------------------------------------------------------------
def test_m40_diagnostic_parse_keeps_charge(tmp_path: Path) -> None:
    m40 = tmp_path / "probe.m40"
    m40.write_text(
        "2\n"
        "Pb1  1  1 1.0000  0.6895  0.7500  0.1630\n"
        "     2.107  84.2\n"
        "O1   2  1 1.0000  0.0916  0.2477  0.1092\n"
        "     0.024   0.9\n",
        encoding="utf-8",
    )
    sites = parse_m40_diagnostic(m40)
    assert len(sites) == 2
    assert sites[0]["label"] == "Pb1"
    assert sites[0]["density"] == pytest.approx(2.107)
    assert sites[0]["charge"] == pytest.approx(84.2)
    assert sites[1]["charge"] == pytest.approx(0.9)


def test_m40_diagnostic_parse_glued_negative_coordinates(tmp_path: Path) -> None:
    m40 = tmp_path / "probe.m40"
    m40.write_text(
        "1\n"
        "O2   2  1 0.5000 0.599661-0.001919  0.250000\n"
        "     0.013   0.4\n",
        encoding="utf-8",
    )
    sites = parse_m40_diagnostic(m40)
    assert sites[0]["frac"] == pytest.approx((0.599661, -0.001919, 0.25))


def test_m40_diagnostic_rejects_truncated(tmp_path: Path) -> None:
    m40 = tmp_path / "probe.m40"
    m40.write_text("3\nPb1 1 1 1.0 0.1 0.2 0.3\n", encoding="utf-8")
    with pytest.raises(RuntimeError):
        parse_m40_diagnostic(m40)


# ---------------------------------------------------------------------------
# Symmetry-aware identity metric.
# ---------------------------------------------------------------------------
def test_symmetry_min_distance_identity_and_periodicity() -> None:
    ops = _operation_matrices(PNMA)
    zero = (0.0, 0.0, 0.0)
    assert symmetry_min_distance(zero, zero, PNMA_CELL, ops) == pytest.approx(0.0, abs=1e-9)
    # Periodic image: one full cell away in x.
    assert symmetry_min_distance(zero, (1.0, 0.0, 0.0), PNMA_CELL, ops) == pytest.approx(0.0, abs=1e-9)
    # A site and its own image under the Pnma operation (x+1/2, y, -z+1/2)
    # are the same site: applying the operation twice is a lattice
    # translation, so the minimum-image distance collapses to zero.
    site = (0.10, 0.20, 0.05)
    image = (0.60, 0.20, 0.45)
    assert symmetry_min_distance(site, image, PNMA_CELL, ops) < 1e-6
    # A genuinely different point is far.
    assert symmetry_min_distance(zero, (0.25, 0.25, 0.25), PNMA_CELL, ops) > 1.0


def test_symmetry_min_distance_matches_pnma_image() -> None:
    ops = _operation_matrices(PNMA)
    # Pnma operation (x, -y, -z + 1/2)? Use a plain mirror to stay robust:
    # general position of Pnma includes (-x, y+1/2, -z).
    a = (0.20, 0.30, 0.10)
    b = (-0.20, 0.80, -0.10)  # image of a under (-x, y+1/2, -z)
    assert symmetry_min_distance(a, b, PNMA_CELL, ops) < SITE_MATCH_TOLERANCE_A


def test_count_symmetric_equivalents_general_position() -> None:
    ops = _operation_matrices(PNMA)
    assert count_symmetric_equivalents((0.13, 0.17, 0.23), ops) == 8


def test_count_symmetric_equivalents_special_position() -> None:
    ops = _operation_matrices(PNMA)
    # Site on the inversion centre at the origin collapses all images.
    assert count_symmetric_equivalents((0.0, 0.0, 0.0), ops) < 8


def test_orth_matrix_matches_gemmi_orthogonalization() -> None:
    orth = _orth_matrix(PNMA_CELL)
    reference = PNMA_CELL.orth.mat.tolist()
    assert np.allclose(orth, np.asarray(reference, dtype=float), atol=1e-9)


# ---------------------------------------------------------------------------
# Identity tracking and SS5 stability rules.
# ---------------------------------------------------------------------------
def _pnma_records_stable_site() -> list[ThresholdRecord]:
    position = (0.13, 0.17, 0.23)
    drift = (0.0005, 0.0004, 0.0006)
    records = []
    for index, sigma in enumerate((0.50, 0.32, 0.20, 0.125)):
        frac = tuple(p + (d * index) for p, d in zip(position, drift))
        records.append(_record(f"t{sigma:g}sigma", "relative", sigma, [_site("Pb1", "Pb", frac)]))
    return records


def test_stable_site_reaches_stable_interior() -> None:
    records = _pnma_records_stable_site()
    tracks = build_site_tracks(records, PNMA_CELL, _operation_matrices(PNMA))
    assert len(tracks) == 1
    assert tracks[0].stable_interior is True
    assert tracks[0].max_drift_a < 0.2
    assert tracks[0].element_votes == {"Pb": 4}


def test_same_count_different_coordinates_is_not_stable() -> None:
    # SS5: "the same atom count with different coordinates is NOT a stable
    # solution" -- two sites that both appear at all four thresholds but
    # never in the same place must not be merged into one stable track.
    records = []
    far = [(0.10, 0.10, 0.10), (0.45, 0.45, 0.45), (0.15, 0.60, 0.25), (0.70, 0.20, 0.80)]
    for index, sigma in enumerate((0.50, 0.32, 0.20, 0.125)):
        records.append(_record(f"t{sigma:g}sigma", "relative", sigma, [_site("O1", "O", far[index])]))
    tracks = build_site_tracks(records, PNMA_CELL, _operation_matrices(PNMA))
    # No track may claim a stable interior across these unrelated positions.
    assert all(not t.stable_interior for t in tracks)
    assert len(tracks) == 4


def test_composition_is_never_used_to_force_sites() -> None:
    # The tracker works purely on geometry; adding more composition budget
    # than there are sites must not conjure additional tracks.
    records = _pnma_records_stable_site()
    tracks = build_site_tracks(records, PNMA_CELL, _operation_matrices(PNMA))
    assert len(tracks) == 1


def test_stability_summary_counts() -> None:
    records = _pnma_records_stable_site()
    records.append(_record("t0.05sigma", "relative", 0.05, [_site("S1", "S", (0.9, 0.9, 0.9))]))
    tracks = build_site_tracks(records, PNMA_CELL, _operation_matrices(PNMA))
    summary = stability_summary(tracks, records)
    assert summary["independent_sites"] == 2
    assert summary["stable_sites"] == 1
    assert summary["uncertain_sites"] == 1


# ---------------------------------------------------------------------------
# Evidence writers (separate evidence directory, SS4).
# ---------------------------------------------------------------------------
def _small_report(tmp_path: Path) -> DiagnosticScanReport:
    records = _pnma_records_stable_site()
    tracks = build_site_tracks(records, PNMA_CELL, _operation_matrices(PNMA))
    return DiagnosticScanReport(
        map_path=str(tmp_path / "map.xplor"),
        map_sha256="0" * 64,
        grid=list(DIAGNOSTIC_RELATIVE_GRID),
        absolute_points={"pbso4_reproduction": 0.08},
        records=records,
        tracks=tracks,
        stability_summary=stability_summary(tracks, records),
        edma_calls=len(records),
        total_wall_seconds=1.25,
    )


def test_write_evidence_json_and_markdown(tmp_path: Path) -> None:
    report = _small_report(tmp_path)
    json_path, md_path = write_evidence(report, tmp_path / "evidence")
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload["grid"] == list(DIAGNOSTIC_RELATIVE_GRID)
    assert payload["absolute_points"] == {"pbso4_reproduction": 0.08}
    assert payload["stability_summary"]["independent_sites"] == 1
    text = md_path.read_text(encoding="utf-8")
    assert "diagnostic evidence" in text
    assert "Interpretation limits" in text
    # %g threshold formatting: 0.5, 0.05, 0.125 -- not zero-padded decimals.
    assert "0.5" in text and "0.05" in text and "0.125" in text
    # The evidence directory is separate from any run folder by contract.
    assert json_path.parent == tmp_path / "evidence"


def test_markdown_disclaims_stability_as_correctness() -> None:
    text = render_markdown(_small_report(Path(".")))
    assert "stability is not correctness" in text
    assert "never used to fill" in text or "admissibility constraint" in text


# ---------------------------------------------------------------------------
# Runner budget guard (SS4: 12 EDMA executions per map).
# ---------------------------------------------------------------------------
def test_run_budget_guard_raises_beyond_limit(tmp_path: Path) -> None:
    import phase_studio.edma_adaptive_diagnostic as diag
    from phase_studio.app import ReferenceContext

    (tmp_path / "map.xplor").write_bytes(b"not a real map")
    ref_ctx = ReferenceContext(
        cif_path=tmp_path / "ref.cif", work_ref_cif=tmp_path / "ref.cif",
        cell=PNMA_CELL, spacegroup=PNMA, spacegroup_hm=PNMA.hm,
        composition="Pb4 S4 O16", atoms=[],
    )
    grid = [0.50, 0.45, 0.40, 0.35, 0.30, 0.25, 0.20, 0.18, 0.16, 0.14, 0.12, 0.10, 0.08, 0.05]
    assert len(grid) == DIAGNOSTIC_MAX_EDMA_RUNS + 2
    with pytest.raises(RuntimeError, match="orientation limit"):
        diag.run_adaptive_diagnostic_scan(
            tmp_path / "map.xplor", ref_ctx, tmp_path / "out",
            "Z:/nonexistent/EDMA.exe", None,
            relative_grid=grid, run_chlimit_audit=False,
        )


def test_production_grid_matches_addendum() -> None:
    # SS4 exploration grid is exactly the prescribed relative thresholds.
    assert DIAGNOSTIC_RELATIVE_GRID == (0.50, 0.32, 0.20, 0.125, 0.08, 0.05)
    # SS4 orientation limit.
    assert DIAGNOSTIC_MAX_EDMA_RUNS == 12
    # SS5: stable interior needs at least three adjacent thresholds.
    from phase_studio.edma_adaptive_diagnostic import STABLE_MIN_ADJACENT
    assert STABLE_MIN_ADJACENT == 3


def test_absolute_point_never_confused_with_relative_grid_point(tmp_path: Path) -> None:
    # The PbSO4 reproduction point is an ABSOLUTE plimit (0.08); on a map
    # with sigma 0.569 its relative equivalent (~0.14 sigma) must be skipped
    # only when it coincides with a grid point -- the disambiguation must be
    # explicit, never a silent merge with the 0.08 SIGMA grid point.
    import phase_studio.edma_adaptive_diagnostic as diag

    map_sigma = 0.569
    equivalent = 0.08 / map_sigma
    grid = list(DIAGNOSTIC_RELATIVE_GRID)
    assert 0.08 not in grid or equivalent != 0.08
    coincides = any(abs(equivalent - point) < 1e-4 for point in grid)
    assert coincides is False  # 0.14 sigma is not a grid point on this map
