import sqlite3

import pytest

from backend import inci_lookup

# the same tables as backend/setup_db.py (setup_db.py itself is never imported: it opens the real database)
SCHEMA = """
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


class FakeCompound:
    def __init__(self, smiles):
        self.smiles = smiles


# a stand-in for PubChem that knows a few names and counts how often it is asked
class FakePubChem:
    def __init__(self, known):
        self.known = known
        self.calls = 0

    def get_compounds(self, name, namespace):
        self.calls += 1
        smiles = self.known.get(name.strip().lower())
        return [FakeCompound(smiles)] if smiles else []


# every test gets its own empty database file and a fake PubChem
@pytest.fixture(autouse=True)
def db(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    conn.close()
    monkeypatch.setattr(inci_lookup, "DB_PATH", str(path))
    return path


# autouse, so no test here can ever reach the real PubChem
@pytest.fixture(autouse=True)
def pubchem(monkeypatch):
    fake = FakePubChem({"ethanol": "CCO"})
    monkeypatch.setattr(inci_lookup.pcp, "get_compounds", fake.get_compounds)
    return fake


def rows(db, table):
    conn = sqlite3.connect(db)
    result = conn.execute(f"SELECT * FROM {table}").fetchall()
    conn.close()
    return result


def add_compound(db, name_key, inci_name, smiles, source):
    conn = sqlite3.connect(db)
    conn.execute("INSERT INTO compounds VALUES (?, ?, ?, ?, '2026-01-01')", (name_key, inci_name, smiles, source))
    conn.commit()
    conn.close()


def test_lookup_ignores_case_and_whitespace(db):
    add_compound(db, "aqua", "AQUA", "O", "pubchem")
    for typed in ["aqua", "Aqua", "AQUA", "AQUA\xa0", "  aqua  "]:
        assert inci_lookup.cache_lookup(typed) == "O"
    assert inci_lookup.cache_lookup("aqua water") is None


def test_pubchem_hit_is_saved_once(db, pubchem):
    assert inci_lookup.inci_to_smiles("Ethanol") == "CCO"
    assert rows(db, "compounds") == [("ethanol", "Ethanol", "CCO", "pubchem", rows(db, "compounds")[0][4])]

    # same name in another casing: served from the cache, PubChem not asked again
    assert inci_lookup.inci_to_smiles("ETHANOL ") == "CCO"
    assert pubchem.calls == 1

    # even a direct second save of the same name does not add a row
    inci_lookup.pubchem_lookup("ethanol")
    assert len(rows(db, "compounds")) == 1


def test_request_miss_goes_to_lookup_misses_not_compounds(db, pubchem):
    assert inci_lookup.inci_to_smiles("Cetearyl Alcohl") is None
    assert rows(db, "compounds") == []
    misses = rows(db, "lookup_misses")
    assert len(misses) == 1
    assert misses[0][0] == "cetearyl alcohl"
    assert misses[0][1] == "Cetearyl Alcohl"
    assert misses[0][3] == 1


def test_repeated_miss_does_not_call_pubchem_again(db, pubchem):
    assert inci_lookup.inci_to_smiles("Cetearyl Alcohl") is None
    assert inci_lookup.inci_to_smiles("CETEARYL  ALCOHL") is None
    assert pubchem.calls == 1
    assert rows(db, "lookup_misses")[0][3] == 2


def test_not_found_row_returns_none_without_calling_pubchem(db, pubchem):
    add_compound(db, "some botanical extract", "SOME BOTANICAL EXTRACT", "NOT_FOUND", "NA")
    assert inci_lookup.inci_to_smiles("Some Botanical Extract") is None
    assert pubchem.calls == 0
    assert rows(db, "lookup_misses") == []


def test_populate_cache_miss_is_still_stored_as_not_found(db, pubchem):
    assert inci_lookup.pubchem_lookup("SOME BOTANICAL EXTRACT", record_not_found=True) is None
    stored = rows(db, "compounds")
    assert [(r[0], r[1], r[2], r[3]) for r in stored] == [
        ("some botanical extract", "SOME BOTANICAL EXTRACT", "NOT_FOUND", "NA")
    ]
    assert rows(db, "lookup_misses") == []


def test_record_without_smiles_is_a_request_miss(db, monkeypatch):
    calls = []
    monkeypatch.setattr(
        inci_lookup.pcp, "get_compounds", lambda name, namespace: calls.append(name) or [FakeCompound(None)]
    )
    assert inci_lookup.inci_to_smiles("Strange Thing") is None
    assert rows(db, "compounds") == []
    assert [r[0] for r in rows(db, "lookup_misses")] == ["strange thing"]

    # the second request is answered from lookup_misses, PubChem is not asked again
    assert inci_lookup.inci_to_smiles("strange thing") is None
    assert len(calls) == 1


def test_record_without_smiles_is_stored_as_not_found_for_populate_cache(db, monkeypatch):
    monkeypatch.setattr(inci_lookup.pcp, "get_compounds", lambda name, namespace: [FakeCompound(None)])
    assert inci_lookup.pubchem_lookup("Strange Thing", record_not_found=True) is None
    assert [(r[0], r[2], r[3]) for r in rows(db, "compounds")] == [("strange thing", "NOT_FOUND", "NA")]
    assert rows(db, "lookup_misses") == []


@pytest.mark.parametrize("bad", [None, "", "  "])
def test_save_to_cache_refuses_an_empty_smiles(db, bad):
    with pytest.raises(ValueError):
        inci_lookup.save_to_cache("Ethanol", bad, "pubchem")
    assert rows(db, "compounds") == []


def test_pubchem_error_writes_nothing(db, monkeypatch):
    def broken(name, namespace):
        raise ConnectionError("offline")
    monkeypatch.setattr(inci_lookup.pcp, "get_compounds", broken)
    assert inci_lookup.inci_to_smiles("Ethanol") is None
    assert rows(db, "compounds") == []
    assert rows(db, "lookup_misses") == []
