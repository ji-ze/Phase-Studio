"""High-resolution regrab of the completed state + Jana selector using the REAL
artifacts and metrics from the paid SharpED API run (job 3026, model UNIVERSAL,
Zn single crystal). No new inference -- the window is harness-driven
(fixture backend, real on-disk artifacts), clearly distinguishable from
the live-run captures 09/11/12."""
import re
import sys
import time
from pathlib import Path
from unittest.mock import patch

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
sys.path.insert(0, str(BASE / "tests"))
SHOTS = BASE / "_e2e_shots"
RUN = Path(r"C:\Users\GolemDev\Documents\SharpED_SQUEEZE_Audit\phase_studio_test\manual_test_208\e2e_Zn_single_crystal\phase_studio_full_run_Zn_sharped\phase_studio_full_run_Zn\run_0001")
CY = RUN / "cycle_001"


def settle(app, rounds=10):
    for _ in range(rounds):
        app.processEvents()
    time.sleep(0.2)
    for _ in range(rounds):
        app.processEvents()


def main() -> int:
    from PySide6.QtWidgets import QApplication, QDialog

    app = QApplication.instance() or QApplication([sys.argv[0]])
    from phase_studio.ui_style import apply_phase_studio_style
    apply_phase_studio_style(app)

    import gemmi
    import phase_studio.app as appmod
    import test_jana_completion as tjc
    from phase_studio.autosolve_window import AutosolveWindow
    from phase_studio.map_quality import MapQualityMetrics

    # real metadata from the run's EDMA CIF
    cif_text = (CY / "edma_deblurred" / "cycle_001_deblurred_edma.cif").read_text(encoding="utf8")
    vals = {}
    for key in ("a", "b", "c"):
        m = re.search(rf"_cell_length_{key}\s+([0-9.]+)", cif_text)
        assert m is not None, key
        vals[key] = float(m.group(1))
    cell = gemmi.UnitCell(vals["a"], vals["b"], vals["c"], 90.0, 90.0, 90.0)
    counts = {}
    for m in re.finditer(r"^(\w+)\s+([A-Za-z]{1,2})\s+(-?[\d.]+)\s+(-?[\d.]+)\s+(-?[\d.]+)\s*$", cif_text, re.M):
        counts[m.group(2)] = counts.get(m.group(2), 0) + 1
    composition = " ".join(f"{el} {n}" for el, n in sorted(counts.items()))
    print("cell:", vals, "composition:", composition, flush=True)

    backend, cycle_results = tjc.build_window(appmod, launch_mode="phase_recycling", cycles=1)
    backend._active_run_id = "real-run-0001"
    backend.jana_wizard_context.launched_from_jana_wizard = True
    backend.jana_wizard_context.launch_mode = "phase_recycling"
    backend.jana_wizard_context.wizard_map_source = "deblurred"
    backend.autosolve_is_jana = lambda: True
    backend.last_run_config.crystal_metadata = appmod.CrystalMetadata(
        cell=cell, spacegroup=gemmi.SpaceGroup("P 1"), spacegroup_hm="P n m a",
        composition=composition, source="Jana2020 .inflip (real Zn e2e, SharpED job 3026)",
        source_path=Path(backend.last_run_config.jana_inflip),
    )
    backend.structure_cell = cell
    result = cycle_results[0]
    result.superflip_map = CY / "cycle_001_superflip.xplor"
    result.superflip_edma_cif = CY / "edma_superflip" / "cycle_001_superflip_edma.cif"
    result.superflip_quality = MapQualityMetrics(
        amplitude_rf=0.0000026, amplitude_cc=0.9999999999, triplet_c3=0.6491,
        entropy_normalized=0.9167, map_concentration=0.0833, standardized_peakiness=12.943,
        n_measured_reflections=1632,
    )
    result.deblur_map = CY / "cycle_001_deblurred.xplor"
    result.deblur_edma_cif = CY / "edma_deblurred" / "cycle_001_deblurred_edma.cif"
    result.deblur_quality = MapQualityMetrics(
        amplitude_rf=0.26686, amplitude_cc=0.93989, triplet_c3=0.6334,
        entropy_normalized=0.8813, map_concentration=0.1187, standardized_peakiness=17.515,
        n_measured_reflections=1632,
    )
    result.sharped_model = "UNIVERSAL (real API run)"
    backend.results = cycle_results
    backend.last_run_config.run_sharped = True

    ex = AutosolveWindow(backend, "B", workflow_name="Superflip + SharpED")
    ex._refresh_timer.stop()
    ex._rotate_timer.stop()
    ex.auto_rotate_button.setChecked(False)
    ex.show()
    ex.resize(1420, 860)
    backend._set_run_status("COMPLETE")
    ex._refresh_tick()
    settle(app, 12)

    print("[grab] 11b:", ex.grab().save(str(SHOTS / "11b_execution_completed_real_sharped_hires.png")), flush=True)

    opened = []
    with patch.object(appmod.ResultSelectionDialog, "exec",
                      lambda d: (opened.append(d), QDialog.Rejected)[1]):
        backend.open_result_selector("jana")
    if opened:
        dlg = opened[0]
        dlg.show()
        dlg.resize(1420, 920)
        settle(app, 12)
        print("[grab] 12b:", dlg.grab().save(str(SHOTS / "12b_jana_result_selector_real_sharped_hires.png")), flush=True)
        dlg.close()
    else:
        print("NO SELECTOR OPENED", flush=True)
    ex.close()
    backend.close()
    settle(app, 10)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
