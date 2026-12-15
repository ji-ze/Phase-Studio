"""Existing CIF fidelity and occupied contents, separate from EDMA peaks."""
import gemmi
from phase_studio import app as a


MODEL = '''data_model
_cell_length_a 10
_cell_length_b 11
_cell_length_c 12
_cell_angle_alpha 90
_cell_angle_beta 90
_cell_angle_gamma 90
_space_group_name_H-M_alt 'P -1'
_chemical_formula_sum 'C0.5 H2 O0.5'
_cell_formula_units_Z 2
loop_
_atom_site_label
_atom_site_type_symbol
_atom_site_fract_x
_atom_site_fract_y
_atom_site_fract_z
_atom_site_occupancy
_atom_site_disorder_group
C7A C 1.12345678(2) .2 .3 .25 1
C7B C 1.12345678(2) .2 .3 .25 2
O9 O 0 0 0 1 .
'''


def test_existing_cif_filter_and_reference_preserve_model(tmp_path):
    source = tmp_path / 'source.cif'
    source.write_text(MODEL, encoding='utf8')
    original = source.read_bytes()
    output = tmp_path / 'filtered.cif'
    _, removed, kept = a.write_filtered_cif(source, output, ['C7B'])
    assert (removed, kept) == (1, 2)
    before = gemmi.cif.read_file(str(source)).sole_block()
    after = gemmi.cif.read_file(str(output)).sole_block()
    tags = list(before.find_values('_atom_site_label').get_loop().tags)
    assert [list(row) for row in after.find(tags)] == [list(before.find(tags)[i]) for i in (0, 2)]
    for tag in ('_cell_formula_units_Z', '_chemical_formula_sum', '_space_group_name_H-M_alt'):
        assert before.find_value(tag) == after.find_value(tag)
    metadata = a.read_reference_crystal_metadata(source)
    context = a.reference_context_from_metadata(metadata, source, tmp_path)
    reference = gemmi.cif.read_file(str(context.work_ref_cif)).sole_block()
    assert [list(row) for row in reference.find(tags)] == [list(row) for row in before.find(tags)]
    assert source.read_bytes() == original


def test_occupied_contents_special_positions_and_declared_formula(tmp_path):
    source = tmp_path / 'source.cif'
    source.write_text(MODEL, encoding='utf8')
    atoms = a.parse_cif_atoms(source)
    cell, sg, _ = a.parse_cif_cell_and_sg(source)
    assert a.composition_from_atoms(atoms) == 'C2 O1'  # Site records.
    assert [atom.occupancy for atom in atoms] == [.25, .25, 1]
    assert a.composition_from_full_cell_atoms(atoms, cell, sg) == 'C1 O1'
    # Centering doubles each distinct orbit, including the special site.
    assert a.composition_from_full_cell_atoms(atoms, cell, gemmi.SpaceGroup('C -1')) == 'C2 O2'
    metadata = a.read_reference_crystal_metadata(source)
    assert metadata.project_composition.value == 'C0.5 H2 O0.5'
    assert metadata.project_composition.semantic_type == 'chemical_formula'
    assert metadata.composition == 'C1 O1'  # Non-H cell search contents.
    assert a.structure_formula_from_cif(source) == 'C0.5 H2 O0.5'
    source.write_text(MODEL.replace("_chemical_formula_sum 'C0.5 H2 O0.5'", ''), encoding='utf8')
    assert a.structure_formula_from_cif(source) == ''  # No guessed Z or Z'.
    assert a.read_reference_crystal_metadata(source).project_composition.semantic_type == 'full_cell'
