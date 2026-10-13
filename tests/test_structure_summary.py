from backend.structure_summary import structure_summary

def test_cetyl_alcohol():
    result = structure_summary('CCCCCCCCCCCCCCCCO')
    assert result['Molecular Weight:'] == 242.447
    assert result['Functional Groups:'] == [{'name': 'free_hydroxyl', 'display_name': '-OH'}]
    assert result['Summed Functional Group Weight:'] == 17.007
    assert result['% Polar Mass:'] == 7.015
    assert result['HLB Score:'] == 1.4

def test_lauric_acid():
    result = structure_summary('CCCCCCCCCCCC(=O)O')
    assert result['Molecular Weight:'] == 200.322
    assert result['Functional Groups:'] == [{'name': 'carboxylic_acid', 'display_name': '-COOH'}]
    assert result['Summed Functional Group Weight:'] == 45.017
    assert result['% Polar Mass:'] == 22.472
    assert result['HLB Score:'] == 4.5

def test_sls():
    result = structure_summary('CCCCCCCCCCCCOS(=O)(=O)[O-]')
    assert result['Molecular Weight:'] == 265.395
    assert result['Functional Groups:'] == [{'name': 'sulfate', 'display_name': '-SO4²⁻'}]
    assert result['Summed Functional Group Weight:'] == 96.063
    assert result['% Polar Mass:'] == 36.196
    assert result['HLB Score:'] == 40.0