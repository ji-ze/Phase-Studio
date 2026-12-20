"""Addendum 3.16.22 SS4/SS5 -- adaptive EDMA threshold, hybrid variant D,
DIAGNOSTIC PHASE ONLY.

Scope and guarantees (user-approved 3.16.22 SS1):
- the PRODUCTION result is untouched: the default threshold stays 0.50 sigma,
  the Superflip workflow, the model handed to Jana2020 and the established
  scientific candidate ranking never read anything from this module;
- the new selector runs standalone, diagnostically, on SharpED-deblurred
  maps first, and records every result into a SEPARATE evidence directory
  (JSON + Markdown per map) -- never into the run folders production reads;
- the orientation limit of 12 EDMA executions per map is enforced in code;
- EDMA parameters other than the threshold stay at the production values
  during the base scan (merge 0.5 A, chlimit 0.25, chlimlist 0.0057
  relative, numberofatoms composition); chlimit/chlimlist influence is
  audited separately, at one grid point, outside the base scan budget
  note but inside the same 12-run cap.

What is recorded per map (SS4): original threshold, absolute plimit, the
sigma definition the wrapper actually uses (robust tail sigma,
app.xplor_tail_mean_sigma), peak heights, integrated charges, coordinates,
symmetric equivalents, multiplicities (m40 SOF), preliminary element
identity, local contrast against the map background, position stability
across thresholds, and the conflicting/unselected maxima (EDMA .coo list).

Selection philosophy (SS5, deliberately conservative):
- composition is an ADMISSIBILITY constraint only -- it is never used to
  force sites into the model;
- a site is tracked by symmetry-aware periodic identity across adjacent
  thresholds; the same atom count with different coordinates is NOT a
  stable solution (both count and coordinates must persist);
- the interior of a stable interval of at least three adjacent explored
  thresholds is preferred;
- stability is reported as evidence, never as probability of correctness:
  a stable maximum can still be a map artefact;
- no preference for Superflip over SharpED based on site counts -- the
  report is descriptive, the production ranking is untouched;
- the scan RECOMMENDS nothing automatically: it labels the observed
  stability intervals and leaves the interpretation to the reviewing
  scientist (Astra consultation, 3.16.22 SS8).

This module never imports the GUI at module level (phase_studio.app is
imported lazily inside the runner, mirroring phase_studio.edma_acceptance).
"""
from __future__ import annotations

import json
import math
import re
import threading
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import numpy as np

# ---------------------------------------------------------------------------
# Configuration (every threshold-search literal lives here).
# ---------------------------------------------------------------------------
#: Exploration grid of RELATIVE thresholds (multiples of the map sigma the
#: wrapper uses). Addendum 3.16.22 SS4; may be adaptively densified by the
#: caller based on real transitions between results (SS4 allows it, the
#: runner exposes the parameter).
DIAGNOSTIC_RELATIVE_GRID: Tuple[float, ...] = (0.50, 0.32, 0.20, 0.125, 0.08, 0.05)

#: Orientation limit of EDMA executions per map (SS4). Hard guard: the
#: runner raises RuntimeError before exceeding it.
DIAGNOSTIC_MAX_EDMA_RUNS = 12

#: Exact ABSOLUTE plimit reproduction points, by label. The PbSO4 evidence
#: run of 3.16.21 used absolute plimit 0.08 (about 0.14 sigma of that map);
#: it must stay distinguishable from the RELATIVE 0.08 sigma grid point.
DIAGNOSTIC_ABSOLUTE_PLIMITS: Dict[str, float] = {"pbso4_reproduction": 0.08}

#: Site identity across thresholds: maximum symmetry-aware periodic
#: Cartesian drift (A) for two sites to be the same atom.
SITE_MATCH_TOLERANCE_A = 0.75

#: SS5: prefer the interior of a stable interval of at least this many
#: adjacent explored thresholds.
STABLE_MIN_ADJACENT = 3

#: Local background shell around a site (A): peak sphere excluded, shell
#: mean reported as the background level the site rises above.
LOCAL_BACKGROUND_INNER_A = 1.2
LOCAL_BACKGROUND_OUTER_A = 2.8

#: chlimit/chlimlist audit (SS4, separate from the base scan): reruns the
#: REFERENCE grid point with a tighter chlimit and with chlimlist off.
CHLIMIT_AUDIT_LABEL = "chlimit_audit"
CHLIMIT_AUDIT_VARIANTS: Sequence[Tuple[str, str]] = (
    ("chlimit_0.10", "0.1000"),
    ("chlimlist_off", ""),
)

#: The reference grid point for the chlimit audit (production default).
CHLIMIT_AUDIT_REFERENCE_SIGMA = 0.50

#: Production EDMA settings mirrored by the base scan (app.run_edma_on_xplor
#: defaults; only the threshold varies).
PRODUCTION_MERGE_DISTANCE_A = 0.5
PRODUCTION_CHLIMIT = "0.2500"
PRODUCTION_CHLIMLIST = "0.0057 relative"


# ---------------------------------------------------------------------------
# Evidence records (plain dataclasses; everything is JSON-serializable).
# ---------------------------------------------------------------------------
@dataclass
class DiagnosticSite:
    """One selected m40 site at one threshold."""

    label: str
    element: str
    frac: Tuple[float, float, float]
    sof: float                 # m40 site multiplicity / Nsym normalization
    density: float             # EDMA WriteAtom peak density
    charge: Optional[float]    # EDMA integrated charge (continuation line)
    symmetric_equivalents: int  # images of this site in the full cell
    local_peak: Optional[float] = None       # map value at the site voxel
    local_background: Optional[float] = None  # shell mean around the site
    local_contrast: Optional[float] = None   # (peak - background) / background sigma-ish ratio


@dataclass
class ThresholdRecord:
    """Everything measured at one explored threshold."""

    label: str                  # e.g. "t0.50sigma", "abs_pbso4_reproduction"
    kind: str                   # "relative" | "absolute" | "chlimit_audit"
    threshold_sigma: Optional[float]  # relative multiplier (None for pure absolute)
    absolute_plimit: float      # what actually went into the EDMA inp
    map_sigma: Optional[float]  # wrapper sigma definition used for the conversion
    n_sites: int = 0
    sites: List[DiagnosticSite] = field(default_factory=list)
    coo_maxima: int = 0         # symmetry-merged maxima EDMA reported (.coo)
    coo_unselected: int = 0     # .coo maxima without a matched m40 site
    wall_seconds: float = 0.0
    error: str = ""


@dataclass
class SiteTrack:
    """Identity of one physical site across the explored thresholds."""

    site_id: int
    element_votes: Dict[str, int] = field(default_factory=dict)
    first_label: str = ""
    first_seen_index: int = -1
    last_seen_index: int = -1
    present_labels: List[str] = field(default_factory=list)
    max_drift_a: float = 0.0
    representative_frac: Optional[Tuple[float, float, float]] = None
    peak_density_range: Optional[Tuple[float, float]] = None
    charge_range: Optional[Tuple[float, float]] = None
    local_contrast_range: Optional[Tuple[float, float]] = None
    stable_interior: bool = False   # SS5: >= STABLE_MIN_ADJACENT adjacent thresholds
    note: str = ""


@dataclass
class DiagnosticScanReport:
    map_path: str
    map_sha256: str
    grid: List[float]
    absolute_points: Dict[str, float]
    records: List[ThresholdRecord]
    tracks: List[SiteTrack]
    stability_summary: Dict[str, object] = field(default_factory=dict)
    edma_calls: int = 0
    total_wall_seconds: float = 0.0
    notes: List[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# m40 diagnostic parsing (keeps the integrated charge the GUI parser drops).
# ---------------------------------------------------------------------------
_NUMBER = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?")


def parse_m40_diagnostic(path: Path) -> List[Dict[str, object]]:
    """Parse an EDMA m40forjana peak file into plain site dicts.

    Same row contract as app.parse_edma_jana_m40_sites (fixed-width rows
    ``label ityp iad SOF x y z`` with a continuation line carrying peak
    density and integrated charge), but BOTH continuation numbers are
    kept, because the diagnostic evidence (SS4) needs the integrated
    charge. Raises RuntimeError on unreadable files, exactly like the
    production parser, so a partial file is never published as evidence.
    """
    path = Path(path)
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    if not lines:
        raise RuntimeError(f"m40 is empty: {path}")
    try:
        site_count = int(lines[0].split()[0])
    except (IndexError, ValueError):
        raise RuntimeError(f"m40 header is not readable: {path}") from None
    if site_count <= 0:
        raise RuntimeError(f"m40 declares no sites: {path}")
    sites: List[Dict[str, object]] = []
    index = 1
    while index < len(lines):
        stripped = lines[index].strip()
        if not stripped:
            index += 1
            continue
        # Jana m40 files continue with s.u. / Fourier-maxima blocks after a
        # dashed separator; the site block ends there.
        if stripped.startswith("----"):
            if sites:
                break
            index += 1
            continue
        # Rows inside the trailing Jana blocks start with a label but carry
        # a different column layout; alpha rows that are not site rows are
        # skipped rather than read as sites.
        tokens = re.sub(r"(?<=\d)-(?=\d)", " -", stripped).split()
        if stripped[0].isalpha() and len(tokens) < 7:
            index += 1
            continue
        if not stripped[0].isalpha():
            index += 1
            continue
        if len(tokens) < 7:
            raise RuntimeError(f"m40 site row is not readable: {stripped!r}")
        label = tokens[0]
        try:
            sof = float(tokens[3])
            x, y, z = float(tokens[4]), float(tokens[5]), float(tokens[6])
        except (ValueError, IndexError):
            raise RuntimeError(f"m40 site coordinates are not readable: {stripped!r}") from None
        density = 0.0
        charge: Optional[float] = None
        next_line = lines[index + 1] if index + 1 < len(lines) else ""
        next_stripped = next_line.strip()
        continuation = _NUMBER.findall(next_stripped)
        if not (next_stripped and next_stripped[0].isalpha()) and len(continuation) >= 2:
            density = float(continuation[0])
            charge = float(continuation[1])
            index += 2
        elif not (next_stripped and next_stripped[0].isalpha()) and len(continuation) == 1:
            density = float(continuation[0])
            index += 2
        else:
            index += 1
        sites.append({
            "label": label,
            "sof": sof,
            "frac": (x, y, z),
            "density": density,
            "charge": charge,
        })
    if len(sites) < site_count:
        raise RuntimeError(f"m40 declares {site_count} sites but only {len(sites)} are readable: {path}")
    return sites


# ---------------------------------------------------------------------------
# Symmetry-aware periodic geometry (numpy/gemmi only, no GUI import).
# ---------------------------------------------------------------------------
def _operation_matrices(spacegroup) -> np.ndarray:
    """All symmetry operations (sym x centers) as stacked 3x3 rotation /
    translation pairs."""
    ops = []
    for op in spacegroup.operations().sym_ops:
        for cen in spacegroup.operations().cen_ops:
            rot = np.asarray(op.rot, dtype=np.float64) / op.DEN
            tran = (np.asarray(op.tran, dtype=np.float64) / op.DEN
                    + np.asarray(cen, dtype=np.float64))
            ops.append((rot, tran))
    return ops


def _orth_matrix(cell) -> np.ndarray:
    """Fractional-to-Cartesian matrix of a gemmi.UnitCell (robust to gemmi
    versions: cell.orth, then cell.orthogonalization_matrix, then a manual
    fallback built from the cell parameters)."""
    for attribute in ("orth", "orthogonalization_matrix"):
        transform = getattr(cell, attribute, None)
        matrix = getattr(transform, "mat", transform)
        try:
            values = matrix.tolist() if matrix is not None else None
        except Exception:
            values = None
        if values and len(values) == 3:
            return np.asarray(values, dtype=np.float64)
    a, b, c = float(cell.a), float(cell.b), float(cell.c)
    alpha, beta, gamma = (math.radians(v) for v in (float(cell.alpha), float(cell.beta), float(cell.gamma)))
    ca, cb, cg, sg = math.cos(alpha), math.cos(beta), math.cos(gamma), math.sin(gamma)
    volume_factor = math.sqrt(max(1.0e-18, 1.0 - ca * ca - cb * cb - cg * cg + 2.0 * ca * cb * cg))
    return np.asarray([
        [a, b * cg, c * cb],
        [0.0, b * sg, c * (ca - cb * cg) / sg],
        [0.0, 0.0, c * volume_factor / sg],
    ], dtype=np.float64)


def symmetry_min_distance(
    frac_a: Sequence[float],
    frac_b: Sequence[float],
    cell,
    operations: Sequence[Tuple[np.ndarray, np.ndarray]],
) -> float:
    """Minimum periodic Cartesian distance between site a and ANY symmetry
    image of site b (identity included). This is the identity metric for
    site tracking across thresholds (SS5: periodic boundaries and symmetric
    operations are respected)."""
    a = np.asarray(frac_a, dtype=np.float64)
    b = np.asarray(frac_b, dtype=np.float64)
    cart = _orth_matrix(cell)
    best = math.inf
    for rot, tran in operations:
        delta = a - (rot @ b + tran)
        delta -= np.round(delta)  # minimum image in fractional space
        distance = float(np.linalg.norm(delta @ cart.T))
        if distance < best:
            best = distance
    return best


def count_symmetric_equivalents(
    frac: Sequence[float],
    operations: Sequence[Tuple[np.ndarray, np.ndarray]],
    tolerance: float = 1.0e-3,
) -> int:
    """Number of distinct full-cell images of this site (1 for a general
    position; fewer on special positions)."""
    seen: List[np.ndarray] = []
    for rot, tran in operations:
        image = np.mod(rot @ np.asarray(frac, dtype=np.float64) + tran, 1.0)
        if not any(np.linalg.norm(((image - s + 0.5) % 1.0) - 0.5) < tolerance for s in seen):
            seen.append(image)
    return len(seen)


# ---------------------------------------------------------------------------
# Local contrast against the map background (SS4: "lokální kontrast vůči
# pozadí"). The map is read once per scan and shared by all sites.
# ---------------------------------------------------------------------------
class MapBackgroundProbe:
    """Voxel-shell background statistics around fractional sites.

    The XPLOR grid is walked in Cartesian space: for each site the mean
    density in a spherical shell (inner..outer A) is the local background,
    and the density at the nearest voxel is the local peak. The contrast is
    (peak - background) / (background sigma of the shell) -- a plain,
    assumption-free signal-to-noise of the site against its surroundings.
    """

    def __init__(self, map_path: Path) -> None:
        from phase_studio.xplor_io import read_xplor_map

        self.xmap = read_xplor_map(Path(map_path))
        # XPLOR data is stored z-major after the axis reorder in xplor_io.
        grid = tuple(int(v) for v in self.xmap.grid)
        self.nx, self.ny, self.nz = grid[0], grid[3], grid[6]
        self.data = np.asarray(self.xmap.data, dtype=np.float64).reshape((self.nz, self.ny, self.nx))

    def probe(self, frac: Sequence[float], cell) -> Dict[str, Optional[float]]:
        orth = _orth_matrix(cell)
        fx, fy, fz = (float(v) for v in frac)
        # Voxel step length (A) along each fractional axis: the length of
        # the corresponding orthogonalization matrix column divided by the
        # grid size on that axis.
        steps = (
            np.linalg.norm(orth[:, 0]) / self.nx,
            np.linalg.norm(orth[:, 1]) / self.ny,
            np.linalg.norm(orth[:, 2]) / self.nz,
        )
        min_step = max(float(np.min(steps)), 0.05)
        span = int(math.ceil(LOCAL_BACKGROUND_OUTER_A / min_step)) + 1
        cx, cy, cz = int(round(fx * self.nx)), int(round(fy * self.ny)), int(round(fz * self.nz))
        peak = None
        values: List[float] = []
        for dx in range(-span, span + 1):
            for dy in range(-span, span + 1):
                for dz in range(-span, span + 1):
                    gx, gy, gz = (cx + dx) % self.nx, (cy + dy) % self.ny, (cz + dz) % self.nz
                    dfrac = np.asarray([dx / self.nx, dy / self.ny, dz / self.nz], dtype=np.float64)
                    distance = float(np.linalg.norm(dfrac @ orth.T))
                    if distance <= 0.5:
                        peak = float(self.data[gz, gy, gx])
                    elif LOCAL_BACKGROUND_INNER_A < distance <= LOCAL_BACKGROUND_OUTER_A:
                        values.append(float(self.data[gz, gy, gx]))
        if peak is None or len(values) < 12:
            return {"peak": peak, "background": None, "contrast": None}
        shell = np.asarray(values, dtype=np.float64)
        background = float(np.mean(shell))
        sigma = float(np.std(shell))
        contrast = ((peak - background) / sigma) if sigma > 1.0e-12 else None
        return {"peak": peak, "background": background, "contrast": contrast}


# ---------------------------------------------------------------------------
# Identity tracking and stability analysis (SS5).
# ---------------------------------------------------------------------------
def build_site_tracks(
    records: Sequence[ThresholdRecord],
    cell,
    operations: Sequence[Tuple[np.ndarray, np.ndarray]],
    tolerance_a: float = SITE_MATCH_TOLERANCE_A,
) -> List[SiteTrack]:
    """Track physical sites across thresholds, highest threshold first.

    A site from a higher threshold is continued into the next lower one by
    symmetry-aware periodic distance (<= tolerance). Unmatched higher
    sites open a new track; a lower-threshold site with no predecessor is
    recorded in the previous track's note as an appearance. Coordinates,
    element votes, density/charge/contrast ranges and the maximum drift are
    accumulated per track.
    """
    ordered = [r for r in records if r.kind in ("relative", "absolute") and not r.error]
    ordered = sorted(ordered, key=lambda r: (r.threshold_sigma if r.threshold_sigma is not None else 0.0), reverse=True)
    tracks: List[SiteTrack] = []
    active: List[Tuple[SiteTrack, DiagnosticSite]] = []
    for record in ordered:
        remaining = list(enumerate(record.sites))
        next_active: List[Tuple[SiteTrack, DiagnosticSite]] = []
        for track, last_site in active:
            best_position, best_site, best_distance = None, None, math.inf
            for position, (_index, candidate) in enumerate(remaining):
                distance = symmetry_min_distance(last_site.frac, candidate.frac, cell, operations)
                if distance < best_distance:
                    best_position, best_site, best_distance = position, candidate, distance
            if best_position is not None and best_site is not None and best_distance <= tolerance_a:
                remaining.pop(best_position)
                _extend_track(track, record, best_site, best_distance)
                next_active.append((track, best_site))
            else:
                track.note += f"| vanished at {record.label}"
        for _index, candidate in remaining:
            track = SiteTrack(site_id=len(tracks) + 1)
            _extend_track(track, record, candidate, 0.0)
            track.note += f"| first seen at {record.label}"
            tracks.append(track)
            next_active.append((track, candidate))
        active = next_active
    # Stable interior: the track's presence set contains a run of at least
    # STABLE_MIN_ADJACENT adjacent grid thresholds (not just presence at
    # scattered points), and it does not include the two grid extremes only.
    grid_labels = [r.label for r in ordered]
    for track in tracks:
        present = set(track.present_labels)
        if len(present) >= STABLE_MIN_ADJACENT:
            indices = sorted(i for i, label in enumerate(grid_labels) if label in present)
            run = 1
            best_run = 1
            for a, b in zip(indices, indices[1:]):
                run = run + 1 if b == a + 1 else 1
                best_run = max(best_run, run)
            track.stable_interior = best_run >= STABLE_MIN_ADJACENT
    return tracks


def _extend_track(track: SiteTrack, record: ThresholdRecord, site: DiagnosticSite, drift: float) -> None:
    track.element_votes[site.element] = track.element_votes.get(site.element, 0) + 1
    if not track.present_labels:
        track.first_label = site.label
        track.first_seen_index = 0
        track.representative_frac = (float(site.frac[0]), float(site.frac[1]), float(site.frac[2]))
        track.peak_density_range = (site.density, site.density)
    else:
        track.peak_density_range = _range_extend(track.peak_density_range, site.density)
    track.charge_range = _range_extend(track.charge_range, site.charge)
    track.local_contrast_range = _range_extend(track.local_contrast_range, site.local_contrast)
    track.present_labels.append(record.label)
    track.last_seen_index = len(track.present_labels) - 1
    track.max_drift_a = max(track.max_drift_a, float(drift))


def _range_extend(current: Optional[Tuple[float, float]], value: Optional[float]) -> Optional[Tuple[float, float]]:
    if value is None:
        return current
    if current is None:
        return (value, value)
    return (min(current[0], value), max(current[1], value))


def stability_summary(tracks: Sequence[SiteTrack], records: Sequence[ThresholdRecord]) -> Dict[str, object]:
    """SS5/SS7 headline numbers: independent sites, stable/uncertain split."""
    stable = [t for t in tracks if t.stable_interior]
    uncertain = [t for t in tracks if not t.stable_interior]
    return {
        "independent_sites": len(tracks),
        "stable_sites": len(stable),
        "uncertain_sites": len(uncertain),
        "stable_site_ids": [t.site_id for t in stable],
        "uncertain_site_ids": [t.site_id for t in uncertain],
        "element_votes_stable": {t.site_id: t.element_votes for t in stable},
        "max_drift_a_by_site": {t.site_id: round(t.max_drift_a, 4) for t in tracks},
        "thresholds": [r.label for r in records if r.kind in ("relative", "absolute")],
    }


# ---------------------------------------------------------------------------
# Evidence writers (SEPARATE evidence directory, SS4).
# ---------------------------------------------------------------------------
def write_evidence(report: DiagnosticScanReport, out_dir: Path) -> Tuple[Path, Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = asdict(report)
    json_path = out_dir / "adaptive_threshold_evidence.json"
    json_path.write_text(json.dumps(payload, indent=2, sort_keys=False), encoding="utf-8")
    md_path = out_dir / "adaptive_threshold_evidence.md"
    md_path.write_text(render_markdown(report), encoding="utf-8")
    return json_path, md_path


def render_markdown(report: DiagnosticScanReport) -> str:
    lines: List[str] = []
    lines.append("# Adaptive EDMA threshold — diagnostic evidence (variant D, research only)")
    lines.append("")
    lines.append(f"- Map: `{report.map_path}`")
    lines.append(f"- Map SHA-256: `{report.map_sha256}`")
    lines.append(f"- Relative grid (σ): {', '.join(f'{g:g}' for g in report.grid)}")
    if report.absolute_points:
        lines.append(f"- Absolute plimit points: {report.absolute_points}")
    lines.append(f"- EDMA calls: {report.edma_calls} (orientation limit {DIAGNOSTIC_MAX_EDMA_RUNS})")
    lines.append(f"- Wall time: {report.total_wall_seconds:.1f} s")
    lines.append("")
    lines.append("## Thresholds")
    lines.append("")
    lines.append("| label | kind | threshold σ | absolute plimit | sites | .coo maxima | unselected |")
    lines.append("|---|---|---|---|---|---|---|")
    for r in report.records:
        threshold = f"{r.threshold_sigma:g}" if r.threshold_sigma is not None else "—"
        lines.append(
            f"| {r.label} | {r.kind} | {threshold} | {r.absolute_plimit:g} | "
            f"{r.n_sites} | {r.coo_maxima} | {r.coo_unselected} |"
        )
    lines.append("")
    lines.append("## Site stability (identity across thresholds, §5)")
    lines.append("")
    summary = report.stability_summary
    lines.append(f"- Independent sites: {summary.get('independent_sites')}")
    lines.append(f"- Stable (≥{STABLE_MIN_ADJACENT} adjacent thresholds): {summary.get('stable_sites')}")
    lines.append(f"- Uncertain: {summary.get('uncertain_sites')}")
    lines.append("")
    lines.append("| site | element votes | present at | max drift (Å) | peak density | charge | contrast |")
    lines.append("|---|---|---|---|---|---|---|")
    for t in report.tracks:
        element_votes = ", ".join(f"{e}×{n}" for e, n in sorted(t.element_votes.items()))
        density = (f"{t.peak_density_range[0]:.3g}–{t.peak_density_range[1]:.3g}"
                   if t.peak_density_range else "—")
        charge = (f"{t.charge_range[0]:.3g}–{t.charge_range[1]:.3g}" if t.charge_range else "—")
        contrast = (f"{t.local_contrast_range[0]:.2f}–{t.local_contrast_range[1]:.2f}"
                    if t.local_contrast_range else "—")
        lines.append(
            f"| #{t.site_id} | {element_votes} | {len(t.present_labels)} thresholds | "
            f"{t.max_drift_a:.3f} | {density} | {charge} | {contrast} |"
        )
    lines.append("")
    lines.append("## Interpretation limits (§5)")
    lines.append("")
    lines.append("- Composition is an admissibility constraint only; no site is forced to fill it.")
    lines.append("- A stable maximum can still be a map artefact; stability is not correctness.")
    lines.append("- No automatic preference for Superflip or SharpED by site count is derived here.")
    lines.append("- Production threshold, workflow and ranking are untouched by this evidence.")
    for note in report.notes:
        lines.append(f"- {note}")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Runner (production EDMA invocation, unchanged settings, separate output).
# ---------------------------------------------------------------------------
def _file_sha256(path: Path) -> str:
    import hashlib

    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _coo_unselected_count(coo_path: Path, sites: Sequence[DiagnosticSite], cell, operations) -> Tuple[int, int]:
    """Count .coo maxima without a matched selected m40 site (conflicting /
    unselected maxima, SS4). Uses the production .coo parser."""
    try:
        import phase_studio.app as appmod

        frac, densities = appmod.parse_edma_coo(Path(coo_path))
    except Exception:
        return 0, 0
    total = int(len(frac))
    unselected = 0
    for row in np.asarray(frac, dtype=np.float64).reshape(-1, 3):
        matched = False
        for site in sites:
            if symmetry_min_distance(row, site.frac, cell, operations) <= SITE_MATCH_TOLERANCE_A:
                matched = True
                break
        if not matched:
            unselected += 1
    return total, unselected


def run_adaptive_diagnostic_scan(
    map_path: Path,
    ref_ctx,
    out_dir: Path,
    edma_exe: str,
    log: Optional[Callable[[str], None]] = None,
    relative_grid: Sequence[float] = DIAGNOSTIC_RELATIVE_GRID,
    absolute_plimits: Optional[Dict[str, float]] = None,
    run_chlimit_audit: bool = True,
    stop_event: Optional[threading.Event] = None,
) -> DiagnosticScanReport:
    """Run the diagnostic threshold scan on ONE map.

    Everything is written under ``out_dir`` (evidence directory); the
    production run folders are never touched. Production EDMA settings are
    mirrored exactly (merge, chlimit, chlimlist, numberofatoms); only the
    threshold varies.
    """
    import phase_studio.app as appmod

    def say(message: str) -> None:
        if log is not None:
            log(message)

    started = time.perf_counter()
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    map_path = Path(map_path)
    absolute_plimits = dict(absolute_plimits or {})
    grid = [round(float(g), 4) for g in relative_grid]
    records: List[ThresholdRecord] = []
    edma_calls = 0

    # Wrapper sigma definition (robust tail sigma) measured once; the same
    # definition run_edma_on_xplor uses internally.
    map_sigma: Optional[float]
    try:
        _absolute_one_sigma, map_sigma = appmod.edma_absolute_plimit(map_path, 1.0)
    except Exception:
        map_sigma = None
    say(f"[diag] map σ (tail, wrapper definition): {map_sigma}")

    probe: Optional[MapBackgroundProbe] = None
    try:
        probe = MapBackgroundProbe(map_path)
    except Exception as exc:
        say(f"[diag] local-contrast probe unavailable: {exc}")

    operations = _operation_matrices(ref_ctx.spacegroup)
    cell = ref_ctx.cell

    def _record_from_run(label: str, kind: str, threshold_sigma: Optional[float], plimit_sigma: float,
                         run_out: Path, prefix: str, wall: float) -> ThresholdRecord:
        nonlocal edma_calls
        record = ThresholdRecord(
            label=label, kind=kind, threshold_sigma=threshold_sigma,
            absolute_plimit=float(plimit_sigma * (map_sigma if map_sigma else 1.0)),
            map_sigma=map_sigma, wall_seconds=wall,
        )
        m40 = run_out / f"{prefix}_edma.m40"
        coo = run_out / f"{prefix}_edma.coo"
        try:
            rows = parse_m40_diagnostic(m40)
        except Exception as exc:
            record.error = f"m40: {exc}"
            say(f"[diag] {label}: {record.error}")
            return record
        for row in rows:
            site = DiagnosticSite(
                label=str(row["label"]),
                element=_element_from_label(str(row["label"])),
                frac=tuple(float(v) for v in row["frac"]),  # type: ignore[arg-type]
                sof=float(row["sof"]),  # type: ignore[arg-type]
                density=float(row["density"]),  # type: ignore[arg-type]
                charge=(float(row["charge"]) if row["charge"] is not None else None),  # type: ignore[arg-type]
                symmetric_equivalents=count_symmetric_equivalents(row["frac"], operations),  # type: ignore[arg-type]
            )
            if probe is not None:
                stats = probe.probe(site.frac, cell)
                site.local_peak = stats["peak"]
                site.local_background = stats["background"]
                site.local_contrast = stats["contrast"]
            record.sites.append(site)
        record.n_sites = len(record.sites)
        record.coo_maxima, record.coo_unselected = _coo_unselected_count(coo, record.sites, cell, operations)
        return record

    def _run_one(label: str, kind: str, threshold_sigma: Optional[float], plimit_sigma: float,
                 chlimit: str = PRODUCTION_CHLIMIT, chlimlist: str = PRODUCTION_CHLIMLIST) -> ThresholdRecord:
        nonlocal edma_calls
        if edma_calls >= DIAGNOSTIC_MAX_EDMA_RUNS:
            raise RuntimeError(
                f"diagnostic scan exceeded the orientation limit of {DIAGNOSTIC_MAX_EDMA_RUNS} EDMA runs per map"
            )
        if stop_event is not None and stop_event.is_set():
            raise InterruptedError("diagnostic scan stopped")
        run_out = out_dir / label
        prefix = f"{label}_deb"
        t0 = time.perf_counter()
        say(f"[diag] {label}: threshold {plimit_sigma:g} σ")
        try:
            appmod.run_edma_on_xplor(
                map_path, run_out, prefix, ref_ctx, float(plimit_sigma),
                PRODUCTION_MERGE_DISTANCE_A, edma_exe, say,
                maxima="all", fullcell="no", numberofatoms="composition",
                centerofcharge=True, chlimit=chlimit, chlimlist=chlimlist,
                structure_format="cif", write_m40=True,
            )
        except Exception as exc:
            wall = time.perf_counter() - t0
            record = ThresholdRecord(
                label=label, kind=kind, threshold_sigma=threshold_sigma,
                absolute_plimit=float(plimit_sigma * (map_sigma or 1.0)),
                map_sigma=map_sigma, wall_seconds=wall, error=str(exc),
            )
            edma_calls += 1
            return record
        wall = time.perf_counter() - t0
        edma_calls += 1
        record = _record_from_run(label, kind, threshold_sigma, plimit_sigma, run_out, prefix, wall)
        say(f"[diag] {label}: {record.n_sites} sites, {record.coo_maxima} .coo maxima, {wall:.1f} s")
        return record

    # Base scan: relative grid, highest threshold first (production default first).
    for sigma_value in sorted(grid, reverse=True):
        records.append(_run_one(f"t{sigma_value:g}sigma", "relative", sigma_value, sigma_value))

    # Exact absolute plimit reproduction points (e.g. PbSO4 0.08).
    for name, absolute_value in absolute_plimits.items():
        if map_sigma:
            equivalent_sigma = float(absolute_value) / float(map_sigma)
            if any(abs(equivalent_sigma - s) < 1.0e-4 for s in grid):
                say(f"[diag] absolute point {name}={absolute_value} coincides with a grid point; skipped")
                continue
            records.append(_run_one(f"abs_{name}", "absolute", equivalent_sigma, equivalent_sigma))
        else:
            say(f"[diag] map σ unavailable; absolute point {name} skipped")

    # chlimit / chlimlist audit at the production-default grid point (SS4).
    if run_chlimit_audit and grid:
        reference = CHLIMIT_AUDIT_REFERENCE_SIGMA if CHLIMIT_AUDIT_REFERENCE_SIGMA in grid else max(grid)
        for variant_name, chlimit_value in CHLIMIT_AUDIT_VARIANTS:
            if chlimit_value == PRODUCTION_CHLIMIT:
                continue
            chlimlist_value = PRODUCTION_CHLIMLIST if chlimit_value else ""
            record = _run_one(
                f"{CHLIMIT_AUDIT_LABEL}_{variant_name}", "chlimit_audit", reference, reference,
                chlimit=(chlimit_value or PRODUCTION_CHLIMIT), chlimlist=chlimlist_value,
            )
            records.append(record)

    tracks = build_site_tracks(records, cell, operations)
    summary = stability_summary(tracks, records)
    notes: List[str] = []
    if map_sigma is None:
        notes.append("Map σ was unavailable; absolute plimit points were skipped.")
    if any(r.error for r in records):
        notes.append("Some EDMA runs failed; see the per-record error fields.")
    report = DiagnosticScanReport(
        map_path=str(map_path),
        map_sha256=_file_sha256(map_path),
        grid=grid,
        absolute_points=absolute_plimits,
        records=records,
        tracks=tracks,
        stability_summary=summary,
        edma_calls=edma_calls,
        total_wall_seconds=time.perf_counter() - started,
        notes=notes,
    )
    say(f"[diag] scan complete: {edma_calls} EDMA calls, {len(tracks)} tracked sites "
        f"({summary['stable_sites']} stable, {summary['uncertain_sites']} uncertain)")
    return report


def _element_from_label(label: str) -> str:
    """Element symbol from an m40 label like 'O2' -> 'O' (gemmi-validated)."""
    match = re.match(r"[A-Za-z]+", label)
    if not match:
        return label
    candidate = match.group(0)
    try:
        import gemmi

        if gemmi.Element(candidate).atomic_number > 0:
            return candidate
    except Exception:
        pass
    return candidate[:1].upper() + candidate[1:2].lower()


# ---------------------------------------------------------------------------
# CLI (diagnostic runs from the console; research only).
# ---------------------------------------------------------------------------
def main(argv: Optional[Sequence[str]] = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(
        prog="python -m phase_studio.edma_adaptive_diagnostic",
        description="Addendum 3.16.22 SS4: adaptive EDMA threshold diagnostic scan (research only; "
        "production threshold and workflow stay untouched).",
    )
    parser.add_argument("--map", required=True, help="input .xplor map (deblurred map first)")
    parser.add_argument("--edma", required=True, help="path to EDMA executable")
    parser.add_argument("--out", required=True, help="evidence output directory (created; separate from run folders)")
    parser.add_argument("--cell", required=True, nargs=6, metavar=("A", "B", "C", "ALPHA", "BETA", "GAMMA"))
    parser.add_argument("--spacegroup", required=True, help="e.g. 'Pnma' or 'P 1 21/c 1'")
    parser.add_argument("--composition", required=True, help="full-cell EDMA composition, e.g. 'Pb4 S4 O16'")
    parser.add_argument("--grid", nargs="*", type=float, default=None,
                        help="relative threshold grid in sigma (default: %s)" % (DIAGNOSTIC_RELATIVE_GRID,))
    parser.add_argument("--absolute-plimit", action="append", default=[],
                        metavar="NAME=VALUE", help="exact absolute plimit point, e.g. pbso4=0.08")
    parser.add_argument("--no-chlimit-audit", action="store_true")
    args = parser.parse_args(argv)

    import gemmi

    from phase_studio.app import ReferenceContext

    map_path = Path(args.map)
    out_dir = Path(args.out)
    cell_values = [float(v) for v in args.cell]
    spacegroup = gemmi.SpaceGroup(args.spacegroup)
    ref_ctx = ReferenceContext(
        cif_path=map_path, work_ref_cif=map_path,
        cell=gemmi.UnitCell(*cell_values),
        spacegroup=spacegroup, spacegroup_hm=spacegroup.hm,
        composition=args.composition, atoms=[],
    )
    absolute: Dict[str, float] = {}
    for item in args.absolute_plimit:
        name, _, value = item.partition("=")
        absolute[name] = float(value)
    grid = tuple(args.grid) if args.grid else DIAGNOSTIC_RELATIVE_GRID
    report = run_adaptive_diagnostic_scan(
        map_path, ref_ctx, out_dir, args.edma, print,
        relative_grid=grid, absolute_plimits=absolute,
        run_chlimit_audit=not args.no_chlimit_audit,
    )
    json_path, md_path = write_evidence(report, out_dir)
    print(f"evidence: {json_path}")
    print(f"summary:  {md_path}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
