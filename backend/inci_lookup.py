import sqlite3
from datetime import date

import pubchempy as pcp
from rdkit import Chem

from backend.structure_summary import structure_summary


# look up an INCI name in the local cache
def cache_lookup(inci_name):
    conn = sqlite3.connect("backend/compounds.db")
    cursor = conn.cursor()
    cursor.execute("SELECT smiles FROM compounds WHERE inci_name = ?", (inci_name,))
    result = cursor.fetchone()
    if result is None:
        return None
    return result[0]


# store a lookup result (a real SMILES, or "NOT_FOUND") in the local cache
def save_to_cache(inci_name, smiles, source):
    conn = sqlite3.connect("backend/compounds.db")
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO compounds (inci_name, smiles, source, date_added) VALUES (?, ?, ?, ?)",
        (inci_name, smiles, source, str(date.today())),
    )
    conn.commit()


# ask PubChem, and remember the answer either way
def pubchem_lookup(inci_name):
    try:
        compound = pcp.get_compounds(inci_name, 'name')
    except Exception:
        return None

    if len(compound) == 0:
        save_to_cache(inci_name, "NOT_FOUND", "NA")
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