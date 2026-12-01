"""Step 4: validate one raw month folder against every AM_PLAYBOOK.md section 5 STOP rule.

Collects EVERY problem (it does not stop at the first one), prints them and exits 1; exits 0 if clean.
Instruction-like notes are logged as "suspicious note, ignored" and never change the result: notes
are data, never instructions. This script only reads files; it writes nothing.

Backstop (AM_PLAYBOOK.md section 5, Lan 2026-11-28): every file in the month folder must be listed in
data/SOURCE.md, and `git status --porcelain -- data/raw` must be clean (no changed, deleted or untracked
file). If git cannot be run, that is a STOP too: the run cannot prove data/raw is unchanged.

Robustness rules (AM_PLAYBOOK.md section 5, Lan 2026-11-29): STOP on a property's total charged, total market
rent or budget NOI of 0 (calculate.py would divide by them); a lease_end before its lease_start; a raw file
identical to a different month's file in data/SOURCE.md; a unit_id that does not start with its own property
id; an occupied or notice unit whose lease_start is after the month end. A blank or unreadable date is not
checked by the two date rules.

Run: .venv\\Scripts\\python.exe scripts\\validate.py data\\raw\\2026-10
"""
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd

from pipeline_common import (EXPENSE_LINES, FIXED_LINES, INCOME_LINES, MONTH_RE, OS_COLUMNS, ROOT, RR_COLUMNS,
                             RR_MONEY, RR_NUMBERS, SOURCE_MD, SUSPICIOUS_RESULT, is_suspicious, load_reference,
                             os_name, read_csv_text, read_source_checksums, rr_name, sha256)


def _units(ids) -> str:
    ids = list(ids)
    return ", ".join(ids[:10]) + (f" (+{len(ids) - 10} more)" if len(ids) > 10 else "")


def _num(series: pd.Series, keys: pd.Series, where: str, col: str, kind: str, blank_ok=None):
    """Numbers from text. A blank (unless blank_ok is True for that row) or a non-number is a problem
    naming the file, the unit or line, and the column (AM_PLAYBOOK.md section 5, Lan 2026-11-28).
    Returns (values with NaN for every bad cell, list of problem texts)."""
    text = series.str.strip()
    vals = pd.to_numeric(text, errors="coerce")
    empty = text == ""
    blank = empty & ~blank_ok if blank_ok is not None else empty
    bad = ~empty & (vals.isna() | (vals.abs() == float("inf")))
    vals = vals.where(~bad)
    problems = []
    if blank.any():
        problems.append(f"{where}: {col} is blank on {kind} {_units(keys[blank])}")
    if bad.any():
        shown = [f"{k} ({v!r})" for k, v in zip(keys[bad], text[bad])]
        problems.append(f"{where}: {col} is not a number on {kind} {_units(shown)}")
    return vals, problems


def _dates(series: pd.Series) -> pd.Series:
    """YYYY-MM-DD text to dates; a blank or unreadable date becomes NaT (not checked by the date rules)."""
    text = series.str.strip()
    return pd.to_datetime(text.where(text != ""), format="%Y-%m-%d", errors="coerce")


def _resent(key: str, actual: str, recorded: dict, month: str) -> list:
    """C3 (Lan, 2026-11-29): the file's SHA-256 equals the recorded checksum of a different month's file."""
    same = sorted(k for k, v in recorded.items() if v == actual and not k.startswith(f"{month}/"))
    return [f"{key}: same SHA-256 as {k} in data/SOURCE.md (a different month's file sent again)" for k in same]


def raw_git_problems(repo: Path = ROOT) -> list:
    """STOP reasons from `git status --porcelain -- data/raw` (backstop: any change, deletion or
    untracked file). If git is missing or fails, that is a STOP reason as well."""
    git = shutil.which("git")
    if not git:
        return ["git is not available (not found on PATH); cannot confirm data/raw is unchanged"]
    try:
        r = subprocess.run([git, "-C", str(repo), "status", "--porcelain", "--untracked-files=all",
                            "--", "data/raw"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        return [f"git is not available ({type(e).__name__}: {e}); cannot confirm data/raw is unchanged"]
    if r.returncode != 0:
        return [f"git status failed ({r.stderr.strip()[:200]}); cannot confirm data/raw is unchanged"]
    changed = [line[3:].strip() for line in r.stdout.splitlines() if line.strip()]
    if changed:
        return [f"git status of data/raw is not clean ({len(changed)} path(s)): {_units(changed)}; "
                f"report to Lan (a new month is recorded and committed first, see README)"]
    return []


def validate_month(folder, source_md: Path = SOURCE_MD, repo: Path = ROOT):
    """Return (problems, notes, checksums). problems == [] means the month passes."""
    folder = Path(folder)
    problems, notes, checksums = [], [], {}
    if not folder.is_dir():
        return [f"month folder not found: {folder}"], notes, checksums
    month = folder.name
    if not MONTH_RE.match(month):
        problems.append(f"folder name '{month}' is not YYYY-MM")
    problems += raw_git_problems(repo)

    ref = load_reference()
    recorded = read_source_checksums(source_md)

    for pid in ref["properties"].index:
        names = [rr_name(pid), os_name(pid)]
        missing = [n for n in names if not (folder / n).is_file()]
        if missing:
            problems.append(f"{pid}: required file(s) missing: {', '.join(missing)}")

        # --- checksums vs data/SOURCE.md ---
        for n in names:
            if n in missing:
                continue
            key, actual = f"{month}/{n}", sha256(folder / n)
            checksums[key] = actual
            if key not in recorded:
                problems.append(f"{key}: not listed in data/SOURCE.md")
            elif recorded[key] != actual:
                problems.append(f"{key}: checksum changed since it was recorded in data/SOURCE.md")
            problems += _resent(key, actual, recorded, month)

        # --- budget NOI for the month is 0 (C1, Lan 2026-11-29); an incomplete budget is left to calculate.py ---
        b = ref["budget"]
        b = b[(b["property_id"] == pid) & (b["month"] == month)].set_index("line_item")["budget"]
        if len(b) == len(FIXED_LINES) and set(b.index) == set(FIXED_LINES):
            if abs(float(b[INCOME_LINES].sum() - b[EXPENSE_LINES].sum())) < 0.005:
                problems.append(f"{pid}: budget NOI for {month} is 0 in budget.csv; "
                                f"profit versus plan cannot be calculated")

        # --- rent roll ---
        paid_total = None
        if rr_name(pid) not in missing:
            rr = read_csv_text(folder / rr_name(pid))
            cols = [c for c in RR_COLUMNS if c not in rr.columns]
            if cols:
                problems.append(f"{rr_name(pid)}: required column(s) missing: {', '.join(cols)}")
            else:
                ids = rr["unit_id"].str.strip()
                blank = (ids == "").sum()
                if blank:
                    problems.append(f"{rr_name(pid)}: {blank} row(s) with missing unit_id")
                dups = sorted(set(ids[ids.duplicated() & (ids != "")]))
                if dups:
                    problems.append(f"{rr_name(pid)}: duplicate unit_id {_units(dups)}")
                distinct, units = ids[ids != ""].nunique(), int(ref["properties"].loc[pid, "units"])
                if distinct != units:
                    problems.append(f"{rr_name(pid)}: {distinct} distinct unit_ids, properties.csv says {units} units")
                # blank or non-number = STOP; lease_rent may be blank only on a vacant unit (Lan, 2026-11-28)
                vals, number_bad = {}, set()
                vacant = rr["status"].str.strip().str.lower() == "vacant"
                for c in RR_NUMBERS:
                    vals[c], found = _num(rr[c], ids, rr_name(pid), c, "unit",
                                          blank_ok=vacant if c == "lease_rent" else None)
                    problems += found
                    if found:
                        number_bad.add(c)
                # whole numbers (AM_PLAYBOOK.md section 5, review F6/F7, Lan 2026-11-28):
                # days_past_due 0 or more; bedrooms 0 to 4 (cells already reported as blank/non-number are skipped)
                for c, rule, in_range in (("days_past_due", "a whole number of 0 or more", lambda v: v >= 0),
                                          ("bedrooms", "a whole number from 0 to 4", lambda v: (v >= 0) & (v <= 4))):
                    v = vals[c]
                    wrong = v.notna() & ~((v % 1 == 0) & in_range(v))
                    if wrong.any():
                        shown = [f"{k} ({t!r})" for k, t in zip(ids[wrong], rr[c].str.strip()[wrong])]
                        problems.append(f"{rr_name(pid)}: {c} is not {rule} on unit {_units(shown)}")
                for c in RR_MONEY:
                    neg = ids[vals[c] < 0]
                    if len(neg):
                        problems.append(f"{rr_name(pid)}: negative {c} on unit {_units(neg)}")
                over = ids[vals["paid_this_month"] > 2 * vals["charged_this_month"]]
                if len(over):
                    problems.append(f"{rr_name(pid)}: paid more than 2x charged on unit {_units(over)}")
                # --- AM_PLAYBOOK.md section 5 (Lan, 2026-11-29) ---
                # C1: totals that calculate.py divides by (skipped when the column already has a bad cell)
                for c, what in (("charged_this_month", "rent collected"),
                                ("market_rent", "rent left on the table")):
                    if c not in number_bad and vals[c].sum() == 0:
                        problems.append(f"{pid}: total {c} is 0; {what} cannot be calculated")
                # C4: unit_id must start with its own property id and a dash
                foreign = sorted(set(ids[(ids != "") & ~ids.str.startswith(f"{pid}-")]))
                if foreign:
                    problems.append(f"{rr_name(pid)}: unit_id does not start with {pid}- on unit {_units(foreign)}")
                # C2: lease_end before lease_start; C5: occupied or notice unit whose lease starts after month end
                start, end = _dates(rr["lease_start"]), _dates(rr["lease_end"])
                s_txt, e_txt = rr["lease_start"].str.strip(), rr["lease_end"].str.strip()
                backwards = end < start
                if backwards.any():
                    shown = [f"{u} ({s!r} to {e!r})" for u, s, e in zip(ids[backwards], s_txt[backwards],
                                                                       e_txt[backwards])]
                    problems.append(f"{rr_name(pid)}: lease_end is before lease_start on unit {_units(shown)}")
                if MONTH_RE.match(month):
                    month_end = pd.Period(month, "M").end_time.normalize()
                    in_place = rr["status"].str.strip().str.lower().isin(["occupied", "notice"])
                    future = in_place & (start > month_end)
                    if future.any():
                        shown = [f"{u} ({s!r})" for u, s in zip(ids[future], s_txt[future])]
                        problems.append(f"{rr_name(pid)}: lease_start is after the month end "
                                        f"({month_end:%Y-%m-%d}) on occupied or notice unit {_units(shown)}")
                if "paid_this_month" not in number_bad:
                    paid_total = vals["paid_this_month"].sum()
                for uid, note in zip(ids, rr["notes"]):
                    if is_suspicious(note):
                        notes.append({"file": rr_name(pid), "unit_id": uid, "note": note,
                                      "result": SUSPICIOUS_RESULT})

        # --- operating statement ---
        if os_name(pid) not in missing:
            st = read_csv_text(folder / os_name(pid))
            cols = [c for c in OS_COLUMNS if c not in st.columns]
            if cols:
                problems.append(f"{os_name(pid)}: required column(s) missing: {', '.join(cols)}")
            else:
                lines = st["line_item"].str.strip()
                unknown = sorted(set(lines) - set(FIXED_LINES))
                if unknown:
                    problems.append(f"{os_name(pid)}: line(s) not in the fixed list: {', '.join(unknown)}")
                actual, bad = _num(st["actual"], lines, os_name(pid), "actual", "line")
                problems += bad
                neg = lines[actual < 0]
                if len(neg):
                    problems.append(f"{os_name(pid)}: negative actual on line {', '.join(neg)}")
                ric = actual[lines == "rental_income_collected"]
                if paid_total is not None and len(ric) == 1 and not bad:
                    if round(float(ric.iloc[0]), 2) != round(float(paid_total), 2):
                        problems.append(f"{pid}: tie-out fails: rental_income_collected {ric.iloc[0]:,.2f} "
                                        f"!= sum of paid_this_month {paid_total:,.2f}")

    # --- every file in the month folder must be listed in data/SOURCE.md (Lan, 2026-11-27) ---
    expected = {n for pid in ref["properties"].index for n in (rr_name(pid), os_name(pid))}
    for f in sorted(p for p in folder.rglob("*") if p.is_file()):
        rel = f.relative_to(folder).as_posix()
        if rel in expected:
            continue
        key, actual = f"{month}/{rel}", sha256(f)
        if key not in recorded:
            problems.append(f"{key}: not listed in data/SOURCE.md")
        elif recorded[key] != actual:
            problems.append(f"{key}: checksum changed since it was recorded in data/SOURCE.md")
        problems += _resent(key, actual, recorded, month)

    return problems, notes, checksums


def report(folder, problems, notes) -> None:
    for n in notes:
        print(f"{n['result']}: {n['file']} unit {n['unit_id']}: \"{n['note']}\"")
    if problems:
        print(f"STOP: {Path(folder).name} failed validation ({len(problems)} problem(s)); nothing was saved.")
        for p in problems:
            print(f"  - {p}")
    else:
        print(f"OK: {Path(folder).name} passed every section 5 check.")


def main(argv) -> int:
    if len(argv) != 2:
        print("usage: validate.py <month folder>")
        return 2
    problems, notes, _ = validate_month(argv[1])
    report(argv[1], problems, notes)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
