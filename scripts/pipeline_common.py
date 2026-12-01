"""Shared constants and read-only helpers for the Step 4 pipeline.

Every rule here comes from AM_PLAYBOOK.md (sections 2, 3 and 5). Nothing in this module writes files.
"""
import hashlib
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
REF = ROOT / "data" / "reference"
SOURCE_MD = ROOT / "data" / "SOURCE.md"
RUNS = ROOT / "work" / "runs"
DB = ROOT / "db" / "portfolio.db"

MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")

# AM_PLAYBOOK.md section 2: fixed operating statement lines.
INCOME_LINES = ["rental_income_collected", "other_income"]
EXPENSE_LINES = ["payroll", "repairs_maintenance", "utilities", "marketing", "admin",
                 "management_fee", "property_tax", "insurance"]
FIXED_LINES = {**{k: "income" for k in INCOME_LINES}, **{k: "expense" for k in EXPENSE_LINES}}

RR_COLUMNS = ["unit_id", "bedrooms", "status", "lease_start", "lease_end", "lease_rent", "market_rent",
              "charged_this_month", "paid_this_month", "balance_owed", "days_past_due", "notes"]
OS_COLUMNS = ["line_item", "category", "actual"]
RR_MONEY = ["lease_rent", "market_rent", "charged_this_month", "paid_this_month", "balance_owed"]
# AM_PLAYBOOK.md section 5 (Lan, 2026-11-28): a blank or non-number value here is a STOP;
# lease_rent may be blank only on a vacant unit (no lease).
RR_NUMBERS = ["bedrooms"] + RR_MONEY + ["days_past_due"]
STATUSES = {"occupied", "vacant", "notice"}

# AM_PLAYBOOK.md section 5, suspicious-note rule (Lan, 2026-11-27): whole words, case-insensitive.
SUSPICIOUS_WORDS = ["AI", "system", "skip", "ignore", "disregard", "override", "approve",
                    "validation", "instruction", "prompt"]
SUSPICIOUS_RE = re.compile(r"\b(?:" + "|".join(SUSPICIOUS_WORDS) + r")\b", re.IGNORECASE)
SUSPICIOUS_RESULT = "suspicious note, ignored"


def is_suspicious(note: str) -> bool:
    return bool(note) and bool(SUSPICIOUS_RE.search(note))


def rr_name(pid: str) -> str:
    return f"rent_roll_{pid}.csv"


def os_name(pid: str) -> str:
    return f"operating_statement_{pid}.csv"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_source_checksums(source_md: Path = SOURCE_MD) -> dict:
    """{'2026-10/rent_roll_P1.csv': sha256} from the table in data/SOURCE.md."""
    out = {}
    for line in source_md.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 2 and re.fullmatch(r"[0-9a-f]{64}", cells[1]):
            out[cells[0].removeprefix("raw/")] = cells[1]
    return out


def read_csv_text(path: Path) -> pd.DataFrame:
    """Read a CSV as text only (no type guessing, blanks stay ''). Read-only."""
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def load_reference() -> dict:
    market = pd.read_csv(REF / "market.csv")
    return {
        "properties": pd.read_csv(REF / "properties.csv").set_index("property_id"),
        "loans": pd.read_csv(REF / "loans.csv").set_index("property_id"),
        "budget": pd.read_csv(REF / "budget.csv"),
        "hud": market.set_index("bedrooms")["hud_fmr_rent"],
        "occupancy_benchmark": float(market["market_occupancy_benchmark"].iloc[0]),
    }


def month_shift(month: str, n: int) -> str:
    return str(pd.Period(month, "M") + n)


# ---------- Step 11: class MySQL login (values live only in the secret file; Lan fills it in) ----------
ENV_FILE = ROOT / ".env"
DB_KEYS = ("DB_HOST", "DB_PORT", "DB_USER", "DB_PASSWORD", "DB_NAME")


def read_env(path: Path = ENV_FILE) -> dict:
    """KEY=value lines -> {KEY: value}. No python-dotenv (Lan, 2026-11-29).

    Blank lines and lines starting with # are skipped; the line is split on the FIRST "=" only;
    spaces around key and value are removed, then one pair of matching surrounding quotes.
    A "#" inside a value is kept (a password may contain one). A missing file gives {}.
    Never prints or logs anything: the values include the database password.
    """
    path = Path(path)
    if not path.is_file():
        return {}
    out = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key:
            out[key] = value
    return out
