"""Step 11 Part B: copy the approved SQLite database (db/portfolio.db) to the class MySQL database.

Lan runs it himself, in plain PowerShell (never inside Claude Code), after every approved load.py:
    .venv\\Scripts\\python.exe scripts\\copy_to_mysql.py

In order:
  1. Refuses unless stdin is an interactive terminal (like load.py): a pipe or an agent cannot approve.
  2. Reads the login from .env (read_env). An empty key: prints its name only and stops (no connection).
  3. Reads the 7 tables from db/portfolio.db opened read-only (file:...?mode=ro). Their columns must be
     exactly the ones in load.SCHEMA / load.PROPERTIES_SCHEMA.
  4. Prints the plan: each table with its SQLite row count, the target database, "each table is replaced
     in full".
  5. Checks every value fits BEFORE connecting: key columns VARCHAR(64) (64 characters), other text TEXT
     (65,535 bytes), INT (signed 32-bit, whole numbers), DOUBLE (finite), NOT NULL. Any misfit = FAIL,
     nothing written.
  6. Asks "Copy these 7 tables to MySQL? (yes/no)". Anything but "yes" writes nothing.
  7. Connects over TLS (encrypted, server certificate not verified; same tls_context as db_check.py),
     CREATE TABLE IF NOT EXISTS, then ONE transaction: DELETE + INSERT for all 7 tables, commit;
     rollback on any error. Then re-counts each table in MySQL; any difference = FAIL.
     CREATE TABLE IF NOT EXISTS runs before the transaction, so a failure after it can leave new, empty
     tables in MySQL. An error AFTER the commit (during the re-count) says the data was copied and asks
     for the copy to be run again to check the row counts; it does not say "Nothing written".
On an error it prints the error TYPE only, never the message text or the password.
MySQL column types are built from load.SCHEMA by code: primary-key text columns VARCHAR(64), other text
TEXT, REAL DOUBLE, INTEGER INT. validation_notes has no primary key in SQLite; in MySQL it gets
`id INT AUTO_INCREMENT PRIMARY KEY` (managed MySQL servers may refuse tables without one) (Lan, 2026-11-29).
"""
import math
import re
import sqlite3
import sys
from pathlib import Path

import pymysql

from load import PROPERTIES_SCHEMA, SCHEMA, interactive
from mysql_change_password import TLS_NOTE, tls_context
from pipeline_common import DB, DB_KEYS, read_env

TABLES = ["properties", "runs", "property_month", "line_items", "flags", "late_units", "validation_notes"]
KEY_LEN = 64
TEXT_BYTES = 65_535
INT_MIN, INT_MAX = -2_147_483_648, 2_147_483_647
SURROGATE = {"validation_notes": "id"}  # MySQL only (Lan, 2026-11-29)

REFUSED = ("Refused: copy_to_mysql.py copies only when Lan types the answer in his own terminal "
           "(stdin is not an interactive terminal). Nothing was written.")


class Fail(Exception):
    """A check failed; the message is safe to print (no values, no password)."""


# ---------- schema (from load.py) ----------
def _split_defs(text: str) -> list:
    out, depth, cur = [], 0, []
    for ch in text:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    out.append("".join(cur).strip())
    return [d for d in out if d]


def parse_schema(defs: str) -> tuple:
    """SQLite column definitions -> ([(name, type, not_null)], [primary key columns])."""
    cols, pk = [], []
    for d in _split_defs(" ".join(defs.split())):
        m = re.match(r"PRIMARY KEY\s*\(([^)]*)\)", d, re.I)
        if m:
            pk = [c.strip() for c in m.group(1).split(",")]
            continue
        parts = d.split()
        name, typ, rest = parts[0], parts[1].upper(), " ".join(parts[2:]).upper()
        cols.append((name, typ, "NOT NULL" in rest or "PRIMARY KEY" in rest))
        if "PRIMARY KEY" in rest:
            pk = [name]
    return cols, pk


def table_spec(table: str) -> dict:
    """{'columns': [(name, sqlite type, not null)], 'pk': [...], 'mysql': {name: mysql type}}."""
    cols, pk = parse_schema(PROPERTIES_SCHEMA if table == "properties" else SCHEMA[table])
    mysql = {}
    for name, typ, _ in cols:
        if typ == "TEXT":
            mysql[name] = f"VARCHAR({KEY_LEN})" if name in pk else "TEXT"
        elif typ == "REAL":
            mysql[name] = "DOUBLE"
        elif typ == "INTEGER":
            mysql[name] = "INT"
        else:
            raise Fail(f"{table}.{name}: unknown column type {typ}")
    return {"columns": cols, "pk": pk, "mysql": mysql}


def create_sql(table: str) -> str:
    spec = table_spec(table)
    parts = []
    if table in SURROGATE:
        parts.append(f"`{SURROGATE[table]}` INT AUTO_INCREMENT PRIMARY KEY")
    for name, _, not_null in spec["columns"]:
        parts.append(f"`{name}` {spec['mysql'][name]}" + (" NOT NULL" if not_null else ""))
    if spec["pk"]:
        parts.append("PRIMARY KEY (" + ", ".join(f"`{c}`" for c in spec["pk"]) + ")")
    return f"CREATE TABLE IF NOT EXISTS `{table}` (" + ", ".join(parts) + ")"


def insert_sql(table: str) -> str:
    names = [n for n, _, _ in table_spec(table)["columns"]]
    return (f"INSERT INTO `{table}` (" + ", ".join(f"`{n}`" for n in names) + ") VALUES ("
            + ", ".join(["%s"] * len(names)) + ")")


# ---------- SQLite (read-only) ----------
def read_sqlite(db_path: Path) -> dict:
    """{table: list of row tuples}, columns in load.SCHEMA order. Opened read-only."""
    if not Path(db_path).is_file():
        raise Fail(f"{Path(db_path).name} not found")
    con = sqlite3.connect(f"file:{Path(db_path).as_posix()}?mode=ro", uri=True)
    try:
        data = {}
        for t in TABLES:
            names = [n for n, _, _ in table_spec(t)["columns"]]
            have = [r[1] for r in con.execute(f"PRAGMA table_info({t})")]
            if sorted(have) != sorted(names):
                raise Fail(f"table {t} in SQLite does not have the columns in load.py")
            data[t] = con.execute(f"SELECT {', '.join(names)} FROM {t}").fetchall()
        return data
    finally:
        con.close()


def fit_problems(data: dict) -> list:
    """One line per value that would not fit in MySQL (names the column and row, never the value)."""
    out = []
    for t, rows in data.items():
        spec = table_spec(t)
        for i, (name, typ, not_null) in enumerate(spec["columns"]):
            mtype = spec["mysql"][name]
            for n, row in enumerate(rows, start=1):
                v = row[i]
                where = f"{t}.{name} row {n}"
                if v is None:
                    if not_null:
                        out.append(f"{where} is empty (NOT NULL)")
                    continue
                if mtype.startswith("VARCHAR"):
                    if len(str(v)) > KEY_LEN:
                        out.append(f"{where} is {len(str(v))} characters (key column holds {KEY_LEN})")
                elif mtype == "TEXT":
                    size = len(str(v).encode("utf-8"))
                    if size > TEXT_BYTES:
                        out.append(f"{where} is {size:,} bytes (TEXT holds {TEXT_BYTES:,})")
                elif mtype == "INT":
                    if isinstance(v, bool) or not isinstance(v, int) and not (isinstance(v, float) and v.is_integer()):
                        out.append(f"{where} is not a whole number (INT)")
                    elif not INT_MIN <= int(v) <= INT_MAX:
                        out.append(f"{where} is outside the INT range")
                elif mtype == "DOUBLE":
                    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(float(v)):
                        out.append(f"{where} is not a finite number (DOUBLE)")
    return out


# ---------- the copy ----------
def run(env: dict, db_path: Path = DB, ask=input, connect=pymysql.connect) -> int:
    """0 = copied and re-counted; 1 = refused, stopped or FAIL (nothing written unless it says Copied or
    "after the data was copied")."""
    if ask is input and not interactive():
        print(REFUSED)
        return 1
    values = {k: (env.get(k) or "").strip() for k in DB_KEYS}
    empty = [k for k in DB_KEYS if not values[k]]
    if empty:
        print(f"Missing value in .env: {', '.join(empty)}")
        return 1
    if not values["DB_PORT"].isdigit():
        print("DB_PORT in .env is not a whole number")
        return 1

    try:
        data = read_sqlite(db_path)
    except Fail as e:
        print(f"FAIL: {e}. Nothing written.")
        return 1
    except Exception as e:
        print(f"FAIL: could not read the SQLite database ({type(e).__name__}). Nothing written.")
        return 1

    print(f"Plan: copy {len(TABLES)} tables from db/portfolio.db to the MySQL database {values['DB_NAME']}; "
          f"each table is replaced in full.")
    for t in TABLES:
        print(f"  {t}: {len(data[t])} rows")

    problems = fit_problems(data)
    if problems:
        for p in problems:
            print(f"FAIL: {p}.")
        print("Nothing written.")
        return 1

    answer = ask(f"Copy these {len(TABLES)} tables to MySQL? (yes/no) ")
    if (answer or "").strip().lower() != "yes":
        print("Not copied. Nothing written.")
        return 1

    print(TLS_NOTE)
    con, committed = None, False
    try:
        con = connect(host=values["DB_HOST"], port=int(values["DB_PORT"]), user=values["DB_USER"],
                      password=values["DB_PASSWORD"], database=values["DB_NAME"], ssl=tls_context(),
                      connect_timeout=10)
        with con.cursor() as cur:
            for t in TABLES:
                cur.execute(create_sql(t))
        try:
            con.begin()
            with con.cursor() as cur:
                for t in TABLES:
                    cur.execute(f"DELETE FROM `{t}`")
                    if data[t]:
                        cur.executemany(insert_sql(t), data[t])
            con.commit()
            committed = True
        except Exception:
            con.rollback()
            raise
        counts = {}
        with con.cursor() as cur:
            for t in TABLES:
                cur.execute(f"SELECT COUNT(*) FROM `{t}`")
                counts[t] = cur.fetchone()[0]
    except Exception as e:  # type only: never the message text, never the password
        if committed:
            print(f"FAIL: {type(e).__name__} after the data was copied; check the row counts by running "
                  f"the copy again.")
        else:
            print(f"FAIL: {type(e).__name__}. Nothing written (any change was rolled back).")
        return 1
    finally:
        if con is not None:
            try:
                con.close()
            except Exception:
                pass

    wrong = [t for t in TABLES if counts[t] != len(data[t])]
    if wrong:
        for t in wrong:
            print(f"FAIL: {t} has {counts[t]} rows in MySQL, {len(data[t])} in SQLite.")
        return 1
    print("Copied: " + ", ".join(f"{t}={counts[t]}" for t in TABLES) + ". Done.")
    return 0


if __name__ == "__main__":
    sys.exit(run(read_env()))
