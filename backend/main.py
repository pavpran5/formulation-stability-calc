# import Fast API
from fastapi import FastAPI
app = FastAPI() 

# import pipeline from backend
from backend.pipeline import pipeline

@app.get("/score")
def get_score(smiles: str, oil: str):
    result = pipeline(smiles, oil)
    return {"score": result}