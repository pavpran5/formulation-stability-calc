# Formulation Stability Calculator

Computes HLB (hydrophilic-lipophilic balance) for cosmetic emulsifiers from their chemical structure, and blends several ingredients into one HLB. FastAPI backend (RDKit, SQLite cache, PubChem lookups) plus a React page. The project may be delivered to a client, so licensing of data sources matters. The owner is learning Python and React, so keep changes small and explain them in plain language.

## Layout
- `backend/` is the MVP:
  - `main.py`: the only endpoint, `GET /summary`
  - `inci_lookup.py`: INCI name to SMILES (SQLite cache first, then PubChem), `inci_split`, `blend_ratio`
  - `structure_summary.py`, `hlb.py` (Griffin and Davies), `classifier.py`, `descriptors.py`
  - `davies_test_groups.json`: the functional-group table
  - `populate_cache.py`, `setup_db.py`
- `backend/v2/` is a parked oil-compatibility score. Do not edit it.
- `frontend/` is Vite + React. `src/App.jsx` is the calculator page. `src/MoleculeScene.jsx` is a parked 3D scene. Do not edit it.
- `tests/` holds the pytest suite. `LIMITATIONS.md` lists known gaps. Do not fix them unless asked.

## Commands
Run everything from the project root, with `source venv/bin/activate` first.
- Tests: `python3 -m pytest` (currently 21 pass)
- Backend: `uvicorn backend.main:app --reload`
- Frontend: `cd frontend && npm run dev`, then open http://localhost:5173. Use `localhost`, not `127.0.0.1`, because CORS allows only that origin.
- Fill the cache: `python3 -m backend.populate_cache` (long-running, reads `backend/local_cache.csv`)
- Create the database once: `python3 backend/setup_db.py`

## How it works (not obvious from the code)
- `classifier.py` routes by formal charge: charged goes to Davies, neutral goes to Griffin.
- `inci_split(inci_name, ratios)` splits the label on " (and) ", splits each SMILES on ".", drops single-atom pieces such as [Na+], summarizes each molecule, and returns `{"components", "blended_hlb", "missing"}`. `blended_hlb` is None if any ingredient is unresolved or has no ratio.
- Several molecules inside one ingredient get an equal split. Ingredients are then blended by mole fraction.
- Summary keys have trailing colons, for example `"Molecular Weight:"` and `"HLB Score:"`.
- The lipophilic-tail SMARTS pattern lives in two places: `lipoW` in `descriptors.py` and `ch2_ch3_tail` in `davies_test_groups.json`. Change both together.
- Cache table: `compounds(inci_name, smiles, source, date_added)`. A failed lookup is stored with smiles `"NOT_FOUND"`.

## Rules
- Make the smallest change that does the task. No unrelated refactors, renames or reformatting. Ask first if a task touches more than 3 files or needs a new dependency.
- Run `python3 -m pytest` before saying a task is done, and show the result. New behavior gets a test.
- Tests never call PubChem or any live API, and never touch `backend/compounds.db`. Use a fake lookup, as `tests/test_inci_lookup.py` does.
- Never delete, overwrite or migrate `backend/compounds.db` or `backend/local_cache.csv`. They are gitignored and cost hours of API calls to rebuild. Back up before any schema change.
- Every cached structure keeps a `source` tag (`pubchem`, `manual`, and so on). A new data source gets its own tag so its rows can be removed for licensing reasons. CAS Common Chemistry data is CC BY-NC (non-commercial), so ask before storing any of it. Failed lookups are stored with source `NA` and smiles `NOT_FOUND`. They are not a data source, so ignore them in any licensing cleanup.
- Respect PubChem's request limits. The 0.25s throttle is in `populate_cache.py`, which stops after `TEST_LIMIT = 10000` new names per run. API errors are caught in `pubchem_lookup` in `inci_lookup.py`. Keep both.
- Do not run `git commit` or `git push`. List the files changed and suggest a commit message.
- Never commit `.db` files, the CosIng CSV, or `node_modules`.

## Gotchas
- Always use `venv`, never `.venv`. Never copy or move a venv. Recreate it with `python3 -m venv venv && pip install -r requirements.txt`.
- File paths in the code are relative to the project root, so run everything from there.
- Stale import errors after moving files: `find backend tests -name "__pycache__" -type d -exec rm -rf {} +`

## When you finish a task, report
1. The files you changed and why, in plain language.
2. The test output.
3. Anything you guessed or did not verify.
