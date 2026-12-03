# import sqlite mod
import sqlite3

# setup connection
conn = sqlite3.connect("backend/compounds.db")

# setup SQL cursor
cursor = conn.cursor()

# create SQLite tables (IF NOT EXISTS: never replaces a table that is already there)
# name_key is the normalized name (backend/names.py); inci_name is the display name
cursor.execute("""
CREATE TABLE IF NOT EXISTS compounds (
    name_key TEXT PRIMARY KEY,
    inci_name TEXT NOT NULL,
    smiles TEXT NOT NULL,
    source TEXT NOT NULL,
    date_added TEXT
)
""")
# typed names that PubChem did not know, so the same typo is not looked up twice
cursor.execute("""
CREATE TABLE IF NOT EXISTS lookup_misses (
    name_key TEXT PRIMARY KEY,
    typed_text TEXT NOT NULL,
    first_seen TEXT,
    count INTEGER NOT NULL DEFAULT 1
)
""")
conn.commit()