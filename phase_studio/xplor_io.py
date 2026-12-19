"""XPLOR map I/O, shared by the full scientific GUI (phase_studio.app) and
the lightweight Jana2020 wrapper (phase_studio.jana_superflip) without
either needing to import the other. Kept dependency-light (numpy only) so
the wrapper's frozen build stays small and fast.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Optional, Tuple

import numpy as np


@dataclass
class XplorMap:
    title: str
    grid: Tuple[int, int, int, int, int, int, int, int, int]
    cell: Tuple[float, float, float, float, float, float]
    axis_order: str
    data: np.ndarray


def _xplor_numbers(line: str, cast: Callable[[str], object]) -> List[object]:
    return [cast(tok.replace("D", "E").replace("d", "e")) for tok in str(line or "").split()]


XPLOR_FLOAT_RE = re.compile(r"[+-]?(?:(?:\d+\.\d*)|(?:\.\d+)|(\d+))(?:[EeDd][+-]?\d+)?")


def read_xplor_header(path: Path) -> Tuple[str, Tuple[int, int, int, int, int, int, int, int, int], Tuple[float, float, float, float, float, float], str]:
    """Parse only the XPLOR header (title, grid, cell, axis order).

    Reads at most a few kilobytes from the front of the file instead of the
    whole map: callers that only need the grid geometry (e.g. the Superflip
    voxel keyword fallback) must not pay for a full value parse — XPLOR value
    lines can be megabytes of glued fixed-width numbers that only the regex
    reader can split. Raises the same class of RuntimeError as read_xplor_map
    on malformed headers; callers that need to tolerate that can fall back to
    read_xplor_map.
    """
    path = Path(path)
    with path.open("rb") as handle:
        chunk = handle.read(8192)
        text = chunk.decode("utf-8", errors="replace")
        # make sure we have the axis-order line; extend once if the header is unusually long
        if "ZYX" not in text.upper():
            chunk += handle.read(32768)
            text = chunk.decode("utf-8", errors="replace")
    lines = text.splitlines()
    i = 0
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i >= len(lines):
        raise RuntimeError(f"XPLOR map is empty: {path}")
    try:
        ntitle = int(lines[i].strip().split()[0])
    except Exception as exc:
        raise RuntimeError(f"Cannot read XPLOR title count in {path}") from exc
    i += 1
    title_lines = lines[i:i + max(0, ntitle)]
    i += max(0, ntitle)
    title = title_lines[0].strip() if title_lines else path.stem
    while i < len(lines) and not lines[i].strip():
        i += 1
    grid_vals = _xplor_numbers(lines[i], int)
    if len(grid_vals) < 9:
        raise RuntimeError(f"XPLOR grid line has too few integers in {path}")
    grid = tuple(int(v) for v in grid_vals[:9])
    i += 1
    while i < len(lines) and not lines[i].strip():
        i += 1
    cell_vals = _xplor_numbers(lines[i], float)
    if len(cell_vals) < 6:
        raise RuntimeError(f"XPLOR cell line has too few numbers in {path}")
    cell = tuple(float(v) for v in cell_vals[:6])
    i += 1
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i >= len(lines):
        raise RuntimeError(f"Cannot read XPLOR axis order in {path}")
    axis_order = lines[i].strip() or "ZYX"
    validate_xplor_layout(grid, axis_order)
    return title, grid, cell, axis_order


def validate_xplor_layout(grid, axis_order):
    """The array consumers require a full unit cell with canonical coordinates."""
    if (str(axis_order).strip().upper() != 'ZYX' or len(grid) != 9 or
            any(int(grid[index]) <= 0 or int(grid[index+1]) != 0 or
                int(grid[index+2]) != int(grid[index])-1 for index in (0,3,6))):
        raise RuntimeError('Unsupported XPLOR map layout: a full-cell zero-origin ZYX map is required. '
                           'Convert axis order and grid origin with a crystallographic map tool before import; '
                           'changing the header alone would move density and corrupt phases.')


def _xplor_float_values(line: str) -> List[float]:
    text = str(line or "")
    values: List[float] = []
    for match in XPLOR_FLOAT_RE.finditer(text):
        token = match.group(0).replace("D", "E").replace("d", "E")
        values.append(float(token))
    return values


# Fast-path alphabet for value lines produced with %12.5E fixed-width fields:
# digits, sign, exponent letter, decimal point and whitespace only. Anything
# else (D exponents, letters such as nan/inf, underscores) drops the layer to
# the strict regex path above, preserving the exact legacy semantics.
_XPLOR_FAST_ALPHABET = "0123456789+-.Ee \t"


def _xplor_fast_layer_values(fast_lines: List[str]) -> Optional[np.ndarray]:
    """Parse joined fixed-width value lines with one vectorized NumPy pass.

    Returns None when the joined text is not a clean sequence of 12-character
    float fields; the caller must then re-parse those lines with the strict
    regex path. Equivalence: a chunk that NumPy accepts as a float is a single
    numeric token of the regex grammar with the same value, and a chunk that
    NumPy rejects triggers the fallback, so accepted fast-path results match
    the legacy per-token parse exactly.
    """
    blob = "".join(fast_lines)
    if not blob or len(blob) % 12 != 0 or not blob.isascii():
        return None
    if blob.strip(_XPLOR_FAST_ALPHABET):
        return None
    try:
        chunks = np.frombuffer(blob.encode("ascii"), dtype=np.dtype("S12"))
        return chunks.astype(np.float64)
    except (ValueError, UnicodeEncodeError):
        return None


def read_xplor_map(path: Path) -> XplorMap:
    lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    i = 0
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i >= len(lines):
        raise RuntimeError(f"XPLOR map is empty: {path}")
    try:
        ntitle = int(lines[i].strip().split()[0])
    except Exception as exc:
        raise RuntimeError(f"Cannot read XPLOR title count in {path}") from exc
    i += 1
    title_lines = lines[i:i + max(0, ntitle)]
    i += max(0, ntitle)
    title = title_lines[0].strip() if title_lines else Path(path).stem
    while i < len(lines) and not lines[i].strip():
        i += 1
    try:
        grid_vals = _xplor_numbers(lines[i], int)
    except Exception as exc:
        raise RuntimeError(f"Cannot read XPLOR grid in {path}") from exc
    if len(grid_vals) < 9:
        raise RuntimeError(f"XPLOR grid line has too few integers in {path}")
    grid = tuple(int(v) for v in grid_vals[:9])
    i += 1
    while i < len(lines) and not lines[i].strip():
        i += 1
    try:
        cell_vals = _xplor_numbers(lines[i], float)
    except Exception as exc:
        raise RuntimeError(f"Cannot read XPLOR cell in {path}") from exc
    if len(cell_vals) < 6:
        raise RuntimeError(f"XPLOR cell line has too few numbers in {path}")
    cell = tuple(float(v) for v in cell_vals[:6])
    i += 1
    while i < len(lines) and not lines[i].strip():
        i += 1
    if i >= len(lines):
        raise RuntimeError(f"Cannot read XPLOR axis order in {path}")
    axis_order = lines[i].strip() or "ZYX"
    validate_xplor_layout(grid, axis_order)
    i += 1

    nx = int(grid[0])
    ny = int(grid[3])
    nz = int(grid[6])
    layer_size = nx * ny
    if nx <= 0 or ny <= 0 or nz <= 0:
        raise RuntimeError(f"XPLOR grid dimensions must be positive in {path}")
    pieces: list = []
    n_lines = len(lines)
    for layer in range(nz):
        layer_pieces: list = []
        layer_tokens = 0
        fast_disabled = False
        while i < n_lines and not lines[i].strip():
            i += 1
        if i < n_lines:
            marker = lines[i].strip()
            if re.fullmatch(r"[+-]?\d+", marker) and int(marker) == layer:
                i += 1
        retry_layer = True
        while retry_layer:
            retry_layer = False
            fast_lines: List[str] = []
            fast_count = 0
            fast_start_i = -1
            while True:
                if layer_tokens + fast_count >= layer_size:
                    break
                if i >= n_lines:
                    if fast_lines:
                        # Account for pending fast values before declaring a
                        # truncated layer: on success the true counts may
                        # already complete the layer (the fast count can
                        # under-report token counts only for lines whose
                        # vectorized parse then fails, which rewinds below).
                        arr = _xplor_fast_layer_values(fast_lines)
                        if arr is not None:
                            layer_pieces.append(arr)
                            layer_tokens += arr.size
                            fast_lines = []
                            fast_count = 0
                            continue
                        i = fast_start_i
                        fast_disabled = True
                        retry_layer = True
                        break
                    raise RuntimeError(f"XPLOR map ended inside layer {layer} in {path}")
                orig = lines[i]
                # Fast path: the unstripped line is a whole number of
                # fixed-width 12-char float fields over the XPLOR numeric
                # alphabet and taking it whole cannot overshoot the layer.
                # It is counted as len(orig)//12 tokens, which equals the
                # legacy regex token count whenever the vectorized parse
                # below succeeds (a chunk NumPy accepts is a single token of
                # the same value). If the parse fails, the buffered lines
                # are rewound (i = fast_start_i) and re-read through the
                # legacy path with fast disabled for this layer, so the
                # line-consumption order and error behaviour are exactly
                # the legacy ones. The unstripped line is used because
                # %12.5E pads positive values with a leading space that
                # .strip() would remove, breaking field alignment.
                if (
                    not fast_disabled
                    and len(orig) % 12 == 0
                    and orig.isascii()
                    and not orig.strip(_XPLOR_FAST_ALPHABET)
                    and layer_tokens + fast_count + len(orig) // 12 <= layer_size
                ):
                    if not fast_lines:
                        fast_start_i = i
                    fast_lines.append(orig)
                    fast_count += len(orig) // 12
                    i += 1
                    continue
                raw = orig.strip()
                i += 1
                if not raw:
                    continue
                if fast_lines:
                    arr = _xplor_fast_layer_values(fast_lines)
                    if arr is not None:
                        layer_pieces.append(arr)
                        layer_tokens += arr.size
                        fast_lines = []
                        fast_count = 0
                    else:
                        i = fast_start_i
                        fast_disabled = True
                        retry_layer = True
                        break
                try:
                    line_values = _xplor_float_values(raw)
                except Exception as exc:
                    raise RuntimeError(f"Cannot read XPLOR density values in {path}") from exc
                layer_pieces.append(line_values)
                layer_tokens += len(line_values)
            if fast_lines:
                arr = _xplor_fast_layer_values(fast_lines)
                if arr is not None:
                    layer_pieces.append(arr)
                    layer_tokens += arr.size
                else:
                    i = fast_start_i
                    fast_disabled = True
                    retry_layer = True
            if not retry_layer:
                if layer_tokens > layer_size:
                    raise RuntimeError(f"XPLOR layer {layer} has too many density values in {path}")
                if len(layer_pieces) == 1 and isinstance(layer_pieces[0], np.ndarray):
                    pieces.append(layer_pieces[0])
                else:
                    pieces.append(np.asarray(
                        [v for chunk in layer_pieces for v in chunk], dtype=np.float64))
    if pieces and all(isinstance(p, np.ndarray) for p in pieces):
        data = pieces[0] if len(pieces) == 1 else np.concatenate(pieces)
        if not isinstance(data, np.ndarray) or data.dtype != np.float64:
            data = np.asarray(data, dtype=np.float64)
    else:
        data = np.asarray([v for chunk in pieces for v in chunk], dtype=np.float64)
    expected = nx * ny * nz
    if data.size != expected:
        raise RuntimeError(f"XPLOR map {path} has {data.size} values, expected {expected}")
    return XplorMap(title=title, grid=grid, cell=cell, axis_order=axis_order, data=data)


def write_xplor_map(path: Path, xmap: XplorMap, title: Optional[str] = None, values_per_line: int = 6) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    grid = tuple(int(v) for v in xmap.grid)
    validate_xplor_layout(grid, xmap.axis_order or 'ZYX')
    nx, ny, nz = grid[0], grid[3], grid[6]
    layer_size = nx * ny
    data = np.asarray(xmap.data, dtype=np.float64).reshape(-1)
    expected = nx * ny * nz
    if data.size != expected:
        raise RuntimeError(f"Cannot write XPLOR map {path}: {data.size} values, expected {expected}")
    map_title = (title or xmap.title or Path(path).stem).strip()
    with Path(path).open("w", encoding="utf-8", newline="\n") as f:
        f.write("\n")
        f.write(f"{1:8d}\n")
        f.write(map_title[:80] + "\n")
        f.write(
            f"{grid[0]:8d}{grid[1]:8d}{grid[2]:8d}"
            f"{grid[3]:8d}{grid[4]:8d}{grid[5]:8d}"
            f"{grid[6]:8d}{grid[7]:8d}{grid[8]:8d}\n"
        )
        c = xmap.cell
        f.write(f"{c[0]:12.5f}{c[1]:12.5f}{c[2]:12.5f}{c[3]:12.5f}{c[4]:12.5f}{c[5]:12.5f}\n")
        f.write((xmap.axis_order or "ZYX") + "\n")
        for layer in range(nz):
            f.write(f"{layer:8d}\n")
            start = layer * layer_size
            layer_data = data[start:start + layer_size]
            if values_per_line <= 1:
                for value in layer_data:
                    f.write(f"{float(value):12.5E}\n")
            else:
                ncols = max(1, int(values_per_line))
                for offset in range(0, layer_size, ncols):
                    row = layer_data[offset:offset + ncols]
                    f.write("".join(f"{float(value):12.5E}" for value in row) + "\n")
        f.write("-9999\n")
        f.write(f"{float(np.mean(data)):20.6E}{float(np.std(data)):20.6E}\n")
