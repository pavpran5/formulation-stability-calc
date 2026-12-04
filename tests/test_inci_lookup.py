import pytest

from backend import inci_lookup
from backend.inci_lookup import blend_entries, blend_ratio
from backend.schemas import Ingredient

# fake lookup table, so these tests never touch the cache or PubChem
SMILES = {
    "cetearyl alcohol": "CCCCCCCCCCCCCCCCCCO.CCCCCCCCCCCCCCCCO",
    "sodium lauryl sulfate": "CCCCCCCCCCCCOS(=O)(=O)[O-].[Na+]",
}
# fake CAS lookup: glycerin's CAS resolves, every other CAS is unknown
CAS_SMILES = {"56-81-5": "OCC(O)CO"}


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(inci_lookup, "inci_to_smiles", lambda name: SMILES.get(name.lower()))
    monkeypatch.setattr(inci_lookup, "cas_to_smiles", lambda cas: CAS_SMILES.get(cas))


# a validated ingredient, as the endpoint would pass it
def ing(value, blend=None, type="inci"):
    return Ingredient(type=type, value=value, blend=blend)


# blend_ratio: the math, on its own
def test_blend_ratio_is_weighted_by_moles():
    result = blend_ratio([
        {'hlb': 4, 'molecular weight': 100, 'ratio': 50},
        {'hlb': 16, 'molecular weight': 200, 'ratio': 50},
    ])
    assert round(result['hlb'], 1) == 8.0
    assert round(result['molecular weight'], 1) == 133.3


def test_blend_ratio_equal_weights_gives_plain_average():
    result = blend_ratio([
        {'hlb': 4, 'molecular weight': 100, 'ratio': 50},
        {'hlb': 16, 'molecular weight': 100, 'ratio': 50},
    ])
    assert round(result['hlb'], 1) == 10.0
    assert round(result['molecular weight'], 1) == 100.0


def test_blend_ratio_single_component_returns_itself():
    result = blend_ratio([{'hlb': 7.5, 'molecular weight': 250, 'ratio': 100}])
    assert round(result['hlb'], 1) == 7.5
    assert round(result['molecular weight'], 1) == 250.0


# blend_entries: filtering, collapsing, blending
def test_single_ingredient_with_two_molecules():
    result = blend_entries([ing("Cetearyl Alcohol")])
    assert len(result['components']) == 2
    assert result['blended_hlb'] == 1.4
    assert result['missing'] == []


# stearyl alcohol CH3(CH2)17OH = C18H38O (H: 3 + 34 + 1); cetyl alcohol CH3(CH2)15OH = C16H34O (H: 3 + 30 + 1)
def test_each_molecule_carries_its_formula():
    result = blend_entries([ing("Cetearyl Alcohol")])
    assert [c['Formula:'] for c in result['components']] == ["C18H38O", "C16H34O"]
    # the counterion is dropped, so only the organic ion's formula is shown
    sls = blend_entries([ing("sodium lauryl sulfate")])
    assert [c['Formula:'] for c in sls['components']] == ["C12H25O4S-"]


def test_counterion_is_dropped():
    result = blend_entries([ing("sodium lauryl sulfate")])
    assert len(result['components']) == 1
    assert result['components'][0]['source_ingredient'] == "sodium lauryl sulfate"
    assert result['components'][0]['Molecular Weight:'] == 265.395


def test_two_ingredient_blend():
    result = blend_entries([ing("Cetearyl Alcohol", 70), ing("sodium lauryl sulfate", 30)])
    assert result['blended_hlb'] == 12.6
    assert result['missing'] == []


def test_unresolved_ingredient_blocks_the_blend():
    result = blend_entries([ing("Cetearyl Alcohol", 80), ing("mystery ingredient", 20)])
    assert result['blended_hlb'] is None
    assert result['missing'] == ["mystery ingredient"]
    assert {'name': 'mystery ingredient', 'status': 'not found'} in result['components']


def test_ingredient_without_a_blend_blocks_the_blend():
    result = blend_entries([ing("Cetearyl Alcohol", 100), ing("sodium lauryl sulfate")])
    assert result['blended_hlb'] is None
    assert result['missing_blend'] == ["sodium lauryl sulfate"]
    assert result['missing'] == []


# new behavior: per-ingredient results and missing_blend
def test_single_ingredient_without_a_blend_counts_as_100():
    result = blend_entries([ing("Cetearyl Alcohol")])
    [only] = result['ingredients']
    assert only['blend'] == 100
    assert only['status'] == "resolved"
    assert only['hlb'] == result['blended_hlb'] == 1.4
    assert result['missing_blend'] == []


def test_two_resolved_no_blends():
    result = blend_entries([ing("Cetearyl Alcohol"), ing("sodium lauryl sulfate")])
    assert [i['hlb'] for i in result['ingredients']] == [1.4, 40.0]
    assert [i['blend'] for i in result['ingredients']] == [None, None]
    assert result['missing_blend'] == ["Cetearyl Alcohol", "sodium lauryl sulfate"]
    assert result['missing'] == []
    assert result['blended_hlb'] is None


def test_two_resolved_one_blend():
    result = blend_entries([ing("Cetearyl Alcohol", 70), ing("sodium lauryl sulfate")])
    assert [i['hlb'] for i in result['ingredients']] == [1.4, 40.0]
    assert result['missing_blend'] == ["sodium lauryl sulfate"]
    assert result['blended_hlb'] is None


def test_two_resolved_both_blends():
    result = blend_entries([ing("Cetearyl Alcohol", 70), ing("sodium lauryl sulfate", 30)])
    assert isinstance(result['blended_hlb'], float)
    assert result['missing_blend'] == []
    assert [i['blend'] for i in result['ingredients']] == [70, 30]


def test_unresolved_plus_resolved_still_reports_the_resolved_hlb():
    result = blend_entries([ing("mystery ingredient", 20), ing("Cetearyl Alcohol", 80)])
    unresolved, resolved = result['ingredients']
    assert unresolved == {"value": "mystery ingredient", "type": "inci", "status": "not_found",
                          "hlb": None, "molecular_weight": None, "blend": 20}
    assert resolved['status'] == "resolved"
    assert resolved['hlb'] == 1.4
    assert resolved['molecular_weight'] is not None
    assert result['missing'] == ["mystery ingredient"]
    assert result['blended_hlb'] is None


def test_unknown_cas_entry_is_not_found():
    result = blend_entries([ing("64-17-5", type="cas")])
    assert result['missing'] == ["64-17-5"]
    assert result['blended_hlb'] is None
    assert result['ingredients'][0]['status'] == "not_found"
    assert result['ingredients'][0]['type'] == "cas"


def test_mixed_inci_and_cas_where_the_cas_is_missing():
    result = blend_entries([ing("Cetearyl Alcohol", 70), ing("7732-18-5", 30, type="cas")])
    assert result['missing'] == ["7732-18-5"]
    assert result['missing_blend'] == []
    assert result['ingredients'][0]['hlb'] == 1.4
    assert result['blended_hlb'] is None


def test_cas_entry_resolves_through_the_cas_lookup():
    result = blend_entries([ing("56-81-5", type="cas")])
    assert result['missing'] == []
    assert result['ingredients'][0]['status'] == "resolved"
    assert result['components'][0]['source_ingredient'] == "56-81-5"
    assert result['blended_hlb'] == result['ingredients'][0]['hlb']
