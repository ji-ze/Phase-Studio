"""EDMA CIF preview must mirror the exact Jana m40 model (2.0.8 parity fix).

Real-run evidence (Zn example, Pnma, run_0001/cycle_002): EDMA's m40forjana
output -- the model actually handed to Jana2020 -- contains the strong
13.93 e/A^3 maximum typed as N1 and excludes a 0.28 e/A^3 noise maximum,
while the CIF preview (and the composition caption built from it) did the
opposite: it merged the split strong peak away and presented the 0.28
noise maximum as atom "C3".  The CIF preview, caption, viewer model and
next-round seeds must describe the same model Jana receives, so for Jana
runs the CIF is now built directly from EDMA's composition-constrained m40
selection.  Standalone runs (no Jana m40 requested) keep the documented
symmetry-merged maxima behaviour.
"""
from pathlib import Path

import gemmi
import numpy as np
import pytest

from phase_studio import app as application


REAL_RUN_DIR = Path(
    r"C:\Users\GolemDev\Documents\SharpED_SQUEEZE_Audit\phase_studio_test"
    r"\jana_test_install\jobs\w1_Zn\phase_studio_full_run_Zn_Superflip\run_0001"
    r"\cycle_002\edma_deblurred"
)

# Exact EDMA m40forjana layout, including the fixed-width column collision
# where a negative coordinate eats the separating space ("0.599661-0.001919").
M40_TEXT = (
    "2 0 0 0\n"
    " 1.000000 0.000000 0.000000 0.000000 0.000000 0.000000\n"
    " 0.000000\n"
    " 0.000000 0.000000 0.000000 0.000000 0.000000 0.000000\n"
    " 0.000000 0.000000 0.000000 0.000000 0.000000 0.000000\n"
    "Cl1       2  1     1.000000 0.599661-0.001919 0.208743\n"
    "  17.2832   1.1375\n"
    "N1        4  1     0.875000 0.598648 0.982286 0.210262\n"
    "  13.9299   0.6196\n"
)


def test_parse_edma_jana_m40_sites_reads_label_element_xyz_density(tmp_path):
    m40 = tmp_path / "model.m40"
    m40.write_text(M40_TEXT, encoding="utf-8")
    atoms = application.parse_edma_jana_m40_sites(m40)
    assert [a.label for a in atoms] == ["Cl1", "N1"]
    assert [a.element for a in atoms] == ["Cl", "N"]
    assert np.allclose(atoms[0].frac, (0.599661, -0.001919, 0.208743))
    assert np.allclose(atoms[1].frac, (0.598648, 0.982286, 0.210262))
    assert atoms[0].density == pytest.approx(17.2832)
    assert atoms[1].density == pytest.approx(13.9299)
    # SOF column (site multiplicity / Nsym) is preserved as occupancy data.
    assert atoms[0].occupancy == pytest.approx(1.0)
    assert atoms[1].occupancy == pytest.approx(0.875)
    assert all(a.uiso_angstrom2 is None for a in atoms)


def test_parse_edma_jana_m40_sites_rejects_truncated_file(tmp_path):
    m40 = tmp_path / "model.m40"
    # Declares three sites but only two rows exist.
    m40.write_text(M40_TEXT.replace("2 0 0 0", "3 0 0 0", 1), encoding="utf-8")
    with pytest.raises(RuntimeError, match="declares 3 sites"):
        application.parse_edma_jana_m40_sites(m40)


def test_parse_edma_jana_m40_sites_reads_all_rows_when_header_underdeclares(tmp_path):
    """Addendum 3.16.15 (run_0005): with a bare element set EDMA writes the
    m40 header atom count from its composition interpretation (1) while the
    body carries every typed maximum (measured: header 1, 52 rows).  The
    parser must publish ALL typed rows, not truncate to the header."""
    m40 = tmp_path / "model.m40"
    m40.write_text(M40_TEXT.replace("2 0 0 0", "1 0 0 0", 1), encoding="utf-8")
    atoms = application.parse_edma_jana_m40_sites(m40)
    assert [a.label for a in atoms] == ["Cl1", "N1"]


def test_normalize_edma_m40_header_corrects_underdeclared_count(tmp_path):
    """The Jana interchange must be self-consistent: when EDMA typed more
    rows than the header declares (bare element set), the header count is
    corrected to the row count and the site rows stay byte-for-byte."""
    m40 = tmp_path / "model.m40"
    m40.write_text(M40_TEXT.replace("2 0 0 0", "1 0 0 0", 1), encoding="utf-8")
    logged = []
    application.normalize_edma_m40_header(m40, logged.append)
    lines = m40.read_text(encoding="utf-8").splitlines()
    assert lines[0].split()[0] == "2"
    assert lines[5:] == M40_TEXT.splitlines()[5:]
    assert any("m40 header corrected" in msg for msg in logged)


def test_normalize_edma_m40_header_leaves_consistent_file_alone(tmp_path):
    m40 = tmp_path / "model.m40"
    m40.write_text(M40_TEXT, encoding="utf-8")
    logged = []
    application.normalize_edma_m40_header(m40, logged.append)
    assert m40.read_text(encoding="utf-8") == M40_TEXT
    assert not logged


def test_parse_edma_jana_m40_sites_rejects_non_element_label(tmp_path):
    m40 = tmp_path / "model.m40"
    m40.write_text(M40_TEXT.replace("N1        4", "Q1        4", 1), encoding="utf-8")
    with pytest.raises(RuntimeError, match="does not name an element"):
        application.parse_edma_jana_m40_sites(m40)


def _reference_context():
    source = Path(__file__).parent / "data" / "placeholder.cif"
    return application.ReferenceContext(
        source, source,
        gemmi.UnitCell(10, 11, 12, 90, 90, 90),
        gemmi.SpaceGroup("P 1"), "P 1", "Cl1 N1 C1", [],
    )


def test_edma_site_selection_uses_m40_model_when_present(tmp_path):
    m40 = tmp_path / "model.m40"
    m40.write_text(M40_TEXT, encoding="utf-8")
    # .coo maxima: the two m40 sites plus one noise maximum EDMA refused to
    # type (it is not part of the model handed to Jana).
    coo_frac = np.asarray([
        (0.599661, -0.001919, 0.208743),
        (0.598648, 0.982286, 0.210262),
        (0.804708, 0.737500, 0.936632),
    ])
    coo_dens = np.asarray([17.2832, 13.9299, 0.2811])
    messages: list = []
    atoms, source = application.edma_site_selection(
        coo_frac, coo_dens, m40, _reference_context(), 0.75, messages.append,
    )
    assert source == "jana_m40_parity"
    assert [a.label for a in atoms] == ["Cl1", "N1"]
    assert not any(np.allclose(a.frac, (0.804708, 0.737500, 0.936632)) for a in atoms)
    assert any("m40" in m for m in messages)


def test_edma_site_selection_falls_back_without_m40():
    # Well-separated maxima: the documented standalone behaviour keeps every
    # maximum above plimit (the split-pair merge is exercised separately).
    coo_frac = np.asarray([
        (0.10, 0.10, 0.10),
        (0.50, 0.50, 0.50),
        (0.80, 0.20, 0.90),
    ])
    coo_dens = np.asarray([17.2832, 13.9299, 0.2811])
    messages: list = []
    atoms, source = application.edma_site_selection(
        coo_frac, coo_dens, None, _reference_context(), 0.75, messages.append,
    )
    assert source == "symmetry_merged_peaks"
    assert len(atoms) == 3  # P 1: every separated maximum stays a site


def test_edma_site_selection_falls_back_on_invalid_m40(tmp_path):
    m40 = tmp_path / "model.m40"
    m40.write_text("garbage\n", encoding="utf-8")
    coo_frac = np.asarray([(0.1, 0.2, 0.3), (0.4, 0.5, 0.6)])
    coo_dens = np.asarray([5.0, 1.0])
    messages: list = []
    atoms, source = application.edma_site_selection(
        coo_frac, coo_dens, m40, _reference_context(), 0.75, messages.append,
    )
    assert source == "symmetry_merged_peaks"
    assert len(atoms) == 2
    assert any("falling back" in m for m in messages)


def test_run_edma_writes_cif_matching_m40_model(tmp_path, monkeypatch):
    source = tmp_path / "density.xplor"
    source.write_text("fixture", encoding="utf-8")
    peak_m40 = (
        "2 0 0 0\n"
        "C1 1 1 1.000000 0.100000 0.200000 0.300000\n"
        "   1.4668   0.1692\n"
        "O1 2 1 1.000000 0.400000 0.500000 0.600000\n"
        "   0.0100   0.0533\n"
    ).encode()

    def edma_command(command, *, cwd, log_path, **kwargs):
        prefix = Path(command[1]).stem
        (cwd / (prefix + ".coo")).write_text(
            "# x y z x_coc y_coc z_coc charge density vol.\n"
            "0.1 0.2 0.3 0.1 0.2 0.3 0.16921 1.4668 6.8225\n"
            "0.4 0.5 0.6 0.4 0.5 0.6 0.0533 0.0100 2.0\n"
            "0.8 0.7 0.9 0.8 0.7 0.9 0.0010 0.0100 1.0\n", encoding="utf-8")
        (cwd / (prefix + ".m40")).write_bytes(peak_m40)
        log_path.write_text("EDMA completed", encoding="utf-8")

    monkeypatch.setattr(application, "run_command", edma_command)
    monkeypatch.setattr(application, "normalize_xplor_for_edma", lambda *args: None)
    monkeypatch.setattr(application, "edma_absolute_plimit", lambda *args: (0.5, 1.0))
    context = application.ReferenceContext(
        source, source, gemmi.UnitCell(10, 11, 12, 90, 90, 90),
        gemmi.SpaceGroup("P 1"), "P 1", "C1 O1", [])
    messages: list = []
    cif = application.run_edma_on_xplor(
        source, tmp_path / "output", "candidate", context,
        .5, .75, "mock-edma", messages.append, structure_format="pdb",
    )
    assert cif.with_suffix(".m40").read_bytes() == peak_m40
    atoms = application.parse_cif_atoms(cif)
    # The CIF must carry EDMA's m40 typing: the dense maximum is C1 per the
    # m40 handed to Jana, not the composition-rank O the old path invented.
    assert next(a.element for a in atoms if np.allclose(a.frac, (.1, .2, .3))) == "C"
    assert next(a.label for a in atoms if np.allclose(a.frac, (.1, .2, .3))) == "C1"
    # The noise maximum EDMA did not type must not appear as a CIF site.
    assert not any(np.allclose(a.frac, (.8, .7, .9)) for a in atoms)
    assert len(atoms) == 2 and all(a.uiso_angstrom2 is None for a in atoms)
    assert "_atom_site_U_iso_or_equiv" not in cif.read_text()
    counts = __import__("json").loads(
        cif.with_name(cif.stem + "_site_counts.json").read_text(encoding="utf-8"))
    assert counts["cif_sites"] == 2
    assert counts["jana_m40_sites"] == 2
    assert counts["cif_selection"] == "jana_m40_parity"
    assert counts["raw_edma_sites"] == 3


@pytest.mark.skipif(not (REAL_RUN_DIR / "cycle_002_deblurred_edma.m40").is_file(),
                    reason="real Zn run artifacts are not available on this host")
def test_real_cycle_002_artifacts_select_exactly_the_jana_model():
    m40 = REAL_RUN_DIR / "cycle_002_deblurred_edma.m40"
    coo = REAL_RUN_DIR / "cycle_002_deblurred_edma.coo"
    ref_ctx = application.ReferenceContext(
        coo, coo, gemmi.UnitCell(12.9154, 19.257, 6.1867, 90, 90, 90),
        gemmi.SpaceGroup("Pnma"), "Pnma", "Zn4 Cl24 C16 N16 H80", [],
    )
    frac, dens = application.parse_edma_coo(coo)
    assert len(frac) == 12  # raw EDMA maxima, including the noise peak
    messages: list = []
    atoms, source = application.edma_site_selection(
        frac, dens, m40, ref_ctx, 0.75, messages.append,
    )
    assert source == "jana_m40_parity"
    assert len(atoms) == 10
    elements: dict = {}
    for a in atoms:
        elements[a.element] = elements.get(a.element, 0) + 1
    # The exact model Jana2020 received: Zn1 Cl4 N3 C2.
    assert elements == {"Zn": 1, "Cl": 4, "N": 3, "C": 2}
    # The 13.93 e/A^3 maximum EDMA typed as N1 is retained...
    n1 = next(a for a in atoms if a.label == "N1")
    assert np.allclose(n1.frac, (0.598648, 0.982286, 0.210262))
    assert n1.density == pytest.approx(13.9299, abs=1e-3)
    # ...and the 0.28 e/A^3 noise maximum is not presented as a site.
    assert not any(np.allclose(a.frac, (0.804708, 0.737500, 0.936632)) for a in atoms)
    zn1 = next(a for a in atoms if a.label == "Zn1")
    assert np.allclose(zn1.frac, (0.796361, 0.750702, 0.123009))
    assert zn1.density == pytest.approx(18.3715, abs=1e-3)
