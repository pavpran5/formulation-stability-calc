# import total molecular weight and lipophilic weight functions from descriptors.py
from backend.descriptors import molW , lipoW

# import davies test functional groups JSON from backend
import json
davies_fxgroup = json.load(open("backend/davies_test_groups.json"))

# import Chem package from rdkit
from rdkit import Chem

# Griffin Method
# HLB = 20 * Mh/MMh
# Mh = hydrophilic portion of molecule 
# M = molecular mass of whole molecule

def griffin_method(hydrophilic_mass , total_mass):
    if hydrophilic_mass == 0 or total_mass == 0:
        raise ValueError("Mass input must be greater than 0")
    HLB = 20 * (hydrophilic_mass / total_mass)
    return HLB

def griffin_hlb(smiles_str):
    total_mass = molW(smiles_str)
    hydrophilic_mass = total_mass - lipoW(smiles_str)
    return griffin_method(hydrophilic_mass , total_mass)

# Davies Method
# HLB = 7 + Σ(hydrophilic group numbers) − Σ(lipophilic group numbers)
# group numbers refer to quantity of func groups

def davies_method(hydrophilic_num , lipophilic_num):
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
    return davies_method(hydrophilic , lipophilic)