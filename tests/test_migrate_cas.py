import csv
import hashlib
import sqlite3

import pytest

from backend import migrate_cas
from backend.migrate_cas import migrate
from backend.setup_db import create_tables

# the compounds table as it is before this migration (after migrate_name_key)
PRE_CAS_SCHEMA = """
CREATE TABLE compounds (
    name_key TEXT PRIMARY KEY,
    inci_name TEXT NOT NULL,
    smiles TEXT NOT NULL,
    source TEXT NOT NULL,
    date_added TEXT
);
CREATE TABLE lookup_misses (
    name_key TEXT PRIMARY KEY,
    typed_text TEXT NOT NULL,
    first_seen TEXT,
    count INTEGER NOT NULL DEFAULT 1
);
"""

COMPOUND_ROWS = [
    ("alcohol", "ALCOHOL", "CCO", "pubchem", "2026-09-18"),
    ("glycerin", "GLYCERIN", "OCC(O)CO", "pubchem", "2026-09-18"),
    ("some extract", "SOME EXTRACT", "NOT_FOUND", "NA", "2026-09-18"),
    ("blank one", "BLANK ONE", "NOT_FOUND", "NA", "2026-09-18"),
    ("dash one", "DASH ONE", "NOT_FOUND", "NA", "2026-09-18"),
    ("two cas", "TWO CAS", "NOT_FOUND", "NA", "2026-09-18"),
    ("generic one", "GENERIC ONE", "NOT_FOUND", "NA", "2026-09-18"),
    ("typo one", "TYPO ONE", "NOT_FOUND", "NA", "2026-09-18"),
    ("conflicted", "CONFLICTED", "NOT_FOUND", "NA", "2026-09-18"),
    ("shifted row", "SHIFTED ROW", "NOT_FOUND", "NA", "2026-09-18"),
]

HEADER = ["reference_number", "inci_name", "inn", "ph_eur_name", "cas_number",
          "einecs_number", "description", "restriction", "functions", "update_date"]


def csv_row(number, name, cas):
    return [str(number), name, "", "", cas, "", "", "", "", ""]


CSV_ROWS = [
    csv_row(1, "ALCOHOL", " 64-17-5 "),           # accepted (pubchem row)
    csv_row(2, "Glycerin", "56-81-5"),            # accepted, name matched case-insensitively
    csv_row(3, "SOME  EXTRACT", " 7732-18-5"),    # accepted (NA row), extra space in the name
    csv_row(4, "BLANK ONE", " "),                 # blank
    csv_row(5, "DASH ONE", "-"),                  # placeholder
    csv_row(6, "TWO CAS", "64-17-5 / 56-81-5"),   # more than one CAS
    csv_row(7, "GENERIC ONE", "64743-02-8 (generic)"),  # bad format
    csv_row(8, "TYPO ONE", "64-17-6"),            # bad check digit
    csv_row(9, "CONFLICTED", "64-17-5"),          # conflict ...
    csv_row(10, "conflicted", "56-81-5"),         # ... with this row: neither is written
    csv_row(11, "NOT IN THE DATABASE", "50-00-0"),  # no compounds row
    csv_row(12, "ALCOHOL", "64-17-5"),            # same name, same CAS: not a conflict
    # a shifted row (11 fields): its cas_number cell looks fine but must not be trusted
    ["13", "SHIFTED ROW", "", "", "1333-86-4", "7440-44-0", "", "", "", "", "EXTRA"],
]


def write_csv(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(HEADER)
        writer.writerows(rows)


@pytest.fixture
def paths(tmp_path):
    db = tmp_path / "compounds.db"
    conn = sqlite3.connect(db)
    conn.executescript(PRE_CAS_SCHEMA)
    conn.executemany(
        "INSERT INTO compounds (name_key, inci_name, smiles, source, date_added) VALUES (?, ?, ?, ?, ?)",
        COMPOUND_ROWS,
    )
    conn.commit()
    conn.close()
    csv_path = tmp_path / "cosing.csv"
    write_csv(csv_path, CSV_ROWS)
    return db, csv_path


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def columns(db):
    conn = sqlite3.connect(db)
    names = [row[1] for row in conn.execute("PRAGMA table_info(compounds)")]
    conn.close()
    return names


def cas_values(db):
    conn = sqlite3.connect(db)
    result = dict(conn.execute("SELECT name_key, cas FROM compounds"))
    conn.close()
    return result


def triples(db):
    conn = sqlite3.connect(db)
    result = conn.execute("SELECT name_key, smiles, source FROM compounds ORDER BY name_key").fetchall()
    conn.close()
    return result


def run(paths, apply):
    db, csv_path = paths
    return migrate(str(db), str(csv_path), apply=apply, check_ignored=False)


# backups are named to the second and never overwritten, so a second apply in
# the same second would (rightly) refuse; tests remove their temporary backups first
def clear_backups(db):
    for backup in db.parent.glob("compounds.bak-*.db"):
        backup.unlink()


def test_dry_run_changes_nothing_and_reports_every_category(paths, capsys):
    db, _ = paths
    before = file_hash(db)
    assert run(paths, apply=False) == 0
    assert file_hash(db) == before
    assert "cas" not in columns(db)
    assert list(db.parent.glob("compounds.bak-*.db")) == []
    report = capsys.readouterr().out
    for line in [
        "CSV data rows: 13",
        "skipped, malformed row: 1",
        "skipped, blank or placeholder: 2",
        "skipped, more than one CAS: 1",
        "skipped, bad format: 1",
        "skipped, bad check digit: 1",
        "Conflicts (one name, different valid CAS values; neither written): 1",
        "CSV names with no compounds row: 1 (of which 1 had one valid CAS)",
        "Rows that would receive a cas: 3 {'NA': 1, 'pubchem': 2}",
    ]:
        assert line in report


def test_apply_adds_columns_index_and_fills_cas(paths):
    db, _ = paths
    before = triples(db)
    assert run(paths, apply=True) == 0

    assert columns(db)[-3:] == ["cas", "cid", "inchikey"]
    conn = sqlite3.connect(db)
    indexes = [row[1] for row in conn.execute("PRAGMA index_list(compounds)")]
    ids = conn.execute("SELECT cid, inchikey FROM compounds WHERE cid IS NOT NULL OR inchikey IS NOT NULL").fetchall()
    conn.close()
    assert "idx_compounds_cas" in indexes
    assert ids == []

    assert triples(db) == before
    assert cas_values(db) == {
        "alcohol": "64-17-5",
        "glycerin": "56-81-5",
        "some extract": "7732-18-5",
        "blank one": None,
        "dash one": None,
        "two cas": None,
        "generic one": None,
        "typo one": None,
        "conflicted": None,
        "shifted row": None,
    }
    assert len(list(db.parent.glob("compounds.bak-*.db"))) == 1


def test_apply_twice_is_safe(paths, capsys):
    db, csv_path = paths
    assert run(paths, apply=True) == 0
    first = cas_values(db)

    # a CAS row added by a live lookup (with cid and inchikey) must survive a second run
    conn = sqlite3.connect(db)
    conn.execute(
        "INSERT INTO compounds (name_key, inci_name, smiles, source, date_added, cas, cid, inchikey) "
        "VALUES ('cas:50-00-0', '50-00-0', 'C=O', 'pubchem_cas', '2026-12-05', '50-00-0', 712, 'WSFSSNUMVMOOMR-UHFFFAOYSA-N')"
    )
    conn.commit()
    conn.close()

    clear_backups(db)
    assert run(paths, apply=True) == 0
    second = cas_values(db)
    assert second == {**first, "cas:50-00-0": "50-00-0"}
    assert "Rows that would receive a cas: 0" in capsys.readouterr().out


def test_existing_cas_is_never_overwritten(paths):
    db, csv_path = paths
    assert run(paths, apply=True) == 0
    conn = sqlite3.connect(db)
    conn.execute("UPDATE compounds SET cas = '50-00-0' WHERE name_key = 'alcohol'")
    conn.commit()
    conn.close()
    clear_backups(db)
    assert run(paths, apply=True) == 0
    assert cas_values(db)["alcohol"] == "50-00-0"


def test_fresh_setup_db_database_works(tmp_path):
    db = tmp_path / "compounds.db"
    create_tables(str(db))
    csv_path = tmp_path / "cosing.csv"
    write_csv(csv_path, CSV_ROWS)
    assert migrate(str(db), str(csv_path), apply=True, check_ignored=False) == 0
    assert columns(db)[-3:] == ["cas", "cid", "inchikey"]


def test_failed_verification_rolls_back(paths, monkeypatch, capsys):
    db, _ = paths
    monkeypatch.setattr(migrate_cas, "verify", lambda conn, before, updates: ["forced failure"])
    assert run(paths, apply=True) == 1
    assert "Rolled back" in capsys.readouterr().out
    assert "cas" not in columns(db)
    assert triples(db) == sorted((row[0], row[2], row[3]) for row in COMPOUND_ROWS)
