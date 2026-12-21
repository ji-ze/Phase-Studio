"""(Addendum 3.16.25 §10/§11) Run Overview full-window screenshot at the
user's reference size 1767x1027: the real AutosolveWindow (wizard Run
Overview) in the completed two-round PbSO4 state — banner 'Phasing
complete · 2 rounds', '2 of 2 rounds completed', single SharpED structure
viewer fed by the real w7_PbSO4 cycle-002 EDMA structure, 'Select result…'
action, no repeated completion text.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.pop('SHARPED_API_TOKEN', None)

JOB = Path("C:/Users/GolemDev/Documents/SharpED_SQUEEZE_Audit/"
           "phase_studio_test/jana_test_install/jobs/w7_PbSO4")
RUN = JOB / "phase_studio_full_run_PbSO4_Superflip" / "run_0001"
INFLIP = JOB / "PbSO4_Superflip.inflip"

OUT = ROOT / 'build' / 'addendum_3_16_25'
OUT.mkdir(parents=True, exist_ok=True)


def main() -> int:
    import dataclasses
    import gemmi
    from PySide6.QtWidgets import QApplication
    from phase_studio import app as appmod
    from phase_studio.autosolve_window import AutosolveWindow
    from phase_studio import autosolve_review as guided
    from phase_studio.map_quality import MapQualityMetrics, ValidationProfile
    from phase_studio.ui_style import apply_phase_studio_style
    import test_jana_completion as tjc

    app = QApplication([])
    apply_phase_studio_style(app)

    # Real w7_PbSO4 unit cell and composition (from the run's .inflip).
    metadata = appmod.CrystalMetadata(
        cell=gemmi.UnitCell(8.4827, 5.4002, 6.9621, 90, 90, 90),
        spacegroup=gemmi.SpaceGroup("Pnma"), spacegroup_hm="Pnma",
        composition="Pb4 S4 O16", source="test", source_path=INFLIP,
    )
    values = {}
    for field in dataclasses.fields(appmod.RunConfig):
        text_type = field.type if isinstance(field.type, str) else str(field.type)
        if field.name == "crystal_metadata":
            values[field.name] = metadata
        elif field.name == "jana_inflip":
            values[field.name] = INFLIP
        elif field.name == "work_dir":
            values[field.name] = RUN
        elif text_type.startswith("Optional"):
            values[field.name] = None
        elif text_type == "Path":
            values[field.name] = RUN / "placeholder"
        elif text_type == "bool":
            values[field.name] = False
        elif text_type == "int":
            values[field.name] = 1
        elif text_type == "float":
            values[field.name] = 0.0
        else:
            values[field.name] = ""
    values["cycles"] = 2
    values["jana_return_to_jana"] = True
    config = appmod.RunConfig(**values)

    # Real cycle results from the w7 run (paths on disk; quality metrics
    # from the run's cycle_metrics.csv, cycle 1 superflip + cycle 2 both
    # sources).
    sf1 = MapQualityMetrics(
        reference_f05=None, reference_rmsd=None, reference_phase_agreement=None,
        amplitude_rf=0.0, amplitude_cc=0.9999999999905521, r_free=None, cc_free=None,
        omit_map_correlation=0.8277565934491533, triplet_c3=0.9367731861660962,
        n_measured_reflections=384, n_work_reflections=384, n_free_reflections=0,
    )
    db2 = MapQualityMetrics(
        reference_f05=None, reference_rmsd=None, reference_phase_agreement=None,
        amplitude_rf=0.2623574471525461, amplitude_cc=0.8771901046417221,
        r_free=None, cc_free=None,
        omit_map_correlation=0.8411737951117132, triplet_c3=0.8152111727117821,
        n_measured_reflections=384, n_work_reflections=384, n_free_reflections=0,
    )
    sf2 = MapQualityMetrics(
        reference_f05=None, reference_rmsd=None, reference_phase_agreement=None,
        amplitude_rf=0.07331676876621354, amplitude_cc=0.98521895144679,
        r_free=None, cc_free=None,
        omit_map_correlation=0.820343889117168, triplet_c3=0.9330297870391336,
        n_measured_reflections=384, n_work_reflections=384, n_free_reflections=0,
    )
    db1 = MapQualityMetrics(
        reference_f05=None, reference_rmsd=None, reference_phase_agreement=None,
        amplitude_rf=0.24618810562335058, amplitude_cc=0.887551310814419,
        r_free=None, cc_free=None,
        omit_map_correlation=0.8409866105193153, triplet_c3=0.8195924683860791,
        n_measured_reflections=384, n_work_reflections=384, n_free_reflections=0,
    )
    results = [
        appmod.CycleResult(
            cycle=1, model_source="none", model_in=None, model_metric=None,
            superflip_map=RUN / "cycle_001" / "cycle_001_superflip.xplor",
            superflip_edma_cif=RUN / "cycle_001" / "edma_superflip" / "cycle_001_superflip_edma.cif",
            superflip_metric=0.83,
            deblur_map=RUN / "cycle_001" / "cycle_001_deblurred.xplor",
            deblur_edma_cif=RUN / "cycle_001" / "edma_deblurred" / "cycle_001_deblurred_edma.cif",
            deblur_metric=0.84,
            validation_profile=ValidationProfile.REFERENCE_FREE.value,
            superflip_quality=sf1, deblur_quality=db1, sharped_model="",
        ),
        appmod.CycleResult(
            cycle=2, model_source="deblurred_xplor", model_in=None, model_metric=None,
            superflip_map=RUN / "cycle_002" / "cycle_002_superflip.xplor",
            superflip_edma_cif=RUN / "cycle_002" / "edma_superflip" / "cycle_002_superflip_edma.cif",
            superflip_metric=0.82,
            deblur_map=RUN / "cycle_002" / "cycle_002_deblurred.xplor",
            deblur_edma_cif=RUN / "cycle_002" / "edma_deblurred" / "cycle_002_deblurred_edma.cif",
            deblur_metric=0.84,
            validation_profile=ValidationProfile.REFERENCE_FREE.value,
            superflip_quality=sf2, deblur_quality=db2, sharped_model="SEED",
        ),
    ]

    backend = tjc.inert_window(appmod)
    backend.jana_wizard_context.launched_from_jana_wizard = True
    backend.last_run_config = config
    backend.results = results
    backend.progress_bar.setRange(0, 2)
    backend.progress_bar.setValue(2)
    backend._apply_cycle_progress_state(appmod.CycleProgressState(
        cycle_index=2, cycle_total=2, stage_name="EDMA · SharpED map",
        stage_index=5, stage_total=5, busy=False,
    ))
    backend._set_run_status("COMPLETE")

    win = AutosolveWindow(backend, "A", inflip_path=INFLIP,
                          workflow_name="Superflip + SharpED")
    win._refresh_tick()
    app.processEvents()

    observed = guided.ReviewPanel(
        role=guided.ROLE_OBSERVED, cycle=1,
        map_path=RUN / "cycle_001" / "cycle_001_superflip.xplor",
        current_cif=RUN / "cycle_001" / "edma_superflip" / "cycle_001_superflip_edma.cif",
        threshold_sigma=0.5, superflip_initialization="Random phase start",
    )
    predicted = guided.ReviewPanel(
        role=guided.ROLE_PREDICTED, cycle=2,
        map_path=RUN / "cycle_002" / "cycle_002_deblurred.xplor",
        current_cif=RUN / "cycle_002" / "edma_deblurred" / "cycle_002_deblurred_edma.cif",
        threshold_sigma=0.5, sharped_model="SEED",
    )
    win._render_structures(observed, predicted)
    win._refresh_tick()
    app.processEvents()

    win.resize(1767, 1027)
    for _ in range(50):
        app.processEvents()
    win._refresh_tick()
    app.processEvents()

    target = OUT / 'run-overview-1767x1027.png'
    pix = win.grab()
    assert pix.save(str(target)), 'grab failed'
    print(f'saved {target} ({pix.width()}x{pix.height()})')

    # Print the completion-related texts for the §7 duplication check.
    texts = {
        'headline': win.status_headline.text(),
        'cycle_detail': backend.current_cycle_detail.text(),
        'stage_counter': backend.current_cycle_stage_counter.text(),
        'overall_progress': backend.overall_progress_label.text()
        if hasattr(backend, 'overall_progress_label') else '',
        'pass_button': win.pass_now_button.text(),
        'pass_enabled': win.pass_now_button.isEnabled(),
    }
    for key, value in texts.items():
        print(f'{key}: {value!r}')
    win.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
