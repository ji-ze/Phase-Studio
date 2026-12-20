"""End-to-end verification: the app's own run-start chain on the real
FujitaMOF-B18 data with the committed fix (commit dfd5b44).

resolve_crystal_metadata (the function the run uses to read the Jana .inflip)
-> reference_context_from_metadata -> run_edma_on_xplor with the REAL
EDMA.exe on the REAL run_0015 cycle_003 map, run_0015 settings
(plimit_sigma 0.5, merge 0.5, write_m40 True).
"""
import re
import sys
import collections
from pathlib import Path

sys.path.insert(0, r"C:/Users/GolemDev/Documents/SharpED_SQUEEZE_Audit/phase_studio_test/PhaseStudio_experimental")
from phase_studio.app import (
    resolve_crystal_metadata,
    reference_context_from_metadata,
    run_edma_on_xplor,
)

JANA = Path(r"C:/Users/GolemDev/Documents/fujita-B18-fullmeasurement_auto_deb_Jana")
inflip = JANA / "fujita-B18-fullmeasurement_auto_Superflip.inflip"
xplor = JANA / "phase_studio_full_run_fujita-B18-fullmeasurement_auto_Superflip/run_0015/cycle_003/cycle_003_superflip.xplor"
work = Path(r"C:/Users/GolemDev/AppData/Local/hermes/cache/scratch/fujita_e2e")
work.mkdir(parents=True, exist_ok=True)

metadata = resolve_crystal_metadata("jana_inflip", jana_inflip=inflip)
print("metadata composition:", repr(metadata.composition), "| sg:", metadata.spacegroup_hm)

ref_ctx = reference_context_from_metadata(metadata, None, work)
print("ref_ctx composition:", repr(ref_ctx.composition))

logs = []
run_edma_on_xplor(
    xplor_map=xplor, out_dir=work, prefix="e2e_fixed", ref_ctx=ref_ctx,
    plimit_sigma=0.5, merge_distance_a=0.5,
    edma_exe=r"C:/Jana2020/SUPERFLIP/EDMA.exe",
    log=lambda m: logs.append(m), write_m40=True,
)
print("--- run log tail ---")
for line in logs[-6:]:
    print(" ", line)
inp = (work / "e2e_fixed_edma.inp").read_text(encoding="utf-8")
print("--- generated inp composition lines ---")
for line in inp.splitlines():
    if "composition" in line or "numberofatoms" in line:
        print("  ", line)
m40 = (work / "e2e_fixed.m40").read_text(encoding="utf-8", errors="replace").splitlines()
atoms = [l[:10].strip() for l in m40[5:] if l[:10].strip() and l[:10].strip()[0].isalpha()]
els = collections.Counter(re.match(r"([A-Z][a-z]?)", a).group(1) for a in atoms)
print(f"--- e2e result: header={m40[0].split()[0]} atom rows={len(atoms)} elements={dict(els)} ---")
