# import sqlite mod
import sqlite3


# create SQLite tables (IF NOT EXISTS: never replaces a table that is already there)
# a function, so tests can build a temporary database with exactly this schema
def create_tables(db_path="backend/compounds.db"):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # name_key is the normalized name (backend/names.py); inci_name is the display name
    # cas, cid and inchikey are internal lookup keys (nullable; see backend/migrate_cas.py)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS compounds (
        name_key TEXT PRIMARY KEY,
        inci_name TEXT NOT NULL,
        smiles TEXT NOT NULL,
        source TEXT NOT NULL,
        date_added TEXT,
        cas TEXT,
        cid INTEGER,
        inchikey TEXT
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
    # an older database may not have the cas column yet: migrate_cas.py adds it and the index
    columns = [row[1] for row in cursor.execute("PRAGMA table_info(compounds)")]
    if "cas" in columns:
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_compounds_cas ON compounds(cas)")
    conn.commit()
    conn.close()


if __name__ == "__main__":
    create_tables()
