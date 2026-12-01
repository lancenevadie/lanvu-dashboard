import sys
from pathlib import Path

import pymysql
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


class RealDatabaseBlocked(RuntimeError):
    pass


def _no_real_database(*args, **kwargs):
    raise RealDatabaseBlocked("tests never connect to a real database")


@pytest.fixture(autouse=True)
def no_real_mysql(monkeypatch):
    """Step 11 Part B: no test may reach the class MySQL database. Streamlit's AppTest reads the project's
    .streamlit/secrets.toml whenever at.secrets is empty (streamlit/testing/v1/app_test.py), so once Lan
    fills it in, a dashboard test would otherwise connect. Code that calls pymysql.connect at run time
    (the dashboard) gets this error instead and falls back to SQLite; tests that need MySQL pass a fake."""
    monkeypatch.setattr(pymysql, "connect", _no_real_database)
    monkeypatch.setattr(pymysql, "Connect", _no_real_database, raising=False)
