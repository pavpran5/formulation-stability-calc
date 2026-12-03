import sqlite3
from datetime import date

import pubchempy as pcp
from rdkit import Chem

from backend.names import clean_name, normalize_name
from backend.structure_summary import structure_summary

# the cache file; tests point this at a temporary database instead
DB_PATH = "backend/compounds.db"

# look up an INCI name in the local cache
def cache_lookup(inci_name):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT smiles FROM compounds WHERE name_key = ?", (normalize_name(inci_name),))
    result = cursor.fetchone()
    if result is None:
        return None
    return result[0]


# store a lookup result (a real SMILES, or "NOT_FOUND") in the local cache
# OR IGNORE: if the name is already there, keep the existing row
def save_to_cache(inci_name, smiles, source):
    if smiles is None or smiles.strip() == "":
        raise ValueError(f"no SMILES to save for {inci_name!r}")
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT OR IGNORE INTO compounds (name_key, inci_name, smiles, source, date_added) VALUES (?, ?, ?, ?, ?)",
        (normalize_name(inci_name), clean_name(inci_name), smiles, source, str(date.today())),
    )
    conn.commit()


# remember a typed name that PubChem did not know (count goes up on repeats)
def record_miss(inci_name):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO lookup_misses (name_key, typed_text, first_seen) VALUES (?, ?, ?) "
        "ON CONFLICT(name_key) DO UPDATE SET count = count + 1",
        (normalize_name(inci_name), inci_name, str(date.today())),
    )
    conn.commit()


# True if this typed name already missed before; also counts the repeat
def known_miss(inci_name):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("UPDATE lookup_misses SET count = count + 1 WHERE name_key = ?", (normalize_name(inci_name),))
    conn.commit()
    return cursor.rowcount > 0


# ask PubChem and remember the answer
# record_not_found=True (populate_cache, real CosIng names): a miss is stored in compounds as NOT_FOUND
# record_not_found=False (typed names): a miss goes to lookup_misses, so typos stay out of compounds
def pubchem_lookup(inci_name, record_not_found=False):
    try:
        compound = pcp.get_compounds(inci_name, 'name')
    except Exception:
        return None

    # a record with no SMILES is a miss too (compound.smiles can be None)
    if len(compound) == 0 or not (compound[0].smiles or "").strip():
        if record_not_found:
            save_to_cache(inci_name, "NOT_FOUND", "NA")
        else:
            record_miss(inci_name)
        return None

    smiles = compound[0].smiles
    save_to_cache(inci_name, smiles, "pubchem")
    return smiles


# INCI name -> SMILES: cache first, PubChem only for names never tried before
def inci_to_smiles(inci_name):
    smiles = cache_lookup(inci_name)
    if smiles == "NOT_FOUND":
        return None
    if smiles is None:
        if known_miss(inci_name):
            return None
        return pubchem_lookup(inci_name)
    return smiles


# mole-fraction-weighted HLB for a blend; each component has hlb, molecular weight, ratio
def blend_ratio(components):
    total_moles = 0
    total_ratio = 0
    for component in components:
        moles = component['ratio'] / component['molecular weight']
        total_moles += moles
        total_ratio += component['ratio']

    blended_hlb = 0
    for component in components:
        moles = component['ratio'] / component['molecular weight']
        mole_fraction = moles / total_moles
        blended_hlb += mole_fraction * component['hlb']

    # effective molecular weight of the mixture: total mass / total moles
    effective_mw = total_ratio / total_moles

    return {"hlb": blended_hlb, "molecular weight": effective_mw}


# split a multi-part INCI name on "(and)", summarize every structure in it,
# and blend the ingredients using the user's ratios
def inci_split(inci_name, ratios):
    ratios_lower = {}
    for name, percent in ratios.items():
        ratios_lower[name.lower()] = percent

    split = inci_name.split(' (and) ')

    # a single ingredient needs no ratio
    if len(split) == 1 and len(ratios_lower) == 0:
        ratios_lower[split[0].lower()] = 100

    summaries = []
    ingredient_components = []
    missing = []

    for inci in split:
        smiles = inci_to_smiles(inci)

        # keep only real molecules, dropping lone ions like [Na+]
        molecules = []
        if smiles is not None:
            for piece in smiles.split("."):
                piece_mol = Chem.MolFromSmiles(piece)
                if piece_mol is not None and piece_mol.GetNumHeavyAtoms() > 1:
                    molecules.append(piece)

        if len(molecules) == 0:
            summaries.append({"name": inci, "status": "not found"})
            missing.append(inci)
            continue

        # one component per molecule, sharing the ingredient equally
        components = []
        for fragment in molecules:
            summary = structure_summary(fragment)
            summary["source_ingredient"] = inci
            summaries.append(summary)
            components.append({
                "hlb": summary["HLB Score:"],
                "molecular weight": summary["Molecular Weight:"],
                "ratio": 100 / len(molecules)
            })

        if inci.lower() not in ratios_lower:
            missing.append(inci)
            continue

        # collapse the ingredient's molecules into one HLB and one molecular weight
        collapsed = blend_ratio(components)
        ingredient_components.append({
            "hlb": collapsed["hlb"],
            "molecular weight": collapsed["molecular weight"],
            "ratio": ratios_lower[inci.lower()]
        })

    # no blended number if any ingredient is unresolved or has no ratio
    blended_hlb = None
    if len(missing) == 0:
        blended_hlb = round(blend_ratio(ingredient_components)["hlb"], 1)

    return {"components": summaries, "blended_hlb": blended_hlb, "missing": missing}