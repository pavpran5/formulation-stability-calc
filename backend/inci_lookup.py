import sqlite3
from datetime import date

from rdkit import Chem
import pubchempy as pcp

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


# split a multi-part INCI name on "(and)" and summarize every structure in it
def inci_split(inci_name, ratios):
    fragments = []

    ratios_lower = {}
    for name, percent in ratios.items():
        ratios_lower[name.lower()] = percent

    split = inci_name.split(' (and) ')
    for inci in split:
        smiles = inci_to_smiles(inci)
        if smiles is None:
            fragments.append({"name": inci, "status": "not found"})
        else:
            # keep only real molecules, dropping lone ions like [Na+]
            molecules = []
            for piece in smiles.split("."):
                piece_mol = Chem.MolFromSmiles(piece)
                if piece_mol is not None and piece_mol.GetNumHeavyAtoms() > 1:
                    molecules.append(piece)

            for fragment in molecules:
                summary = structure_summary(fragment)
                summary["source_ingredient"] = inci
                fragments.append(summary)
    return fragments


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

    effective_mw = total_ratio / total_moles

    return {"hlb": blended_hlb, "molecular weight": effective_mw}



