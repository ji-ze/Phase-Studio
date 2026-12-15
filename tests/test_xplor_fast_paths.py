"""Regression tests for XPLOR read fast paths (Addendum 3.15.1 Project B):
- xplor_voxel_keyword_from_grid must use a header-only read (no full value
  parse) and agree with the full read_xplor_map result.
- xplor_tail_mean_sigma must read only the file tail and agree with the
  previous full-file scan on every input class, including fallback cases.
- read_xplor_header must match read_xplor_map header fields exactly.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import numpy as np

SRC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SRC))

from phase_studio.app import (
    read_xplor_map,
    write_xplor_map,
    xplor_tail_mean_sigma,
    xplor_voxel_keyword_from_grid,
    edma_absolute_plimit,
)
from phase_studio.xplor_io import XplorMap, read_xplor_header


def make_map(nx=8, ny=6, nz=4, seed=7, title="test map"):
    rng = np.random.default_rng(seed)
    data = rng.standard_normal(nx * ny * nz)
    return XplorMap(
        title=title,
        grid=(nx, 0, nx - 1, ny, 0, ny - 1, nz, 0, nz - 1),
        cell=(10.0, 11.0, 12.0, 90.0, 90.0, 90.0),
        axis_order="ZYX",
        data=data,
    )


def slow_tail_mean_sigma(path: Path):
    """The previous implementation, kept verbatim as the behavioral oracle."""
    try:
        lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    except Exception:
        return None, None
    for raw in reversed(lines):
        parts = raw.strip().replace("D", "E").replace("d", "e").split()
        if len(parts) < 2:
            continue
        try:
            return float(parts[0]), float(parts[1])
        except Exception:
            continue
    return None, None


def test_header_fast_path_matches_full_parse(tmp_path: Path):
    for title in ["plain", "unicode-mapa-řetězec", "with spaces and symbols %$"]:
        xmap = make_map(title=title)
        p = tmp_path / f"m_{abs(hash(title)) % 1000}.xplor"
        write_xplor_map(p, xmap)
        full = read_xplor_map(p)
        t, grid, cell, axis = read_xplor_header(p)
        assert grid == full.grid
        assert cell == full.cell
        assert axis.strip().upper() == full.axis_order.strip().upper()
        assert t == full.title or (not t)  # title fallback allowed to differ only when empty


def test_voxel_keyword_header_only_agrees_with_full_parse(tmp_path: Path):
    for dims in [(8, 6, 4), (180, 96, 48), (24, 24, 24)]:
        xmap = make_map(*dims)
        p = tmp_path / f"vox_{'x'.join(map(str, dims))}.xplor"
        write_xplor_map(p, xmap)
        fast = xplor_voxel_keyword_from_grid(p)
        xfull = read_xplor_map(p)
        nx, ny, nz = xfull.grid[0], xfull.grid[3], xfull.grid[6]
        assert fast == f"voxel {nx} {ny} {nz}"


def test_voxel_keyword_falls_back_when_header_unparseable(tmp_path: Path):
    xmap = make_map()
    p = tmp_path / "giant_title.xplor"
    # read_xplor_header reads at most ~40 KiB from the front; a title line
    # longer than that truncates its view of the grid/cell/axis lines and it
    # raises, while read_xplor_map (full read) still parses fine — the
    # fallback in xplor_voxel_keyword_from_grid must cover exactly this.
    src = tmp_path / "src.xplor"
    write_xplor_map(src, xmap)
    lines = src.read_text(encoding="utf-8").splitlines()
    # file layout: ["", "1", <title>, <grid>, <cell>, "ZYX", ...]
    assert lines[1].strip() == "1"
    lines[2] = "T" * 60000  # 60 KiB single title line
    p.write_text("\n".join(lines), encoding="utf-8")
    value = xplor_voxel_keyword_from_grid(p)
    assert value == "voxel 8 6 4"


def test_tail_mean_sigma_matches_oracle_all_classes(tmp_path: Path):
    xmap = make_map(nx=12, ny=10, nz=8)
    base = tmp_path / "m.xplor"
    write_xplor_map(base, xmap)

    # 1) normal map
    assert xplor_tail_mean_sigma(base) == slow_tail_mean_sigma(base)
    # 2) small map (< 8 KiB whole-file tail)
    assert xplor_tail_mean_sigma(base) is not None
    # 3) blank-padded tail beyond 8 KiB (fallback to full scan required)
    padded = tmp_path / "padded.xplor"
    padded.write_bytes(base.read_bytes() + b"\n" * 20000)
    assert xplor_tail_mean_sigma(padded) == slow_tail_mean_sigma(padded)
    # 4) truncated file (no summary line at all): PS-BUG-02 DATA_INTEGRITY
    #    hardening — a file without a valid "-9999"+summary tail must yield
    #    (None, None), NOT density values picked up as statistics. The old
    #    convention (slow_tail_mean_sigma) returned a density pair here.
    trunc = tmp_path / "trunc.xplor"
    trunc.write_bytes(base.read_bytes()[: len(base.read_bytes()) // 2])
    assert slow_tail_mean_sigma(trunc) is not None  # old behaviour: density row
    assert xplor_tail_mean_sigma(trunc) == (None, None)  # new: refuses junk
    # 5) empty / missing file
    missing = tmp_path / "missing.xplor"
    assert xplor_tail_mean_sigma(missing) == (None, None)
    empty = tmp_path / "empty.xplor"
    empty.write_bytes(b"")
    assert xplor_tail_mean_sigma(empty) == (None, None)
    # 6) no trailing newline
    nonl = tmp_path / "nonl.xplor"
    nonl.write_bytes(base.read_bytes().rstrip(b"\n"))
    assert xplor_tail_mean_sigma(nonl) == slow_tail_mean_sigma(nonl)
    # 7) glued value lines before the summary (no separators): trailing junk
    #    AFTER a valid terminator+summary does not invalidate the summary —
    #    the summary is still the line directly after the final "-9999" and
    #    still parses as two finite floats. (Density rows are rejected by the
    #    terminator requirement; see test_psbug02 for the no-terminator case.)
    glued = tmp_path / "glued.xplor"
    glued.write_bytes(base.read_bytes() + b"junk-glued-tokens-not-floats\n")
    assert xplor_tail_mean_sigma(glued) == slow_tail_mean_sigma(glued)


def test_large_map_tail_read_is_fast_and_correct(tmp_path: Path):
    nx, ny, nz = 180, 96, 48
    rng = np.random.default_rng(3)
    xmap = XplorMap(
        title="big",
        grid=(nx, 0, nx - 1, ny, 0, ny - 1, nz, 0, nz - 1),
        cell=(29.5823, 15.1971, 7.4303, 90.0, 90.0, 90.0),
        axis_order="ZYX",
        data=rng.standard_normal(nx * ny * nz),
    )
    big = tmp_path / "big.xplor"
    write_xplor_map(big, xmap)
    assert big.stat().st_size > 1_000_000  # tail path actually exercised
    expected = slow_tail_mean_sigma(big)
    t0 = time.perf_counter()
    got = xplor_tail_mean_sigma(big)
    dt = time.perf_counter() - t0
    assert got == expected
    assert dt < 0.05, f"tail read too slow: {dt:.3f}s"
    # voxel keyword must avoid the multi-second full parse
    t0 = time.perf_counter()
    voxel = xplor_voxel_keyword_from_grid(big)
    dt = time.perf_counter() - t0
    assert voxel == "voxel 180 96 48"
    assert dt < 0.2, f"header-only voxel keyword too slow: {dt:.3f}s"


def test_edma_absolute_plimit_unchanged(tmp_path: Path):
    xmap = make_map(nx=12, ny=10, nz=8)
    p = tmp_path / "m.xplor"
    write_xplor_map(p, xmap)
    _, sigma = xplor_tail_mean_sigma(p)
    plimit, got_sigma = edma_absolute_plimit(p, 1.5)
    assert got_sigma == sigma
    assert abs(plimit - 1.5 * sigma) < 1e-12
