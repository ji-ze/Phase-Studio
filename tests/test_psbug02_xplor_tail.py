"""PS-BUG-02 regression tests: XPLOR tail-read mean/sigma extraction.

Two defects are pinned here:
1. _xplor_tail_lines may start the last-chunk read in the middle of a line,
   so the first returned line can be a numeric FRAGMENT: a stats line
   "123.5 0.2" cut after the leading '1' parses as "23.5 0.2" (user repro).
2. _xplor_last_mean_sigma accepted ANY last two-float line, so map DENSITY
   rows could be mistaken for the mean/sigma summary when the "-9999"
   terminator was missing (pre-existing weakness of the original full-scan
   implementation as well).

Classification per Addendum 3.15.5: (1) is a regression of the fast-path
patch (SCIENTIFIC/DATA_INTEGRITY bug in the patched build); (2) hardens the
parser on INVALID files and intentionally changes behaviour there — files
without a valid terminator+summary now yield (None, None) instead of
density values -> DATA_INTEGRITY_BUG fix, not a mere performance change.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

SRC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SRC))

from phase_studio.app import (  # noqa: E402
    edma_absolute_plimit,
    xplor_tail_mean_sigma,
    _xplor_last_mean_sigma,
)

CHUNK = 8192


def _pad_to_exact_length(total: int) -> str:
    """Padding of exactly `total` bytes; lines never parse as two floats."""
    out = []
    remaining = total
    while remaining >= 4:
        out.append("0.0\n")
        remaining -= 4
    if remaining:
        out.append("0.0"[:remaining] + "\n" if remaining >= 3 else "0" * remaining)
        if remaining < 3:
            out[-1] = "0" * remaining
    return "".join(out)


def _map_text(stats_line: str, *, terminator: bool = True,
              tail_after_stats: str = "", data_lines: int = 40) -> str:
    rows = "\n".join(
        "  ".join(f"{0.5 + ((i * 7 + j) % 13) * 0.1:.5E}" for j in range(6))
        for i in range(data_lines)
    )
    term = "-9999\n" if terminator else ""
    return (
        "\n1\nPS-BUG-02 test map\n"
        "      40       0      39       0      40       0      39       0      40       0      39\n"
        "  10.00000  10.00000  10.00000  90.00000  90.00000  90.00000\n"
        "ZYX\n" + rows + "\n" + term + stats_line + tail_after_stats
    )


def _write(tmp_path: Path, name: str, text: str) -> Path:
    p = tmp_path / name
    p.write_text(text, encoding="utf-8", newline="\n")
    return p


def test_chunk_boundary_inside_number_user_repro(tmp_path):
    """Stats '123.5 0.2' followed by padding; the 8 KiB chunk starts after
    the leading '1', so the fragment '23.5 0.2' must NOT be accepted."""
    stats = "123.5 0.2\n"
    fragment_len = len("23.5 0.2\n")            # what the buggy tail sees
    pad = _pad_to_exact_length(CHUNK - fragment_len)
    p = _write(tmp_path, "cut_number.map", _map_text(stats, tail_after_stats=pad))
    assert xplor_tail_mean_sigma(p) == (123.5, 0.2)


def test_chunk_boundary_inside_exponent(tmp_path):
    """'1.234E+05 2.0E-01' cut inside the exponent: fragment '+05 2.0E-01'
    parses as (5.0, 0.2) in the buggy reader."""
    stats = "1.234E+05 2.0E-01\n"
    fragment_len = len("+05 2.0E-01\n")
    pad = _pad_to_exact_length(CHUNK - fragment_len)
    p = _write(tmp_path, "cut_exponent.map", _map_text(stats, tail_after_stats=pad))
    assert xplor_tail_mean_sigma(p) == (123400.0, 0.2)


def test_long_trailing_padding_after_stats(tmp_path):
    """Well-formed file, stats buried >8 KiB before EOF by padding lines."""
    stats = " 12.35000      0.200000\n"
    pad = ("0.0\n" * 3000)
    p = _write(tmp_path, "buried.map", _map_text(stats, tail_after_stats=pad))
    assert xplor_tail_mean_sigma(p) == (12.35, 0.2)


def test_stats_line_with_trailing_spaces_and_blank_tail(tmp_path):
    stats = "12.35 0.2   \n"
    p = _write(tmp_path, "spaces.map",
               _map_text(stats, tail_after_stats="   \n\n   \n"))
    assert xplor_tail_mean_sigma(p) == (12.35, 0.2)


def test_missing_terminator_returns_none_not_density(tmp_path):
    """No '-9999' anywhere: the last two-float line is DENSITY, never stats.
    DATA_INTEGRITY_BUG fix: (None, None) instead of density values."""
    p = _write(tmp_path, "no_term.map", _map_text("123.5 0.2\n", terminator=False))
    assert xplor_tail_mean_sigma(p) == (None, None)


def test_missing_stats_line_returns_none(tmp_path):
    p = _write(tmp_path, "no_stats.map", _map_text("", terminator=True))
    assert xplor_tail_mean_sigma(p) == (None, None)


def test_truncated_map_returns_none(tmp_path):
    text = _map_text("123.5 0.2\n")
    p = _write(tmp_path, "truncated.map", text[: int(len(text) * 0.8)])
    assert xplor_tail_mean_sigma(p) == (None, None)


def test_negative_sigma_rejected(tmp_path):
    p = _write(tmp_path, "neg_sigma.map", _map_text("1.5 -0.25\n"))
    assert xplor_tail_mean_sigma(p) == (None, None)


def test_nan_and_inf_rejected(tmp_path):
    for name, stats in (("nan_inf.map", "nan inf\n"),
                        ("inf_sigma.map", "1.0 inf\n"),
                        ("nan_mean.map", "nan 0.2\n")):
        p = _write(tmp_path, name, _map_text(stats))
        assert xplor_tail_mean_sigma(p) == (None, None), name


def test_fortran_d_exponents(tmp_path):
    p = _write(tmp_path, "fortran_d.map", _map_text("1.2350D+02 2.0D-01\n"))
    assert xplor_tail_mean_sigma(p) == (123.5, 0.2)


def test_terminator_with_spaces_and_decimal_form(tmp_path):
    p = _write(tmp_path, "term_spaces.map",
               _map_text("123.5 0.2\n").replace("-9999\n", "   -9999.0  \n"))
    assert xplor_tail_mean_sigma(p) == (123.5, 0.2)


def test_large_valid_map_matches_independent_oracle(tmp_path):
    """Independent oracle: statistics computed directly from the written
    array, not from the production parsing convention."""
    from phase_studio.app import write_xplor_map, read_xplor_map, XplorMap

    rng = np.random.default_rng(42)
    nx = ny = nz = 72
    data = rng.normal(loc=3.0, scale=0.7, size=nx * ny * nz)
    grid = (nz, 0, nz - 1, ny, 0, ny - 1, nx, 0, nx - 1)
    big = XplorMap(title="oracle", grid=grid,
                   cell=(10.0, 10.0, 10.0, 90.0, 90.0, 90.0),
                   axis_order="ZYX", data=data)
    p = tmp_path / "big.map"
    write_xplor_map(p, big)
    assert p.stat().st_size > CHUNK
    roundtrip = read_xplor_map(p)  # layout must be accepted by the real reader
    assert roundtrip.data.size == data.size
    mean, sigma = xplor_tail_mean_sigma(p)
    assert abs(mean - float(np.mean(data))) < 1e-4 * max(1.0, abs(mean))
    assert abs(sigma - float(np.std(data))) < 1e-4 * max(1.0, abs(sigma))


def test_edma_plimit_without_sigma(tmp_path):
    p = _write(tmp_path, "no_term2.map", _map_text("123.5 0.2\n", terminator=False))
    limit, sigma = edma_absolute_plimit(p, 3.0)
    assert limit == 3.0 and sigma is None


def test_last_mean_sigma_requires_terminator():
    lines = ["1 2 3 4 5 6", "-9999", "12.5 0.5"]
    assert _xplor_last_mean_sigma(lines) == (12.5, 0.5)
    assert _xplor_last_mean_sigma(["1 2 3 4 5 6", "12.5 0.5"]) is None
    assert _xplor_last_mean_sigma(["-9999"]) is None
