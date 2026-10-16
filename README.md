# Running locally

Install Python 3.14 and Node.js (the current LTS works). Run the commands from the project root unless stated otherwise.

1. Clone the repo: `git clone https://github.com/pavpran5/formulation-stability-calc.git`
2. Access `cd formulation-stability-calc`
3. Create venv: `python3 -m venv venv`
4. Activate:  `source venv/bin/activate` (Mac/Linux) or `venv\Scripts\activate` (Windows)
5. Install backend dependencies: `pip install -r requirements.txt`
6. Create local lookup database: `python3 backend/setup_db.py`
7. Install frontend dependencies: `cd frontend`, then `npm install`, then `cd ..`

## Start it

Requires two terminals 

**Terminal 1, the backend** (from the project root, with the virtual environment active):

`uvicorn backend.main:app --reload`

**Terminal 2, the frontend:**

`cd frontend`, then `npm run dev`

Open **http://localhost:5173/** in your browser

## Using the page

- **INCI name:** one ingredient, or several joined with ` (and) `.
- **Ratios:** leave empty for a single ingredient. For a blend, give each ingredient's percentage as `Name: percent`, separated by commas. The names must match the ones in the INCI name.

Example blend:

- INCI name: `Cetearyl Alcohol (and) sodium lauryl sulfate`
- Ratios: `Cetearyl Alcohol: 70, sodium lauryl sulfate: 30`

The page shows the blended HLB and, for every ingredient, a table with its molecular weight, functional groups, group weight, polar mass and HLB. If an ingredient can't be found or has no ratio, the blended HLB reads "Not available" and the page says which ingredient is the problem.

## Notes

- Ingredient names are looked up on PubChem the first time and then saved locally, so you need an internet connection and first lookups are slower. The local database isn't in the repo, so everyone starts with an empty one.
- On a Mac with a python.org install of Python, a certificate error on the first lookup is fixed by running `Install Certificates.command` from the `Applications/Python 3.14` folder.
- `frontend/src/MoleculeScene.jsx` is the 3D molecule scene. It isn't used by the page yet.
- Run the tests with `python3 -m pytest`.
- Refer to `LIMITATIONS.md` for current gaps.