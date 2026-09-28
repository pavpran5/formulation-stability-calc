# import functions from classifier, score, and hlb
from backend.classifier import smiles_input
from backend.hlb import davies_hlb , griffin_hlb
from backend.v2.score import score
import json

# import oil hlb data
oil_hlb = json.load(open("backend/v2/oil_hlb.json"))

# pipeline from smiles input to final score
def pipeline(smiles_str , oil_str):
    oil_str = oil_str.lower()
    oil_required_hlb = oil_hlb[oil_str]['required_hlb']
    route = smiles_input(smiles_str)
    if route == "griffin":
        surfactant_hlb = griffin_hlb(smiles_str)
    else:
        surfactant_hlb = davies_hlb(smiles_str)
    return score(oil_required_hlb, surfactant_hlb)
    

        