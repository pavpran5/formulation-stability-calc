# Griffin (1954) rules for two families of NEUTRAL nonionic surfactants.
# RDKit only: no database, no network.
#
# Atomic weights used in the hand checks (the same ones RDKit uses):
#   C 12.011, H 1.008, O 15.999
#
#   stearic acid       C18H36O2: 18*12.011 + 36*1.008 + 2*15.999 = 216.198 + 36.288 + 31.998 = 284.484
#   sorbitan stearate  C24H46O6: 24*12.011 + 46*1.008 + 6*15.999 = 288.264 + 46.368 + 95.994 = 430.626
#   glyceryl stearate  C21H42O4: 21*12.011 + 42*1.008 + 4*15.999 = 252.231 + 42.336 + 63.996 = 358.563
#   caprylic acid      C8H16O2:   8*12.011 + 16*1.008 + 2*15.999 =  96.088 + 16.128 + 31.998 = 144.214
#   glyceryl caprylate C11H22O4: 11*12.011 + 22*1.008 + 4*15.999 = 132.121 + 22.176 + 63.996 = 218.293
#   steareth-2         C22H46O3: 22*12.011 + 46*1.008 + 3*15.999 = 264.242 + 46.368 + 47.997 = 358.607
#   one oxyethylene unit C2H4O:   2*12.011 +  4*1.008 + 1*15.999 =  24.022 +  4.032 + 15.999 =  44.053

import pytest

from backend.descriptors import lipoW, molW
from backend.hlb import griffin_hlb, griffin_method
from backend.structure_summary import structure_summary

SORBITAN_STEARATE = "CCCCCCCCCCCCCCCCCC(=O)OC[C@H]([C@@H]1[C@@H]([C@H](CO1)O)O)O"
GLYCERYL_STEARATE = "CCCCCCCCCCCCCCCCCC(=O)OCC(O)CO"
GLYCERYL_CAPRYLATE = "CCCCCCCC(=O)OCC(O)CO"
STEARETH_2 = "CCCCCCCCCCCCCCCCCCOCCOCCO"


def names(result):
    return [group["name"] for group in result["Functional Groups:"]]


# --- ester rule: HLB = 20 * (1 - sum(free fatty acid MW) / MW) ---

def test_sorbitan_stearate():
    # 20 * (1 - 284.484 / 430.626) = 20 * 146.142 / 430.626 = 20 * 0.33937 = 6.787 -> 6.8
    result = structure_summary(SORBITAN_STEARATE)
    assert result["HLB Score:"] == 6.8
    # hydrophilic mass = 430.626 - 284.484 = 146.142; 146.142 / 430.626 = 33.937 %
    assert result["Summed Functional Group Weight:"] == pytest.approx(146.142, abs=0.01)
    assert result["% Polar Mass:"] == pytest.approx(33.937, abs=0.01)
    # the ring oxygen is a real ether; the ester oxygen is no longer shown as one
    assert names(result) == ["free_hydroxyl", "ether", "fatty_acid_ester"]


def test_glyceryl_stearate():
    # 20 * (1 - 284.484 / 358.563) = 20 * 74.079 / 358.563 = 20 * 0.20660 = 4.132 -> 4.1
    result = structure_summary(GLYCERYL_STEARATE)
    assert result["HLB Score:"] == 4.1
    assert result["Summed Functional Group Weight:"] == pytest.approx(74.079, abs=0.01)
    # no true ether here: the only "ether" match was the ester oxygen
    assert names(result) == ["free_hydroxyl", "fatty_acid_ester"]


def test_c8_fatty_acid_counts():
    # caprylic acid has 8 carbons (R = 7), so the ester rule applies
    # 20 * (1 - 144.214 / 218.293) = 20 * 74.079 / 218.293 = 20 * 0.33936 = 6.787 -> 6.8
    assert structure_summary(GLYCERYL_CAPRYLATE)["HLB Score:"] == 6.8


def test_unsaturated_fatty_acid_counts():
    # glyceryl oleate: oleic acid C18H34O2 = 216.198 + 34.272 + 31.998 = 282.468
    # molecule C21H40O4 = 252.231 + 40.320 + 63.996 = 356.547
    # 20 * (1 - 282.468 / 356.547) = 20 * 74.079 / 356.547 = 4.155 -> 4.2
    assert structure_summary("CCCCCCCC/C=C\\CCCCCCCC(=O)OCC(O)CO")["HLB Score:"] == 4.2


# --- ethoxylate rule: HLB = E / 5, E = weight % of oxyethylene units (terminal OH not counted) ---

def test_steareth_2():
    # 2 units = 2 * 44.053 = 88.106; E = 88.106 / 358.607 * 100 = 24.569 %; HLB = 24.569 / 5 = 4.914 -> 4.9
    result = structure_summary(STEARETH_2)
    assert result["HLB Score:"] == 4.9
    assert result["Summed Functional Group Weight:"] == pytest.approx(88.106, abs=0.01)
    assert result["% Polar Mass:"] == pytest.approx(24.569, abs=0.01)
    # only the oxyethylene entry: the listed group matches the weight used
    assert names(result) == ["oxyethylene"]


# --- the ester rule is limited to esters of polyols and PEGs ---
# The alcohol side must be only C/H/O, have no plain hydrocarbon chain of 8+ carbons,
# and carry a free -OH or an oxyethylene unit. Otherwise the old tail path is used.
# Old values below were recorded from the committed (HEAD) code before this change.

def test_glyceryl_distearate_keeps_the_ester_rule():
    # the second stearoyl chain is not part of the alcohol side; glycerol still has one -OH
    # C39H76O5: 39*12.011 + 76*1.008 + 5*15.999 = 468.429 + 76.608 + 79.995 = 625.032
    # 20 * (1 - 2 * 284.484 / 625.032) = 20 * 56.064 / 625.032 = 1.794 -> 1.8
    assert structure_summary("CCCCCCCCCCCCCCCCCC(=O)OCC(O)COC(=O)CCCCCCCCCCCCCCCCC")["HLB Score:"] == 1.8


@pytest.mark.parametrize("smiles, old_hlb", [
    # stearyl stearate: a wax ester, the alcohol side is a C18 chain (HEAD: 2.2)
    ("CCCCCCCCCCCCCCCCCCOC(=O)CCCCCCCCCCCCCCCCC", 2.2),
    # DIOCTYLDODECYL STEAROYL GLUTAMATE, SMILES as stored in the cache (HEAD: 3.9)
    ("CCCCCCCCCCCCCCCCCC(=O)OC(=O)CC[C@@H](C(=O)OC(CCCCCCCC)(CCCCCCCC)CCCCCCCCCCC)N", 3.9),
    # CERAMIDE 1, SMILES as stored in the cache (HEAD: 3.9)
    ("CCCCCCCCCCCCCCCCCC(=O)OCCCCCCCCCCCCCCCCCCCCCCCCCCC(=O)N[C@@H](CO)[C@@H]([C@@H](CCCCCCCCCCCCCC)O)O", 3.9),
    # caprylic/capric-style triglyceride: no free -OH and no oxyethylene on glycerol (HEAD value)
    ("CCCCCCCC(=O)OCC(OC(=O)CCCCCCC)COC(=O)CCCCCCC", None),
])
def test_non_polyol_esters_keep_their_old_value(smiles, old_hlb):
    if old_hlb is None:
        # no recorded number for this one: it must simply take the old tail path
        from backend.hlb import griffin_hydrophilic_mass
        assert griffin_hydrophilic_mass(smiles)[1] == "tail"
    else:
        assert structure_summary(smiles)["HLB Score:"] == old_hlb


def test_ethylene_glycol_does_not_crash():
    # HO-CH2-CH2-OH: both oxygens are -OH, so there is no ether and no ethoxylate (HEAD: 11.0)
    assert structure_summary("C(CO)O")["HLB Score:"] == 11.0


def test_ester_wins_when_both_patterns_match():
    # PEG-2 laurate: lauric acid C12H24O2 = 144.132 + 24.192 + 31.998 = 200.322
    # molecule C16H32O4 = 192.176 + 32.256 + 63.996 = 288.428
    # ester rule: 20 * (1 - 200.322 / 288.428) = 20 * 88.106 / 288.428 = 6.109 -> 6.1
    result = structure_summary("CCCCCCCCCCCC(=O)OCCOCCO")
    assert result["HLB Score:"] == 6.1
    assert "fatty_acid_ester" in names(result)


# --- negative controls: values recorded before the change, must not move ---

@pytest.mark.parametrize("smiles, hlb", [
    ("CCCCCCCCCCCCCCCCO", 1.4),                 # cetyl alcohol
    ("CC(=O)OC1=CC=CC=C1C(=O)O", 18.3),         # aspirin: acetyl R is 1 carbon
    ("CCCCCCCCCCCCOS(=O)(=O)[O-]", 40.0),       # sodium lauryl sulfate (ionic, Davies)
    ("C(COCCOCCOCCO)O", 17.1),                  # PEG-4: no fatty chain
    ("CCCCCCC(=O)OCC(O)CO", 10.3),              # C7 acid ester: fatty acid too short
    ("CCCCCCOCCOCCO", 11.0),                    # C6 alcohol ethoxylate: chain too short
    ("CCCCCCCCCCCCOCCOS(=O)(=O)[O-]", 41.3),    # laureth-1 sulfate (ionic, Davies)
    ("CCCCCCCCCCCC(=O)O", 4.5),                 # lauric acid: an acid, not an ester
])
def test_negative_controls_unchanged(smiles, hlb):
    assert structure_summary(smiles)["HLB Score:"] == hlb


def test_negative_control_display_unchanged():
    # aspirin keeps exactly today's display
    result = structure_summary("CC(=O)OC1=CC=CC=C1C(=O)O")
    assert names(result) == ["carboxylic_acid", "ether"]
    assert result["Summed Functional Group Weight:"] == 85.038
    assert result["% Polar Mass:"] == 47.202


def test_rules_never_apply_to_charged_molecules():
    # a stearate ester that also carries a quaternary ammonium: it would match the
    # ester rule if it were neutral. Called directly, griffin_hlb keeps the old formula.
    smiles = "CCCCCCCCCCCCCCCCCC(=O)OCC(O)C[N+](C)(C)C"
    total = molW(smiles)
    assert griffin_hlb(smiles) == pytest.approx(griffin_method(total - lipoW(smiles), total))
