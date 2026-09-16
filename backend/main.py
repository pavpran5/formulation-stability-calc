# import Fast API
from fastapi import FastAPI
app = FastAPI() 

# import pipeline from backend
from backend.pipeline import pipeline

# import classifier for smiles input
from backend.classifier import smiles_input

#import hlb equations
from backend.hlb import davies_hlb , griffin_hlb

# import structure summary
from backend.structure_summary import structure_summary

# output for hlb gap score
@app.get("/score")
def get_score(smiles: str, oil: str):
    result = pipeline(smiles, oil)
    return {"score": result}

# output for individual hlb scores
@app.get("/hlb")
def get_hlb(smiles: str):
    route = smiles_input(smiles)
    if route == "griffin":
        return {"hlb": griffin_hlb(smiles)}
    else:
        return {"hlb": davies_hlb(smiles)}

# output for structure summary
@app.get("/summary")
def get_summary(smiles: str):
    summary = structure_summary(smiles)
    return summary