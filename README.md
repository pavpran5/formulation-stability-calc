# formulation stability calculation
Given an INCI name of a compound used in cosmetics formulation, this program dervies the SMILES string, identify SMARTS substructures (primarily functional groups) to provide the user with:
    - Functional Groups
    - Molecular Weight
    - ∑ Weight of Functional Groups
    - % Polar Mass
    - HLB score
    
HLB (Hydrophilic - Lipophilic Balance) is a measure of any emulsifer's preference to an oil or water emulsion. Furthermore, it helps describe the suitability of the emulsifier/surfactant for a given emulsion.

# Running locally

Developed on Python 3.14. Run every command below from the project root.

1. Clone the repo: `git clone https://github.com/pavpran5/formulation-stability-calc.git`
2. Go into it: `cd formulation-stability-calc`
3. Create a virtual environment: `python3 -m venv venv`
4. Activate it: `source venv/bin/activate` (Mac/Linux) or `venv\Scripts\activate` (Windows)
5. Install dependencies: `pip install -r requirements.txt`
6. Create the local lookup database (one time): `python3 backend/setup_db.py`
7. Start the server: `uvicorn backend.main:app --reload`
8. Open http://127.0.0.1:8000/docs in your browser
9. Expand `/summary`, click **Try it out**, fill in the two boxes, and click **Execute**

## Using `/summary`

- **inci_name:** one ingredient, or several joined with ` (and) `
- **ratios:** leave empty for a single ingredient. For a blend, give each ingredient's percentage as `Name: percent`, separated by commas. The names must match the ones in `inci_name`.

Example blend:

- inci_name: `Cetearyl Alcohol (and) sodium lauryl sulfate`
- ratios: `Cetearyl Alcohol: 70, sodium lauryl sulfate: 30`

The response has a summary for each structure, one `blended_hlb` (about 12.6 for this example), and a `missing` list. If any ingredient can't be resolved or has no ratio, `blended_hlb` is `null` and `missing` says which one.

## Notes

- Ingredient names are looked up on PubChem the first time and saved locally, so an internet connection is needed and first lookups are slower. The local database isn't in the repo, so everyone starts with an empty one.
- On a Mac with a python.org install of Python, a certificate error on the first lookup is fixed by running `Install Certificates.command` from the `Applications/Python 3.14` folder.
- Run the tests with `python3 -m pytest`.
- Known gaps are listed in `LIMITATIONS.md`.
