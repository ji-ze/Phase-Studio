"""Restore normalized map copies needed by archived EDMA .inp files.

The evidence commit stores one normalized map per structure to avoid ~67 MB of
identical binary copies. This script recreates the exact inputfile in each run
directory before replay. It never runs EDMA and never alters the original map.

    python restore_maps.py                 # audit only
    python restore_maps.py --restore       # materialize map copies for replay
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCES = {
    "w7_PbSO4": ("abs_pbso4_reproduction/deblurred.xplor", "4e14f5a4a8ebbb4530c224bf29a4fe2637e4c68f305570448a491d393aae1d57"),
    "w1_Zn": ("chlimit_audit_chlimit_0.10/cycle_001_deblurred.xplor", "6824a8c74189dac7834f573966fa307c827bf420591a6a7481391c2e8eed957e"),
    "FujitaMOF_1549066_B": ("chlimit_audit_chlimit_0.10/map_B_deb.xplor", "7a936d54587e25245dd66e75ae0e1cb9ccabbb47912b533a868d3f7ab9d1a579"),
}


def digest(path: Path) -> str:
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(chunk)
    return sha.hexdigest()


def audit(restore: bool = False) -> dict[str, int]:
    totals = {"present": 0, "missing": 0, "restored": 0}
    for structure, (relative_source, expected) in SOURCES.items():
        base = ROOT / structure
        source = base / relative_source
        actual = digest(source)
        if actual != expected:
            raise ValueError(f"Source map hash mismatch: {source}: {actual} != {expected}")
        for inp in sorted(base.rglob("*.inp")):
            lines = inp.read_text(encoding="utf-8", errors="replace").splitlines()
            names = [line.split(maxsplit=1)[1].strip() for line in lines if line.lower().startswith("inputfile ")]
            if len(names) != 1:
                raise ValueError(f"Expected exactly one inputfile in {inp}: {names}")
            target = inp.parent / names[0]
            if target == source:
                totals["present"] += 1
                continue
            if target.exists():
                if digest(target) != expected:
                    raise ValueError(f"Existing normalized map differs: {target}")
                totals["present"] += 1
            elif restore:
                shutil.copyfile(source, target)
                if digest(target) != expected:
                    raise ValueError(f"Restored map differs: {target}")
                totals["restored"] += 1
            else:
                totals["missing"] += 1
    return totals


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--restore", action="store_true", help="Copy verified normalized maps beside archived EDMA inputs")
    args = parser.parse_args()
    print(audit(args.restore))
