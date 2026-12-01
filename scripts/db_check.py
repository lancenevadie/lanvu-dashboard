"""Step 11: check the class MySQL login from .env (DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME).

Connects with pymysql over SSL, runs SELECT USER(), DATABASE(), prints the two values and "Login OK",
then closes the connection. The connection is encrypted, but the server certificate is not verified.
On any problem it prints ONE plain line: which key is empty, that DB_PORT is not a whole number, or
the error type (e.g. "Login failed: OperationalError"). It never prints the password or the full
exception text (a driver message could echo connection details).

Lan runs it himself, in plain PowerShell (never inside Claude Code), from the project folder:
    .venv\\Scripts\\python.exe scripts\\db_check.py
"""
import pymysql

from mysql_change_password import TLS_NOTE, tls_context
from pipeline_common import DB_KEYS, read_env


def check(env: dict, connect=pymysql.connect) -> int:
    """0 = Login OK; 1 = a missing value or a failed login (one plain line printed)."""
    values = {k: (env.get(k) or "").strip() for k in DB_KEYS}
    empty = [k for k in DB_KEYS if not values[k]]
    if empty:
        print(f"Missing value in .env: {', '.join(empty)}")
        return 1
    if not values["DB_PORT"].isdigit():
        print("DB_PORT in .env is not a whole number")
        return 1
    con = None
    try:
        con = connect(host=values["DB_HOST"], port=int(values["DB_PORT"]), user=values["DB_USER"],
                      password=values["DB_PASSWORD"], database=values["DB_NAME"], ssl=tls_context(),
                      connect_timeout=10)
        with con.cursor() as cur:
            cur.execute("SELECT USER(), DATABASE()")
            account, database = cur.fetchone()
    except Exception as e:  # type only: never the message text, never the password
        print(f"Login failed: {type(e).__name__}")
        return 1
    finally:
        if con is not None:
            try:
                con.close()
            except Exception:
                pass
    print(TLS_NOTE)
    print(f"Account: {account}")
    print(f"Database: {database}")
    print("Login OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(check(read_env()))
