import re

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from backend.inci_lookup import inci_split

app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins = ["http://localhost:5173"], allow_methods = ["GET"])

@app.get("/summary")
def get_summary(inci_name: str, ratios: str = ""):
    # turn "Cetearyl Alcohol: 70, sodium lauryl sulfate: 30" into a dictionary
    ratios_dict = {}
    for name, percent in re.findall(r"\s*([^:]+?)\s*:\s*(\d+(?:\.\d+)?)\s*%?\s*(?:,|$)", ratios):
        ratios_dict[name] = float(percent)

    if ratios.strip() != "" and len(ratios_dict) == 0:
        raise HTTPException(status_code=400, detail="Ratios should look like: Name: 70, Other Name: 30")

    return inci_split(inci_name, ratios_dict)