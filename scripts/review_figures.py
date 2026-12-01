"""Step 7: independent figures check for one run folder (the figures-reviewer subagent runs this).

Recomputes, straight from data/raw/<month>/ and data/reference/, for each property in properties.csv,
the AM_PLAYBOOK.md section 3 figures: occupancy, collections %, rent 61+ days late, NOI,
NOI vs budget %, annualized NOI and DSCR. It also rebuilds the PORTFOLIO row from the three
properties' own sums (audit E3, 2026-11-28): NOI, NOI vs budget %, occupancy, collections and DSCR.
Then compares them with the run's metrics.csv.
From its own recomputed figures it also works out the levels (RED / AMBER / OK) of flags F1, F3, F4,
F5 and F6 for each property with the AM_PLAYBOOK.md section 4 thresholds, using the same comparisons
as calculate.py (< or >= or >), and compares them with the run's flags.csv (review F4, 2026-11-28):
a different level, or a missing or repeated flag row, is a DIFF.

Deliberately different code from calculate.py: standard library only (csv, decimal, hashlib),
exact Decimal arithmetic row by row, its own copy of the line lists typed from AM_PLAYBOOK.md
section 2, and NO import from scripts/ (not calculate, clean, validate, load or pipeline_common).
It never reads the cleaned files in the run folder; only metrics.csv (to compare) and
validation.json (month and the checksums the run recorded) and flags.csv (to compare the levels).

Read-only: writes nothing. Prints one line per figure and a final verdict line:
  REVIEWER: PASS                      exit 0
  REVIEWER: FAIL (<n> differences)    exit 1

Tolerance (AM_PLAYBOOK.md section 5, Lan 2026-11-28): money $0.01; occupancy, collections and
NOI vs budget % 0.0001; DSCR 0.0001. metrics.csv must hold exactly one row per property in
properties.csv plus exactly one PORTFOLIO row: a duplicate row, a missing property or PORTFOLIO row, or
an extra one is a FAIL.

Run: .venv\\Scripts\\python.exe scripts\\review_figures.py work\\runs\\<run-id>
"""
import csv
import hashlib
import json
import re
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW_ROOT = ROOT / "data" / "raw"
REF_ROOT = ROOT / "data" / "reference"

# AM_PLAYBOOK.md section 2 (own copy on purpose)
INCOME = ("rental_income_collected", "other_income")
EXPENSES = ("payroll", "repairs_maintenance", "utilities", "marketing", "admin",
            "management_fee", "property_tax", "insurance")

MONEY, RATIO, DSCR_TOL = Decimal("0.01"), Decimal("0.0001"), Decimal("0.0001")
PORTFOLIO = "PORTFOLIO"   # the portfolio total row in metrics.csv (not a property)
# (label, metrics.csv column, tolerance, how to print)
FIGURES = [
    ("occupancy", "occupancy", RATIO, "pct"),
    ("collections", "collections_rate", RATIO, "pct"),
    ("61+ late $", "late_61_plus", MONEY, "usd"),
    ("NOI", "noi", MONEY, "usd"),
    ("NOI vs budget %", "noi_variance_pct", RATIO, "pct"),
    ("annualized NOI", "annualized_noi", MONEY, "usd"),
    ("DSCR", "dscr", DSCR_TOL, "x"),
]
# the PORTFOLIO row: rebuilt from the property sums (sum NOI; sum occupied / sum units; sum paid / sum
# charged; (sum NOI - sum budget NOI) / sum budget NOI; sum annualized NOI / sum annual debt service)
PORTFOLIO_FIGURES = [f for f in FIGURES if f[1] in ("occupancy", "collections_rate", "noi", "noi_variance_pct", "dscr")]

# AM_PLAYBOOK.md section 4 thresholds (own copy on purpose; review F4, 2026-11-28). The comparisons are
# the same as calculate.py's: "below" = <, "by >= x" = >=, "any balance" / "over $5,000" = >.
CHECKED_FLAGS = ("F1", "F3", "F4", "F5", "F6")
F1_CUSHION = Decimal("0.10")                          # AMBER below min_dscr + 0.10, RED below min_dscr
F3_AMBER, F3_RED = Decimal("0.03"), Decimal("0.10")   # NOI below budget by >= 3% / >= 10%
F4_RED_GAP = Decimal("0.05")                          # AMBER below benchmark, RED below benchmark - 5 points
F5_AMBER, F5_RED = Decimal("0.97"), Decimal("0.95")   # collections below 97% / below 95%
F6_RED = Decimal("5000")                              # 61+ late: AMBER any balance, RED over $5,000


def level(amber: bool, red: bool) -> str:
    return "RED" if red else ("AMBER" if amber else "OK")


def flag_levels(f: dict, min_dscr: Decimal, bench: Decimal) -> dict:
    """Levels of F1, F3, F4, F5, F6 from one property's recomputed figures (section 4)."""
    short = -f["noi_variance_pct"]
    return {
        "F1": level(f["dscr"] < min_dscr + F1_CUSHION, f["dscr"] < min_dscr),
        "F3": level(short >= F3_AMBER, short >= F3_RED),
        "F4": level(f["occupancy"] < bench, f["occupancy"] < bench - F4_RED_GAP),
        "F5": level(f["collections_rate"] < F5_AMBER, f["collections_rate"] < F5_RED),
        "F6": level(f["late_61_plus"] > 0, f["late_61_plus"] > F6_RED),
    }


class ReviewError(Exception):
    pass


def rows(path: Path) -> list:
    if not path.is_file():
        raise ReviewError(f"missing file {path.relative_to(ROOT).as_posix()}")
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def D(text) -> Decimal:
    return Decimal(str(text).strip())


def prev_month(month: str) -> str:
    y, m = int(month[:4]), int(month[5:7])
    y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    return f"{y:04d}-{m:02d}"


def statement_noi(month: str, pid: str) -> Decimal:
    """NOI from the raw operating statement: 2 income lines minus 8 expense lines."""
    actual = {}
    for r in rows(RAW_ROOT / month / f"operating_statement_{pid}.csv"):
        actual[r["line_item"].strip()] = D(r["actual"])
    missing = [x for x in INCOME + EXPENSES if x not in actual]
    if missing:
        raise ReviewError(f"{month} {pid} operating statement lacks {', '.join(missing)}")
    return sum(actual[x] for x in INCOME) - sum(actual[x] for x in EXPENSES)


def recompute(month: str) -> dict:
    """{pid: {metrics.csv column: Decimal}} for every property in properties.csv, plus PORTFOLIO."""
    props = {r["property_id"]: r for r in rows(REF_ROOT / "properties.csv")}
    loans = {r["property_id"]: r for r in rows(REF_ROOT / "loans.csv")}
    budget = {}
    for r in rows(REF_ROOT / "budget.csv"):
        if r["month"] == month:
            budget.setdefault(r["property_id"], {})[r["line_item"]] = D(r["budget"])

    month_folders = sorted(p.name for p in RAW_ROOT.iterdir()
                           if p.is_dir() and re.fullmatch(r"\d{4}-\d{2}", p.name))
    one_back = prev_month(month)
    two_back = prev_month(one_back)
    early = not month_folders or two_back < month_folders[0]

    out = {}
    tot = {k: Decimal(0) for k in ("occupied", "units", "charged", "paid", "noi", "noi_budget", "annual_noi", "ds")}
    for pid, p in props.items():
        units = int(p["units"])
        rr = rows(RAW_ROOT / month / f"rent_roll_{pid}.csv")
        if len({r["unit_id"] for r in rr}) != units:
            raise ReviewError(f"{pid} rent roll has {len({r['unit_id'] for r in rr})} units, "
                              f"properties.csv says {units}")
        occupied = charged = paid = late61 = Decimal(0)
        for r in rr:
            if r["status"].strip() in ("occupied", "notice"):
                occupied += 1
            charged += D(r["charged_this_month"])
            paid += D(r["paid_this_month"])
            if int(r["days_past_due"]) >= 61:
                late61 += D(r["balance_owed"])

        noi = statement_noi(month, pid)
        b = budget.get(pid, {})
        if any(x not in b for x in INCOME + EXPENSES):
            raise ReviewError(f"budget.csv has no complete budget for {pid} {month}")
        noi_budget = sum(b[x] for x in INCOME) - sum(b[x] for x in EXPENSES)

        if early:
            annual_noi = noi * 12
        else:
            annual_noi = (noi + statement_noi(one_back, pid) + statement_noi(two_back, pid)) * 4
        debt_service = D(loans[pid]["monthly_payment"]) * 12   # section 3: monthly_payment x 12

        for k, v in (("occupied", occupied), ("units", Decimal(units)), ("charged", charged), ("paid", paid),
                     ("noi", noi), ("noi_budget", noi_budget), ("annual_noi", annual_noi), ("ds", debt_service)):
            tot[k] += v
        out[pid] = {
            "occupancy": occupied / units,
            "collections_rate": paid / charged,
            "late_61_plus": late61,
            "noi": noi,
            "noi_variance_pct": (noi - noi_budget) / noi_budget,
            "annualized_noi": annual_noi,
            "dscr": annual_noi / debt_service,
            "min_dscr": D(loans[pid]["min_dscr"]),   # for the F1 level only (not compared)
        }
    out[PORTFOLIO] = {
        "occupancy": tot["occupied"] / tot["units"],
        "collections_rate": tot["paid"] / tot["charged"],
        "noi": tot["noi"],
        "noi_variance_pct": (tot["noi"] - tot["noi_budget"]) / tot["noi_budget"],
        "dscr": tot["annual_noi"] / tot["ds"],
    }
    return out


def compare(pid: str, label: str, theirs: Decimal, ours: Decimal, tol: Decimal, kind: str) -> tuple:
    """(ok, line): ok when the run's value is within tol of the recomputed one (tol itself counts as ok)."""
    text = f"{pid} {label}: run {show(theirs, kind)} vs recomputed {show(ours, kind)}"
    ok = abs(theirs - ours) <= tol
    return ok, ("OK   " if ok else "DIFF ") + text


def property_rows(run_rows: list, expected: list, diffs: list) -> dict:
    """{pid: row}; adds a DIFF for every duplicate, missing or extra property row."""
    seen = {}
    for r in run_rows:
        pid = (r.get("property_id") or "").strip()
        if pid in seen:
            diffs.append(f"DIFF {pid or '(blank)'}: duplicate row in metrics.csv")
            continue
        seen[pid] = r
    for pid in sorted(set(seen) - set(expected)):
        diffs.append(f"DIFF {pid or '(blank)'}: in metrics.csv but not in properties.csv")
    for pid in expected:
        if pid not in seen:
            diffs.append(f"DIFF {pid}: no row in metrics.csv")
    return {pid: r for pid, r in seen.items() if pid in expected}


def occupancy_benchmark() -> Decimal:
    """market_occupancy_benchmark from data/reference/market.csv (the F4 line; one value)."""
    values = {r["market_occupancy_benchmark"].strip() for r in rows(REF_ROOT / "market.csv")}
    if len(values) != 1:
        raise ReviewError(f"market.csv market_occupancy_benchmark is not one value: {sorted(values)}")
    return D(values.pop())


def check_flags(run_dir: Path, expected: dict, lines: list, diffs: list) -> None:
    """Compare flags.csv levels of CHECKED_FLAGS with expected {pid: {flag: level}}."""
    seen = {}
    for r in rows(run_dir / "flags.csv"):
        key = ((r.get("property_id") or "").strip(), (r.get("flag") or "").strip())
        if key[0] not in expected or key[1] not in CHECKED_FLAGS:
            continue
        if key in seen:
            diffs.append(f"DIFF {key[0]} {key[1]}: duplicate row in flags.csv")
            continue
        seen[key] = (r.get("level") or "").strip()
    for pid, levels in expected.items():
        for flag in CHECKED_FLAGS:
            if (pid, flag) not in seen:
                diffs.append(f"DIFF {pid} {flag}: no row in flags.csv")
                continue
            got, want = seen[(pid, flag)], levels[flag]
            text = f"{pid} {flag} level: run {got or '(blank)'} vs recomputed {want}"
            (lines if got == want else diffs).append(("OK   " if got == want else "DIFF ") + text)


def show(value: Decimal, kind: str) -> str:
    if kind == "usd":
        return f"${value:,.2f}".replace(".00", "")
    if kind == "pct":
        return f"{value * 100:.3f}%"
    return f"{value:.4f}x"


def review(run_dir) -> tuple:
    """(passed, lines). Raises nothing: any error becomes a FAIL line."""
    run_dir = Path(run_dir)
    lines, diffs = [], []
    try:
        meta = json.loads((run_dir / "validation.json").read_text(encoding="utf-8"))
        month = meta["month"]
        lines.append(f"Reviewer: run {meta.get('run_id', run_dir.name)}, month {month}, "
                     f"recomputed from data/raw/{month}/ and data/reference/")

        # the raw files must be the ones the run used
        for name, recorded in meta.get("checksums", {}).items():
            path = RAW_ROOT / name
            now = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else "missing"
            if now != recorded:
                diffs.append(f"DIFF raw file {name}: checksum changed since the run")

        mine = recompute(month)
        run_rows = property_rows(rows(run_dir / "metrics.csv"), list(mine), diffs)
        for pid, figs in mine.items():
            r = run_rows.get(pid)
            if r is None:
                continue
            if r.get("month") != month:
                diffs.append(f"DIFF {pid}: metrics.csv month {r.get('month')} vs {month}")
            for label, col, tol, kind in (PORTFOLIO_FIGURES if pid == PORTFOLIO else FIGURES):
                try:
                    theirs = D(r[col])
                except Exception:
                    diffs.append(f"DIFF {pid} {label}: run value {r.get(col)!r} is not a number")
                    continue
                ok, line = compare(pid, label, theirs, figs[col], tol, kind)
                (lines if ok else diffs).append(line)

        # flag levels F1, F3-F6 from the recomputed figures (review F4)
        bench = occupancy_benchmark()
        expected = {pid: flag_levels(figs, figs["min_dscr"], bench)
                    for pid, figs in mine.items() if pid != PORTFOLIO}
        check_flags(run_dir, expected, lines, diffs)
    except Exception as e:  # missing file, bad number, ...: never a PASS
        diffs.append(f"DIFF reviewer could not finish: {e}")

    lines += diffs
    lines.append("REVIEWER: PASS" if not diffs else f"REVIEWER: FAIL ({len(diffs)} differences)")
    return not diffs, lines


def main(argv) -> int:
    if len(argv) != 2:
        print("usage: review_figures.py <run-dir>")
        print("REVIEWER: FAIL (1 differences)")
        return 1
    ok, lines = review(argv[1])
    print("\n".join(lines))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
