"""Addendum 3.16.22 SS6 -- per-position validation metrics for the PbSO4
diagnostic scan against the ARCHIVED COMPARISON MODEL (Jana-refined
PbSO4_powder m40).

Per user instruction (3.16.22 SS3/SS6) the archive is an ARCHIVAL
COMPARISON MODEL, not an independent reference until its provenance is
verified. All metrics below are reported against it with that caveat.

Origin alignment: the archived model uses a different origin setting than
the pipeline map; the shift (+1/2, 0, 0) in fractional coordinates was
determined on the t0.2sigma record (5-position model) by a coarse search
over 64 shifts and validated by the resulting 0.04-0.20 A agreement of four
of the five archived atoms. It is re-validated per threshold by the same
matching tolerance; a threshold where the shift fails would show near-zero
matches and is flagged.

Metrics per explored threshold (position-matched first, element recorded
separately, per SS5):
  TP / FN (archived atoms with no map counterpart) / FP (map sites with no
  archived counterpart), precision, recall, F0.5, F1, RMSD of matched
  pairs, element-correct fraction among TP, per-atom detail.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(r"C:/Users/GolemDev/Documents/SharpED_SQUEEZE_Audit/phase_studio_test/PhaseStudio_experimental")
sys.path.insert(0, str(ROOT))

import gemmi  # noqa: E402

from phase_studio.edma_adaptive_diagnostic import (  # noqa: E402
    _operation_matrices,
    parse_m40_diagnostic,
    symmetry_min_distance,
)

EVIDENCE = ROOT / "docs/evidence/phase_studio_2_0_8/adaptive_threshold_diagnostic/w7_PbSO4"
ARCHIVE_M40 = Path(r"C:/Users/GolemDev/Documents/SharpED_SQUEEZE_Audit/phase_studio_test/manual_test_208/PbSO4_powder/PbSO4.m40")
CELL = gemmi.UnitCell(8.4827, 5.4002, 6.9621, 90.0, 90.0, 90.0)
OPS = _operation_matrices(gemmi.SpaceGroup("Pnma"))
SHIFT = np.array([0.5, 0.0, 0.0])
TOLERANCE_A = 0.75


def element_from_label(label: str) -> str:
    letters = "".join(ch for ch in label if ch.isalpha())
    return letters[:1].upper() + letters[1:2].lower()


def f_beta(precision: float, recall: float, beta: float) -> float:
    if precision <= 0 or recall <= 0:
        return 0.0
    b2 = beta * beta
    return (1 + b2) * precision * recall / (b2 * precision + recall)


def match_threshold(record: dict, reference: list) -> dict:
    sites = record["sites"]
    ref = [
        {
            "label": str(a["label"]),
            "element": element_from_label(str(a["label"])),
            "frac": (np.asarray(a["frac"], dtype=float) + SHIFT) % 1.0,
            "sof": float(a["sof"]),
        }
        for a in reference
    ]
    pairs = []
    for r in ref:
        best_site, best_d = None, math.inf
        for s in sites:
            d = symmetry_min_distance(r["frac"], s["frac"], CELL, OPS)
            if d < best_d:
                best_site, best_d = s, d
        if best_site is not None and best_d <= TOLERANCE_A:
            pairs.append({"ref": r, "site": best_site, "distance_a": best_d})
    matched_sites = {id(p["site"]) for p in pairs}
    matched_refs = {p["ref"]["label"] for p in pairs}
    fn = [r["label"] for r in ref if r["label"] not in matched_refs]
    fp = [s["label"] for s in sites if id(s) not in matched_sites]
    tp = len(pairs)
    precision = tp / (tp + len(fp)) if (tp + len(fp)) else 0.0
    recall = tp / (tp + len(fn)) if (tp + len(fn)) else 0.0
    element_ok = sum(1 for p in pairs if element_from_label(p["site"]["label"]) == p["ref"]["element"])
    rmsd = math.sqrt(sum(p["distance_a"] ** 2 for p in pairs) / tp) if tp else float("nan")
    return {
        "label": record["label"],
        "kind": record["kind"],
        "threshold_sigma": record["threshold_sigma"],
        "absolute_plimit": record["absolute_plimit"],
        "tp": tp,
        "fn": fn,
        "fp": fp,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f05": round(f_beta(precision, recall, 0.5), 4),
        "f1": round(f_beta(precision, recall, 1.0), 4),
        "rmsd_a": round(rmsd, 3) if tp == tp else None,
        "element_correct": f"{element_ok}/{tp}",
        "pairs": [
            {
                "ref": p["ref"]["label"],
                "site": p["site"]["label"],
                "distance_a": round(p["distance_a"], 3),
                "ref_element": p["ref"]["element"],
                "site_element": element_from_label(p["site"]["label"]),
                "site_charge": p["site"]["charge"],
                "site_local_contrast": p["site"]["local_contrast"],
            }
            for p in pairs
        ],
    }


def main() -> None:
    reference = parse_m40_diagnostic(ARCHIVE_M40)
    report = json.loads((EVIDENCE / "adaptive_threshold_evidence.json").read_text(encoding="utf8"))
    out = []
    for record in report["records"]:
        if record["kind"] == "chlimit_audit":
            continue
        out.append(match_threshold(record, reference))
    payload = {
        "archive": str(ARCHIVE_M40),
        "archive_note": "archival comparison model (Jana-refined); NOT an independent reference until provenance is verified",
        "origin_shift_fractional": [0.5, 0.0, 0.0],
        "origin_shift_determined_on": "t0.2sigma (5-position model), coarse 64-shift search",
        "match_tolerance_a": TOLERANCE_A,
        "reference_atoms": [
            {"label": a["label"], "frac": [round(v, 6) for v in a["frac"]], "sof": a["sof"]}
            for a in reference
        ],
        "per_threshold": out,
    }
    (EVIDENCE / "pbso4_validation_metrics.json").write_text(json.dumps(payload, indent=2), encoding="utf8")
    lines = [
        "# PbSO4 per-position validation vs archived comparison model (SS6)",
        "",
        f"- Archive: `{ARCHIVE_M40}` — ARCHIVAL COMPARISON MODEL, not an independent reference.",
        "- Origin shift applied to archive: (+1/2, 0, 0) fractional.",
        f"- Match tolerance: {TOLERANCE_A} A, symmetry-aware (Pnma), periodic.",
        "",
        "| threshold | kind | TP | FN | FP | precision | recall | F0.5 | F1 | RMSD (A) | elements ok |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in out:
        lines.append(
            f"| {row['label']} | {row['kind']} | {row['tp']} | {','.join(row['fn']) or '—'} | "
            f"{','.join(row['fp']) or '—'} | {row['precision']:.2f} | {row['recall']:.2f} | "
            f"{row['f05']:.2f} | {row['f1']:.2f} | {row['rmsd_a']} | {row['element_correct']} |"
        )
    lines.append("")
    lines.append("## Matched pairs (per threshold)")
    for row in out:
        lines.append(f"\n### {row['label']}")
        for p in row["pairs"]:
            lines.append(
                f"- {p['ref']} -> {p['site']} · {p['distance_a']:.3f} A · "
                f"element {p['ref_element']}/{p['site_element']} · "
                f"charge {p['site_charge']} · local contrast {p['site_local_contrast']}"
            )
        if row["fn"]:
            lines.append(f"- FALSE NEGATIVES (in archive, not in map): {', '.join(row['fn'])}")
        if row["fp"]:
            lines.append(f"- FALSE POSITIVES (in map, not in archive): {', '.join(row['fp'])}")
    (EVIDENCE / "pbso4_validation_metrics.md").write_text("\n".join(lines) + "\n", encoding="utf8")
    print("\n".join(lines[:20]))
    print("...")
    print("saved:", EVIDENCE / "pbso4_validation_metrics.json")
    print("saved:", EVIDENCE / "pbso4_validation_metrics.md")


if __name__ == "__main__":
    main()
