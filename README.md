# formulation stability calculation
Given an INCI name of a compound used in cosmetics formulation, this program dervies the SMILES string, identify SMARTS substructures (primarily functional groups) to provide the user with:
    - Functional Groups
    - Molecular Weight
    - ∑ Weight of Functional Groups
    - % Polar Mass
    - HLB score
    
HLB (Hydrophilic - Lipophilic Balance) is a measure of any emulsifer's preference to an oil or water emulsion. Furthermore, it helps describe the suitability of the emulsifier/surfactant for a given emulsion.

# To run locally:
1. Install dependencies: `pip install -r requirements.txt`
2. Start the server: `uvicorn backend.main:app --reload`
3. Open http://127.0.0.1:8000/docs in your browser
4. Input the INCI name of an emulsifier in the `/summary` or `/score` endpoints directly from that page
