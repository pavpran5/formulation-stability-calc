# Formulation Stability Calculator

Computes HLB (hydrophilic-lipophilic balance) for cosmetic emulsifiers from their chemical structure, and blends several ingredients into one HLB. FastAPI backend (RDKit, SQLite cache, PubChem lookups) plus a React page. The project may be delivered to a client, so licensing of data sources matters. The owner is learning Python and React, so keep changes small and explain them in plain language.

## Layout
- `backend/` is the MVP:
  - `main.py`: the only endpoint, `POST /summary` (JSON list of ingredients; `GET` is gone)
  - `schemas.py`: Pydantic request models; every input rule lives here and fails as a 422
  - `cas.py`: CAS format and check-digit validation only (no database, no network)
  - `inci_lookup.py`: INCI name to SMILES and `cas_to_smiles` (SQLite cache first, then PubChem), `blend_entries`, `blend_ratio`
  - `structure_summary.py`, `hlb.py` (Griffin and Davies), `classifier.py`, `descriptors.py`
  - `davies_test_groups.json`: the functional-group table
  - `names.py`: `normalize_name` (the cache key) and `clean_name` (display name)
  - `populate_cache.py`, `setup_db.py`, `migrate_name_key.py` (one-time migration, already applied)
  - `migrate_cas.py`: adds `cas`, `cid`, `inchikey` and fills `cas` from the CosIng CSV. `python3 -m backend.migrate_cas` is a dry run; `--apply` backs up first. CAS lookups need it applied.
- `backend/v2/` is a parked oil-compatibility score. Do not edit it.
- `frontend/` is Vite + React. `src/App.jsx` is the calculator page; it calls `POST /summary` with a JSON list of ingredients. `src/MoleculeScene.jsx` is a parked 3D scene. Do not edit it.
- `tests/` holds the pytest suite. `LIMITATIONS.md` lists known gaps. Do not fix them unless asked.

## Commands
Run everything from the project root, with `source venv/bin/activate` first.
- Tests: `python3 -m pytest` (currently 120 pass)
- Backend: `uvicorn backend.main:app --reload`
- Frontend: `cd frontend && npm run dev`, then open http://localhost:5173. Use `localhost`, not `127.0.0.1`, because CORS allows only that origin.
- Fill the cache: `python3 -m backend.populate_cache` (long-running, reads `backend/local_cache.csv`)
- Create the database once (new schema, `IF NOT EXISTS` only): `python3 backend/setup_db.py`

## How it works (not obvious from the code)
- `classifier.py` routes by formal charge: charged goes to Davies, neutral goes to Griffin.
- `blend_entries(entries)` takes the validated ingredients. For each, `summarize_ingredient` splits the SMILES on ".", drops single-atom pieces such as [Na+], and summarizes each molecule. It returns `{"components", "ingredients", "blended_hlb", "missing", "missing_blend"}`. `missing` is unresolved ingredients; `missing_blend` is ingredients with no blend (only when there are two or more; a lone ingredient counts as 100). `blended_hlb` is None if either list is non-empty; per-ingredient results are still returned.
- Several molecules inside one ingredient get an equal split. Ingredients are then blended by mole fraction.
- Summary keys have trailing colons, for example `"Molecular Weight:"` and `"HLB Score:"`.
- The lipophilic-tail SMARTS pattern lives in two places: `lipoW` in `descriptors.py` and `ch2_ch3_tail` in `davies_test_groups.json`. Change both together.
- Cache tables: `compounds(name_key, inci_name, smiles, source, date_added, cas, cid, inchikey)`, where `name_key = normalize_name(name)` is the primary key, so case and spacing do not matter. `cas`, `cid` and `inchikey` are internal lookup keys (nullable). A row found by CAS has `name_key = "cas:" + CAS` and source `pubchem_cas`; a CAS miss is stored in `lookup_misses` under the same `cas:` key. `lookup_misses(name_key, typed_text, first_seen, count)` holds typed names PubChem did not know. `compounds_old` is the pre-migration table, kept for now.

## Rules
- Make the smallest change that does the task. No unrelated refactors, renames or reformatting. Ask first if a task touches more than 3 files or needs a new dependency.
- Run `python3 -m pytest` before saying a task is done, and show the result. New behavior gets a test.
- Tests never call PubChem or any live API, and never touch `backend/compounds.db`. Use a fake lookup, as `tests/test_inci_lookup.py` does, or a `tmp_path` database with `inci_lookup.DB_PATH` patched and a fake PubChem, as `tests/test_cache.py` does.
- Never delete, overwrite or migrate `backend/compounds.db` or `backend/local_cache.csv` unless asked. They are gitignored and cost hours of API calls to rebuild. Back up before any schema change, as `migrate_name_key.py --apply` does.
- Every cached structure keeps a `source` tag (`pubchem`, `manual`, and so on). A new data source gets its own tag so its rows can be removed for licensing reasons. CAS Common Chemistry data is CC BY-NC (non-commercial), so ask before storing any of it. `populate_cache.py` (CosIng names) stores failed lookups in `compounds` with source `NA` and smiles `NOT_FOUND`; a typed name that fails goes to `lookup_misses` instead. Neither is a data source, so ignore them in any licensing cleanup.
- Respect PubChem's request limits. The 0.25s throttle is in `populate_cache.py`, which stops after `TEST_LIMIT = 10000` new names per run. API errors are caught in `pubchem_lookup` in `inci_lookup.py`. Keep both.
- Do not run `git commit` or `git push`. List the files changed and suggest a commit message.
- Never commit `.db` files, the CosIng CSV, or `node_modules`.

## Gotchas
- Always use `venv`, never `.venv`. Never copy or move a venv. Recreate it with `python3 -m venv venv && pip install -r requirements.txt`.
- File paths in the code are relative to the project root, so run everything from there.
- Scripts that import from `backend` must run as modules: `python3 -m backend.populate_cache`, `python3 -m backend.migrate_name_key`.
- Stale import errors after moving files: `find backend tests -name "__pycache__" -type d -exec rm -rf {} +`

## When you finish a task, report
1. The files you changed and why, in plain language.
2. The test output.
3. Anything you guessed or did not verify.
