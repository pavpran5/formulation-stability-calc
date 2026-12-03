import hashlib
import sqlite3

import pytest

from backend import migrate_name_key
from backend.migrate_name_key import migrate

OLD_SCHEMA = """
CREATE TABLE compounds (
    inci_name TEXT PRIMARY KEY,
    smiles TEXT,
    source TEXT,
    date_added TEXT
)
"""

# a small old-style database with the same kinds of duplicates as the real one
OLD_ROWS = [
    ("caffeine", "CN1C=NC2=C1C(=O)N(C(=O)N2C)C", "pubchem", "2026-09-16"),
    ("CAFFEINE", "CN1C=NC2=C1C(=O)N(C(=O)N2C)C", "pubchem", "2026-09-18"),
    ("Caffeine", "CN1C=NC2=C1C(=O)N(C(=O)N2C)C", "pubchem", "2026-10-01"),
    ("ROOT FERMENT FILTRATE ", "NOT_FOUND", "NA", "2026-09-18"),
    ("ROOT FERMENT FILTRATE\xa0", "NOT_FOUND", "NA", "2026-09-18"),
    ("glycerin", "NOT_FOUND", "NA", "2026-09-01"),
    ("GLYCERIN", "OCC(O)CO", "pubchem", "2026-09-18"),
    ("CITRUS GLAUCA FRUIT\xa0POWDER", "NOT_FOUND", "NA", "2026-09-18"),
    ("AQUA", "O", "pubchem", "2026-09-18"),
]


def make_old_db(path, rows):
    conn = sqlite3.connect(path)
    conn.execute(OLD_SCHEMA)
    conn.executemany("INSERT INTO compounds VALUES (?, ?, ?, ?)", rows)
    conn.commit()
    conn.close()


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tables(path):
    conn = sqlite3.connect(path)
    names = sorted(row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'"))
    conn.close()
    return names


def backups(tmp_path):
    return sorted(tmp_path.glob("compounds.bak-*.db"))


@pytest.fixture
def old_db(tmp_path):
    path = tmp_path / "compounds.db"
    make_old_db(path, OLD_ROWS)
    return path


def test_dry_run_writes_nothing(old_db, tmp_path, capsys):
    before = file_hash(old_db)
    assert migrate(str(old_db)) == 0
    assert file_hash(old_db) == before
    assert tables(old_db) == ["compounds"]
    assert backups(tmp_path) == []
    report = capsys.readouterr().out
    assert "Old row count: 9" in report
    assert "New row count: 5" in report
    assert "Rows dropped: 4" in report


def test_apply_merges_duplicates_and_keeps_the_old_table(old_db, tmp_path):
    assert migrate(str(old_db), apply=True, check_ignored=False) == 0
    assert tables(old_db) == ["compounds", "compounds_old", "lookup_misses"]

    conn = sqlite3.connect(old_db)
    new = {row[0]: row[1:] for row in conn.execute("SELECT * FROM compounds")}
    old_count = conn.execute("SELECT COUNT(*) FROM compounds_old").fetchone()[0]
    conn.close()

    assert old_count == len(OLD_ROWS)
    assert new == {
        # case duplicates: the earliest row wins
        "caffeine": ("caffeine", "CN1C=NC2=C1C(=O)N(C(=O)N2C)C", "pubchem", "2026-09-16"),
        # space vs non-breaking space: one row, cleaned display name
        "root ferment filtrate": ("ROOT FERMENT FILTRATE", "NOT_FOUND", "NA", "2026-09-18"),
        # a real SMILES beats an earlier NOT_FOUND
        "glycerin": ("GLYCERIN", "OCC(O)CO", "pubchem", "2026-09-18"),
        "citrus glauca fruit powder": ("CITRUS GLAUCA FRUIT POWDER", "NOT_FOUND", "NA", "2026-09-18"),
        "aqua": ("AQUA", "O", "pubchem", "2026-09-18"),
    }

    # the backup sits next to the database and holds every original row
    [backup] = backups(tmp_path)
    conn = sqlite3.connect(backup)
    assert conn.execute("SELECT COUNT(*) FROM compounds").fetchone()[0] == len(OLD_ROWS)
    conn.close()


def test_second_run_does_nothing(old_db, capsys):
    assert migrate(str(old_db), apply=True, check_ignored=False) == 0
    before = file_hash(old_db)
    assert migrate(str(old_db), apply=True, check_ignored=False) == 0
    assert "already has a name_key column" in capsys.readouterr().out
    assert file_hash(old_db) == before


def test_conflicting_smiles_stop_without_changes(tmp_path, capsys):
    path = tmp_path / "compounds.db"
    make_old_db(path, OLD_ROWS + [("Aqua", "[OH2]", "pubchem", "2026-10-01")])
    before = file_hash(path)
    assert migrate(str(path), apply=True, check_ignored=False) == 1
    assert "different real SMILES" in capsys.readouterr().out
    assert file_hash(path) == before
    assert tables(path) == ["compounds"]
    assert backups(tmp_path) == []


def test_failed_verification_rolls_back(old_db, monkeypatch, capsys):
    monkeypatch.setattr(migrate_name_key, "verify", lambda conn, old_rows, chosen: ["(i) forced failure"])
    assert migrate(str(old_db), apply=True, check_ignored=False) == 1
    assert "Rolled back" in capsys.readouterr().out
    assert tables(old_db) == ["compounds"]
