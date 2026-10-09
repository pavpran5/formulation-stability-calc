from rdkit import Chem
from rdkit.Chem import Descriptors, GetPeriodicTable

pt = GetPeriodicTable()


# total molecular weight of the molecule
def molW(smiles_str):
    mol = Chem.MolFromSmiles(smiles_str)
    if mol is None:
        return "Unknown"
    weight = Descriptors.MolWt(mol)
    return weight


# molecular weight of the lipophilic tail (CH2/CH3 carbons, plus their hydrogens)
def lipoW(smiles_str):
    mol = Chem.MolFromSmiles(smiles_str)
    if mol is None:
        return "Unknown"
    backbone_totalW = 0
    matches = mol.GetSubstructMatches(Chem.MolFromSmarts("[CH2,CH3;!$([CH2,CH3][OX2;$([OX2]([#6])[#6])])]"))
    for group in matches:
        for index in group:
            atom = mol.GetAtomWithIdx(index)
            atom_mass = atom.GetMass()
            h_mass = atom.GetTotalNumHs() * pt.GetAtomicWeight(1)
            backbone_totalW += atom_mass + h_mass
    return backbone_totalW

         
   