# import total molecular weight and lipophilic weight functions from descriptors.py
from backend.descriptors import molW , lipoW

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

