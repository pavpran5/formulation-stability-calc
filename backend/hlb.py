import json

from rdkit import Chem

from backend.classifier import smiles_input
from backend.descriptors import fatty_acid_masses, lipoW, molW, oxyethylene_mass

davies_fxgroup = json.load(open("backend/davies_test_groups.json"))


# Griffin method: HLB = 20 * Mh / M
# Mh = mass of the hydrophilic part, M = mass of the whole molecule
def griffin_method(hydrophilic_mass, total_mass):
    if hydrophilic_mass == 0 or total_mass == 0:
        raise ValueError("Mass input must be greater than 0")
    HLB = 20 * (hydrophilic_mass / total_mass)
    return HLB


# the hydrophilic mass Griffin's method uses, and which rule gave it (Griffin 1954):
#   "ester"       fatty-acid esters: whole molecule minus the free fatty acids,
#                 so 20 * Mh / M = 20 * (1 - acids / M)
#   "ethoxylate"  fatty-alcohol ethoxylates: the oxyethylene units, so 20 * Mh / M = E / 5
#   "tail"        everything else: whole molecule minus the CH2/CH3 tail (as before)
# The ester rule wins when both match (polysorbates). Both apply to neutral molecules only.
def griffin_hydrophilic_mass(smiles_str):
    total_mass = molW(smiles_str)
    if smiles_input(smiles_str) == "griffin":
        acids = fatty_acid_masses(smiles_str)
        if len(acids) > 0:
            return total_mass - sum(acids), "ester"
        units = oxyethylene_mass(smiles_str)
        if units > 0:
            return units, "ethoxylate"
    return total_mass - lipoW(smiles_str), "tail"


def griffin_hlb(smiles_str):
    total_mass = molW(smiles_str)
    hydrophilic_mass, _ = griffin_hydrophilic_mass(smiles_str)
    return griffin_method(hydrophilic_mass, total_mass)


# Davies method: HLB = 7 + sum(hydrophilic group numbers) - sum(lipophilic group numbers)
def davies_method(hydrophilic_num, lipophilic_num):
    HLB = 7 + sum(hydrophilic_num) - sum(lipophilic_num)
    return HLB


def davies_hlb(smiles_str):
    mol = Chem.MolFromSmiles(smiles_str)
    if mol is None:
        return "Unknown"
    hydrophilic = []
    lipophilic = []
    for group_name, group_info in davies_fxgroup.items():
        matches = mol.GetSubstructMatches(Chem.MolFromSmarts(group_info['smarts']))
        count = len(matches)
        if group_info['type'] == 'hydrophilic':
            hydrophilic += [group_info['value']] * count
        else:
            lipophilic += [group_info['value']] * count
    return davies_method(hydrophilic, lipophilic)