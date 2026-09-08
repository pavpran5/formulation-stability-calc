# import smiles input to initiate classification
from backend.classifier import smiles_input

# test smiles input classification
def test_smiles_input_griffin():
    assert smiles_input('CCO') == 'griffin'

def test_smiles_input_davies():
    assert smiles_input('CC(=O)[O-]') == 'davies'

def test_smiles_input_invalid():
    assert smiles_input('xijdfo') == 'Unknown'