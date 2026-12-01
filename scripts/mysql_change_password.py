"""One-time helper: change the class MySQL password (ITOM 4336 cloud bonus).

Host, port and username come from .env when Lan has filled them in there (DB_HOST, DB_PORT, DB_USER);
any that are empty are asked in the terminal (port: 25060 when empty). The CURRENT and NEW passwords are
always asked in the terminal with getpass (hidden while you type); they are never read from or written to
any file, and never printed. At the end it prints the account name and the database it connected as.
The connection is encrypted, but the server certificate is not verified.

Lan runs it himself, in plain PowerShell (never inside Claude Code), from the project folder:
    .venv\\Scripts\\python.exe scripts\\mysql_change_password.py
"""
import getpass
import ssl

import pymysql

from pipeline_common import read_env

DEFAULT_PORT = 25060
TLS_NOTE = "The connection is encrypted, but the server certificate is not verified."


def login_values(env: dict, ask=input) -> tuple:
    """(host, port, user): from .env when filled in, otherwise asked in the terminal."""
    host = (env.get("DB_HOST") or "").strip() or ask("Server (host) from the professor's email: ").strip()
    user = (env.get("DB_USER") or "").strip() or ask("Username: ").strip()
    port_text = (env.get("DB_PORT") or "").strip() or str(DEFAULT_PORT)
    if not port_text.isdigit():
        raise SystemExit("DB_PORT in .env is not a whole number. Nothing changed.")
    return host, int(port_text), user


def tls_context() -> ssl.SSLContext:
    # The connection is encrypted (TLS), but the server certificate is NOT verified:
    # the class server uses its own certificate, so hostname and certificate checks are off.
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx


def main(env=None, ask=input, secret=getpass.getpass, connect=pymysql.connect) -> int:
    host, port, user = login_values(read_env() if env is None else env, ask)
    current = secret("Current password (hidden): ")
    new = secret("New password (hidden): ")
    again = secret("New password again (hidden): ")
    if new != again:
        raise SystemExit("The two new passwords do not match. Nothing changed.")
    if not new or any(ch in new for ch in "'\"\\"):
        raise SystemExit("Use a non-empty password without quotes or backslashes. Nothing changed.")

    print(TLS_NOTE)
    ctx = tls_context()
    con = connect(host=host, port=port, user=user, password=current, database=user, ssl=ctx)
    try:
        with con.cursor() as cur:
            cur.execute("ALTER USER USER() IDENTIFIED BY %s", (new,))
        con.commit()
    finally:
        con.close()

    con = connect(host=host, port=port, user=user, password=new, database=user, ssl=ctx)
    try:
        with con.cursor() as cur:
            cur.execute("SELECT USER(), DATABASE()")
            account, database = cur.fetchone()
    finally:
        con.close()
    print(f"Password changed and checked. Connected as: {account}, database: {database}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
