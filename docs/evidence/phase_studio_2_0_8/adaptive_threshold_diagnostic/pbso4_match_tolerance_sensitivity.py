"""Sensitivity of PbSO4 archive matching to distance tolerance, one-to-one.

Does not execute EDMA or modify production. The reference is an archival
comparison model, *not* independently established ground truth.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np

from pbso4_validation_metrics import ARCHIVE_M40, CELL, EVIDENCE, OPS, SHIFT
from phase_studio.edma_adaptive_diagnostic import parse_m40_diagnostic, symmetry_min_distance

TOLERANCES_A = (0.25, 0.50, 0.75, 1.00)
ARCHIVE_SHA256 = "b42c8aa83136b405dd2de653fce07fefb42c6e37ca59b8ab8040ed860c624ea3"
SCAN_SHA256 = "612b261abab834f8e1ca8e3582cdefacc22544e4559a11662aad6ccbf5636ee9"


def verify_input(path: Path, expected: str) -> None:
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual != expected:
        raise ValueError(f"Input changed: {path}: {actual} != {expected}")



def optimal_matching(distances: list[list[float]], tolerance: float) -> list[tuple[int, int, float]]:
    """Maximise unique matches; among ties minimise sum squared distances."""
    best: list[tuple[int, int, float]] = []
    best_score = (-1, float("-inf"))

    def visit(i: int, used: frozenset[int], pairs: list[tuple[int, int, float]]) -> None:
        nonlocal best, best_score
        if i == len(distances):
            score = (len(pairs), -sum(d * d for _, _, d in pairs))
            if score > best_score:
                best, best_score = pairs.copy(), score
            return
        if len(pairs) + len(distances) - i < best_score[0]:
            return
        visit(i + 1, used, pairs)
        for j, distance in enumerate(distances[i]):
            if j not in used and distance <= tolerance:
                visit(i + 1, used | {j}, pairs + [(i, j, distance)])

    visit(0, frozenset(), [])
    return best


def main() -> None:
    scan_path = EVIDENCE / "adaptive_threshold_evidence.json"
    verify_input(ARCHIVE_M40, ARCHIVE_SHA256)
    verify_input(scan_path, SCAN_SHA256)
    archive = parse_m40_diagnostic(ARCHIVE_M40)
    scan = json.loads(scan_path.read_text(encoding="utf-8"))
    published = json.loads((EVIDENCE / "pbso4_validation_metrics.json").read_text(encoding="utf-8"))
    published_by_label = {r["label"]: r for r in published["per_threshold"]}
    rows = []
    for record in scan["records"]:
        if record["kind"] == "chlimit_audit":
            continue
        sites = record["sites"]
        distances = [
            [symmetry_min_distance((np.asarray(ref["frac"]) + SHIFT) % 1.0, site["frac"], CELL, OPS)
             for site in sites]
            for ref in archive
        ]
        for tolerance in TOLERANCES_A:
            pairs = optimal_matching(distances, tolerance)
            matched_ref = {i for i, _, _ in pairs}
            matched_site = {j for _, j, _ in pairs}
            tp = len(pairs)
            row = {
                "threshold": record["label"], "tolerance_a": tolerance,
                "tp": tp, "fn": [ref["label"] for i, ref in enumerate(archive) if i not in matched_ref],
                "fp": [site["label"] for j, site in enumerate(sites) if j not in matched_site],
                "precision": round(tp / len(sites), 4) if sites else 0.0,
                "recall": round(tp / len(archive), 4) if archive else 0.0,
                "rmsd_a": round(math.sqrt(sum(d*d for _,_,d in pairs) / tp), 4) if tp else None,
                "pairs": [{"archive": archive[i]["label"], "site": sites[j]["label"], "distance_a": round(d, 4)}
                          for i, j, d in pairs],
            }
            if tolerance == 0.75:
                old = published_by_label[record["label"]]
                assert (row["tp"], len(row["fn"]), len(row["fp"])) == (old["tp"], len(old["fn"]), len(old["fp"])), row
            rows.append(row)
    payload = {
        "method": "one-to-one symmetry-aware max-cardinality then minimum-squared-distance matching",
        "archive": str(ARCHIVE_M40),
        "archive_sha256": ARCHIVE_SHA256,
        "scan_sha256": SCAN_SHA256,
        "archive_caveat": "archival comparison model, not independently verified truth",
        "origin_shift_fractional": SHIFT.tolist(),
        "origin_caveat": "shift selected on t0.2sigma; no independent origin determination",
        "tolerances_a": list(TOLERANCES_A),
        "rows": rows,
    }
    out = EVIDENCE / "pbso4_match_tolerance_sensitivity.json"
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    lines = ["# PbSO4 archival match tolerance sensitivity (diagnostic-only)", "",
             "One-to-one, symmetry-aware, maximum-cardinality matching. Archive is a **comparison model**, not independently verified truth. Origin shift (+1/2, 0, 0) was chosen using t0.2sigma, so these rows are not independent validation.", "",
             "| threshold | tolerance Å | TP | FN | FP | precision | recall | RMSD Å |",
             "|---|---:|---:|---|---|---:|---:|---:|"]
    for r in rows:
        lines.append(f"| {r['threshold']} | {r['tolerance_a']:.2f} | {r['tp']} | {','.join(r['fn']) or '—'} | {','.join(r['fp']) or '—'} | {r['precision']:.2f} | {r['recall']:.2f} | {r['rmsd_a'] if r['rmsd_a'] is not None else '—'} |")
    md = EVIDENCE / "pbso4_match_tolerance_sensitivity.md"
    md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(rows)} rows; at 0.75 Å, all {len(published_by_label)} thresholds match the published TP/FN/FP counts")
    print(out, md)


if __name__ == "__main__":
    main()
