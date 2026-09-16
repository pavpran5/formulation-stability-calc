# import sqlite mod
import sqlite3

# setup connection
conn = sqlite3.connect("backend/compounds.db")

# setup SQL cursor
cursor = conn.cursor()

# create SQLite table
cursor.execute("""
CREATE TABLE IF NOT EXISTS compounds (
    inci_name TEXT PRIMARY KEY,
    smiles TEXT,
    source TEXT,
    date_added TEXT
)
""")
conn.commit()