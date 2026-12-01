"""Step 4: write one calculated run into db/portfolio.db (SQLite).

Asks "Write <month> to the database? (yes/no)" and writes nothing unless the answer is yes.
The answer must be typed by a person: run from the command line, or with the default `ask=input`,
it refuses (and writes nothing) unless stdin is an interactive terminal, so an agent or a pipe
(echo yes | ...) can never approve a load (Step 7, Codex review).
Before asking, it re-runs the reviewer check (review_figures.review, read-only) on the run folder
(review F2, 2026-11-28): a FAIL or any error prints "Refused: reviewer check failed: <reasons>.
Nothing written." and returns without asking, so a run the reviewer does not PASS is never loaded.
Re-running a month replaces it: in one transaction every table's rows for that month are deleted and
the run's rows inserted. The portfolio is stored as property_id = 'PORTFOLIO' in property_month.
The same transaction also replaces the whole `properties` table (property_id, name, units) from
data/reference/properties.csv, so the dashboard can show names while reading only the database.

Run: .venv\\Scripts\\python.exe scripts\\load.py work\\runs\\<run-id>
"""
import json
import sqlite3
import sys
from pathlib import Path

import pandas as pd

from pipeline_common import DB, REF

SCHEMA = {
    "runs": """run_id TEXT PRIMARY KEY, month TEXT NOT NULL, created_at TEXT, raw_folder TEXT""",
    "property_month": """month TEXT NOT NULL, property_id TEXT NOT NULL, run_id TEXT NOT NULL,
        units INTEGER, occupied_units INTEGER, occupancy REAL, gpr REAL, loss_to_lease REAL,
        loss_to_lease_pct REAL, charged REAL, paid REAL, collections_rate REAL, late_1_30 REAL,
        late_31_60 REAL, late_61_plus REAL, egi REAL, opex REAL, noi REAL, noi_budget REAL,
        noi_variance REAL, noi_variance_pct REAL, monthly_payment REAL, annual_debt_service REAL,
        annualized_noi REAL, annualized_basis TEXT, dscr REAL, min_dscr REAL, cash_flow_after_ds REAL,
        cash_on_cash REAL, equity_invested REAL, PRIMARY KEY (month, property_id)""",
    "line_items": """month TEXT NOT NULL, property_id TEXT NOT NULL, line_item TEXT NOT NULL, category TEXT,
        actual REAL, budget REAL, variance REAL, variance_pct REAL, PRIMARY KEY (month, property_id, line_item)""",
    "flags": """month TEXT NOT NULL, property_id TEXT NOT NULL, flag TEXT NOT NULL, level TEXT, value TEXT,
        action TEXT, detail TEXT, PRIMARY KEY (month, property_id, flag)""",
    "late_units": """month TEXT NOT NULL, property_id TEXT NOT NULL, unit_id TEXT NOT NULL, balance_owed REAL,
        days_past_due INTEGER, bucket TEXT, PRIMARY KEY (month, property_id, unit_id)""",
    "validation_notes": """month TEXT NOT NULL, run_id TEXT NOT NULL, file TEXT, unit_id TEXT, note_text TEXT,
        result TEXT""",
}
# Not month-based: replaced in full on every load (Lan, 2026-11-27).
PROPERTIES_SCHEMA = "property_id TEXT PRIMARY KEY, name TEXT NOT NULL, units INTEGER NOT NULL"
PROPERTIES_COLUMNS = ["property_id", "name", "units"]
CSV_FOR = {"property_month": "metrics.csv", "line_items": "line_items.csv", "flags": "flags.csv",
           "late_units": "late_units.csv"}


def _insert(con, table: str, df: pd.DataFrame) -> None:
    df = df.astype(object).where(df.notna(), None)
    cols = ", ".join(df.columns)
    marks = ", ".join("?" * len(df.columns))
    con.executemany(f"INSERT INTO {table} ({cols}) VALUES ({marks})", df.itertuples(index=False, name=None))


REFUSED = ("Refused: load.py writes to the database only when Lan types the answer in his own terminal "
           "(stdin is not an interactive terminal). Nothing was written.")


def interactive() -> bool:
    try:
        return bool(sys.stdin) and sys.stdin.isatty()
    except (AttributeError, ValueError, OSError):
        return False


def reviewer_problems(run_dir: Path) -> list:
    """[] when review_figures PASSes the run folder; otherwise its DIFF lines (or the error)."""
    try:
        from review_figures import review  # imported here: only a run that reaches the gate needs it
        ok, lines = review(run_dir)
    except Exception as e:  # review() catches its own errors; this is a second net
        return [f"reviewer could not run: {type(e).__name__}: {e}"]
    if ok:
        return []
    return [x for x in lines if x.startswith("DIFF")] or [lines[-1] if lines else "no verdict"]


def load_run(run_dir, db_path: Path = DB, ask=input, ref_dir: Path = REF) -> bool:
    """Return True if written, False if the answer was not yes (or no person could answer)."""
    if ask is input and not interactive():
        print(REFUSED)
        return False
    run_dir = Path(run_dir)
    reasons = reviewer_problems(run_dir)
    if reasons:
        print(f"Refused: reviewer check failed: {'; '.join(reasons)}. Nothing written.")
        return False
    meta = json.loads((run_dir / "validation.json").read_text(encoding="utf-8"))
    month, run_id = meta["month"], meta["run_id"]
    missing = [f for f in list(CSV_FOR.values()) + ["summary.json"] if not (run_dir / f).is_file()]
    if missing:
        raise FileNotFoundError(f"run {run_id} is not calculated yet; missing {missing}")

    answer = ask(f"Write {month} to the database? (yes/no) ")
    if answer.strip().lower() != "yes":
        print(f"Not written. {month} was not saved to the database.")
        return False

    data = {t: pd.read_csv(run_dir / f, keep_default_na=False, na_values=[""]) for t, f in CSV_FOR.items()}
    data["property_month"].insert(2, "run_id", run_id)
    data["runs"] = pd.DataFrame([{k: meta[k] for k in ("run_id", "month", "created_at", "raw_folder")}])
    data["validation_notes"] = pd.DataFrame(
        [{"month": month, "run_id": run_id, "file": n["file"], "unit_id": n["unit_id"],
          "note_text": n["note"], "result": n["result"]} for n in meta["suspicious_notes"]],
        columns=["month", "run_id", "file", "unit_id", "note_text", "result"])

    properties = pd.read_csv(Path(ref_dir) / "properties.csv")[PROPERTIES_COLUMNS]

    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    try:
        with con:  # one transaction: all or nothing
            for t, cols in SCHEMA.items():
                con.execute(f"CREATE TABLE IF NOT EXISTS {t} ({cols})")
            for t in SCHEMA:
                con.execute(f"DELETE FROM {t} WHERE month = ?", (month,))
            for t, df in data.items():
                _insert(con, t, df)
            con.execute(f"CREATE TABLE IF NOT EXISTS properties ({PROPERTIES_SCHEMA})")
            con.execute("DELETE FROM properties")
            _insert(con, "properties", properties)
    finally:
        con.close()
    print(f"Written: {month} (run {run_id}) to {db_path}; any earlier load of {month} was replaced; properties table refreshed.")
    return True


def main(argv) -> int:
    if len(argv) != 2:
        print("usage: load.py <run folder>")
        return 2
    if not interactive():
        print(REFUSED)
        return 1
    return 0 if load_run(argv[1]) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
