import sqlite3

import pytest

from backend import inci_lookup
from backend.setup_db import create_tables


class FakeCompound:
    def __init__(self, smiles, synonyms, cid=702, inchikey="LFQSCWFLJHTTHZ-UHFFFAOYSA-N"):
        self.smiles = smiles
        self.synonyms = synonyms
        self.cid = cid
        self.inchikey = inchikey


# a stand-in for PubChem: answers from a dict of query -> list of compounds, and counts calls
class FakePubChem:
    def __init__(self, answers):
        self.answers = answers
        self.calls = 0

    def get_compounds(self, query, namespace):
        self.calls += 1
        return self.answers.get(query, [])


ETHANOL = FakeCompound("CCO", ["ethanol", "64-17-5", "Ethyl alcohol"])


# every test gets its own database built by setup_db, and a fake PubChem
@pytest.fixture(autouse=True)
def db(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    create_tables(str(path))
    monkeypatch.setattr(inci_lookup, "DB_PATH", str(path))
    return path


@pytest.fixture(autouse=True)
def pubchem(monkeypatch):
    fake = FakePubChem({"64-17-5": [ETHANOL]})
    monkeypatch.setattr(inci_lookup.pcp, "get_compounds", fake.get_compounds)
    return fake


def rows(db, sql):
    conn = sqlite3.connect(db)
    result = conn.execute(sql).fetchall()
    conn.close()
    return result


def add_compound(db, name_key, smiles, source, cas):
    conn = sqlite3.connect(db)
    conn.execute(
        "INSERT INTO compounds (name_key, inci_name, smiles, source, date_added, cas) VALUES (?, ?, ?, ?, '2026-01-01', ?)",
        (name_key, name_key.upper(), smiles, source, cas),
    )
    conn.commit()
    conn.close()


def test_cache_hit_by_cas(db, pubchem):
    add_compound(db, "alcohol", "CCO", "pubchem", "64-17-5")
    assert inci_lookup.cas_to_smiles(" 64-17-5 ") == "CCO"
    assert pubchem.calls == 0


def test_na_row_with_that_cas_is_ignored(db, pubchem):
    add_compound(db, "some extract", "NOT_FOUND", "NA", "64-17-5")
    assert inci_lookup.cas_to_smiles("64-17-5") == "CCO"
    assert pubchem.calls == 1


def test_rows_that_disagree_return_none_without_network(db, pubchem):
    add_compound(db, "alcohol", "CCO", "pubchem", "64-17-5")
    add_compound(db, "something else", "OCC(O)CO", "pubchem", "64-17-5")
    assert inci_lookup.cas_to_smiles("64-17-5") is None
    assert pubchem.calls == 0
    assert rows(db, "SELECT * FROM lookup_misses") == []


def test_pubchem_hit_with_cas_in_synonyms_is_stored(db, pubchem):
    assert inci_lookup.cas_to_smiles("64-17-5") == "CCO"
    stored = rows(db, "SELECT name_key, inci_name, smiles, source, cas, cid, inchikey FROM compounds")
    assert stored == [("cas:64-17-5", "64-17-5", "CCO", "pubchem_cas", "64-17-5", 702, "LFQSCWFLJHTTHZ-UHFFFAOYSA-N")]

    # the second request is a cache hit by cas
    assert inci_lookup.cas_to_smiles("64-17-5") == "CCO"
    assert pubchem.calls == 1


def test_pubchem_hit_without_cas_in_synonyms_is_a_miss(db, pubchem):
    pubchem.answers["64-17-5"] = [FakeCompound("CCO", ["ethanol", "Ethyl alcohol"])]
    assert inci_lookup.cas_to_smiles("64-17-5") is None
    assert rows(db, "SELECT * FROM compounds") == []
    assert rows(db, "SELECT name_key, typed_text, count FROM lookup_misses") == [("cas:64-17-5", "64-17-5", 1)]


@pytest.mark.parametrize("smiles", [None, "", "   "])
def test_blank_smiles_is_a_miss(db, pubchem, smiles):
    pubchem.answers["64-17-5"] = [FakeCompound(smiles, ["64-17-5"])]
    assert inci_lookup.cas_to_smiles("64-17-5") is None
    assert rows(db, "SELECT * FROM compounds") == []
    assert rows(db, "SELECT name_key FROM lookup_misses") == [("cas:64-17-5",)]


def test_no_result_is_a_miss_and_is_not_queried_again(db, pubchem):
    assert inci_lookup.cas_to_smiles("56-81-5") is None
    assert inci_lookup.cas_to_smiles("56-81-5") is None
    assert pubchem.calls == 1
    assert rows(db, "SELECT name_key, count FROM lookup_misses") == [("cas:56-81-5", 2)]


class BrokenSynonyms(FakeCompound):
    @property
    def synonyms(self):
        raise ConnectionError("offline")

    @synonyms.setter
    def synonyms(self, value):
        pass


@pytest.mark.parametrize("where", ["search", "synonyms"])
def test_network_error_is_not_recorded(db, monkeypatch, where):
    if where == "search":
        def broken(query, namespace):
            raise ConnectionError("offline")
        monkeypatch.setattr(inci_lookup.pcp, "get_compounds", broken)
    else:
        monkeypatch.setattr(inci_lookup.pcp, "get_compounds", lambda q, n: [BrokenSynonyms("CCO", None)])
    assert inci_lookup.cas_to_smiles("64-17-5") is None
    assert rows(db, "SELECT * FROM compounds") == []
    assert rows(db, "SELECT * FROM lookup_misses") == []


def test_inci_value_typed_as_a_cas_string_does_not_collide(db, pubchem):
    # a CAS row (from a hit) and a CAS miss
    assert inci_lookup.cas_to_smiles("64-17-5") == "CCO"
    assert inci_lookup.cas_to_smiles("56-81-5") is None
    calls = pubchem.calls

    # the same strings typed as INCI names: neither the CAS row nor the CAS miss answers them
    assert inci_lookup.cache_lookup("64-17-5") is None
    assert inci_lookup.inci_to_smiles("56-81-5") is None
    assert pubchem.calls == calls + 1

    misses = dict(rows(db, "SELECT name_key, count FROM lookup_misses"))
    assert misses == {"cas:56-81-5": 1, "56-81-5": 1}

    # and the INCI miss does not change the CAS side: still one row, still a known CAS miss
    assert inci_lookup.cas_to_smiles("56-81-5") is None
    assert pubchem.calls == calls + 1
    assert rows(db, "SELECT name_key FROM compounds") == [("cas:64-17-5",)]
