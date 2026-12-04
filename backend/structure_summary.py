from rdkit import Chem

from backend.classifier import smiles_input
from backend.descriptors import molW, pt
from backend.hlb import davies_fxgroup, davies_hlb, griffin_hlb, griffin_hydrophilic_mass

# an ether oxygen that is not part of an ester
TRUE_ETHER = Chem.MolFromSmarts("[OX2;!$([OX2][CX3]=[OX1])]([#6])[#6]")


def structure_summary(smiles_str):
    mol = Chem.MolFromSmiles(smiles_str)
    if mol is None:
        return "Unknown"

    weight = molW(smiles_str)

    # functional groups present, and the combined weight of their atoms
    present_groups = []
    group_weight = 0
    for group_name, group_info in davies_fxgroup.items():
        if group_name == "ch2_ch3_tail":
            continue
        matches = mol.GetSubstructMatches(Chem.MolFromSmarts(group_info['smarts']))
        if len(matches) > 0:
            present_groups.append({"name": group_name, "display_name": group_info['display_name']})
            for group in matches:
                for index in group:
                    atom = mol.GetAtomWithIdx(index)
                    atom_mass = atom.GetMass()
                    h_mass = atom.GetTotalNumHs() * pt.GetAtomicWeight(1)
                    group_weight += atom_mass + h_mass

    # fatty-acid esters and ethoxylates: show the hydrophilic part Griffin's rule used,
    # so the group weight matches the HLB (% Polar Mass / 5 = HLB for these molecules)
    hydrophilic_mass, rule = griffin_hydrophilic_mass(smiles_str)
    if rule == "ester":
        # the ester oxygen is not an ether; keep "ether" only if a real one is present
        if not mol.HasSubstructMatch(TRUE_ETHER):
            present_groups = [g for g in present_groups if g["name"] != "ether"]
        present_groups.append({"name": "fatty_acid_ester", "display_name": "R-COO-R'"})
        group_weight = hydrophilic_mass
    elif rule == "ethoxylate":
        present_groups = [{"name": "oxyethylene", "display_name": "-(OCH2CH2)n-"}]
        group_weight = hydrophilic_mass

    polar_mass = (group_weight / weight) * 100

    if smiles_input(smiles_str) == "davies":
        hlb = davies_hlb(smiles_str)
    else:
        hlb = griffin_hlb(smiles_str)

    return {
        "Molecular Weight:": round(weight, 3),
        "Functional Groups:": present_groups,
        "Summed Functional Group Weight:": round(group_weight, 3),
        "% Polar Mass:": round(polar_mass, 3),
        "HLB Score:": round(hlb, 1),
    }