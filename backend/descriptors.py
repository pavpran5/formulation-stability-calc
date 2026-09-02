# import Chem package and then descriptors mod
from rdkit import Chem
from rdkit.Chem import Descriptors

def molW(smiles_str):
   mol = Chem.MolFromSmiles(smiles_str)
   if mol is None:
      return "Unknown"
   weight = Descriptors.MolWt(mol)
   return weight


   
   