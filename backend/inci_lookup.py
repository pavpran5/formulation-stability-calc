# import SQLite mod
import sqlite3

# import PubChemPy for secondary search after local cache check
import pubchempy as pcp

# import Chem from rdkit
from rdkit import Chem

# import date and time mod
from datetime import date

# import structure summary
from backend.structure_summary import structure_summary

# import classifier
from backend.classifier import smiles_input

# import hlb compute
from backend.hlb import compute_hlb

# import molecular weight calculation
from backend.hlb import molW

# INCI name lookup and smiles conversion
def inci_lookup(inci_name):
    conn = sqlite3.connect("backend/compounds.db")
    cursor = conn.cursor()
    cursor.execute("SELECT smiles FROM compounds WHERE inci_name = ?", (inci_name,))
    result = cursor.fetchone()

    if result is None:
        return None
    else:
        return result[0]

# secondary Pubchem search
def pubchem_lookup(inci_name):
    try:
        compound = pcp.get_compounds(inci_name, 'name')
    except Exception:
        return None

    if len(compound) == 0:
        conn = sqlite3.connect("backend/compounds.db")
        cursor = conn.cursor()
        today = str(date.today())
        cursor.execute("INSERT INTO compounds (inci_name, smiles, source, date_added) VALUES (?, ?, ?, ?)", (inci_name, "NOT_FOUND", "NA", today))
        conn.commit()
        return None
    else:
        smiles = compound[0].smiles
        conn = sqlite3.connect("backend/compounds.db")
        cursor = conn.cursor()
        today = str(date.today())
        cursor.execute("INSERT INTO compounds (inci_name, smiles, source, date_added) VALUES (?, ?, ?, ?)", (inci_name, smiles, "pubchem", today))
        conn.commit()
        return smiles

# INCI to SMILES Conversion
def inci_to_smiles(inci_name):
    smiles = inci_lookup(inci_name)
    if smiles is None:
        smiles = pubchem_lookup(inci_name)
    elif smiles == "NOT_FOUND":
        return None
    else:
        return smiles
    return smiles

# INCI splitter for multi-compound emulsifiers
def inci_split(inci_name):
    fragments = []
    split = inci_name.split(' (and) ')
    for inci in split:
        smiles = inci_to_smiles(inci)
        if smiles is None:
            fragments.append({"name": inci, "status": "not found"})
        else:
            smiles_fragments = smiles.split(".")
            for fragment in smiles_fragments:
                summary = structure_summary(fragment)
                summary["source_ingredient"] = inci
                fragments.append(summary)
    return fragments

# blend ratio for multi-compound emulsifiers
def blend_ratio(components):
    total_moles = 0
    for component in components:
        moles = component['ratio'] / component['molecular weight']
        total_moles += moles

    blended_hlb = 0
    for component in components:
        moles = component['ratio'] / component['molecular weight']
        mole_fraction = moles / total_moles
        blended_hlb += mole_fraction * component['hlb']

    return blended_hlb

# collapse one INCI name into a single HLB and a single molecular weight,
# so it can be blended with other named ingredients using the user's ratios
def resolve_ingredient(inci_name):
    smiles = inci_to_smiles(inci_name)
    if smiles is None:
        return None

    # keep real molecules only, dropping single-atom pieces like [Na+] or water
    fragments = []
    for fragment in smiles.split("."):
        fragment_mol = Chem.MolFromSmiles(fragment)
        if fragment_mol is not None and fragment_mol.GetNumHeavyAtoms() > 1:
            fragments.append(fragment)

    if len(fragments) == 0:
        return None

    # no real ratio exists inside one named ingredient, so default to an equal split
    share = 100 / len(fragments)

    components = []
    for fragment in fragments:
        components.append({
            "hlb": compute_hlb(fragment),
            "molecular weight": molW(fragment),
            "ratio": share
        })

    blended_hlb = blend_ratio(components)

    # effective molecular weight of the mixture: total mass / total moles
    total_moles = 0
    for component in components:
        total_moles += component['ratio'] / component['molecular weight']
    effective_mw = 100 / total_moles

    return {"hlb": blended_hlb, "molecular weight": effective_mw}
            
                
