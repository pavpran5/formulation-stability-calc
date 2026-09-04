# import Chem package from rdkit
from rdkit import Chem

# convert smiles input into a structure and parse for charge
# after parse direct to one of two formulas 

def smiles_input(smiles_str):
    mol = Chem.MolFromSmiles(smiles_str)
    if mol is None:
        return "Unknown"
    if mol.HasSubstructMatch(Chem.MolFromSmarts("[!+0]")):
        return "davies"
    else:
        return "griffin"