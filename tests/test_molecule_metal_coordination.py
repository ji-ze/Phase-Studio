"""Metal-anion coordination bonding in the Complete-molecules view.

Reproduces the live PbSO4 failure (run_0011, cycle 2, 0.25 sigma, sent to
Jana2020): anglesite-type Pb-O contacts measure 2.69-2.88 A, past every
covalent-radius limit (1.15*(1.46+0.66)=2.44 A, hard cap 2.6 A).  The view
left Pb permanently unbonded and silently dropped it from the molecular
content -- the reported "atoms not joined into a molecule".  Metal-anion
pairs now use the crystallographic first-coordination-sphere display cutoff,
the view no longer admits coincident special-position mates, and the final
drawable graph is derived from the placed coordinates.  Presentation-only:
EDMA, metrics, composition, and the Jana handoff never consult these limits.
"""
import gemmi
import numpy as np
import pytest

from phase_studio.autosolve_window import (
    BOND_TOLERANCE,
    MAX_BOND_LENGTH_ANGSTROM,
    AtomSite,
    bond_graph_problems,
    build_complete_molecule_view,
    periodic_connectivity_unwrap,
    _pair_bond_limits,
)

# Anglesite-like cell and the exact EDMA-predicted sites of the live run.
CELL = gemmi.UnitCell(8.48270, 5.40020, 6.96210, 90.0, 90.0, 90.0)
SG = gemmi.SpaceGroup("Pnma")
PBSO4_SITES = [
    AtomSite("Pb1", "Pb", np.array([0.314179, 0.252344, 0.163808]), 1.0),
    AtomSite("S1", "S", np.array([0.064436, 0.748769, 0.181072]), 1.0),
    AtomSite("O1", "O", np.array([0.420902, 0.736573, 0.389024]), 1.0),
    AtomSite("O2", "O", np.array([0.915944, 0.042013, 0.695479]), 1.0),
]


def test_metal_anion_pairs_get_the_coordination_cutoff():
    limit = _pair_bond_limits(
        "Pb", np.array([0.66]), np.array([False]), np.array([True]),
        BOND_TOLERANCE, MAX_BOND_LENGTH_ANGSTROM,
    )
    assert float(limit[0]) >= 2.88  # every Pb-O contact of the live structure


def test_non_metal_pairs_keep_the_covalent_rule():
    limit = _pair_bond_limits(
        "S", np.array([0.66]), np.array([False]), np.array([True]),
        BOND_TOLERANCE, MAX_BOND_LENGTH_ANGSTROM,
    )
    assert float(limit[0]) == pytest.approx(1.15 * (1.05 + 0.66), rel=1e-3)


def test_bond_graph_gate_accepts_coordination_bonds_with_elements():
    # A 2.8 A Pb-O pair: over the covalent cap, inside the cutoff.
    coords = np.array([[0.0, 0.0, 0.0], [2.8, 0.0, 0.0]])
    bonds = [(0, 1)]
    assert bond_graph_problems(2, coords, bonds) != []  # without elements
    assert bond_graph_problems(2, coords, bonds, elements=["Pb", "O"]) == []
    # ...but a 3.0 A S-O pair is still rejected.
    assert bond_graph_problems(2, coords, [(0, 1)], elements=["S", "O"]) != []


def test_pbso4_view_joins_the_framework():
    view = build_complete_molecule_view(PBSO4_SITES, CELL, SG)
    assert view.bonds, "the PbSO4 framework must be drawn bonded"
    pb_o = [
        (i, j) for i, j in view.bonds
        if {view.atoms[i].element, view.atoms[j].element} == {"Pb", "O"}
    ]
    s_o = [
        (i, j) for i, j in view.bonds
        if {view.atoms[i].element, view.atoms[j].element} == {"S", "O"}
    ]
    assert pb_o, "Pb must bond through its O coordination sphere"
    assert s_o, "SO4 tetrahedra must stay bonded"
    for i, j in view.bonds:
        distance = float(np.linalg.norm(view.coords[j] - view.coords[i]))
        assert 1.0 < distance <= 3.2
    # No coincident special-position mates may be drawn.
    rounded = {tuple(np.round(c, 2)) for c in view.coords}
    assert len(rounded) == len(view.atoms)
    assert bond_graph_problems(
        len(view.atoms), view.coords, view.bonds,
        elements=[a.element for a in view.atoms],
    ) == []


def test_pbso4_periodic_unwrap_bonds_lead():
    _atoms, _coords, bonds, _extended = periodic_connectivity_unwrap(PBSO4_SITES, CELL)
    assert bonds, "the asymmetric-unit graph itself must be connected"
