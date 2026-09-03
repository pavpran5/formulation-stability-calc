# import Chem package and mods
from rdkit import Chem
from rdkit.Chem import Descriptors
from rdkit.Chem import GetPeriodicTable

pt = GetPeriodicTable()
# calculate total molecular weight of input molecule
def molW(smiles_str):
   mol = Chem.MolFromSmiles(smiles_str)
   if mol is None:
      return "Unknown"
   weight = Descriptors.MolWt(mol)
   return weight

# calculate lipophilic tail molecular weight of input molecule
def lipoW(smiles_str):
    mol = Chem.MolFromSmiles(smiles_str)
    if mol is None:
        return "Unknown"
    
    backbone_totalW = 0
    matches = mol.GetSubstructMatches(Chem.MolFromSmarts("[CH2,CH3]"))
    for group in matches:
        for index in group:
            atom = mol.GetAtomWithIdx(index)
            atom_mass = atom.GetMass()
            h_mass = atom.GetTotalNumHs() * pt.GetAtomicWeight(1)
            backbone_totalW += atom_mass + h_mass
    return backbone_totalW

         
   