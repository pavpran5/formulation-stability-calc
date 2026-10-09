from rdkit import Chem


# routes a molecule to the right HLB method: charged -> davies, neutral -> griffin
def smiles_input(smiles_str):
    mol = Chem.MolFromSmiles(smiles_str)
    if mol is None:
        return "Unknown"
    if mol.HasSubstructMatch(Chem.MolFromSmarts("[!+0]")):
        return "davies"
    else:
        return "griffin"