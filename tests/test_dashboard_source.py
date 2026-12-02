"""Step 11 Part B (B2): where the dashboard reads its rows (MySQL when the secrets are filled in, else SQLite).

In-process Streamlit AppTest (no server is started). MySQL is a fake: it answers the dashboard's SQL from
the real db/portfolio.db opened read-only, so "same rows" means the same figures on the page.
at.secrets is ALWAYS set explicitly: AppTest reads the project's secrets file whenever at.secrets is
empty (streamlit/testing/v1/app_test.py), and conftest.py blocks every real pymysql.connect.
"""
import hashlib
import sqlite3

import pymysql
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from pipeline_common import DB, DB_KEYS, ROOT

APP = str(ROOT / "app" / "dashboard.py")
SOURCE_MYSQL = "Data source: the class MySQL database (copied from db/portfolio.db after approval)."
SOURCE_LOCAL = "Data source: the local file db/portfolio.db."
EMPTY = {k: "" for k in DB_KEYS}
FILLED = {"DB_HOST": "db.example.test", "DB_PORT": "25060", "DB_USER": "student1",
          "DB_PASSWORD": "S3cret#pw=x", "DB_NAME": "student1"}


class FakeMySQL:
    """Answers SELECTs from the real database opened read-only; refuses anything else."""

    def __init__(self):
        self.sqlite = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True, check_same_thread=False)
        self.queries, self.pinged, self.closed = [], 0, False
        self.rewrite = {}  # dashboard SQL -> the SQL the fake really runs (B4 test adds one row)

    def ping(self, reconnect=False):
        self.pinged += 1

    def cursor(self):
        return FakeCursor(self)

    def close(self):
        self.closed = True
        self.sqlite.close()


class FakeCursor:
    def __init__(self, con):
        self.con, self.cur = con, None

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params=None):
        assert sql.lstrip().upper().startswith("SELECT"), sql
        self.con.queries.append(sql)
        self.cur = self.con.sqlite.execute(self.con.rewrite.get(sql, sql))

    @property
    def description(self):
        return self.cur.description

    def fetchall(self):
        return self.cur.fetchall()


def db_sha():
    return hashlib.sha256(DB.read_bytes()).hexdigest()


def render(secrets: dict, month="2026-10") -> AppTest:
    st.cache_data.clear()
    st.cache_resource.clear()
    at = AppTest.from_file(APP, default_timeout=60)
    for k, v in secrets.items():
        at.secrets[k] = v
    at.run()
    assert not at.exception
    at.selectbox[0].set_value(month).run()
    assert not at.exception
    return at


def page(at: AppTest) -> dict:
    """Everything a reader sees, except the data-source line and the MySQL warning."""
    return {
        "title": [e.value for e in at.title],
        "subheader": [e.value for e in at.subheader],
        "markdown": [e.value for e in at.markdown],
        "caption": [e.value for e in at.caption if not e.value.startswith("Data source:")],
        "success": [e.value for e in at.success],
        "error": [e.value for e in at.error],
        "warning": [e.value for e in at.warning if "class database could not be reached" not in e.value],
        "dataframe": [e.value.to_dict() for e in at.dataframe],
    }


def source_lines(at: AppTest) -> list:
    return [e.value for e in at.caption if e.value.startswith("Data source:")]


@pytest.fixture(scope="module")
def sqlite_page():
    return page(render(EMPTY))


def test_empty_secrets_reads_sqlite(monkeypatch):
    calls = []
    monkeypatch.setattr(pymysql, "connect", lambda **kw: calls.append(kw))
    before = db_sha()
    at = render(EMPTY)
    assert at.title[0].value == "Results for October 2026"
    assert source_lines(at) == [SOURCE_LOCAL]
    assert not [w for w in at.warning if "class database" in w.value]  # no warning
    assert calls == []  # never tried MySQL
    assert db_sha() == before


def test_one_empty_key_reads_sqlite_without_warning(monkeypatch):
    calls = []
    monkeypatch.setattr(pymysql, "connect", lambda **kw: calls.append(kw))
    at = render(dict(FILLED, DB_PASSWORD=""))
    assert source_lines(at) == [SOURCE_LOCAL] and calls == []
    assert not [w for w in at.warning if "class database" in w.value]


def test_fake_mysql_same_figures_and_mysql_line(monkeypatch, sqlite_page):
    made = []

    def fake_connect(**kw):
        made.append(kw)
        return FakeMySQL()

    monkeypatch.setattr(pymysql, "connect", fake_connect)
    before = db_sha()
    at = render(FILLED)
    assert source_lines(at) == [SOURCE_MYSQL]
    assert page(at) == sqlite_page  # every figure, label and table identical to the SQLite page
    # the comparison is not empty: the October figures are on both pages
    assert any("&#36;291,936" in m for m in sqlite_page["markdown"])  # whole-portfolio box
    assert any("Corvel Heights" in m for m in sqlite_page["markdown"])  # scorecard
    assert sqlite_page["dataframe"] and sqlite_page["dataframe"][0]["Unit"]  # late-rent table rows
    assert len(made) == 1  # one cached connection across both runs
    kw = made[0]
    assert kw["host"] == "db.example.test" and kw["port"] == 25060 and kw["database"] == "student1"
    assert kw["ssl"] is not None and kw["connect_timeout"] == 10
    assert kw["autocommit"] is True  # audit fixes B2: each read sees the latest copy
    assert db_sha() == before


def test_mysql_error_warns_type_only_and_uses_sqlite(monkeypatch, sqlite_page):
    def failing_connect(**kw):
        raise pymysql.err.OperationalError(2003, "Can't connect to db.example.test (password S3cret#pw=x)")

    monkeypatch.setattr(pymysql, "connect", failing_connect)
    at = render(FILLED)
    warnings = [w.value for w in at.warning if "class database" in w.value]
    assert warnings and set(warnings) == {
        "The class database could not be reached (OperationalError); showing the local copy."}
    shown = " ".join(str(e.value) for e in list(at.warning) + list(at.caption) + list(at.markdown))
    assert "db.example.test" not in shown and "S3cret" not in shown and "Can't connect" not in shown
    assert source_lines(at) == [SOURCE_LOCAL]
    assert page(at) == sqlite_page


def test_source_lines_match_am_playbook():
    text = (ROOT / "AM_PLAYBOOK.md").read_text(encoding="utf-8")
    assert f'"{SOURCE_MYSQL}"' in text and f'"{SOURCE_LOCAL}"' in text
    app = (ROOT / "app" / "dashboard.py").read_text(encoding="utf-8")
    assert f'"{SOURCE_MYSQL}"' in app and f'"{SOURCE_LOCAL}"' in app


# ---------- audit fixes, 2026-11-29 ----------
def _const(name: str):
    import ast
    source = (ROOT / "app" / "dashboard.py").read_text(encoding="utf-8")
    return next(ast.literal_eval(n.value) for n in ast.walk(ast.parse(source))
                if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == name)


def test_footer_matches_playbook():
    """A2: the footer is AM_PLAYBOOK.md section 7 word for word, with the F9 rent-check wording."""
    playbook = (ROOT / "AM_PLAYBOOK.md").read_text(encoding="utf-8")
    line = next(x for x in playbook.splitlines() if x.startswith("- Footer: "))
    footer = _const("FOOTER")
    assert line == f'- Footer: "{footer}"'
    assert "Rent check (F9): HUD FY2026 Fair Market Rents." in footer
    assert "Market rents: HUD" not in footer + playbook


def chart_months(at: AppTest) -> list:
    """The x values (months) of the bar trace of every profit chart on the page."""
    import json
    charts = at.get("plotly_chart")
    assert len(charts) == 3  # one per property
    return [json.loads(c.proto.spec)["data"][0]["x"] for c in charts]


def test_charts_stop_at_the_picked_month_september():
    """B1: picking September 2026 shows no October bar."""
    at = render(EMPTY, month="2026-09")
    assert at.title[0].value == "Results for September 2026"
    for xs in chart_months(at):
        assert xs == ["Jul 2026", "Aug 2026", "Sep 2026"]


def test_charts_october_still_shows_jul_to_oct():
    at = render(EMPTY, month="2026-10")
    for xs in chart_months(at):
        assert xs == ["Jul 2026", "Aug 2026", "Sep 2026", "Oct 2026"]


def test_late_rent_current_bucket_says_not_yet_late(monkeypatch):
    """B4: a balance owed with days_past_due 0 (bucket "current") reads "Not yet late" and sorts last."""
    import dashboard_db

    def fake_connect(**kw):
        con = FakeMySQL()
        con.rewrite[dashboard_db.QUERIES["late"]] = (
            "SELECT * FROM late_units UNION ALL SELECT '2026-10', 'P1', 'P1-999', 100.0, 0, 'current'")
        return con

    monkeypatch.setattr(pymysql, "connect", fake_connect)
    at = render(FILLED)
    late = at.dataframe[0].value
    assert list(late["Unit"])[-1] == "P1-999"
    assert list(late["How late"])[-1] == "Not yet late"
    assert late["How late"].notna().all() and (late["How late"] != "").all()


def test_mysql_connection_is_autocommit(monkeypatch):
    import dashboard_db
    made = []
    monkeypatch.setattr(pymysql, "connect", lambda **kw: made.append(kw) or object())
    monkeypatch.setattr(dashboard_db, "mysql_settings", lambda: FILLED)
    st.cache_resource.clear()
    dashboard_db.mysql_connection()
    st.cache_resource.clear()
    assert made and made[0]["autocommit"] is True


class _ClearStub:
    """Stands in for the cached mysql_connection: returns one connection, records .clear()."""

    def __init__(self, con):
        self.con, self.cleared = con, 0

    def __call__(self):
        return self.con

    def clear(self):
        self.cleared += 1


def test_two_reads_run_one_at_a_time(monkeypatch):
    """B2: the shared connection is used by one read at a time (ping + all queries)."""
    import threading
    import time

    import dashboard_db

    class SlowCon(FakeMySQL):
        def __init__(self):
            super().__init__()
            self.active = self.most = 0
            self.guard = threading.Lock()

        def ping(self, reconnect=False):
            with self.guard:
                self.active += 1
                self.most = max(self.most, self.active)
            time.sleep(0.05)

        def cursor(self):
            outer = self

            class Cur(FakeCursor):
                def __exit__(self, *a):
                    with outer.guard:
                        outer.active -= 1
                    return False
            return Cur(self)

    con = SlowCon()
    monkeypatch.setattr(dashboard_db, "mysql_connection", _ClearStub(con))
    results = []
    threads = [threading.Thread(target=lambda: results.append(dashboard_db._read_locked())) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    assert len(results) == 2 and all(set(r) == set(dashboard_db.QUERIES) for r in results)
    assert con.most == 1  # never two reads on the connection at once
    con.close()


def test_read_error_closes_and_clears_the_connection(monkeypatch):
    import dashboard_db

    class BrokenCon(FakeMySQL):
        def cursor(self):
            raise pymysql.err.OperationalError(2013, "Lost connection")

    con = BrokenCon()
    stub = _ClearStub(con)
    monkeypatch.setattr(dashboard_db, "mysql_connection", stub)
    with pytest.raises(pymysql.err.OperationalError):
        dashboard_db._read_locked()
    assert con.closed and stub.cleared == 1


def test_read_cache_is_one_minute():
    source = (ROOT / "scripts" / "dashboard_db.py").read_text(encoding="utf-8")
    assert "@st.cache_data(ttl=60)\ndef read_mysql" in source
    assert "ttl=600" not in source + (ROOT / "app" / "dashboard.py").read_text(encoding="utf-8")


def _no_local_db(monkeypatch):
    import pathlib

    import dashboard_db
    real = pathlib.Path.exists
    monkeypatch.setattr(pathlib.Path, "exists",
                        lambda self, *a, **k: False if self == dashboard_db.DB else real(self, *a, **k))


def test_online_mysql_failure_without_local_copy(monkeypatch):
    """B2: secrets filled in, MySQL fails, no db/portfolio.db (the online app): the try-again message."""
    def failing_connect(**kw):
        raise pymysql.err.OperationalError(2003, "Can't connect to db.example.test")

    monkeypatch.setattr(pymysql, "connect", failing_connect)
    _no_local_db(monkeypatch)
    st.cache_data.clear()
    st.cache_resource.clear()
    at = AppTest.from_file(APP, default_timeout=60)
    for k, v in FILLED.items():
        at.secrets[k] = v
    at.run()
    assert not at.exception
    assert [e.value for e in at.error] == ["The class database could not be reached; please try again in a minute."]
    assert not [w for w in at.warning if "showing the local copy" in w.value]
    assert "db.example.test" not in " ".join(e.value for e in at.error)


# ---------- outside-person test changes (Lan, 2026-12-01) ----------
def scorecard(at: AppTest) -> str:
    """The scorecard table's HTML (the markdown block holding the "Loan safety cushion" header)."""
    return next(m.value for m in at.markdown if "Loan safety cushion</th>" in m.value)


def test_scorecard_shows_loan_payment_per_property():
    """Each property's stored monthly_payment, under the loan safety cushion chip (October 2026)."""
    table = scorecard(render(EMPTY))
    for amount in ("38,224", "71,042", "107,261"):  # Halden Flats, Larkspur Yard, Corvel Heights
        assert table.count(f"loan payment &#36;{amount} this month") == 1
    assert table.count("loan payment") == 3  # one per property, no new column
    assert "Loan payment</th>" not in table


def test_loan_payment_line_hidden_when_missing(monkeypatch):
    """A missing monthly_payment shows nothing extra (never "nan" or "$0")."""
    import dashboard_db
    real = dashboard_db.read_db

    def read_without_p3_payment():
        d = real()
        d["pm"] = d["pm"].copy()
        d["pm"].loc[d["pm"].property_id == "P3", "monthly_payment"] = None
        return d

    monkeypatch.setattr(dashboard_db, "read_db", read_without_p3_payment)
    table = scorecard(render(EMPTY))
    assert table.count("loan payment") == 2
    assert "&#36;107,261" not in table and "nan" not in table.lower()


def test_whole_portfolio_label_is_bold():
    at = render(EMPTY)
    assert any("<b>Whole portfolio:</b> profit before the loan &#36;291,936 (-6.7% vs plan); "
               "loan safety cushion 1.39x" in m.value for m in at.markdown)


def test_loan_payment_line_in_playbook():
    playbook = (ROOT / "AM_PLAYBOOK.md").read_text(encoding="utf-8")
    line = next(x for x in playbook.splitlines() if x.startswith("- Loan payment line and bold portfolio label"))
    assert "(Lan, 2026-12-01, outside-person test)" in line and '"loan payment $X this month"' in line


def test_laptop_without_database_still_says_no_database_yet(monkeypatch):
    _no_local_db(monkeypatch)
    st.cache_data.clear()
    st.cache_resource.clear()
    at = AppTest.from_file(APP, default_timeout=60)
    for k, v in EMPTY.items():
        at.secrets[k] = v
    at.run()
    assert not at.exception
    assert len(at.error) == 1 and at.error[0].value.startswith("No database yet")
