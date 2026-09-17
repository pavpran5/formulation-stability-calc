# import SQLite mod
import sqlite3

# import PubChemPy for secondary search after local cache check
import pubchempy as pcp

# import date and time mod
from datetime import date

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
    compound = pcp.get_compounds(inci_name, 'name')
    if len(compound) == 0:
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
    return smiles