"""EDMA composition scale semantics (user verification request 2026-12-18).

Two composition consumers with two DIFFERENT scientific semantics:

1. ``integerize_composition_for_edma`` -- the EDMA ``composition`` keyword
   input.  EDMA's manual defines it as "number of atoms in unit cell" and
   the Superflip manual adds the counts must "always correspond to the full
   unit cell and not to the asymmetric unit".  Fractional per-cell counts
   (partial occupancy x multiplicity, e.g. ``Pr6.8``) are therefore
   physical quantities and are rounded, never LCM-rescaled: the earlier LCM
   approach multiplied the whole typing budget by the denominators' LCM
   (measured on the PrSrMnO repro map: ``Pr8.4`` -> ``Pr42`` typed 11
   all-heavy sites incl. false maxima, identical to a deliberate 5x budget
   inflation, while correct per-cell counts typed the model's true sites).

2. ``parse_composition_counts`` -- the ratio-driven fallback for EDMA peak
   element assignment.  Only stoichiometric RATIOS matter there, so the
   smallest exact integer rescale (LCM) is correct and must be preserved.

User's specific check: the 10/81 case (``Mn0.1234567890123``) must NOT
become ``Mn10``.  Under per-cell rounding it rounds to zero and is dropped
with a note, because 0.12 atoms per cell is below EDMA's typing resolution;
it never inflates the budget 81x.
"""
from fractions import Fraction
from pathlib import Path
from tempfile import mkdtemp

import pytest

from phase_studio.app import (
    edma_composition_intel,
    integerize_composition_for_edma,
    parse_composition_counts,
    run_edma_on_xplor,
)


@pytest.mark.parametrize(
    "raw,expected_text",
    [
        ("", ""),
        ("Zn8 I8 C8 H8 N8", "Zn8 I8 C8 H8 N8"),
        ("Ag 196 S 108", "Ag196 S108"),
        # A bare element carries no count: unknown, never fabricated as 1.
        ("Zn", ""),
        # Fractional per-cell contents: physical rounding, never LCM.
        ("Pr8.4 Sr8.4 Mn4.2 O24.2", "Pr8 Sr8 Mn4 O24"),
        ("Pr6.8", "Pr7"),
        ("Pb4 S4 O16", "Pb4 S4 O16"),
        # Halves round away from zero, so mixed-occupancy halves survive.
        ("Mn1 O3 Pr0.5 Sr0.5", "Mn1 O3 Pr1 Sr1"),
    ],
)
def test_integerize_rounds_per_cell_counts(raw, expected_text):
    text, notes = integerize_composition_for_edma(raw)
    assert text == expected_text


def test_integerize_never_fabricates_bare_element_sets():
    """run_0005 (Addendum 3.16.15): an element set without counts must not
    become I1 Br1 Zn1 N1 C1 -- that fabricated stoichiometry limited EDMA
    to exactly one site per element (5 sites, one atom of each element)."""
    text, notes = integerize_composition_for_edma("I Br Zn N C")
    assert text == ""
    assert notes and "counts not provided" in notes[0]
    assert "I, Br, Zn, N, C" in notes[0]
    assert any("unconstrained" in note for note in notes)


def test_edma_composition_intel_exposes_bare_element_pool():
    """The writer needs the element pool for EDMA's compulsory composition
    keyword (m40 export) without the fabricated counts."""
    text, bare, notes = edma_composition_intel("I Br Zn N C")
    assert text == ""
    assert bare == "I Br Zn N C"
    assert notes and "counts not provided" in notes[0]
    # A formula with explicit counts (the real 1549066 audit composition)
    # keeps its semantics: the trailing bare S defaults to 1, loudly.
    text, bare, notes = edma_composition_intel("C15 H21 N3 O2 S")
    assert text == "C15 H21 N3 O2 S1"
    assert bare == ""
    assert notes and "defaulted to 1" in notes[0]


def test_edma_writer_bare_element_set_routes():
    """Addendum 3.16.15 §3: with a bare element set the EDMA input gets the
    element pool (m40 path -- native EDMA requires composition for the Jana
    export and accepts an element list without counts) but never a
    fabricated count, and 'numberofatoms composition' stays out."""
    import phase_studio.app as appmod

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
        from phase_studio.app import ReferenceContext
        import gemmi

        ref_ctx = ReferenceContext(
            cif_path=Path("ref.cif"), work_ref_cif=Path("ref_work.cif"),
            cell=gemmi.UnitCell(10, 10, 10, 90, 90, 90),
            spacegroup=gemmi.SpaceGroup("P 1"), spacegroup_hm="P 1",
            composition="I Br Zn N C", atoms=[],
        )
        tmp = Path(mkdtemp())
        xplor = tmp / "cycle.xplor"
        xplor.write_text("map", encoding="utf-8")
        for write_m40, expect_composition in ((True, "composition I Br Zn N C"), (False, None)):
            out_dir = tmp / f"edma_{write_m40}"
            try:
                run_edma_on_xplor(
                    xplor_map=xplor, out_dir=out_dir, prefix="cyc001",
                    ref_ctx=ref_ctx, plimit_sigma=3.0, merge_distance_a=0.5,
                    edma_exe="EDMA.exe", log=lambda _m: None, write_m40=write_m40,
                )
            except _Stop:
                pass
            inp = (out_dir / "cyc001_edma.inp").read_text(encoding="utf-8")
            if expect_composition:
                assert f"{expect_composition}\n" in inp
            else:
                assert "composition" not in inp
            assert "numberofatoms" not in inp  # never capped at 1 per element
            assert "m40forjana" in inp if write_m40 else True
    finally:
        appmod.run_command = real_run_command
        appmod.normalize_xplor_for_edma = real_normalize
        appmod.edma_absolute_plimit = real_plimit


def test_integerize_reports_rounding_deltas():
    text, notes = integerize_composition_for_edma("Pr8.4 Sr8.4 Mn4.2 O24.2")
    assert text == "Pr8 Sr8 Mn4 O24"
    assert notes and "rounded" in notes[0]
    assert "Pr 8.4->8" in notes[0]


def test_integerize_never_inflates_budget():
    """The 10/81 case from the user: no LCM multiplication, no Mn10."""
    text, notes = integerize_composition_for_edma("Mn0.1234567890123")
    assert text == ""
    assert any("dropped" in note for note in notes)
    assert all("Mn10" not in note for note in notes)


def test_integerize_flags_sub_cell_composition():
    """Per-formula/per-ASU text under-budgets EDMA and must be flagged."""
    text, notes = integerize_composition_for_edma("Mn0.125 O0.375 Pr0.0625 Sr0.0625")
    # Rounds to zero per cell -> dropped, not clamped to one atom per element.
    assert text == ""
    assert any("dropped" in note for note in notes)
    assert any("per-formula-unit or per-asymmetric-unit" in note for note in notes)


def test_integerize_drops_but_keeps_remaining_elements():
    text, notes = integerize_composition_for_edma("Pb4 S4 O16 Cl0.2")
    assert text == "Pb4 S4 O16"
    assert any("Cl (0.2)" in note and "dropped" in note for note in notes)


def test_integerize_rejects_non_composition_text():
    with pytest.raises(ValueError):
        integerize_composition_for_edma("PbSO4 junk token")


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("Zn8 I8 C8 H8 N8", [("Zn", 8), ("I", 8), ("C", 8), ("H", 8), ("N", 8)]),
        ("Ag 196 S 108", [("Ag", 196), ("S", 108)]),
        ("Zn", [("Zn", 1)]),
        # Ratio fallback: LCM rescale keeps stoichiometric ratios exact.
        ("Mn0.125 O0.375 Pr0.0625 Sr0.0625", [("Mn", 2), ("O", 6), ("Pr", 1), ("Sr", 1)]),
        ("Mn1 O3 Pr0.5 Sr0.5", [("Mn", 2), ("O", 6), ("Pr", 1), ("Sr", 1)]),
        ("", []),
    ],
)
def test_parse_composition_counts_exact_ratios(raw, expected):
    assert parse_composition_counts(raw) == expected


def test_ratios_survive_lcm_exactly():
    counts = dict(parse_composition_counts("Mn0.125 O0.375 Pr0.0625 Sr0.0625"))
    assert Fraction(counts["O"], counts["Mn"]) == Fraction(3, 1)
    assert Fraction(counts["Pr"], counts["Mn"]) == Fraction(1, 2)
