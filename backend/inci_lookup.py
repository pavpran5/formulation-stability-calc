import sqlite3
from datetime import date

import pubchempy as pcp
from rdkit import Chem
from rdkit.Chem.rdMolDescriptors import CalcMolFormula

from backend.cas import normalize_cas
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
# name_key: given for CAS misses ("cas:..."); otherwise the normalized name
def record_miss(inci_name, name_key=None):
    if name_key is None:
        name_key = normalize_name(inci_name)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO lookup_misses (name_key, typed_text, first_seen) VALUES (?, ?, ?) "
        "ON CONFLICT(name_key) DO UPDATE SET count = count + 1",
        (name_key, inci_name, str(date.today())),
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


# the name_key for a CAS number; the "cas:" prefix keeps it apart from INCI names
def cas_key(cas):
    return "cas:" + normalize_cas(cas)


# ask PubChem for a CAS number. Accept the answer only if it has a SMILES AND
# PubChem lists this exact CAS among the compound's synonyms (a name match alone
# is not enough). A hit is saved with source 'pubchem_cas'; a miss goes to
# lookup_misses. A network error is neither: nothing is saved, None is returned.
def pubchem_cas_lookup(cas):
    cas = normalize_cas(cas)
    try:
        found = pcp.get_compounds(cas, 'name')
        compound = found[0] if len(found) > 0 else None
        smiles = (compound.smiles or "").strip() if compound is not None else ""
        # synonyms is a second PubChem request, so only ask when there is a SMILES
        synonyms = (compound.synonyms or []) if smiles else []
    except Exception:
        return None

    if smiles == "" or cas not in synonyms:
        record_miss(cas, name_key=cas_key(cas))
        return None

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "INSERT OR IGNORE INTO compounds (name_key, inci_name, smiles, source, date_added, cas, cid, inchikey) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (cas_key(cas), cas, smiles, "pubchem_cas", str(date.today()), cas, compound.cid, compound.inchikey),
    )
    conn.commit()
    return smiles


# CAS number -> SMILES: cache (by the cas column) first, then known misses, then PubChem
def cas_to_smiles(cas):
    cas = normalize_cas(cas)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    # NA rows hold NOT_FOUND, not a structure, so they never count as a hit
    cursor.execute("SELECT DISTINCT smiles FROM compounds WHERE cas = ? AND source != 'NA'", (cas,))
    found = [row[0] for row in cursor.fetchall()]
    if len(found) == 1:
        return found[0]
    if len(found) > 1:
        # rows disagree about this CAS: never pick one, and do not ask PubChem
        return None
    if known_miss(cas_key(cas)):
        return None
    return pubchem_cas_lookup(cas)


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


# one ingredient: look up its structure, summarize every molecule in it, and
# collapse them (equal shares) into one HLB and one molecular weight.
# returns (summaries, collapsed); collapsed is None if nothing resolved
def summarize_ingredient(entry):
    if entry.type == "inci":
        smiles = inci_to_smiles(entry.value)
    else:
        smiles = cas_to_smiles(entry.value)

    # keep only real molecules, dropping lone ions like [Na+]
    molecules = []
    if smiles is not None:
        for piece in smiles.split("."):
            piece_mol = Chem.MolFromSmiles(piece)
            if piece_mol is not None and piece_mol.GetNumHeavyAtoms() > 1:
                molecules.append(piece)

    if len(molecules) == 0:
        return [{"name": entry.value, "status": "not found"}], None

    # one component per molecule, sharing the ingredient equally
    summaries = []
    components = []
    for fragment in molecules:
        summary = structure_summary(fragment)
        summary["source_ingredient"] = entry.value
        summary["Formula:"] = CalcMolFormula(Chem.MolFromSmiles(fragment))
        summaries.append(summary)
        components.append({
            "hlb": summary["HLB Score:"],
            "molecular weight": summary["Molecular Weight:"],
            "ratio": 100 / len(molecules)
        })
    return summaries, blend_ratio(components)


# summarize every ingredient (validated schemas.Ingredient objects) and blend
# them by their blend weights. blended_hlb is None if anything is unresolved
# or (with two or more ingredients) has no blend; the rest is still returned
def blend_entries(entries):
    summaries = []
    ingredients = []
    ingredient_components = []
    missing = []
    missing_blend = []

    for entry in entries:
        # a lone ingredient with no blend counts as 100
        blend = entry.blend
        if blend is None and len(entries) == 1:
            blend = 100

        entry_summaries, collapsed = summarize_ingredient(entry)
        summaries.extend(entry_summaries)

        if collapsed is None:
            missing.append(entry.value)
        if blend is None:
            missing_blend.append(entry.value)
        if collapsed is not None and blend is not None:
            ingredient_components.append({
                "hlb": collapsed["hlb"],
                "molecular weight": collapsed["molecular weight"],
                "ratio": blend
            })

        ingredients.append({
            "value": entry.value,
            "type": entry.type,
            "status": "not_found" if collapsed is None else "resolved",
            "hlb": None if collapsed is None else round(collapsed["hlb"], 1),
            "molecular_weight": None if collapsed is None else round(collapsed["molecular weight"], 3),
            "blend": blend,
        })

    blended_hlb = None
    if len(missing) == 0 and len(missing_blend) == 0:
        blended_hlb = round(blend_ratio(ingredient_components)["hlb"], 1)

    return {
        "components": summaries,
        "ingredients": ingredients,
        "blended_hlb": blended_hlb,
        "missing": missing,
        "missing_blend": missing_blend,
    }