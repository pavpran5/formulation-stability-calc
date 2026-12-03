# One-time migration: give the compounds table a normalized name_key primary key,
# so "AQUA", "Aqua" and "aqua " all find the same row.
#
# Run from the project root:
#   python3 -m backend.migrate_name_key            (dry run: reads only, prints the report)
#   python3 -m backend.migrate_name_key --apply    (backs up, builds compounds_new, verifies, swaps)
#
# --apply keeps the old table as compounds_old and never drops it.

import argparse
import os
import subprocess
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from backend.names import clean_name, normalize_name

DB_PATH = "backend/compounds.db"

COMPOUNDS_NEW_SQL = """
CREATE TABLE compounds_new (
    name_key TEXT PRIMARY KEY,
    inci_name TEXT NOT NULL,
    smiles TEXT NOT NULL,
    source TEXT NOT NULL,
    date_added TEXT
)
"""

LOOKUP_MISSES_SQL = """
CREATE TABLE IF NOT EXISTS lookup_misses (
    name_key TEXT PRIMARY KEY,
    typed_text TEXT NOT NULL,
    first_seen TEXT,
    count INTEGER NOT NULL DEFAULT 1
)
"""


# open the database so that nothing can be written through this connection
def connect_read_only(db_path):
    return sqlite3.connect(Path(db_path).resolve().as_uri() + "?mode=ro", uri=True)


def has_name_key(conn):
    columns = [row[1] for row in conn.execute("PRAGMA table_info(compounds)")]
    return "name_key" in columns


# old-schema rows: (inci_name, smiles, source, date_added); table is "compounds" or "compounds_old"
def read_old_rows(conn, table):
    return conn.execute(f"SELECT inci_name, smiles, source, date_added FROM {table} ORDER BY inci_name").fetchall()


# group rows by name_key and choose one row per group:
# a real SMILES beats NOT_FOUND, then the earliest date_added, then inci_name A-Z
def plan(old_rows):
    groups = defaultdict(list)
    for row in old_rows:
        groups[normalize_name(row[0])].append(row)

    chosen = {}
    dropped = []
    conflicts = []
    for key, group in groups.items():
        real_smiles = {row[1] for row in group if row[1] != "NOT_FOUND"}
        if len(real_smiles) > 1:
            conflicts.append((key, group))
            continue
        ordered = sorted(group, key=lambda row: (row[1] == "NOT_FOUND", row[3] is None, row[3] or "", row[0]))
        chosen[key] = ordered[0]
        dropped.extend(ordered[1:])
    return groups, chosen, dropped, conflicts


# new-schema rows: (name_key, inci_name, smiles, source, date_added)
def new_rows_from(chosen):
    return [(key, clean_name(row[0]), row[1], row[2], row[3]) for key, row in chosen.items()]


def print_report(title, old_rows, new_rows, groups, chosen, dropped):
    print(f"=== {title} ===")
    print(f"Old row count: {len(old_rows)}")
    print(f"New row count: {len(new_rows)}")
    print(f"Rows per source, before: {dict(sorted(Counter(row[2] for row in old_rows).items()))}")
    print(f"Rows per source, after:  {dict(sorted(Counter(row[3] for row in new_rows).items()))}")
    merged = [key for key, group in groups.items() if len(group) > 1]
    print(f"Groups merged: {len(merged)}")
    print(f"Rows dropped: {len(dropped)}")
    for row in dropped:
        kept = chosen[normalize_name(row[0])]
        print(f"  dropped {row!r}")
        print(f"     kept {kept!r}")
    changed = sum(1 for row in new_rows if row[1] != chosen[row[0]][0])
    print(f"Display names changed by NFKC/whitespace cleanup: {changed}")


# copy the whole database with the sqlite3 backup API, then check the copy
def make_backup(db_path, expected_rows, check_ignored):
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_path = os.path.join(os.path.dirname(db_path), f"compounds.bak-{stamp}.db")
    if os.path.exists(backup_path):
        print(f"Stopped: {backup_path} already exists. No changes made.")
        return None
    try:
        source = connect_read_only(db_path)
        target = sqlite3.connect(backup_path)
        source.backup(target)
        backup_rows = target.execute("SELECT COUNT(*) FROM compounds").fetchone()[0]
        source.close()
        target.close()
    except sqlite3.Error as error:
        print(f"Stopped: backup failed ({error}). No changes made.")
        return None
    if backup_rows != expected_rows:
        print(f"Stopped: backup has {backup_rows} rows, original has {expected_rows}. No changes made.")
        return None
    print(f"Backup written: {backup_path} ({backup_rows} rows in compounds)")

    if check_ignored:
        result = subprocess.run(["git", "check-ignore", "-v", backup_path], capture_output=True, text=True)
        print(f"git check-ignore -v: {result.stdout.strip() or result.stderr.strip()}")
        if result.returncode != 0:
            print("Stopped: the backup file is NOT gitignored. No changes made to the database.")
            return None
    return backup_path


# the four checks, run inside the transaction; returns a list of problems (empty = all good)
def verify(conn, old_rows, chosen):
    problems = []
    count = conn.execute("SELECT COUNT(*) FROM compounds_new").fetchone()[0]
    distinct_keys = {normalize_name(row[0]) for row in old_rows}
    if count != len(distinct_keys):
        problems.append(f"(i) compounds_new has {count} rows, expected {len(distinct_keys)}")

    new_keys = {row[0] for row in conn.execute("SELECT name_key FROM compounds_new")}
    missing = distinct_keys - new_keys
    if missing:
        problems.append(f"(ii) {len(missing)} old name_keys are missing, e.g. {sorted(missing)[:5]}")

    stored = {row[0]: (row[1], row[2]) for row in conn.execute("SELECT name_key, smiles, source FROM compounds_new")}
    wrong = [key for key, row in chosen.items() if stored.get(key) != (row[1], row[2])]
    if wrong:
        problems.append(f"(iii) {len(wrong)} rows have the wrong smiles or source, e.g. {wrong[:5]}")

    repeated = conn.execute("SELECT name_key FROM compounds_new GROUP BY name_key HAVING COUNT(*) > 1").fetchall()
    if repeated:
        problems.append(f"(iv) {len(repeated)} name_keys appear more than once")
    return problems


# build compounds_new, verify it, then swap it in; all in one transaction
def swap(db_path, old_rows, chosen, new_rows):
    conn = sqlite3.connect(db_path, isolation_level=None)
    try:
        conn.execute("BEGIN IMMEDIATE")
        if read_old_rows(conn, "compounds") != old_rows:
            conn.execute("ROLLBACK")
            print("Stopped: compounds changed since it was read. Rolled back, no changes made.")
            return False
        conn.execute(COMPOUNDS_NEW_SQL)
        conn.execute(LOOKUP_MISSES_SQL)
        conn.executemany(
            "INSERT INTO compounds_new (name_key, inci_name, smiles, source, date_added) VALUES (?, ?, ?, ?, ?)",
            new_rows,
        )
        problems = verify(conn, old_rows, chosen)
        if problems:
            conn.execute("ROLLBACK")
            print("Stopped: verification failed. Rolled back, no changes made.")
            for problem in problems:
                print(f"  {problem}")
            return False
        print("Verification (i)-(iv) passed.")
        conn.execute("ALTER TABLE compounds RENAME TO compounds_old")
        conn.execute("ALTER TABLE compounds_new RENAME TO compounds")
        conn.execute("COMMIT")
        print("Swapped: compounds -> compounds_old, compounds_new -> compounds. Committed.")
        return True
    except Exception as error:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        print(f"Stopped: {error}. Rolled back, no changes made.")
        return False
    finally:
        conn.close()


# returns the exit code: 0 = done (or nothing to do), 1 = stopped without changes
def migrate(db_path, apply=False, check_ignored=True):
    if not os.path.exists(db_path):
        print(f"Stopped: {db_path} does not exist.")
        return 1

    conn = connect_read_only(db_path)
    try:
        if has_name_key(conn):
            print("compounds already has a name_key column. Nothing to do, no changes made.")
            return 0
        old_rows = read_old_rows(conn, "compounds")
    finally:
        conn.close()

    groups, chosen, dropped, conflicts = plan(old_rows)
    if conflicts:
        print(f"Stopped: {len(conflicts)} group(s) have different real SMILES. No changes made.")
        for key, group in conflicts:
            print(f"  name_key {key!r}:")
            for row in group:
                print(f"    {row!r}")
        return 1

    new_rows = new_rows_from(chosen)
    print_report("Plan" if apply else "Dry run", old_rows, new_rows, groups, chosen, dropped)
    if not apply:
        print("Dry run: nothing was written. Run with --apply to migrate.")
        return 0

    if make_backup(db_path, len(old_rows), check_ignored) is None:
        return 1
    if not swap(db_path, old_rows, chosen, new_rows):
        return 1

    # report again, this time from what is actually in the database
    conn = connect_read_only(db_path)
    final_old = read_old_rows(conn, "compounds_old")
    final_new = conn.execute("SELECT name_key, inci_name, smiles, source, date_added FROM compounds").fetchall()
    conn.close()
    groups, chosen, dropped, _ = plan(final_old)
    print_report("Final database (read-only)", final_old, final_new, groups, chosen, dropped)
    print(f"Final compounds table matches the plan: {sorted(final_new) == sorted(new_rows)}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="Migrate backend/compounds.db to a normalized name_key.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="report only, write nothing (the default)")
    mode.add_argument("--apply", action="store_true", help="back up, migrate and verify")
    args = parser.parse_args(argv)
    return migrate(DB_PATH, apply=args.apply)


if __name__ == "__main__":
    sys.exit(main())
