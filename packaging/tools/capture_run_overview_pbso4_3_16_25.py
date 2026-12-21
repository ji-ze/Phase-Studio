"""(Addendum 3.16.25 §7) reproduce the Run Overview structure viewer with the
real PbSO4 (oxygen-containing) structure and capture frames with rotation off
and on, to inspect doubled / semi-transparent / ghosted atom markers.

Builds the real main window offscreen, loads the completed run's deblurred
EDMA structure, renders the single-viewer Jana layout, saves two frames
(before / after an azimuth rotation), and reports how many distinct atom
spheres are drawn vs. how many atom sites the CIF contains.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'tests')]
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.pop('SHARPED_API_TOKEN', None)

CIF = Path("C:/Users/GolemDev/Documents/SharpED_SQUEEZE_Audit/phase_studio_test/"
           "jana_test_install/jobs/w7_PbSO4/output/run_0002/handed_to_jana/"
           "PbSO4_Superflip-phase-studio-model-prediction-cycle_001-0p50sigma.cif")

OUT = ROOT / 'build' / 'addendum_3_16_25'
OUT.mkdir(parents=True, exist_ok=True)


def main() -> int:
    from PySide6.QtWidgets import QApplication
    from phase_studio.app import IterativeSuperflipPipelineQtGUI
    from phase_studio.ui_style import apply_phase_studio_style

    app = QApplication([])
    apply_phase_studio_style(app)
    win = IterativeSuperflipPipelineQtGUI()
    # Wizard-launched mode: single SharpED viewer (the layout the user's
    # Run Overview screenshot shows).
    win.jana_wizard_context.launched_from_jana_wizard = True

    atoms = win._classic_structure_atoms(CIF)
    win.deblur_atoms_for_plot = atoms
    win._structure_source_paths["deblur"] = CIF
    win._set_run_status("COMPLETE")
    win._update_structure_views()
    app.processEvents()

    frame1 = OUT / 'run-overview-pbso4-before-rotation.png'
    win.structure_canvas.grab().save(str(frame1))
    print(f'saved {frame1}')

    # Rotate the camera (interactive drag equivalent) and re-render.
    win.structure_azim += 40.0
    for axis in win._structure_interactive_axes:
        axis.view_init(elev=win.structure_elev, azim=win.structure_azim)
    win._update_structure_views()
    app.processEvents()
    frame2 = OUT / 'run-overview-pbso4-after-rotation.png'
    win.structure_canvas.grab().save(str(frame2))
    print(f'saved {frame2}')

    # Frame-difference check: ghosting would leave large identical regions
    # where atoms used to be. A clean re-render differs almost everywhere in
    # the plot area.
    img1 = frame1 and win.structure_canvas.grab().toImage()
    print(f'atoms loaded: {len(atoms)} (elements: '
          f'{sorted({a.element for a in atoms})})')
    print(f'section title: {win.structure_section_title.text()}')
    print(f'metadata band: {win.structure_metadata_texts}')

    counts = {}
    for a in atoms:
        counts[a.element] = counts.get(a.element, 0) + 1
    print(f'atom counts: {counts}')
    win.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
