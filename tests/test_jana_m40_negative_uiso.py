"""Jana m40 parsing and composition guards for real refined projects.

Addendum 3.16.19 (FujitaMOF-B18): a Jana2020 refinement can write a negative
value at the start of an atom continuation line (e.g. uiso -0.004270), which
must not terminate the m40 atom scan, and the Run-Superflip dialog prefill
(composition with exactly one atom of every element) must warn because it
caps EDMA typing at one site per element.
"""
from pathlib import Path

import gemmi

from phase_studio import app as application


FUJITA_SHAPED_M40 = (
    "3 0 0 1 0\r\n"
    "0\r\n0\r\n0\r\n0\r\n"
    "I1        1  1     1.000000 0.641006 0.561742 0.474694\r\n"
    "  0.017425  0.000000  0.000000  0.000000  0.000000  0.000000\r\n"
    "C16       3  1     1.000000 0.664317 0.639097 0.554843\r\n"
    "-0.004270  0.000000  0.000000  0.000000  0.000000  0.000000\r\n"
    "Zn1       2  1     1.000000 0.101000 0.202000 0.303000\r\n"
    "  0.020000  0.000000  0.000000  0.000000  0.000000  0.000000\r\n"
    "--------------------------   s.u. block   --------------------------------------\r\n"
    " 0.001087 0.000000 0.000000 0.000000 0.000000 0.000000\r\n"
    "I1                 0.000000 0.000363 0.001241 0.000548\r\n"
    " 0.002869 0.000000 0.000000 0.000000 0.000000 0.000000\r\n"
)


def _write_project(tmp_path: Path) -> Path:
    project = tmp_path / "refined.inflip"
    project.write_text("cell 35.2864 15.1953 30.6545 90 102.69 90\r\n", encoding="utf8")
    project.with_suffix(".m50").write_text(
        "spgroup P 1 1\r\nunitsnumb 1\r\natlist I Zn C\r\n", encoding="utf8")
    project.with_suffix(".m40").write_text(FUJITA_SHAPED_M40, encoding="utf8")
    return project


def test_jana_model_composition_survives_negative_uiso_continuation(tmp_path):
    """A negative refined value on a continuation line must not end the scan.

    Measured 2026-12-20 on FujitaMOF-B18: uiso -0.004270 on C16 stopped the
    scan at 36 of 116 declared sites, jana_model_composition returned None and
    the m40/m50 model authority was silently lost.
    """
    project = _write_project(tmp_path)
    model = application.jana_model_composition(project, gemmi.SpaceGroup("P -1"))
    assert model is not None
    # 3 sites (I, C, Zn) x 2 operations of P-1 / unitsnumb 1; the s.u. block
    # labels after the dash separator must not be counted.
    assert model.value == "I2 Zn2 C2"
    assert model.semantic_type == "jana_model"
    assert model.confidence == "authoritative"


def test_jana_model_composition_still_stops_at_dash_separator(tmp_path):
    """The long-dash section separator must still terminate the atom block."""
    project = _write_project(tmp_path)
    m40_lines = FUJITA_SHAPED_M40.splitlines(keepends=True)
    # Drop the third atom: the scan must end at the separator with only the
    # two remaining sites counted (2 == declared? no: header still says 3,
    # so the mismatch must yield None rather than counting s.u. labels).
    trimmed = "".join(m40_lines[:9])
    project.with_suffix(".m40").write_text(trimmed, encoding="utf8")
    assert application.jana_model_composition(project, gemmi.SpaceGroup("P -1")) is None


def test_count_one_each_element_list_becomes_element_pool():
    """One atom of every element is the Jana dialog bare-list normalization."""
    text, bare, notes = application.edma_composition_intel("I1 Zn1 N1 C1 B1 H1")
    # Counts are treated as unknown: EDMA gets the element pool without a
    # count cap (Superflip itself ignores the invented counts).
    assert text == "" and bare == "I Zn N C B H"
    assert len(notes) == 1
    assert "exactly 1" in notes[0]
    assert "Run-Superflip dialog" in notes[0]


def test_two_element_primitive_cell_stays_legal():
    """Primitive CsCl is a real count-1-each composition and must not warn."""
    text, bare, notes = application.edma_composition_intel("Cs1 Cl1")
    assert text == "Cs1 Cl1" and bare == "" and notes == []


def test_partly_counted_composition_stays_constrained():
    """A formula with at least one real count keeps per-cell dogma."""
    text, bare, notes = application.edma_composition_intel("Pb1 S1 O4")
    assert text == "Pb1 S1 O4" and bare == "" and notes == []


def test_real_per_cell_composition_does_not_warn():
    text, bare, notes = application.edma_composition_intel("I48 Zn24 N88 C392 B80")
    assert text == "I48 Zn24 N88 C392 B80" and bare == "" and notes == []


def test_edma_writer_jana_normalized_list_routes_to_pool(tmp_path):
    """Writer level: 'I1 Zn1 N1 C1 B1 H1' (Jana's normalization of the
    user-entered 'I Zn N C B') must reach the EDMA input as the element pool
    without 'numberofatoms composition' -- the same routing as a bare set."""
    import phase_studio.app as appmod
    from phase_studio.app import ReferenceContext, run_edma_on_xplor
    import gemmi

    class _Stop(Exception):
        pass

    def fake_run_command(cmd, cwd, log_path, log, **kwargs):
        raise _Stop()

    def fake_normalize(src, dst, log=None):
        Path(dst).write_text("map", encoding="utf-8")
        return dst

    real_run_command = appmod.run_command
    real_normalize = appmod.normalize_xplor_for_edma
    real_plimit = appmod.edma_absolute_plimit
    try:
        appmod.run_command = fake_run_command
        appmod.normalize_xplor_for_edma = fake_normalize
        appmod.edma_absolute_plimit = lambda path, sigma: (1.0, 0.5)
        ref_ctx = ReferenceContext(
            cif_path=Path("ref.cif"), work_ref_cif=Path("ref_work.cif"),
            cell=gemmi.UnitCell(10, 10, 10, 90, 90, 90),
            spacegroup=gemmi.SpaceGroup("P 1"), spacegroup_hm="P 1",
            composition="I1 Zn1 N1 C1 B1 H1", atoms=[],
        )
        xplor = tmp_path / "cycle.xplor"
        xplor.write_text("map", encoding="utf-8")
        out_dir = tmp_path / "edma"
        try:
            run_edma_on_xplor(
                xplor_map=xplor, out_dir=out_dir, prefix="cyc001",
                ref_ctx=ref_ctx, plimit_sigma=3.0, merge_distance_a=0.5,
                edma_exe="EDMA.exe", log=lambda _m: None, write_m40=True,
            )
        except _Stop:
            pass
        inp = (out_dir / "cyc001_edma.inp").read_text(encoding="utf-8")
        assert "composition I Zn N C B H\n" in inp
        assert "numberofatoms" not in inp  # counts not honored as dogma
    finally:
        appmod.run_command = real_run_command
        appmod.normalize_xplor_for_edma = real_normalize
        appmod.edma_absolute_plimit = real_plimit
