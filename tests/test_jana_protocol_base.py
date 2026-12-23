"""Jana2020 protocol path base resolution (3.16.26 regression).

A live Jana2020 PbSO4 project had its .inflip inside ``<jobs>/w7_PbSO4``
while every declared protocol path started with ``w7_PbSO4/``: Jana
resolves those paths against its own working directory (``<jobs>``), not
against the directory containing the .inflip.  The handoff resolved them
against the .inflip directory, published the complete model into a
spurious ``w7_PbSO4/w7_PbSO4`` duplicate directory, and Jana imported an
empty structure.  These tests pin the corrected resolution and the full
native publication for that exact project layout.
"""
import os
from pathlib import Path

import pytest

from phase_studio import app as a

INFLIP_PARENT_RELATIVE = (
    'title controlled_parent_relative\n'
    'outputfile "w7_case/w7_case_Superflip.m81" "w7_case/w7_case_Superflip.m80"\n'
    'outputbase w7_case/w7_case_Superflip\n'
    'writem40 w7_case/w7_case_Superflip_tmp.m40\n'
    'inputfile w7_case/w7_case_Superflip.m81\n'
    'cell 10 10 10 90 90 90\n'
)

INFLIP_PLAIN = (
    'title controlled_plain\n'
    'outputfile "measurement_Superflip.m81" "measurement_Superflip.m80"\n'
    'outputbase measurement_Superflip\n'
    'writem40 measurement_Superflip_tmp.m40\n'
    'cell 10 10 10 90 90 90\n'
)


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf8')
    return path


def test_protocol_base_prefers_directory_with_declared_files(tmp_path):
    # Jana's layout: .inflip inside <jobs>/w7_case, declared paths carry the
    # w7_case/ prefix and the previous-run m81 exists at <jobs>/w7_case.
    jobs = tmp_path / 'jobs'
    inflip = _write(jobs / 'w7_case' / 'w7_case_Superflip.inflip', INFLIP_PARENT_RELATIVE)
    _write(jobs / 'w7_case' / 'w7_case_Superflip.m81', 'previous run density')
    _write(jobs / 'w7_case' / 'w7_case_Superflip.m80', 'previous run fourier')
    _write(jobs / 'w7_case' / 'w7_case.m90', 'canonical reflection sidecar')
    _write(jobs / 'w7_case' / 'w7_case.m50', 'canonical context')
    original_lines = inflip.read_text(encoding='utf8').splitlines()
    assert a._jana_protocol_base(inflip, original_lines) == jobs.resolve()
    # The resolution must not depend on the process working directory.
    cwd = Path.cwd()
    try:
        os.chdir(tmp_path)
        assert a._jana_protocol_base(inflip, original_lines) == jobs.resolve()
    finally:
        os.chdir(cwd)


def test_protocol_base_uses_declared_directory_even_before_outputs_exist(tmp_path):
    # Fresh Jana project: nothing published yet, but the declared directory
    # prefix only exists relative to Jana's working directory.
    jobs = tmp_path / 'jobs'
    inflip = _write(jobs / 'w7_case' / 'w7_case_Superflip.inflip', INFLIP_PARENT_RELATIVE)
    _write(jobs / 'w7_case' / 'w7_case.m90', 'canonical reflection sidecar')
    _write(jobs / 'w7_case' / 'w7_case.m50', 'canonical context')
    original_lines = inflip.read_text(encoding='utf8').splitlines()
    assert a._jana_protocol_base(inflip, original_lines) == jobs.resolve()


def test_protocol_base_defaults_to_inflip_directory_for_plain_names(tmp_path):
    # Harness/self-consistent layout: declared paths have no directory part.
    project = tmp_path / 'project'
    inflip = _write(project / 'measurement_Superflip.inflip', INFLIP_PLAIN)
    _write(project / 'measurement.m90', 'canonical reflection sidecar')
    _write(project / 'measurement.m50', 'canonical context')
    original_lines = inflip.read_text(encoding='utf8').splitlines()
    assert a._jana_protocol_base(inflip, original_lines) == project.resolve()


def test_protocol_base_never_guesses_when_nothing_matches(tmp_path):
    # No declared file or directory exists anywhere: keep the historical
    # behaviour (the .inflip directory) instead of the process cwd.
    project = tmp_path / 'project'
    inflip = _write(project / 'measurement_Superflip.inflip', INFLIP_PLAIN)
    original_lines = inflip.read_text(encoding='utf8').splitlines()
    cwd = Path.cwd()
    try:
        os.chdir(tmp_path)
        assert a._jana_protocol_base(inflip, original_lines) == project.resolve()
    finally:
        os.chdir(cwd)


def test_protocol_output_targets_resolve_against_protocol_base(tmp_path):
    jobs = tmp_path / 'jobs'
    inflip = _write(jobs / 'w7_case' / 'w7_case_Superflip.inflip', INFLIP_PARENT_RELATIVE)
    _write(jobs / 'w7_case' / 'w7_case_Superflip.m81', 'previous run density')
    _write(jobs / 'w7_case' / 'w7_case.m90', 'canonical reflection sidecar')
    _write(jobs / 'w7_case' / 'w7_case.m50', 'canonical context')
    original_lines = inflip.read_text(encoding='utf8').splitlines()
    base = a._jana_protocol_base(inflip, original_lines)
    m80, m81 = a._jana_protocol_output_paths(original_lines, base)
    writem40 = a._jana_protocol_keyword_path(original_lines, base, 'writem40')
    assert m81 == (jobs / 'w7_case' / 'w7_case_Superflip.m81').resolve()
    assert m80 == (jobs / 'w7_case' / 'w7_case_Superflip.m80').resolve()
    assert writem40 == (jobs / 'w7_case' / 'w7_case_Superflip_tmp.m40').resolve()
    # No target may point into a duplicated nested project directory.
    for target in (m80, m81, writem40):
        assert target.parent == (jobs / 'w7_case').resolve()


@pytest.mark.skipif(not os.environ.get('PHASE_STUDIO_NATIVE_SUPERFLIP'), reason='opt-in installed native Superflip/EDMA')
def test_native_handoff_publishes_parent_relative_protocol_paths(tmp_path):
    """The exact live-Jana layout: complete model must land where Jana reads it."""
    from dataclasses import replace
    from phase_studio.handoff_acceptance import _controlled_config, CONTEXT
    from phase_studio.xplor_io import XplorMap, write_xplor_map
    from phase_studio.map_quality import ResultCandidate, MapQualityMetrics
    import numpy as np

    sf = Path(os.environ['PHASE_STUDIO_NATIVE_SUPERFLIP'])
    edma = Path(os.environ.get('PHASE_STUDIO_NATIVE_EDMA') or sf.with_name('EDMA.exe'))
    folder = tmp_path / 'case'
    jobs = folder / 'jobs'
    project = jobs / 'w7_case'
    inflip = _write(project / 'w7_case_Superflip.inflip', INFLIP_PARENT_RELATIVE + (
        'outputformat jana\ndimension 3\nspacegroup P1\n'
        'centro no\ncenters\n0 0 0\nendcenters\nsymmetry\nx1 x2 x3\nendsymmetry\n'
        'perform CF\nfbegin\n1 0 0 10 1\nendf\n'
    ))
    _write(project / 'w7_case.m90', 'canonical reflection sidecar')
    _write(project / 'w7_case.m50', CONTEXT)
    _write(project / 'w7_case_Superflip.m81', 'previous run density')
    work = filesystem_work = folder / 'run_0001'
    work.mkdir(parents=True)
    grid = np.indices((16, 16, 16)).astype(float)
    data = np.zeros((16, 16, 16))
    for point in [(3, 5, 7), (10, 11, 4), (12, 3, 12)]:
        d = sum(np.minimum(abs(grid[i] - point[i]), 16 - abs(grid[i] - point[i])) ** 2 for i in range(3))
        data += np.exp(-d / 2)
    map_path = folder / 'selected_map.xplor'
    write_xplor_map(map_path, XplorMap('controlled', (16, 0, 15, 16, 0, 15, 16, 0, 15), (10, 10, 10, 90, 90, 90), 'ZYX', data.ravel()))
    import gemmi
    metadata = a.CrystalMetadata(gemmi.UnitCell(10, 10, 10, 90, 90, 90), gemmi.SpaceGroup('P 1'), 'P 1', 'C3', 'test', inflip)
    ref = a.reference_context_from_metadata(metadata, None, folder)
    cif = a.run_edma_on_xplor(map_path, folder / 'edma', 'selected', ref, .5, .3, str(edma), lambda _s: None)
    cfg = replace(_controlled_config(a, work, inflip), run_id='controlled-run', cycles=1,
                  superflip_exe=str(sf), edma_exe=str(edma), crystal_metadata=metadata)
    candidate = a.seal_result_candidate(ResultCandidate(1, 'superflip', str(map_path), str(cif), MapQualityMetrics(), edma_sigma=.5, run_id=cfg.run_id))
    result = a.CycleResult(1, 'none', None, None, map_path, cif, None, map_path, cif, None, run_id=cfg.run_id,
                           superflip_edma_sigma=.5, deblur_edma_sigma=.5)
    messages = []
    a.perform_jana_handoff(cfg, result, candidate, messages.append)
    # Model and density pair land where Jana reads them (parent-relative).
    assert (project / 'w7_case_Superflip_tmp.m40').is_file()
    assert a.jana_ready_m40_matches_source(project / 'w7_case_Superflip_tmp.m40', Path(candidate.jana_model_path))
    assert (project / 'w7_case_Superflip.m81').is_file()
    assert (project / 'w7_case_Superflip.m80').is_file()
    # No duplicated nested project directory is created anywhere.
    assert not (project / 'w7_case').exists()
    assert not list(jobs.glob('**/w7_case/w7_case'))
    # Phase Studio sidecar artifacts stay in the project directory.
    assert list(project.glob('w7_case_Superflip-phase-studio-superflip-cycle_*.xplor'))
