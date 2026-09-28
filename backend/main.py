from fastapi import FastAPI, HTTPException

from backend.inci_lookup import inci_to_smiles
from backend.structure_summary import structure_summary

app = FastAPI()


@app.get("/summary")
def get_summary(inci_name: str):
    smiles = inci_to_smiles(inci_name)
    if smiles is None:
        raise HTTPException(status_code=404, detail="Ingredient not found")
    return structure_summary(smiles)
