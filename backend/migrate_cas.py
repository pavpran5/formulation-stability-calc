# Migration: add cas, cid and inchikey columns (nullable) and an index on cas to
# the compounds table, then fill cas from the CosIng CSV. Offline: no network.
#
# Run from the project root:
#   python3 -m backend.migrate_cas            (dry run: reads only, prints the report)
#   python3 -m backend.migrate_cas --apply    (backs up, migrates and verifies in one transaction)
#
# Safe to run twice: existing columns are not added again, and cas is only
# filled where it is still NULL.

import argparse
import csv
import os
import re
import sqlite3
import sys
from collections import Counter, defaultdict

from backend.cas import CAS_FORMAT, cas_problem
from backend.migrate_name_key import connect_read_only, make_backup
from backend.names import normalize_name

DB_PATH = "backend/compounds.db"
CSV_PATH = "backend/local_cache.csv"
NEW_COLUMNS = [("cas", "TEXT"), ("cid", "INTEGER"), ("inchikey", "TEXT")]
INDEX_SQL = "CREATE INDEX IF NOT EXISTS idx_compounds_cas ON compounds(cas)"
CAS_TOKEN = re.compile(r"\d{2,7}-\d{2}-\d")
# for comparison only: earlier diagnostic counts of NOT_FOUND names with one CAS
ESTIMATE_FORMAT_OK = 7594
ESTIMATE_CHECK_DIGIT_OK = 7569

SKIP_CATEGORIES = ["malformed row", "blank or placeholder", "more than one CAS", "bad format", "bad check digit"]


# one CAS cell -> (None, cas) if usable, else (skip category, None). Never guesses.
def classify_cell(cell):
    cell = cell.strip()
    if cell == "" or not any(ch.isdigit() for ch in cell):
        return "blank or placeholder", None
    if len(CAS_TOKEN.findall(cell)) >= 2:
        return "more than one CAS", None
    problem = cas_problem(cell)
    if problem == "format":
        return "bad format", None
    if problem == "check digit":
        return "bad check digit", None
    return None, cell


# read the CSV: one accepted CAS per name_key, plus skip counts and conflicts
def read_csv(csv_path):
    skips = Counter()
    values = defaultdict(set)
    all_keys = set()
    csv_rows = 0
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader)
        name_index = header.index("inci_name")
        cas_index = header.index("cas_number")
        for row in reader:
            csv_rows += 1
            # a row with the wrong number of fields has shifted columns: never trust its CAS
            if len(row) != len(header):
                skips["malformed row"] += 1
                continue
            key = normalize_name(row[name_index])
            all_keys.add(key)
            category, cas = classify_cell(row[cas_index])
            if category is not None:
                skips[category] += 1
                continue
            values[key].add(cas)

    candidates = {}
    conflicts = {}
    for key, found in values.items():
        if len(found) == 1:
            candidates[key] = next(iter(found))
        else:
            conflicts[key] = sorted(found)
    return csv_rows, skips, candidates, conflicts, all_keys


def column_names(conn):
    return [row[1] for row in conn.execute("PRAGMA table_info(compounds)")]


# everything the checks compare: (name_key, smiles, source) and (name_key, cid, inchikey)
def snapshot(conn):
    columns = column_names(conn)
    triples = conn.execute("SELECT name_key, smiles, source FROM compounds ORDER BY name_key").fetchall()
    if "cid" in columns:
        ids = conn.execute("SELECT name_key, cid, inchikey FROM compounds ORDER BY name_key").fetchall()
    else:
        ids = [(key, None, None) for key, _, _ in triples]
    return {"count": len(triples), "triples": triples, "ids": ids}


# which rows get a cas: only rows whose cas is still NULL
def plan(conn, candidates):
    columns = column_names(conn)
    cas_column = "cas" if "cas" in columns else "NULL"
    rows = conn.execute(f"SELECT name_key, inci_name, smiles, source, {cas_column} FROM compounds").fetchall()
    existing = {row[0]: row for row in rows}

    updates = []
    already_same = 0
    already_different = []
    for key, cas in sorted(candidates.items()):
        row = existing.get(key)
        if row is None:
            continue
        if row[4] is None:
            updates.append((cas, key))
        elif row[4] == cas:
            already_same += 1
        else:
            already_different.append((key, row[4], cas))
    return rows, updates, already_same, already_different


def print_report(title, rows, csv_rows, skips, candidates, conflicts, all_keys, updates, already_same, already_different):
    existing = {row[0]: row for row in rows}
    print(f"=== {title} ===")
    print(f"Rows in compounds: {len(rows)}")
    print(f"CSV data rows: {csv_rows}")
    for category in SKIP_CATEGORIES:
        print(f"  skipped, {category}: {skips[category]}")
    print(f"  CSV names with one valid CAS: {len(candidates)}")
    print(f"Conflicts (one name, different valid CAS values; neither written): {len(conflicts)}")
    for key, values in sorted(conflicts.items())[:10]:
        print(f"  {key!r}: {values}")
    no_match = [key for key in all_keys if key not in existing]
    print(f"CSV names with no compounds row: {len(no_match)} "
          f"(of which {sum(1 for key in no_match if key in candidates)} had one valid CAS)")
    by_source = Counter(existing[key][3] for _, key in updates)
    print(f"Rows that would receive a cas: {len(updates)} {dict(sorted(by_source.items()))}")
    print(f"Rows whose cas is already set to the same value: {already_same}")
    print(f"Rows whose cas is already set to a different value (left alone): {len(already_different)}")
    for key, current, new in already_different[:10]:
        print(f"  {key!r}: has {current}, CSV says {new}")

    # among resolved rows (source != 'NA'), CAS values that would point at more than one SMILES
    final_cas = {row[0]: row[4] for row in rows}
    for cas, key in updates:
        final_cas[key] = cas
    smiles_by_cas = defaultdict(set)
    names_by_cas = defaultdict(list)
    for row in rows:
        cas = final_cas[row[0]]
        if cas is not None and row[3] != "NA":
            smiles_by_cas[cas].add(row[2])
            names_by_cas[cas].append((row[1], row[2]))
    ambiguous = sorted(cas for cas, found in smiles_by_cas.items() if len(found) > 1)
    print(f"CAS values mapping to more than one distinct SMILES among resolved rows: {len(ambiguous)}")
    for cas in ambiguous[:10]:
        print(f"  {cas}: {names_by_cas[cas]}")

    print("Sample (name_key, cas) pairs:")
    for cas, key in updates[:: max(1, len(updates) // 10)][:10]:
        print(f"  ({key!r}, {cas!r})")

    na_with_cas = by_source.get("NA", 0)
    for label, estimate in (("valid format", ESTIMATE_FORMAT_OK), ("valid check digit", ESTIMATE_CHECK_DIGIT_OK)):
        diff = (na_with_cas - estimate) / estimate * 100
        flag = "  <-- differs by more than 3%" if abs(diff) > 3 else ""
        print(f"NA rows receiving a cas: {na_with_cas} vs earlier estimate ({label}) {estimate}: {diff:+.1f}%{flag}")

    cas_like = sum(1 for row in rows if CAS_FORMAT.match(row[0]))
    prefixed = sum(1 for row in rows if row[0].startswith("cas:"))
    print(f"Existing name_key values that look like CAS numbers (information only): {cas_like}")
    print(f"Existing name_key values starting with 'cas:': {prefixed}")


# the checks inside the transaction; returns a list of problems (empty = all good)
def verify(conn, before, expected_updates):
    problems = []
    after = snapshot(conn)
    if after["count"] != before["count"]:
        problems.append(f"row count changed: {before['count']} -> {after['count']}")
    if after["triples"] != before["triples"]:
        problems.append("some (name_key, smiles, source) values changed")
    if after["ids"] != before["ids"]:
        problems.append("some cid or inchikey values changed")
    columns = column_names(conn)
    missing = [name for name, _ in NEW_COLUMNS if name not in columns]
    if missing:
        problems.append(f"columns missing: {missing}")
    for cas, key in expected_updates:
        got = conn.execute("SELECT cas FROM compounds WHERE name_key = ?", (key,)).fetchone()
        if got is None or got[0] != cas:
            problems.append(f"cas not written for {key!r}")
            break
    return problems


# add the columns and index, fill cas, verify; all in one transaction
def apply_changes(db_path, before, updates):
    conn = sqlite3.connect(db_path, isolation_level=None)
    try:
        conn.execute("BEGIN IMMEDIATE")
        if snapshot(conn) != before:
            conn.execute("ROLLBACK")
            print("Stopped: compounds changed since it was read. Rolled back, no changes made.")
            return False
        columns = column_names(conn)
        for name, sql_type in NEW_COLUMNS:
            if name not in columns:
                conn.execute(f"ALTER TABLE compounds ADD COLUMN {name} {sql_type}")
        conn.execute(INDEX_SQL)
        conn.executemany("UPDATE compounds SET cas = ? WHERE name_key = ? AND cas IS NULL", updates)
        problems = verify(conn, before, updates)
        if problems:
            conn.execute("ROLLBACK")
            print("Stopped: verification failed. Rolled back, no changes made.")
            for problem in problems:
                print(f"  {problem}")
            return False
        conn.execute("COMMIT")
        print(f"Verification passed. Committed: {len(updates)} rows received a cas.")
        return True
    except Exception as error:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        print(f"Stopped: {error}. Rolled back, no changes made.")
        return False
    finally:
        conn.close()


# returns the exit code: 0 = done, 1 = stopped without changes
def migrate(db_path=DB_PATH, csv_path=CSV_PATH, apply=False, check_ignored=True):
    if not os.path.exists(db_path):
        print(f"Stopped: {db_path} does not exist.")
        return 1

    csv_rows, skips, candidates, conflicts, all_keys = read_csv(csv_path)
    conn = connect_read_only(db_path)
    try:
        columns = column_names(conn)
        if "name_key" not in columns:
            print("Stopped: compounds has no name_key column. Run backend.migrate_name_key first.")
            return 1
        before = snapshot(conn)
        rows, updates, already_same, already_different = plan(conn, candidates)
    finally:
        conn.close()

    print_report("Plan" if apply else "Dry run", rows, csv_rows, skips, candidates, conflicts, all_keys,
                 updates, already_same, already_different)
    print(f"Columns already present: {[name for name, _ in NEW_COLUMNS if name in columns]}")
    if not apply:
        print("Dry run: nothing was written. Run with --apply to migrate.")
        return 0

    if make_backup(db_path, before["count"], check_ignored) is None:
        return 1
    if not apply_changes(db_path, before, updates):
        return 1

    conn = connect_read_only(db_path)
    rows, updates_left, already_same, already_different = plan(conn, candidates)
    by_source = Counter(row[3] for row in rows if row[4] is not None)
    conn.close()
    print("=== Final database (read-only) ===")
    print(f"Rows in compounds: {len(rows)}")
    print(f"Rows with a cas, by source: {dict(sorted(by_source.items()))}")
    print(f"Rows still waiting for a cas from the CSV: {len(updates_left)}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Add cas/cid/inchikey to compounds and fill cas from the CosIng CSV.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="report only, write nothing (the default)")
    mode.add_argument("--apply", action="store_true", help="back up, migrate and verify")
    args = parser.parse_args(argv)
    return migrate(apply=args.apply)


if __name__ == "__main__":
    sys.exit(main())
