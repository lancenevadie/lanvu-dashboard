"""Step 11 Part A (A4, A5): read_env, db_check.py and mysql_change_password.py, offline.

Fake connections only: no network, no real database, and the project's own secret file is never read
(read_env is always given a temporary file or a dict).
"""
import ssl

import pymysql
import pytest

import db_check
import mysql_change_password as mcp
from pipeline_common import DB_KEYS, read_env

PW = "S3cret#pw=x"
GOOD = {"DB_HOST": "db.example.test", "DB_PORT": "25060", "DB_USER": "student1", "DB_PASSWORD": PW,
        "DB_NAME": "student1"}


class FakeCursor:
    def __init__(self, con):
        self.con = con

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params=None):
        if self.con.fail_query:
            raise pymysql.err.ProgrammingError(1064, f"bad query near '{PW}'")
        self.con.executed.append((sql, params))

    def fetchone(self):
        return self.con.row


class FakeCon:
    def __init__(self, row=("student1@10.0.0.1", "student1"), fail_query=False):
        self.row, self.fail_query = row, fail_query
        self.executed, self.closed, self.committed = [], False, False

    def cursor(self):
        return FakeCursor(self)

    def commit(self):
        self.committed = True

    def close(self):
        self.closed = True


class FakeConnect:
    """Records every connect(**kwargs) call and hands out FakeCon objects (or raises)."""

    def __init__(self, raises=None, **con_kw):
        self.calls, self.cons, self.raises, self.con_kw = [], [], raises, con_kw

    def __call__(self, **kw):
        self.calls.append(kw)
        if self.raises:
            raise self.raises
        con = FakeCon(**self.con_kw)
        self.cons.append(con)
        return con


# ---------- read_env (pipeline_common) ----------
def _env_file(tmp_path, text):
    p = tmp_path / ".env"
    p.write_text(text, encoding="utf-8")
    return p


def test_read_env_parses_keys_comments_quotes(tmp_path, capsys):
    p = _env_file(tmp_path, "# class login\n\nDB_HOST=db.example.test\nDB_PORT = 25060 \n"
                            "DB_USER=\"student1\"\nDB_PASSWORD='a=b#c'\nDB_NAME=\n")
    env = read_env(p)
    assert env == {"DB_HOST": "db.example.test", "DB_PORT": "25060", "DB_USER": "student1",
                   "DB_PASSWORD": "a=b#c", "DB_NAME": ""}
    assert capsys.readouterr().out == ""  # never prints a value


def test_read_env_keeps_hash_and_equals_inside_value(tmp_path):
    assert read_env(_env_file(tmp_path, f"DB_PASSWORD={PW}\n"))["DB_PASSWORD"] == PW


def test_read_env_missing_file_is_empty(tmp_path):
    assert read_env(tmp_path / "nope.env") == {}


def test_read_env_handles_bom_and_lines_without_equals(tmp_path):
    p = tmp_path / ".env"
    p.write_bytes("﻿DB_HOST=h\nnot a pair\n=novalue\n".encode("utf-8"))
    assert read_env(p) == {"DB_HOST": "h"}


def test_db_keys_are_the_five_keys():
    assert DB_KEYS == ("DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD", "DB_NAME")


# ---------- db_check.py ----------
def test_db_check_login_ok(capsys):
    connect = FakeConnect()
    assert db_check.check(dict(GOOD), connect=connect) == 0
    out = capsys.readouterr().out
    assert "Account: student1@10.0.0.1" in out and "Database: student1" in out
    assert out.strip().endswith("Login OK")
    assert "certificate is not verified" in out
    assert PW not in out
    kw = connect.calls[0]
    assert kw["host"] == "db.example.test" and kw["port"] == 25060 and kw["user"] == "student1"
    assert kw["password"] == PW and kw["database"] == "student1"
    assert isinstance(kw["ssl"], ssl.SSLContext) and kw["ssl"].verify_mode == ssl.CERT_NONE
    assert connect.cons[0].executed == [("SELECT USER(), DATABASE()", None)]
    assert connect.cons[0].closed


@pytest.mark.parametrize("key", DB_KEYS)
def test_db_check_names_each_empty_key(key, capsys):
    connect = FakeConnect()
    env = dict(GOOD, **{key: "   "})
    assert db_check.check(env, connect=connect) == 1
    out = capsys.readouterr().out
    assert out.strip() == f"Missing value in .env: {key}"
    assert connect.calls == []  # never connects with a missing value
    assert PW not in out


def test_db_check_lists_all_empty_keys_from_an_empty_file(capsys):
    assert db_check.check({}, connect=FakeConnect()) == 1
    assert capsys.readouterr().out.strip() == "Missing value in .env: " + ", ".join(DB_KEYS)


def test_db_check_bad_port(capsys):
    connect = FakeConnect()
    assert db_check.check(dict(GOOD, DB_PORT="25o60"), connect=connect) == 1
    assert capsys.readouterr().out.strip() == "DB_PORT in .env is not a whole number"
    assert connect.calls == []


def test_db_check_login_error_prints_type_only(capsys):
    err = pymysql.err.OperationalError(1045, f"Access denied for user 'student1' (password: {PW})")
    assert db_check.check(dict(GOOD), connect=FakeConnect(raises=err)) == 1
    out = capsys.readouterr().out
    assert out.strip() == "Login failed: OperationalError"
    assert PW not in out and "Access denied" not in out and "Login OK" not in out


def test_db_check_any_exception_type_only(capsys):
    assert db_check.check(dict(GOOD), connect=FakeConnect(raises=TimeoutError(PW))) == 1
    assert capsys.readouterr().out.strip() == "Login failed: TimeoutError"


def test_db_check_query_error_still_closes(capsys):
    connect = FakeConnect(fail_query=True)
    assert db_check.check(dict(GOOD), connect=connect) == 1
    out = capsys.readouterr().out
    assert out.strip() == "Login failed: ProgrammingError"
    assert PW not in out
    assert connect.cons[0].closed


# ---------- mysql_change_password.py ----------
def _no_ask(prompt):
    raise AssertionError(f"should not ask: {prompt}")


def test_change_password_uses_env_values_without_asking():
    assert mcp.login_values({"DB_HOST": "h", "DB_PORT": "3307", "DB_USER": "u", "DB_PASSWORD": PW},
                            ask=_no_ask) == ("h", 3307, "u")


def test_change_password_asks_for_empty_values_and_defaults_port():
    asked = []

    def ask(prompt):
        asked.append(prompt)
        return "typed-host " if "host" in prompt else " typed-user"

    assert mcp.login_values({"DB_HOST": "", "DB_PORT": "", "DB_USER": ""}, ask=ask) == ("typed-host", 25060,
                                                                                         "typed-user")
    assert len(asked) == 2


def test_change_password_bad_port_stops():
    with pytest.raises(SystemExit, match="not a whole number"):
        mcp.login_values({"DB_HOST": "h", "DB_PORT": "abc", "DB_USER": "u"}, ask=_no_ask)


def test_change_password_main_with_fakes(capsys):
    answers = iter(["old-pw", "new-pw-1", "new-pw-1"])
    connect = FakeConnect(row=("student1@10.0.0.1", "student1"))
    env = {"DB_HOST": "h", "DB_PORT": "25060", "DB_USER": "student1", "DB_PASSWORD": "ignored"}
    assert mcp.main(env=env, ask=_no_ask, secret=lambda p: next(answers), connect=connect) == 0
    out = capsys.readouterr().out
    # first login with the current password (never the .env DB_PASSWORD), then with the new one
    assert [c["password"] for c in connect.calls] == ["old-pw", "new-pw-1"]
    assert all(c["database"] == "student1" and c["port"] == 25060 for c in connect.calls)
    assert connect.cons[0].executed == [("ALTER USER USER() IDENTIFIED BY %s", ("new-pw-1",))]
    assert connect.cons[0].committed and all(c.closed for c in connect.cons)
    assert "certificate is not verified" in out
    assert "Connected as: student1@10.0.0.1, database: student1" in out
    assert "old-pw" not in out and "new-pw-1" not in out


def test_change_password_mismatch_changes_nothing():
    answers = iter(["old-pw", "new-a", "new-b"])
    connect = FakeConnect()
    with pytest.raises(SystemExit, match="do not match"):
        mcp.main(env={"DB_HOST": "h", "DB_USER": "u"}, ask=_no_ask, secret=lambda p: next(answers),
                 connect=connect)
    assert connect.calls == []


def test_change_password_never_reads_password_from_file():
    src = (mcp.__file__ and open(mcp.__file__, encoding="utf-8").read())
    assert "DB_PASSWORD" not in src.split('"""', 2)[2]  # code (not the docstring) never uses it
