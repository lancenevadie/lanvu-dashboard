"""Step 11 Part B (B1): copy_to_mysql.py, offline.

A small temporary SQLite database is built from load.SCHEMA in tmp_path (the real db/portfolio.db is
only ever opened read-only, for the column check). MySQL is a fake connection: no network.
"""
import sqlite3

import pymysql
import pytest

import copy_to_mysql as c
from load import PROPERTIES_SCHEMA, SCHEMA
from pipeline_common import DB, DB_KEYS

PW = "S3cret#pw=x"
ENV = {"DB_HOST": "db.example.test", "DB_PORT": "25060", "DB_USER": "student1", "DB_PASSWORD": PW,
       "DB_NAME": "student1"}
YES = lambda prompt: "yes"  # noqa: E731


def make_db(path, notes_text="ok", unit_id="P1-101", units=48):
    con = sqlite3.connect(path)
    with con:
        for t, cols in SCHEMA.items():
            con.execute(f"CREATE TABLE {t} ({cols})")
        con.execute(f"CREATE TABLE properties ({PROPERTIES_SCHEMA})")
        con.execute("INSERT INTO properties VALUES ('P1', 'Corvel Heights', ?)", (units,))
        con.execute("INSERT INTO runs VALUES ('r1', '2026-10', '2026-11-28', 'data/raw/2026-10')")
        con.execute("INSERT INTO flags VALUES ('2026-10', 'P1', 'F1', 'AMBER', '1.27x', 'act', 'detail')")
        con.execute("INSERT INTO late_units VALUES ('2026-10', 'P1', ?, 1200.5, 75, '61+')", (unit_id,))
        con.execute("INSERT INTO validation_notes VALUES ('2026-10', 'r1', 'f.csv', 'P1-1', ?, 'res')",
                    (notes_text,))
        con.execute("INSERT INTO line_items VALUES ('2026-10', 'P1', 'payroll', 'expense', 10.0, 9.0, 1.0, 0.11)")
    con.close()
    return path


class FakeCursor:
    def __init__(self, con):
        self.con = con
        self._one = None

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params=None):
        self.con.log.append(sql)
        if self.con.fail_count and sql.startswith("SELECT COUNT(*)"):
            raise pymysql.err.OperationalError(2013, f"Lost connection; password {PW}")
        if sql.startswith("DELETE FROM"):
            self.con.pending[sql.split("`")[1]] = []
        elif sql.startswith("SELECT COUNT(*)"):
            t = sql.split("`")[1]
            self._one = (len(self.con.tables.get(t, [])) + self.con.count_offset.get(t, 0),)

    def executemany(self, sql, rows):
        self.con.log.append(sql)
        if self.con.fail_insert:
            raise pymysql.err.DataError(1406, f"Data too long; password {PW}")
        self.con.pending[sql.split("`")[1]] = list(rows)

    def fetchone(self):
        return self._one


class FakeCon:
    def __init__(self, fail_insert=False, count_offset=None, fail_count=False):
        self.fail_insert, self.count_offset, self.fail_count = fail_insert, count_offset or {}, fail_count
        self.log, self.tables, self.pending = [], {}, {}
        self.began = self.committed = self.rolled_back = self.closed = False

    def cursor(self):
        return FakeCursor(self)

    def begin(self):
        self.began = True

    def commit(self):
        self.committed = True
        self.tables.update(self.pending)

    def rollback(self):
        self.rolled_back = True
        self.pending = {}

    def close(self):
        self.closed = True


class FakeConnect:
    def __init__(self, raises=None, **kw):
        self.calls, self.cons, self.raises, self.kw = [], [], raises, kw

    def __call__(self, **kw):
        self.calls.append(kw)
        if self.raises:
            raise self.raises
        con = FakeCon(**self.kw)
        self.cons.append(con)
        return con


# ---------- schema ----------
def test_columns_match_load_schema():
    for t in c.TABLES:
        cols, pk = c.parse_schema(PROPERTIES_SCHEMA if t == "properties" else SCHEMA[t])
        spec = c.table_spec(t)
        assert [n for n, _, _ in spec["columns"]] == [n for n, _, _ in cols]
        for name, typ, _ in cols:
            want = {"REAL": "DOUBLE", "INTEGER": "INT"}.get(typ) or ("VARCHAR(64)" if name in pk else "TEXT")
            assert spec["mysql"][name] == want, f"{t}.{name}"
        ddl = c.create_sql(t)
        assert ddl.startswith(f"CREATE TABLE IF NOT EXISTS `{t}`")
        for name, _, _ in cols:
            assert f"`{name}` {spec['mysql'][name]}" in ddl


def test_key_columns_varchar_other_text_columns_text():
    assert c.table_spec("flags")["mysql"] == {"month": "VARCHAR(64)", "property_id": "VARCHAR(64)",
                                              "flag": "VARCHAR(64)", "level": "TEXT", "value": "TEXT",
                                              "action": "TEXT", "detail": "TEXT"}
    assert c.table_spec("property_month")["mysql"]["run_id"] == "TEXT"
    assert c.table_spec("validation_notes")["mysql"]["note_text"] == "TEXT"
    assert c.table_spec("properties")["mysql"]["property_id"] == "VARCHAR(64)"


def test_validation_notes_gets_surrogate_id_in_mysql_only():
    ddl = c.create_sql("validation_notes")
    assert "`id` INT AUTO_INCREMENT PRIMARY KEY" in ddl
    assert "`id`" not in c.insert_sql("validation_notes")
    assert "id" not in SCHEMA["validation_notes"].split()  # SQLite unchanged


def test_real_database_has_the_expected_columns():
    """Read-only: the real db/portfolio.db holds exactly the load.py columns."""
    data = c.read_sqlite(DB)
    assert set(data) == set(c.TABLES)


# ---------- stops before connecting ----------
def test_refuses_without_a_terminal(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(c, "interactive", lambda: False)
    connect = FakeConnect()
    assert c.run(ENV, make_db(tmp_path / "p.db"), connect=connect) == 1  # default ask=input
    assert capsys.readouterr().out.strip() == c.REFUSED
    assert connect.calls == []


@pytest.mark.parametrize("key", DB_KEYS)
def test_empty_key_named_and_no_connect(key, tmp_path, capsys):
    connect = FakeConnect()
    assert c.run(dict(ENV, **{key: ""}), make_db(tmp_path / "p.db"), ask=YES, connect=connect) == 1
    out = capsys.readouterr().out
    assert out.strip() == f"Missing value in .env: {key}"
    assert connect.calls == [] and PW not in out


@pytest.mark.parametrize("answer", ["no", "", "y", "YES please"])
def test_anything_but_yes_writes_nothing(answer, tmp_path, capsys):
    connect = FakeConnect()
    assert c.run(ENV, make_db(tmp_path / "p.db"), ask=lambda p: answer, connect=connect) == 1
    out = capsys.readouterr().out
    assert "Plan: copy 7 tables" in out and "each table is replaced in full" in out
    assert out.strip().endswith("Not copied. Nothing written.")
    assert connect.calls == []


@pytest.mark.parametrize("kw,needle", [
    ({"notes_text": "x" * 65_536}, "validation_notes.note_text row 1 is 65,536 bytes"),
    ({"notes_text": "é" * 40_000}, "validation_notes.note_text row 1 is 80,000 bytes"),
    ({"unit_id": "U" * 65}, "late_units.unit_id row 1 is 65 characters"),
    ({"units": 2_147_483_648}, "properties.units row 1 is outside the INT range"),
])
def test_oversized_value_fails_before_connecting(kw, needle, tmp_path, capsys):
    asked = []
    connect = FakeConnect()
    assert c.run(ENV, make_db(tmp_path / "p.db", **kw), ask=lambda p: asked.append(p) or "yes",
                 connect=connect) == 1
    out = capsys.readouterr().out
    assert f"FAIL: {needle}" in out and out.strip().endswith("Nothing written.")
    assert connect.calls == [] and asked == []
    assert "xxxx" not in out and "UUUU" not in out  # never the value itself


def test_missing_database_fails(tmp_path, capsys):
    assert c.run(ENV, tmp_path / "none.db", ask=YES, connect=FakeConnect()) == 1
    assert "FAIL: none.db not found" in capsys.readouterr().out


# ---------- the copy ----------
def test_success_copies_and_recounts(tmp_path, capsys):
    connect = FakeConnect()
    assert c.run(ENV, make_db(tmp_path / "p.db"), ask=YES, connect=connect) == 0
    out = capsys.readouterr().out
    assert out.strip().splitlines()[-1] == ("Copied: properties=1, runs=1, property_month=0, line_items=1, "
                                            "flags=1, late_units=1, validation_notes=1. Done.")
    assert "certificate is not verified" in out and PW not in out
    con = connect.cons[0]
    assert con.began and con.committed and not con.rolled_back and con.closed
    kw = connect.calls[0]
    assert kw["password"] == PW and kw["connect_timeout"] == 10 and kw["ssl"] is not None
    creates = [s for s in con.log if s.startswith("CREATE TABLE IF NOT EXISTS")]
    deletes = [s for s in con.log if s.startswith("DELETE FROM")]
    assert len(creates) == 7 and len(deletes) == 7
    assert con.log.index(creates[-1]) < con.log.index(deletes[0])  # tables first, then the transaction


def test_insert_error_rolls_back_and_fails(tmp_path, capsys):
    connect = FakeConnect(fail_insert=True)
    assert c.run(ENV, make_db(tmp_path / "p.db"), ask=YES, connect=connect) == 1
    out = capsys.readouterr().out
    assert "FAIL: DataError. Nothing written (any change was rolled back)." in out
    assert PW not in out and "Data too long" not in out and "Copied" not in out
    assert "after the data was copied" not in out  # audit fixes B3: error before the commit
    con = connect.cons[0]
    assert con.rolled_back and not con.committed and con.closed and con.tables == {}


def test_error_during_recount_says_data_was_copied(tmp_path, capsys):
    """Audit fixes B3 (2026-11-29): an error AFTER the commit must not say "Nothing written"."""
    connect = FakeConnect(fail_count=True)
    assert c.run(ENV, make_db(tmp_path / "p.db"), ask=YES, connect=connect) == 1
    out = capsys.readouterr().out
    assert ("FAIL: OperationalError after the data was copied; check the row counts by running the copy again."
            in out)
    assert "Nothing written" not in out and "Done." not in out
    assert PW not in out and "Lost connection" not in out
    con = connect.cons[0]
    assert con.committed and not con.rolled_back and con.closed and con.tables


def test_row_count_mismatch_fails(tmp_path, capsys):
    connect = FakeConnect(count_offset={"flags": -1})
    assert c.run(ENV, make_db(tmp_path / "p.db"), ask=YES, connect=connect) == 1
    out = capsys.readouterr().out
    assert "FAIL: flags has 0 rows in MySQL, 1 in SQLite." in out and "Done." not in out
    assert connect.cons[0].closed


def test_connect_error_prints_type_only(tmp_path, capsys):
    err = pymysql.err.OperationalError(1045, f"Access denied for user 'student1'@'db.example.test' ({PW})")
    assert c.run(ENV, make_db(tmp_path / "p.db"), ask=YES, connect=FakeConnect(raises=err)) == 1
    out = capsys.readouterr().out
    assert "FAIL: OperationalError." in out
    assert PW not in out and "Access denied" not in out and "db.example.test" not in out
