"""Step 6: run-log helper for /refresh-portfolio (AM_PLAYBOOK.md section 6). No calculations.

Reads what the pipeline scripts already wrote (the run folder, data/reference/properties.csv, and
db/portfolio.db opened read-only) and turns it into text. The only file it writes is the run log.

  summary <run-dir>       print the summary for Peter (first line, flags by property, suspicious notes)
  check-load <run-dir>    exit 0 if db/portfolio.db holds this run_id for its month, else exit 1
  write --month-dir D --start T [--run-dir R] [--stopped [--stop-message M]]
        [--approval pending|approved|declined|skipped] [--asked T] [--answered T] [--end T]
        [--reviewer PASS|FAIL]   the figures-reviewer subagent's verdict (step 4 of the skill);
                                 section 4 also re-runs scripts/review_figures.py (read-only).
                                 If that re-run says FAIL or disagrees with the subagent (MISMATCH),
                                 the log records Result STOPPED and `write` exits 1: the skill
                                 must END before the approval stop.
                          write work/runs/<run-id>.md (re-running it rewrites the same log)

Times are local, ISO format (2026-11-27T14:15:02).
Run: .venv\\Scripts\\python.exe scripts\\write_runlog.py <subcommand> ...
"""
import argparse
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

from peter_words import decision_line, month_label, property_status, reasons
from pipeline_common import DB, MONTH_RE, REF, ROOT, RUNS
from review_figures import review
from validate import validate_month

NO_DASHBOARD_RESULT = "Not checked (no dashboard result was given to the log)."


def rel(path) -> str:
    """Path relative to the project folder, Windows style (for commands Lan types)."""
    try:
        return str(Path(path).resolve().relative_to(ROOT)).replace("/", "\\")
    except ValueError:
        return str(path)


def run_meta(run_dir: Path) -> dict:
    return json.loads((Path(run_dir) / "validation.json").read_text(encoding="utf-8"))


# ---------- summary ----------
def summary_parts(run_dir: Path) -> dict:
    """Decision line, one line per property, F9 data checks and suspicious notes, from the run folder."""
    run_dir = Path(run_dir)
    meta = run_meta(run_dir)
    read = lambda f: pd.read_csv(run_dir / f, keep_default_na=False, na_values=[""])
    pm, flags, lines = read("metrics.csv"), read("flags.csv"), read("line_items.csv")
    props = pd.read_csv(REF / "properties.csv")
    names = dict(zip(props.property_id, props.name))
    pids = list(props.property_id)
    pm_m = pm.set_index("property_id")
    status = {p: property_status(flags[flags.property_id == p]) for p in pids}

    per_property = []
    for p in pids:
        fl, ln = flags[flags.property_id == p], lines[lines.property_id == p]
        red, amber = reasons("RED", pm_m.loc[p], fl, ln), reasons("AMBER", pm_m.loc[p], fl, ln)
        text = f"{names[p]}: {status[p]}"
        if red:
            text += " | RED: " + "; ".join(red)
        if amber:
            text += " | AMBER: " + "; ".join(amber)
        per_property.append(text)
    f9 = flags[(flags.flag == "F9") & (flags.level != "OK")]
    data_checks = [f"Data check (F9): possible typo in the rent roll at {names[r.property_id]} ({r.detail})"
                   for r in f9.itertuples()]
    notes = [f'{n["result"]}: {n["file"]} unit {n["unit_id"]}: "{n["note"]}"' for n in meta["suspicious_notes"]]
    basis = pm_m.loc[pids[0], "annualized_basis"]
    return {
        "month": meta["month"],
        "run_id": meta["run_id"],
        "first_line": decision_line(status, names, pm_m, flags, lines),
        "per_property": per_property,
        "data_checks": data_checks,
        "notes": notes,
        "basis": "trailing 3 months x 4" if basis == "trailing_3m" else "early estimate (this month x 12)",
    }


def summary_text(run_dir: Path) -> str:
    s = summary_parts(run_dir)
    out = [f"Results for {month_label(s['month'])} (run {s['run_id']})", "",
           s["first_line"].replace("**", ""), ""]
    out += [f"- {t}" for t in s["per_property"] + s["data_checks"]]
    out += ["", "Suspicious notes: " + ("none" if not s["notes"] else "")] + [f"- {n}" for n in s["notes"]]
    return "\n".join(out)


# ---------- load check ----------
def check_load(run_dir: Path, db_path: Path = DB) -> tuple:
    """(ok, db_run_id, message). Opens the database read-only; never writes."""
    meta = run_meta(run_dir)
    month, run_id = meta["month"], meta["run_id"]
    if not Path(db_path).exists():
        return False, None, f"db/portfolio.db not found; {month} is not loaded"
    con = sqlite3.connect(f"file:{Path(db_path).as_posix()}?mode=ro", uri=True)
    try:
        row = con.execute("SELECT run_id FROM runs WHERE month = ?", (month,)).fetchone()
    except sqlite3.Error as e:
        return False, None, f"database could not be read ({e})"
    finally:
        con.close()
    if row is None:
        return False, None, f"db/portfolio.db has no run for {month}"
    if row[0] != run_id:
        return False, row[0], f"db/portfolio.db run_id for {month} = {row[0]}: does NOT match this run ({run_id})"
    return True, row[0], f"db/portfolio.db run_id for {month} = {row[0]}: matches this run"


# ---------- the run log ----------
def _t(s):
    return datetime.fromisoformat(s) if s else None


def _clock(dt, with_date=False):
    return dt.strftime("%Y-%m-%d %H:%M:%S" if with_date else "%H:%M:%S") if dt else "-"


def _minutes(a, b):
    return f"{(b - a).total_seconds() / 60:.1f}"


def reviewer_section(run_dir: Path, verdict) -> tuple:
    """Section 4: the subagent's verdict, a read-only re-run of review_figures.py, MISMATCH if they disagree.
    Returns (lines, problem): problem is "" when the re-run passes and agrees, else why the run must stop."""
    ok, lines = review(run_dir)
    rerun = "PASS" if ok else "FAIL"
    out = [f"Figures-reviewer subagent verdict: {verdict or 'not recorded'}",
           f"Re-run of scripts/review_figures.py when this log was written (read-only): {lines[-1]}"]
    out += [f"- {x}" for x in lines if x.startswith("DIFF")]
    problem = ""
    if verdict and verdict != rerun:
        out += [f"MISMATCH: the subagent reported {verdict} but the re-run gives {rerun}"]
        problem = f"MISMATCH (subagent {verdict}, re-run {rerun})"
    elif not ok:
        problem = "re-run FAIL"
    return out, problem


def build_log(a) -> tuple:
    """Return (log path, markdown text, reviewer problem) for the parsed arguments.
    reviewer problem is "" unless the read-only re-run says FAIL or disagrees with the subagent."""
    month_dir = Path(a.month_dir)
    start, asked, answered = _t(a.start), _t(a.asked), _t(a.answered)
    end = _t(a.end) or datetime.now().replace(microsecond=0)
    run_dir = Path(a.run_dir) if a.run_dir else None
    has_run = bool(run_dir and (run_dir / "validation.json").is_file())

    if has_run:
        meta = run_meta(run_dir)
        month, run_id, checksums = meta["month"], meta["run_id"], meta["checksums"]
        problems = []
        notes = [f'{n["result"]}: {n["file"]} unit {n["unit_id"]}: "{n["note"]}"' for n in meta["suspicious_notes"]]
    else:  # validation STOP: no run folder exists, so re-read the reasons (read-only)
        month = month_dir.name
        run_id = f"{month if MONTH_RE.match(month) else 'invalid-' + month}_{start:%Y%m%d-%H%M%S}"
        problems, raw_notes, checksums = validate_month(month_dir)
        notes = [f'{n["result"]}: {n["file"]} unit {n["unit_id"]}: "{n["note"]}"' for n in raw_notes]
    calculated = has_run and (run_dir / "summary.json").is_file()
    review_lines, review_problem = reviewer_section(run_dir, a.reviewer) if calculated else ([], "")

    approval = a.approval
    load_ok, load_msg = None, None
    reviewer_stop = (a.stopped and a.reviewer == "FAIL") or bool(review_problem)
    stopped = a.stopped or reviewer_stop
    if a.stopped and a.reviewer == "FAIL":
        result = "STOPPED at reviewer check (figures do not match)"
    elif review_problem:
        result = f"STOPPED at reviewer check ({review_problem}; do not load)"
    elif a.stopped:
        result = "STOPPED at validation" if not has_run else "STOPPED at clean/calculate"
    elif approval == "pending":
        result = "WAITING for approval"
    elif approval == "approved":
        load_ok, _, load_msg = check_load(run_dir)
        result = "LOADED" if load_ok else "NOT CONFIRMED: Lan said loaded, but the database check failed"
    elif approval in ("declined", "skipped"):
        result = f"NOT LOADED ({approval})"
    else:
        result = "ENDED before approval"

    pending = approval == "pending" and not stopped
    if pending:
        timing = f"{_minutes(start, end)} so far" + (f" (of which {_minutes(asked, end)} waiting for Lan's approval)" if asked else "")
    else:
        wait = asked and (answered or end)
        timing = _minutes(start, end) + (f" (of which {_minutes(asked, wait)} waiting for Lan's approval)" if wait else "")

    label = month_label(month) if MONTH_RE.match(month) else month
    L = [f"# Run log: {label} (run {run_id})", "",
         "| | |", "|---|---|",
         f"| Month | {month} · {rel(month_dir)} |",
         f"| Started / ended | {_clock(start, True)} / {'not yet (waiting for approval)' if pending else _clock(end)} (local time) |",
         f"| Minutes taken | {timing} |",
         f"| Result | {result} |", ""]

    L += ["## 1. Files and checksums (SHA-256)", ""]
    if checksums:
        L += ["All match data/SOURCE.md." if not any("checksum" in p or "SOURCE.md" in p for p in problems)
              else "See the validation problems below for any file that does not match data/SOURCE.md.", "",
              "| File | SHA-256 |", "|---|---|"] + [f"| {f} | {h} |" for f, h in checksums.items()]
    else:
        L += ["No files checked (see validation)."]
    L += [""]

    L += ["## 2. Validation (AM_PLAYBOOK.md section 5)", ""]
    if problems:
        L += [f"STOP: {len(problems)} problem(s); nothing was saved."] + [f"- {p}" for p in problems]
    else:
        L += ["OK: passed every section 5 check."]
    L += [""]

    L += ["## 3. Clean and calculate", ""]
    if not has_run:
        L += ["Not run (validation stopped)."]
    else:
        L += [f"Run folder: {rel(run_dir)}\\"]
        if calculated:
            L += [f"Annualized NOI: {summary_parts(run_dir)['basis']}"]
        if a.stopped and not reviewer_stop:
            L += [f"STOP: {a.stop_message or 'see the session output'}"]
    L += ["", "## 4. Reviewer check", ""]
    if calculated:
        L += review_lines
    else:
        L += ["Not run."]
    L += [""]

    L += ["## 5. Summary for Peter", ""]
    if calculated:
        s = summary_parts(run_dir)
        L += [s["first_line"], ""] + [f"- {t}" for t in s["per_property"] + s["data_checks"]]
    else:
        L += ["No summary (the run stopped before calculate)."]
    L += ["", "Suspicious notes: " + ("none" if not notes else "")] + [f"- {n}" for n in notes] + [""]

    L += ["## 6. Approval", ""]
    if calculated and not stopped:
        L += [f"Asked {_clock(asked)} · Decision: {approval} · Answered {_clock(answered)}", "",
              f"Load command given to Lan: `.venv\\Scripts\\python.exe scripts\\load.py {rel(run_dir)}`"]
    else:
        L += ["Not asked (the run stopped)."]
    L += ["", "## 7. Load check", ""]
    L += [load_msg if load_msg else "Not checked (no load approved)."]
    L += ["", "## 8. Dashboard check", ""]
    # Skill step 8 (Chrome DevTools MCP) passes what it saw: screenshot path and console errors, or
    # that the dashboard was not running. The run never fails on this check.
    L += [(getattr(a, "dashboard", None) or NO_DASHBOARD_RESULT) if load_ok else "Not done (nothing new loaded)."]
    L += [""]

    return RUNS / f"{run_id}.md", "\n".join(L), review_problem


def main(argv) -> int:
    ap = argparse.ArgumentParser(prog="write_runlog.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("summary").add_argument("run_dir")
    sub.add_parser("check-load").add_argument("run_dir")
    w = sub.add_parser("write")
    w.add_argument("--month-dir", required=True)
    w.add_argument("--start", required=True)
    w.add_argument("--run-dir")
    w.add_argument("--stopped", action="store_true")
    w.add_argument("--stop-message")
    w.add_argument("--approval", choices=["pending", "approved", "declined", "skipped"], default="pending")
    w.add_argument("--asked")
    w.add_argument("--answered")
    w.add_argument("--end")
    w.add_argument("--reviewer", choices=["PASS", "FAIL"])
    w.add_argument("--dashboard", help="Step 8 result: screenshot path and console errors, or 'not running'")
    a = ap.parse_args(argv[1:])

    if a.cmd == "summary":
        print(summary_text(a.run_dir))
        return 0
    if a.cmd == "check-load":
        ok, _, msg = check_load(a.run_dir)
        print(("OK: " if ok else "PROBLEM: ") + msg)
        return 0 if ok else 1
    path, text, review_problem = build_log(a)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print(f"Run log written: {rel(path)}")
    if review_problem:
        print(f"STOPPED: reviewer check {review_problem}. END the run here: no approval stop, no load command.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
