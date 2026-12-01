"""Step 4: copy and normalize one validated month into work/runs/<run-id>/ (raw stays untouched).

run-id = <YYYY-MM>_<YYYYMMDD-HHMMSS>. Runs validate first and refuses on any STOP; all normalizing
happens in memory before the run folder is created, so a failure saves nothing.

Normalizing: trim spaces; status, category and line_item lowercased; numbers parsed (lease_rent stays
blank for a vacant unit with no lease; any other blank or non-number is a STOP that validate.py
already reports, and is refused here again as a CleanError, never a traceback); dates as YYYY-MM-DD;
property_id and month added. Notes are copied verbatim as data, with note_check = "suspicious note, ignored" where it applies.

Run: .venv\\Scripts\\python.exe scripts\\clean.py data\\raw\\2026-10
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

from pipeline_common import (FIXED_LINES, RAW, RUNS, STATUSES, SUSPICIOUS_RESULT, is_suspicious,
                             load_reference, os_name, read_csv_text, rr_name)
from validate import report, validate_month


class CleanError(Exception):
    """Data that passed section 5 but cannot be normalized safely (stop and report)."""


def _date(series: pd.Series, label: str) -> pd.Series:
    s = series.str.strip()
    parsed = pd.to_datetime(s.replace("", None), format="%Y-%m-%d", errors="coerce")
    bad = s[(s != "") & parsed.isna()]
    if len(bad):
        raise CleanError(f"{label}: dates not in YYYY-MM-DD: {bad.tolist()[:5]}")
    return parsed.dt.strftime("%Y-%m-%d").fillna("")


def _numbers(series: pd.Series, keys: pd.Series, label: str, col: str, blank_ok=None) -> pd.Series:
    """Parse one number column; a blank (unless blank_ok for that row) or a non-number raises CleanError
    naming the file, the units or lines and the column (AM_PLAYBOOK.md section 5, Lan 2026-11-28)."""
    text = series.str.strip()
    vals = pd.to_numeric(text, errors="coerce")
    empty = text == ""
    allowed = empty & blank_ok if blank_ok is not None else empty & False
    bad = (vals.isna() & ~allowed) | (vals.abs() == float("inf"))
    if bad.any():
        shown = [f"{k} ({v!r})" for k, v in zip(keys[bad], text[bad])][:5]
        raise CleanError(f"{label}: {col} is blank or not a number on {', '.join(shown)}")
    return vals


def _whole(vals: pd.Series, keys: pd.Series, label: str, col: str) -> pd.Series:
    """Backstop for .astype(int) (review F6/F7): a fraction would be cut silently, so it is a CleanError.
    validate.py already STOPs on it (days_past_due 0 or more, bedrooms 0-4) before clean runs."""
    bad = vals % 1 != 0
    if bad.any():
        shown = [f"{k} ({v!r})" for k, v in zip(keys[bad], vals[bad])][:5]
        raise CleanError(f"{label}: {col} is not a whole number on {', '.join(shown)}")
    return vals.astype(int)


def normalize_rent_roll(rr: pd.DataFrame, pid: str, month: str) -> pd.DataFrame:
    label = f"{month}/{rr_name(pid)}"
    ids = rr["unit_id"].str.strip()
    out = pd.DataFrame({"month": month, "property_id": pid, "unit_id": ids})
    out["bedrooms"] = _whole(_numbers(rr["bedrooms"], ids, label, "bedrooms"), ids, label, "bedrooms")
    out["status"] = rr["status"].str.strip().str.lower()
    unknown = sorted(set(out["status"]) - STATUSES)
    if unknown:
        raise CleanError(f"{label}: unknown status {unknown} (allowed: occupied, vacant, notice)")
    out["lease_start"] = _date(rr["lease_start"], label)
    out["lease_end"] = _date(rr["lease_end"], label)
    out["lease_rent"] = _numbers(rr["lease_rent"], ids, label, "lease_rent", blank_ok=out["status"] == "vacant")
    for c in ["market_rent", "charged_this_month", "paid_this_month", "balance_owed"]:
        out[c] = _numbers(rr[c], ids, label, c)
    out["days_past_due"] = _whole(_numbers(rr["days_past_due"], ids, label, "days_past_due"), ids, label,
                                  "days_past_due")
    out["notes"] = rr["notes"]
    out["note_check"] = [SUSPICIOUS_RESULT if is_suspicious(n) else "" for n in rr["notes"]]
    return out


def normalize_statement(st: pd.DataFrame, pid: str, month: str) -> pd.DataFrame:
    label = f"{month}/{os_name(pid)}"
    lines = st["line_item"].str.strip().str.lower()
    out = pd.DataFrame({"month": month, "property_id": pid, "line_item": lines,
                        "category": st["category"].str.strip().str.lower(),
                        "actual": _numbers(st["actual"], lines, label, "actual")})
    counts = out["line_item"].value_counts()
    missing = [k for k in FIXED_LINES if k not in counts]
    doubled = sorted(counts[counts > 1].index)
    if missing or doubled:
        raise CleanError(f"{label}: fixed lines missing {missing} or repeated {doubled}")
    wrong = out[out["category"] != out["line_item"].map(FIXED_LINES)]
    if len(wrong):
        raise CleanError(f"{label}: wrong category on {wrong['line_item'].tolist()}")
    return out


def read_month(folder: Path) -> dict:
    """Normalize every property's files for a month, in memory. Returns {pid: (rent_roll, statement)}."""
    month = folder.name
    return {pid: (normalize_rent_roll(read_csv_text(folder / rr_name(pid)), pid, month),
                  normalize_statement(read_csv_text(folder / os_name(pid)), pid, month))
            for pid in load_reference()["properties"].index}


def clean_month(folder, runs_dir: Path = RUNS, now: datetime | None = None, quiet: bool = False):
    """Validate, normalize and write the run folder. Returns its Path, or None if the month STOPs."""
    folder = Path(folder)
    problems, notes, checksums = validate_month(folder)
    if not quiet:
        report(folder, problems, notes)
    if problems:
        return None
    data = read_month(folder)  # may raise CleanError before anything is written

    now = now or datetime.now()
    run_id = f"{folder.name}_{now:%Y%m%d-%H%M%S}"
    run_dir = Path(runs_dir) / run_id
    (run_dir / "clean").mkdir(parents=True, exist_ok=False)
    for pid, (rr, st) in data.items():
        rr.to_csv(run_dir / "clean" / rr_name(pid), index=False)
        st.to_csv(run_dir / "clean" / os_name(pid), index=False)
    try:
        raw_folder = str(folder.resolve().relative_to(RAW.parents[1]))
    except ValueError:
        raw_folder = str(folder.resolve())
    meta = {"run_id": run_id, "month": folder.name, "raw_folder": raw_folder,
            "created_at": now.isoformat(timespec="seconds"), "checksums": checksums,
            "suspicious_notes": notes}
    (run_dir / "validation.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    if not quiet:
        print(f"Cleaned into {run_dir}")
    return run_dir


def main(argv) -> int:
    if len(argv) != 2:
        print("usage: clean.py <month folder>")
        return 2
    try:
        run_dir = clean_month(argv[1])
    except CleanError as e:
        print(f"STOP: {e}; nothing was saved.")
        return 1
    except Exception as e:  # bad data must never end in a traceback (AM_PLAYBOOK.md section 5)
        print(f"STOP: could not clean {Path(argv[1]).name}: {type(e).__name__}: {e}; nothing was saved.")
        return 1
    return 0 if run_dir else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
