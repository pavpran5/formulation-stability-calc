# import Fast API
from fastapi import FastAPI, HTTPException
app = FastAPI() 

# import pipeline from backend
from backend.pipeline import pipeline

# import classifier for smiles input
from backend.classifier import smiles_input

#import hlb equations
from backend.hlb import davies_hlb , griffin_hlb

# import structure summary
from backend.structure_summary import structure_summary

# import INCI to Smiles lookup and conversion
from backend.inci_lookup import inci_to_smiles

# output for hlb gap score
@app.get("/score")
def get_score(surfactant_name: str, oil: str):
    smiles = inci_to_smiles(surfactant_name)
    if smiles is None:
            raise HTTPException(status_code=404, detail= "Ingredient not found")
    return {"score": pipeline(smiles, oil)}

# output for individual hlb scores
@app.get("/hlb")
def get_hlb(inci_name: str):
    smiles = inci_to_smiles(inci_name)
    if smiles is None:
        raise HTTPException(status_code=404, detail= "Ingredient not found")
    route = smiles_input(smiles)
    if route == "griffin":
        return {"hlb": griffin_hlb(smiles)}
    else:
        return {"hlb": davies_hlb(smiles)}
    
# output for structure summary
@app.get("/summary")
def get_summary(inci_name: str):
    smiles = inci_to_smiles(inci_name)
    if smiles is None:
            raise HTTPException(status_code=404, detail= "Ingredient not found")
    return structure_summary(smiles)