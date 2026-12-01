"""Where the dashboard reads its rows (moved out of app/dashboard.py, audit fixes 2026-11-29, so it can be
tested without starting the page; the page and its figures are unchanged).

- read_db(): db/portfolio.db opened read-only (file:...?mode=ro), exactly as before.
- read_mysql(): the class MySQL database (a copy of db/portfolio.db made by scripts/copy_to_mysql.py),
  SELECT only, cached 60 seconds so a new copy shows within a minute. One shared cached pymysql connection
  over TLS (encrypted, server certificate not verified), opened with autocommit=True so each read sees the
  latest committed copy. A lock lets only one read use that shared connection at a time (ping + queries).
  On any error the connection is closed and the cached one cleared, then the error is raised again.
"""
import sqlite3
import threading
from pathlib import Path

import pandas as pd
import pymysql
import streamlit as st

from mysql_change_password import tls_context
from pipeline_common import DB_KEYS

DB = Path(__file__).resolve().parents[1] / "db" / "portfolio.db"

# The same queries for both sources.
QUERIES = {
    "props": "SELECT property_id, name, units FROM properties ORDER BY property_id",
    "pm": "SELECT * FROM property_month",
    "flags": "SELECT * FROM flags",
    "lines": "SELECT * FROM line_items",
    "late": "SELECT * FROM late_units",
}

_LOCK = threading.Lock()


def read_db(db: Path = DB) -> dict:
    """The local SQLite file, opened read-only."""
    con = sqlite3.connect(f"file:{Path(db).as_posix()}?mode=ro", uri=True)
    try:
        return {k: pd.read_sql(sql, con) for k, sql in QUERIES.items()}
    finally:
        con.close()


def mysql_settings():
    """The five DB_ keys from the Streamlit secrets, or None when the secrets are missing or any is empty."""
    try:
        s = {k: str(st.secrets.get(k, "") or "").strip() for k in DB_KEYS}
    except Exception:  # no secrets file at all (StreamlitSecretNotFoundError)
        return None
    return s if all(s.values()) else None


@st.cache_resource
def mysql_connection():
    s = mysql_settings()
    # Encrypted (TLS), but the server certificate is not verified (same as scripts/db_check.py).
    return pymysql.connect(host=s["DB_HOST"], port=int(s["DB_PORT"]), user=s["DB_USER"],
                           password=s["DB_PASSWORD"], database=s["DB_NAME"], ssl=tls_context(),
                           connect_timeout=10, autocommit=True)


def _read_locked() -> dict:
    """Ping + every query on the shared connection, one read at a time. On any error: close the
    connection, clear the cached one, raise again."""
    with _LOCK:
        con = mysql_connection()
        try:
            con.ping(reconnect=True)
            out = {}
            with con.cursor() as cur:
                for k, sql in QUERIES.items():
                    cur.execute(sql)
                    cols = [c[0] for c in cur.description]
                    out[k] = pd.DataFrame(list(cur.fetchall()), columns=cols)
            return out
        except Exception:
            try:
                con.close()
            except Exception:
                pass
            mysql_connection.clear()
            raise


@st.cache_data(ttl=60)
def read_mysql() -> dict:
    """The class MySQL database (a copy of db/portfolio.db), SELECT only."""
    return _read_locked()
