import pytest

from backend import inci_lookup
from backend.inci_lookup import blend_ratio, inci_split

# fake lookup table, so these tests never touch the cache or PubChem
SMILES = {
    "cetearyl alcohol": "CCCCCCCCCCCCCCCCCCO.CCCCCCCCCCCCCCCCO",
    "sodium lauryl sulfate": "CCCCCCCCCCCCOS(=O)(=O)[O-].[Na+]",
}


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(inci_lookup, "inci_to_smiles", lambda name: SMILES.get(name.lower()))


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


# inci_split: splitting, filtering, blending
def test_single_ingredient_with_two_molecules():
    result = inci_split("Cetearyl Alcohol", {})
    assert len(result['components']) == 2
    assert result['blended_hlb'] == 1.4
    assert result['missing'] == []


def test_counterion_is_dropped():
    result = inci_split("sodium lauryl sulfate", {})
    assert len(result['components']) == 1
    assert result['components'][0]['source_ingredient'] == "sodium lauryl sulfate"
    assert result['components'][0]['Molecular Weight:'] == 265.395


def test_two_ingredient_blend():
    result = inci_split(
        "Cetearyl Alcohol (and) sodium lauryl sulfate",
        {"Cetearyl Alcohol": 70, "sodium lauryl sulfate": 30},
    )
    assert result['blended_hlb'] == 12.6
    assert result['missing'] == []


def test_unresolved_ingredient_blocks_the_blend():
    result = inci_split(
        "Cetearyl Alcohol (and) mystery ingredient",
        {"Cetearyl Alcohol": 80, "mystery ingredient": 20},
    )
    assert result['blended_hlb'] is None
    assert result['missing'] == ["mystery ingredient"]
    assert {'name': 'mystery ingredient', 'status': 'not found'} in result['components']


def test_ingredient_without_a_ratio_blocks_the_blend():
    result = inci_split(
        "Cetearyl Alcohol (and) sodium lauryl sulfate",
        {"Cetearyl Alcohol": 100},
    )
    assert result['blended_hlb'] is None
    assert result['missing'] == ["sodium lauryl sulfate"]