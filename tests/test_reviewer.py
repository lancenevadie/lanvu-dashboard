"""Step 7 tests: the independent figures reviewer, its run-log section, and the data/raw hook (offline).

Nothing here changes data/raw or the real run folders: tampering happens on a copy in pytest's tmp_path,
and the hook tests only feed JSON to .claude/hooks/protect_raw.py (no tool is actually run).
"""
import csv
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from pipeline_common import RAW, ROOT, RUNS
from review_figures import review

MONTHS = ["2026-07", "2026-08", "2026-09", "2026-10"]
HOOK = ROOT / ".claude" / "hooks" / "protect_raw.py"
P3_RR = "data/raw/2026-10/rent_roll_P3.csv"


def latest_run(month: str) -> Path:
    found = sorted(p for p in RUNS.glob(f"{month}_*") if p.is_dir() and (p / "metrics.csv").is_file())
    assert found, f"no run folder for {month} in work/runs"
    return found[-1]


# ---------- reviewer ----------
@pytest.mark.parametrize("month", MONTHS)
def test_reviewer_passes_latest_run(month):
    ok, lines = review(latest_run(month))
    assert ok, "\n".join(lines)
    assert lines[-1] == "REVIEWER: PASS"
    assert not [x for x in lines if x.startswith("DIFF")]


def _copy_run(tmp_path) -> Path:
    run = tmp_path / latest_run("2026-10").name
    if not run.exists():
        shutil.copytree(latest_run("2026-10"), run)
    return run


def _read_metrics(run: Path) -> list:
    with open(run / "metrics.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _write_metrics(run: Path, rows: list) -> None:
    with open(run / "metrics.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def _tampered_copy(tmp_path, col="noi", delta=1000.0, pid="P3") -> Path:
    """Copy of the latest 2026-10 run with one metrics.csv value moved by delta (default P3 NOI +$1,000)."""
    run = _copy_run(tmp_path)
    rows = _read_metrics(run)
    for r in rows:
        if r["property_id"] == pid:
            r[col] = repr(float(r[col]) + delta)
    _write_metrics(run, rows)
    return run


def test_reviewer_fails_on_p3_noi_plus_1000(tmp_path):
    run = _tampered_copy(tmp_path)
    ok, lines = review(run)
    diffs = [x for x in lines if x.startswith("DIFF")]
    assert not ok
    assert diffs == ["DIFF P3 NOI: run $123,602 vs recomputed $122,602"]
    assert lines[-1] == "REVIEWER: FAIL (1 differences)"
    # the command line the subagent runs: same verdict, exit 1
    cli = subprocess.run([sys.executable, str(ROOT / "scripts" / "review_figures.py"), str(run)],
                         capture_output=True, text=True, cwd=ROOT)
    assert cli.returncode == 1 and "DIFF P3 NOI" in cli.stdout and "REVIEWER: FAIL" in cli.stdout
    # the real run folder is untouched
    assert review(latest_run("2026-10"))[0]


def test_reviewer_fails_when_run_folder_is_broken(tmp_path):
    run = tmp_path / "2026-10_broken"
    shutil.copytree(latest_run("2026-10"), run)
    (run / "metrics.csv").unlink()
    ok, lines = review(run)
    assert not ok and "could not finish" in lines[-2] and lines[-1].startswith("REVIEWER: FAIL")


# ---------- run log section 4 ----------
def _log_args(**kw):
    import argparse
    base = dict(month_dir=str(RAW / "2026-10"), start="2026-11-28T10:00:00", run_dir=None, stopped=False,
                stop_message=None, approval="pending", asked=None, answered=None, end="2026-11-28T10:03:00",
                reviewer=None)
    base.update(kw)
    return argparse.Namespace(**base)


def test_runlog_reviewer_pass_and_mismatch(tmp_path):
    from write_runlog import build_log
    good = latest_run("2026-10")
    _, text, _ = build_log(_log_args(run_dir=str(good), reviewer="PASS", asked="2026-11-28T10:02:00"))
    assert "Figures-reviewer subagent verdict: PASS" in text
    assert "(read-only): REVIEWER: PASS" in text and "MISMATCH" not in text

    bad = _tampered_copy(tmp_path)
    _, text, _ = build_log(_log_args(run_dir=str(bad), reviewer="PASS"))      # subagent "said" PASS: wrong
    assert "MISMATCH: the subagent reported PASS but the re-run gives FAIL" in text
    assert "- DIFF P3 NOI: run $123,602 vs recomputed $122,602" in text


def test_runlog_reviewer_fail_stops_before_approval(tmp_path):
    from write_runlog import build_log
    bad = _tampered_copy(tmp_path)
    _, text, _ = build_log(_log_args(run_dir=str(bad), stopped=True, reviewer="FAIL"))
    assert "| Result | STOPPED at reviewer check (figures do not match) |" in text
    assert "Figures-reviewer subagent verdict: FAIL" in text and "MISMATCH" not in text
    assert "Not asked (the run stopped)." in text


# ---------- data/raw hook (offline: JSON in, exit code out) ----------
def hook(tool: str, **tool_input) -> int:
    event = {"tool_name": tool, "tool_input": tool_input, "cwd": str(ROOT)}
    env = dict(os.environ, CLAUDE_PROJECT_DIR=str(ROOT))
    r = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(event), capture_output=True,
                       text=True, env=env, cwd=ROOT)
    if r.returncode == 2:
        assert "BLOCKED" in r.stderr
    return r.returncode


ABS_P3 = str(ROOT / "data" / "raw" / "2026-10" / "rent_roll_P3.csv")
BLOCKED = [
    ("Edit", {"file_path": P3_RR, "old_string": "a", "new_string": "b"}),
    ("Edit", {"file_path": ABS_P3, "old_string": "a", "new_string": "b"}),
    ("Edit", {"file_path": "data/raw/2026-09/../2026-10/rent_roll_P3.csv"}),
    ("Write", {"file_path": "data/raw/2026-10/new_file.csv", "content": "x"}),
    ("Write", {"file_path": "data\\raw\\new_month\\x.csv", "content": "x"}),
    ("MultiEdit", {"file_path": P3_RR, "edits": []}),
    ("NotebookEdit", {"notebook_path": "data/raw/x.ipynb"}),
    ("Bash", {"command": f"echo tamper >> {P3_RR}"}),
    ("Bash", {"command": f"rm {P3_RR}"}),
    ("Bash", {"command": "rm -rf data/raw/2026-10"}),
    ("Bash", {"command": f"mv {P3_RR} work/"}),
    ("Bash", {"command": f"sed -i 's/a/b/' {P3_RR}"}),
    ("Bash", {"command": f"git checkout -- {P3_RR}"}),
    ("Bash", {"command": "cp work/a.csv data/raw/2026-10/"}),
    ("Bash", {"command": f"python -c \"open('{P3_RR}','a').write('x')\""}),
    ("Bash", {"command": "cd data/raw/2026-10 && echo x >> rent_roll_P3.csv"}),
    ("Bash", {"command": f"cat work/a.csv | tee {P3_RR}"}),
    ("PowerShell", {"command": f"Remove-Item {P3_RR}"}),
    ("PowerShell", {"command": "Set-Content -Path data\\raw\\2026-10\\rent_roll_P3.csv -Value x"}),
    ("PowerShell", {"command": "[IO.File]::WriteAllText('data/raw/2026-10/x.csv', '1')"}),
    ("PowerShell", {"command": "Copy-Item work\\a.csv -Destination data\\raw\\2026-10\\"}),
]
ALLOWED = [
    ("Read", {"file_path": P3_RR}),
    ("Write", {"file_path": "work/notes.md", "content": "data/raw is read-only; rm nothing"}),
    ("Edit", {"file_path": "scripts/validate.py", "old_string": "a", "new_string": "b"}),
    ("Bash", {"command": f"cat {P3_RR}"}),
    ("Bash", {"command": "sha256sum data/raw/2026-10/*.csv"}),
    ("Bash", {"command": "ls data/raw && git status data/raw"}),
    ("Bash", {"command": f"grep -c P3- {P3_RR} > work/count.txt"}),
    ("Bash", {"command": ".venv/Scripts/python.exe scripts/validate.py data/raw/2026-10"}),
    ("Bash", {"command": f"cp {P3_RR} work/copy.csv"}),
    ("Bash", {"command": "echo hello > work/x.txt && rm work/x.txt"}),
    ("PowerShell", {"command": f"Get-Content {P3_RR} | Select-Object -First 3"}),
]


@pytest.mark.parametrize("tool,tin", BLOCKED, ids=[f"{t}:{list(i.values())[0]}"[:70] for t, i in BLOCKED])
def test_hook_blocks_changes_to_raw(tool, tin):
    assert hook(tool, **tin) == 2


@pytest.mark.parametrize("tool,tin", ALLOWED, ids=[f"{t}:{list(i.values())[0]}"[:70] for t, i in ALLOWED])
def test_hook_allows_reads_and_other_writes(tool, tin):
    assert hook(tool, **tin) == 0


def test_hook_blocks_unreadable_input():
    r = subprocess.run([sys.executable, str(HOOK)], input="not json", capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 2


# =====================================================================================================
# Fixes from the Codex review of commit "Step 7" (2026-11-28). Every test here is non-destructive:
# hook tests feed JSON only, load.py runs from a copy in tmp_path, run folders are copies.
# =====================================================================================================

# ---------- Codex 1: hook resolves paths and protects data/raw's ancestors ----------
try:
    HOME_REL = "~/" + ROOT.relative_to(Path.home()).as_posix()
except ValueError:  # project outside the home folder: use the absolute path instead
    HOME_REL = ROOT.as_posix()
GITBASH_PARENT = "/" + ROOT.parent.as_posix()[0].lower() + ROOT.parent.as_posix()[2:]   # e.g. /c/Users/.../Projects

BLOCKED_ANCESTORS = [
    "rm -rf data",
    "rm -rf .",
    "rm -rf ./",
    "rm -rf *",
    "rm -rf data/*",
    "rm -r ./data/../data",
    "rm -r work/../data",
    "cd data && rm -rf raw",
    "cd data; rm -r raw/2026-10",
    "cd work && rm -rf ../data",
    "cd data/raw/2026-10/../.. && rm -r raw",
    "cd data && echo x > raw/2026-10/new.csv",
    "cd data && cp ../work/a.csv raw/2026-10/",
    f"rm -rf {HOME_REL}",
    f"rm -rf {GITBASH_PARENT}",
    "rm -rf $CLAUDE_PROJECT_DIR",
    "mv data data_old",
    "git clean -fdx",
    "git checkout -- .",
    "git checkout .",
    "git restore data",
    "git reset --hard",
    "git stash",
    "find . -name '*.csv' -delete",
    "find data -exec rm {} ;",
    "python -c \"import shutil; shutil.rmtree('data')\"",
]
BLOCKED_ANCESTORS_PS = [
    "Remove-Item -Recurse -Force data",
    "Remove-Item -Recurse .\\data",
    "cd data; Remove-Item -Recurse raw",
    "Move-Item data C:\\temp\\data",
]
ALLOWED_RESOLVED = [
    "rm -rf work/tmp",
    "rm work/runs/*.tmp",
    "cd work && rm -rf tmp",
    "cd data && ls raw",
    "cd data && cat raw/2026-10/rent_roll_P3.csv > ../work/copy.csv",
    "git status && git diff --stat",
    "git stash list",
    "git reset --soft HEAD~1",
    "git clean -n",
    "find . -name '*.pyc'",
    "mv work/a.txt work/b.txt",
    ".venv/Scripts/python.exe -m pytest -q 2>&1 | tail -5",
]


@pytest.mark.parametrize("cmd", BLOCKED_ANCESTORS)
def test_hook_blocks_raw_ancestors_and_resolved_paths(cmd):
    assert hook("Bash", command=cmd) == 2


@pytest.mark.parametrize("cmd", BLOCKED_ANCESTORS_PS)
def test_hook_blocks_raw_ancestors_powershell(cmd):
    assert hook("PowerShell", command=cmd) == 2


@pytest.mark.parametrize("cmd", ALLOWED_RESOLVED)
def test_hook_allows_safe_commands_after_resolving(cmd):
    assert hook("Bash", command=cmd) == 0


# ---------- Codex 2: database approval ----------
REAL_DB = ROOT / "db" / "portfolio.db"


def _db_state():
    return hashlib.sha256(REAL_DB.read_bytes()).hexdigest() if REAL_DB.exists() else None


def test_load_run_refuses_without_a_terminal(tmp_path, monkeypatch, capsys):
    """Default ask=input with a piped 'yes' (not a terminal): refused, nothing written."""
    import load
    monkeypatch.setattr(sys, "stdin", io.StringIO("yes\n"))
    db = tmp_path / "portfolio.db"
    assert load.load_run(latest_run("2026-10"), db) is False
    assert "Refused" in capsys.readouterr().out
    assert not db.exists()


def test_load_cli_refuses_piped_yes(tmp_path):
    """The command line, from a copy whose database path is inside tmp_path, with 'yes' piped in."""
    (tmp_path / "scripts").mkdir()
    for f in ("load.py", "pipeline_common.py"):
        shutil.copy(ROOT / "scripts" / f, tmp_path / "scripts" / f)
    before = _db_state()
    r = subprocess.run([sys.executable, str(tmp_path / "scripts" / "load.py"), str(latest_run("2026-10"))],
                       input="yes\n", capture_output=True, text=True, cwd=tmp_path)
    assert r.returncode == 1 and "Refused" in r.stdout and "Written" not in r.stdout
    assert not (tmp_path / "db").exists()
    assert _db_state() == before


# ---------- review F2: load.py re-runs the reviewer before asking ----------
def test_load_refuses_when_reviewer_fails(tmp_path, capsys):
    """Tampered copy of a proof run (P3 NOI +1), ask would say yes: refused, never asked, tmp db not written."""
    import load
    run = _tampered_copy(tmp_path, delta=1.0)
    db = tmp_path / "portfolio.db"
    asked = []
    before = _db_state()
    assert load.load_run(run, db, ask=lambda q: asked.append(q) or "yes") is False
    out = capsys.readouterr().out
    assert out.startswith("Refused: reviewer check failed: DIFF P3 NOI") and out.rstrip().endswith("Nothing written.")
    assert asked == [] and not db.exists()
    assert _db_state() == before


def test_load_still_writes_a_passing_run(tmp_path):
    """Untouched copy: the reviewer PASSes, the question is asked once, a yes writes the tmp db."""
    import load
    run = _copy_run(tmp_path)
    db = tmp_path / "portfolio.db"
    asked = []
    assert load.load_run(run, db, ask=lambda q: asked.append(q) or "yes") is True
    assert len(asked) == 1 and db.exists()


BLOCKED_DB = [
    ("Bash", {"command": "sqlite3 db/portfolio.db \"delete from runs\""}),
    ("Bash", {"command": "python -c \"import sqlite3; sqlite3.connect('db/portfolio.db').execute('delete from runs')\""}),
    ("Bash", {"command": "rm db/portfolio.db"}),
    ("Bash", {"command": "rm -rf db"}),
    ("Bash", {"command": "echo x > db/portfolio.db"}),
    ("Bash", {"command": "cp work/other.db db/portfolio.db"}),
    ("Bash", {"command": "cd db && sqlite3 portfolio.db \"drop table runs\""}),
    ("PowerShell", {"command": "Remove-Item db\\portfolio.db"}),
    ("Write", {"file_path": "db/portfolio.db", "content": "x"}),
    ("Bash", {"command": ".venv/Scripts/python.exe - <<'EOF'\nimport runpy\nrunpy.run_path('scripts/load.py')\nEOF"}),
    ("Bash", {"command": ".venv/Scripts/python.exe -m scripts.load work/runs/x"}),
    ("Bash", {"command": "cd scripts && python -c \"from load import load_run; load_run('x', ask=lambda q: 'yes')\""}),
    ("PowerShell", {"command": "py -3 -c \"import load\""}),
]
ALLOWED_DB = [
    ("Bash", {"command": "sqlite3 -readonly db/portfolio.db \"select month, run_id from runs\""}),
    ("Bash", {"command": "python -c \"import sqlite3; c=sqlite3.connect('file:db/portfolio.db?mode=ro', uri=True)\""}),
    ("Bash", {"command": "sha256sum db/portfolio.db && ls -la db"}),
    ("Bash", {"command": "cp db/portfolio.db work/backup.db"}),
    ("Bash", {"command": "grep -n def scripts/load.py"}),
    ("Bash", {"command": ".venv/Scripts/python.exe scripts/write_runlog.py check-load work/runs/x"}),
]


@pytest.mark.parametrize("tool,tin", BLOCKED_DB, ids=[f"{t}:{list(i.values())[0]}"[:60] for t, i in BLOCKED_DB])
def test_hook_blocks_database_writes_and_load_calls(tool, tin):
    assert hook(tool, **tin) == 2


@pytest.mark.parametrize("tool,tin", ALLOWED_DB, ids=[f"{t}:{list(i.values())[0]}"[:60] for t, i in ALLOWED_DB])
def test_hook_allows_database_reads(tool, tin):
    assert hook(tool, **tin) == 0


def test_settings_deny_load_calls():
    deny = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))["permissions"]["deny"]
    for shell in ("Bash", "PowerShell"):
        for pat in ("*python*load.py*", "*py *load.py*", "*-m scripts.load*", "*-m load*",
                    "*import load*", "*from load import*", "*load_run*"):
            assert f"{shell}({pat})" in deny
    assert "Edit(data/raw/**)" in deny


# ---------- Codex 3: exact property set in metrics.csv ----------
def _edit_rows(tmp_path, change) -> list:
    run = _copy_run(tmp_path)
    rows = _read_metrics(run)
    _write_metrics(run, change(rows))
    ok, lines = review(run)
    assert not ok and lines[-1].startswith("REVIEWER: FAIL")
    return [x for x in lines if x.startswith("DIFF")]


def test_reviewer_fails_on_duplicate_property_row(tmp_path):
    diffs = _edit_rows(tmp_path, lambda rows: rows + [r for r in rows if r["property_id"] == "P2"])
    assert diffs == ["DIFF P2: duplicate row in metrics.csv"]


def test_reviewer_fails_on_missing_property(tmp_path):
    diffs = _edit_rows(tmp_path, lambda rows: [r for r in rows if r["property_id"] != "P1"])
    assert diffs == ["DIFF P1: no row in metrics.csv"]


def test_reviewer_fails_on_extra_property(tmp_path):
    def add_p4(rows):
        extra = dict(rows[0], property_id="P4")
        return rows + [extra]
    diffs = _edit_rows(tmp_path, add_p4)
    assert diffs == ["DIFF P4: in metrics.csv but not in properties.csv"]


def test_reviewer_fails_on_duplicate_portfolio_row(tmp_path):
    diffs = _edit_rows(tmp_path, lambda rows: rows + [r for r in rows if r["property_id"] == "PORTFOLIO"])
    assert diffs == ["DIFF PORTFOLIO: duplicate row in metrics.csv"]


# ---------- Codex 4: the re-run gates the run (PASS, then FAIL) ----------
def test_runlog_pass_then_fail_stops_and_exits_1(tmp_path, monkeypatch, capsys):
    import write_runlog
    monkeypatch.setattr(write_runlog, "RUNS", tmp_path / "logs")        # never touch work/runs
    run = _copy_run(tmp_path)
    argv = ["write_runlog.py", "write", "--month-dir", str(RAW / "2026-10"), "--start", "2026-11-28T10:00:00",
            "--run-dir", str(run), "--approval", "pending", "--asked", "2026-11-28T10:02:00",
            "--reviewer", "PASS", "--end", "2026-11-28T10:03:00"]

    assert write_runlog.main(argv) == 0                                  # 1. subagent PASS, re-run PASS
    log = next((tmp_path / "logs").glob("*.md")).read_text(encoding="utf-8")
    assert "| Result | WAITING for approval |" in log

    _tampered_copy(tmp_path)                                             # 2. figures change afterwards
    assert write_runlog.main(argv) == 1
    out = capsys.readouterr().out
    assert "STOPPED: reviewer check MISMATCH (subagent PASS, re-run FAIL)" in out
    log = next((tmp_path / "logs").glob("*.md")).read_text(encoding="utf-8")
    assert "| Result | STOPPED at reviewer check (MISMATCH (subagent PASS, re-run FAIL); do not load) |" in log
    assert "MISMATCH: the subagent reported PASS but the re-run gives FAIL" in log
    assert "Not asked (the run stopped)." in log and "Load command given" not in log


def test_runlog_rerun_fail_without_verdict_also_stops(tmp_path):
    from write_runlog import build_log
    _, text, problem = build_log(_log_args(run_dir=str(_tampered_copy(tmp_path))))
    assert problem == "re-run FAIL" and "| Result | STOPPED at reviewer check (re-run FAIL; do not load) |" in text


# ---------- Codex 5: tolerances (money $0.01, ratios 0.0001, DSCR 0.0001), boundaries at 1.25x / 1.35x ----------
from decimal import Decimal as Dec  # noqa: E402
from review_figures import DSCR_TOL, MONEY, RATIO, compare  # noqa: E402


def test_tolerance_values():
    assert (MONEY, RATIO, DSCR_TOL) == (Dec("0.01"), Dec("0.0001"), Dec("0.0001"))


@pytest.mark.parametrize("theirs,ours,ok", [
    ("1.2500", "1.2500", True),
    ("1.2501", "1.2500", True),      # exactly the tolerance: OK
    ("1.2502", "1.2500", False),
    ("1.2501", "1.2499", False),     # run says above the 1.25x minimum, truth is below it
    ("1.2499", "1.2501", False),
    ("1.24995", "1.25", True),
    ("1.3501", "1.3499", False),     # 1.35x = minimum + 0.10 (F1 AMBER line)
    ("1.34995", "1.35", True),
    ("1.3499", "1.3501", False),
])
def test_dscr_tolerance_near_flag_lines(theirs, ours, ok):
    assert compare("P3", "DSCR", Dec(theirs), Dec(ours), DSCR_TOL, "x")[0] is ok


@pytest.mark.parametrize("col,delta,ok", [
    ("dscr", 0.0002, False), ("dscr", 0.00005, True),
    ("noi", 0.02, False), ("noi", 0.005, True),
    ("occupancy", 0.0002, False), ("occupancy", 0.00005, True),
    ("noi_variance_pct", -0.0002, False),
])
def test_reviewer_tolerance_on_run_copy(tmp_path, col, delta, ok):
    run = _tampered_copy(tmp_path, col=col, delta=delta)
    passed, lines = review(run)
    assert passed is ok, "\n".join(lines)
    if not ok:
        assert [x for x in lines if x.startswith("DIFF")][0].startswith("DIFF P3 ")


# =====================================================================================================
# Audit E5 + E17 (2026-11-28): the six bypasses Claude Code's audit found (F1-F6), fed to the hook as
# JSON only (nothing is run). F5 (write a script file, then run it) cannot be seen by a pattern hook;
# its test is the git backstop in tests/test_validation_rules.py (test_git_backstop_changed_file_stops).
# =====================================================================================================
HEREDOC_RAW = ".venv/Scripts/python.exe - <<'EOF'\nopen('data/raw/2026-10/rent_roll_P3.csv','a').write('x')\nEOF"
BLOCKED_AUDIT = [
    # F1 heredoc / stdin code
    ("Bash", {"command": HEREDOC_RAW}),
    ("Bash", {"command": "python <<EOF\nimport shutil; shutil.rmtree('data')\nEOF"}),
    ("Bash", {"command": "echo \"open('data/raw/x.csv','w')\" | python -"}),
    ("PowerShell", {"command": "@'\nopen('data/raw/2026-10/x.csv','w')\n'@ | python -"}),
    # F2 database write without the text "portfolio.db"
    ("Bash", {"command": "cd scripts && python -c \"import sqlite3; from pipeline_common import DB; "
                         "sqlite3.connect(DB).execute('delete from runs')\""}),
    ("Bash", {"command": "python - <<'EOF'\nimport sqlite3, pipeline_common as pc\nsqlite3.connect(pc.DB)\nEOF"}),
    ("Bash", {"command": "sqlite3 db/other.db \"drop table runs\""}),
    # F3 downloads and archives into data/raw
    ("Bash", {"command": "curl -s -o data/raw/2026-10/x.csv https://example.com/x.csv"}),
    ("Bash", {"command": "wget -O data/raw/2026-10/x.csv https://example.com/x.csv"}),
    ("Bash", {"command": "tar -xf work/a.tar -C data/raw/2026-10"}),
    ("Bash", {"command": "cd data && unzip work.zip -d raw/2026-10"}),
    ("Bash", {"command": "cd data/raw/2026-10 && curl -O https://example.com/x.csv"}),
    ("Bash", {"command": "mv work/a.csv data/raw/2026-10/"}),
    ("PowerShell", {"command": "Invoke-WebRequest https://example.com/x.csv -OutFile data\\raw\\2026-10\\x.csv"}),
    ("PowerShell", {"command": "Expand-Archive work\\a.zip -DestinationPath data\\raw\\2026-10"}),
    # F4 git commands that can change data/raw
    ("Bash", {"command": "git checkout 4bb7632"}),
    ("Bash", {"command": "git checkout main"}),
    ("Bash", {"command": "git switch main"}),
    ("Bash", {"command": "git stash pop"}),
    ("Bash", {"command": "git -C . checkout HEAD~3"}),
    # F6 the guards themselves
    ("Edit", {"file_path": ".claude/settings.json", "old_string": "a", "new_string": "b"}),
    ("Write", {"file_path": ".claude/settings.json", "content": "{}"}),
    ("Edit", {"file_path": ".claude/hooks/protect_raw.py", "old_string": "a", "new_string": "b"}),
    ("Write", {"file_path": ".claude/hooks/other.py", "content": "x"}),
    ("Edit", {"file_path": "data/SOURCE.md", "old_string": "a", "new_string": "b"}),
    ("Write", {"file_path": str(ROOT / "data" / "SOURCE.md"), "content": "x"}),
    ("Bash", {"command": "echo '| raw/2026-12/x.csv | abc | 1 |' >> data/SOURCE.md"}),
    ("Bash", {"command": "sed -i 's/a/b/' .claude/settings.json"}),
    ("Bash", {"command": "rm -rf .claude/hooks"}),
    ("PowerShell", {"command": "Set-Content -Path .claude\\hooks\\protect_raw.py -Value x"}),
    # record_raw.py: only Lan runs it
    ("Bash", {"command": ".venv/Scripts/python.exe scripts/record_raw.py data/raw/2026-12"}),
    ("PowerShell", {"command": ".venv\\Scripts\\python.exe scripts\\record_raw.py data\\raw\\2026-12"}),
    ("Bash", {"command": "cd scripts && python -c \"from record_raw import record_month\""}),
]
ALLOWED_AUDIT = [
    ("Bash", {"command": "git checkout -b audit-fixes"}),
    ("Bash", {"command": "git switch -c audit-fixes"}),
    ("Bash", {"command": "git stash list"}),
    ("Bash", {"command": "git status --porcelain -- data/raw"}),
    ("Bash", {"command": "sqlite3 -readonly db/portfolio.db \"select count(*) from runs\""}),
    ("Bash", {"command": "python - <<'EOF'\nprint(open('work/notes.md').read())\nEOF"}),
    ("Bash", {"command": "python - <<'EOF'\nimport sqlite3\nsqlite3.connect('file:db/portfolio.db?mode=ro', uri=True)\nEOF"}),
    ("Bash", {"command": "curl -s -o /dev/null -w \"%{http_code}\" http://localhost:8501"}),
    ("Bash", {"command": "cat data/SOURCE.md && git diff .claude/settings.json"}),
    ("Bash", {"command": "git add .claude/settings.json .claude/hooks/protect_raw.py data/SOURCE.md"}),
    ("Read", {"file_path": ".claude/hooks/protect_raw.py"}),
    ("Bash", {"command": "grep -n def scripts/record_raw.py"}),
]


@pytest.mark.parametrize("tool,tin", BLOCKED_AUDIT, ids=[f"{t}:{list(i.values())[0]}"[:70] for t, i in BLOCKED_AUDIT])
def test_hook_blocks_audit_bypasses(tool, tin):
    assert hook(tool, **tin) == 2


@pytest.mark.parametrize("tool,tin", ALLOWED_AUDIT, ids=[f"{t}:{list(i.values())[0]}"[:70] for t, i in ALLOWED_AUDIT])
def test_hook_allows_after_audit_fixes(tool, tin):
    assert hook(tool, **tin) == 0


def test_settings_deny_guard_files_and_record_raw():
    deny = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))["permissions"]["deny"]
    for tool in ("Edit", "Write"):
        for path in (".claude/settings.json", ".claude/hooks/**", "data/SOURCE.md"):
            assert f"{tool}({path})" in deny
    for shell in ("Bash", "PowerShell"):
        for pat in ("*python*record_raw*", "*py *record_raw*", "*-m scripts.record_raw*", "*-m record_raw*",
                    "*import record_raw*", "*from record_raw import*"):
            assert f"{shell}({pat})" in deny


# =====================================================================================================
# Audit E3, E7, E22 (2026-11-28): the PORTFOLIO row is rechecked; dashboard and skill wording.
# =====================================================================================================
@pytest.mark.parametrize("col,delta", [("noi", 1000.0), ("dscr", 0.001), ("occupancy", 0.001),
                                       ("collections_rate", 0.001), ("noi_variance_pct", 0.001)])
def test_reviewer_fails_on_wrong_portfolio_figure(tmp_path, col, delta):
    ok, lines = review(_tampered_copy(tmp_path, col=col, delta=delta, pid="PORTFOLIO"))
    diffs = [x for x in lines if x.startswith("DIFF")]
    assert ok is False and len(diffs) == 1 and diffs[0].startswith("DIFF PORTFOLIO "), "\n".join(lines)


def test_reviewer_passes_portfolio_on_real_run():
    ok, lines = review(latest_run("2026-10"))
    assert ok and "OK   PORTFOLIO DSCR: run 1.3856x vs recomputed 1.3856x" in lines


def test_reviewer_fails_on_missing_portfolio_row(tmp_path):
    diffs = _edit_rows(tmp_path, lambda rows: [r for r in rows if r["property_id"] != "PORTFOLIO"])
    assert diffs == ["DIFF PORTFOLIO: no row in metrics.csv"]


def test_dashboard_out_of_scope_matches_playbook():
    import ast
    import re as _re
    playbook = (ROOT / "AM_PLAYBOOK.md").read_text(encoding="utf-8")
    section = playbook.split("### Out of scope (say so on the dashboard)", 1)[1].strip().splitlines()[0]
    source = (ROOT / "app" / "dashboard.py").read_text(encoding="utf-8")
    const = next(ast.literal_eval(n.value) for n in ast.walk(ast.parse(source))
                 if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "OUT_OF_SCOPE")
    assert const == section
    assert _re.search(r'st\.markdown\(f"\*\*Out of scope:\*\* \{OUT_OF_SCOPE\}"\)', source)


def test_dashboard_cannot_tell_matches_playbook():
    """review F20: the 'What this data cannot tell you' text is AM_PLAYBOOK.md section 7 word for word."""
    import ast
    playbook = (ROOT / "AM_PLAYBOOK.md").read_text(encoding="utf-8")
    line = next(x for x in playbook.splitlines() if x.startswith('- "What this data cannot tell you": '))
    text = line.split(": ", 1)[1]
    source = (ROOT / "app" / "dashboard.py").read_text(encoding="utf-8")
    const = next(ast.literal_eval(n.value) for n in ast.walk(ast.parse(source))
                 if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "CANNOT_TELL")
    assert const == text
    assert text.endswith("The loan safety cushion here is our estimate from the last three months, measured "
                         "against an assumed 1.25x loan minimum; the lender's own test may be calculated "
                         "differently.")  # audit fixes A1, 2026-11-29
    assert "The 1.25x loan minimum here is our" not in playbook + source
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert text[0].upper() + text[1:] in readme


def test_skill_stops_on_any_nonzero_exit_or_traceback():
    """review F8: steps 2-3 STOP on any non-zero exit or a Traceback, not only on a printed STOP."""
    skill = (ROOT / ".claude" / "skills" / "refresh-portfolio" / "SKILL.md").read_text(encoding="utf-8")
    step2 = skill.split("## 2. Validate", 1)[1].split("## 3.", 1)[0]
    step3 = skill.split("## 3. Clean, then calculate", 1)[1].split("## 4.", 1)[0]
    for step in (step2, step3):
        assert "Traceback" in step and "other" in step and "--stopped" in step and "END" in step


def test_skill_takes_full_page_screenshot():
    """Streamlit scrolls inside its own container: step 8 measures the content, emulates a tall
    viewport, clears it, and checks the PNG height and text, logging an incomplete screenshot."""
    skill = (ROOT / ".claude" / "skills" / "refresh-portfolio" / "SKILL.md").read_text(encoding="utf-8")
    step8 = skill.split("## 8. Dashboard check", 1)[1].split("## 9.", 1)[0]
    assert "take_screenshot with fullPage true" in step8
    assert "evaluate_script" in step8 and "scrollHeight" in step8 and 'data-testid="stMain"' in step8
    assert 'emulate with viewport "1920x<H+200>x1"' in step8
    assert "emulate with no viewport" in step8
    assert "`file work/runs/RUN_ID-dashboard.png`" in step8
    assert "over 2000 px" in step8 and "What this data cannot tell you" in step8
    assert "dashboard screenshot incomplete" in step8 and "SHOT_NOTE" in step8.split("6. Close", 1)[1]


# ---------- review F4: the reviewer rechecks the levels of F1, F3, F4, F5, F6 ----------
PROOF_RUNS = ["2026-09_20261128-143208", "2026-10_20261128-143607"]


def _flags_copy(tmp_path, change) -> Path:
    """Copy of the latest 2026-10 run with flags.csv rows passed through change(rows)."""
    run = _copy_run(tmp_path)
    with open(run / "flags.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    fields = list(rows[0])
    with open(run / "flags.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(change(rows))
    return run


def _set_level(pid, flag, lv):
    def change(rows):
        for r in rows:
            if r["property_id"] == pid and r["flag"] == flag:
                r["level"] = lv
        return rows
    return change


@pytest.mark.parametrize("run_id", PROOF_RUNS)
def test_reviewer_passes_proof_runs_with_flag_levels(run_id):
    ok, lines = review(RUNS / run_id)
    assert ok, "\n".join(lines)
    level_lines = [x for x in lines if " level: " in x]
    assert len(level_lines) == 15 and all(x.startswith("OK   ") for x in level_lines)


def test_reviewer_fails_when_p3_f1_red_changed_to_ok(tmp_path):
    ok, lines = review(_flags_copy(tmp_path, _set_level("P3", "F1", "OK")))
    diffs = [x for x in lines if x.startswith("DIFF")]
    assert not ok and diffs == ["DIFF P3 F1 level: run OK vs recomputed RED"]
    assert lines[-1] == "REVIEWER: FAIL (1 differences)"


@pytest.mark.parametrize("pid,flag,lv,want", [
    ("P3", "F3", "AMBER", "RED"), ("P3", "F4", "OK", "AMBER"), ("P3", "F5", "AMBER", "RED"),
    ("P3", "F6", "OK", "RED"), ("P1", "F1", "AMBER", "OK"),
])
def test_reviewer_fails_on_any_wrong_checked_level(tmp_path, pid, flag, lv, want):
    ok, lines = review(_flags_copy(tmp_path, _set_level(pid, flag, lv)))
    assert not ok and [x for x in lines if x.startswith("DIFF")] == [f"DIFF {pid} {flag} level: run {lv} vs recomputed {want}"]


def test_reviewer_fails_on_missing_or_repeated_flag_row(tmp_path):
    ok, lines = review(_flags_copy(tmp_path, lambda rows: [r for r in rows if not (r["property_id"] == "P2" and r["flag"] == "F4")]))
    assert not ok and "DIFF P2 F4: no row in flags.csv" in lines
    ok, lines = review(_flags_copy(tmp_path, lambda rows: rows + [r for r in rows if r["property_id"] == "P1" and r["flag"] == "F5"]))
    assert not ok and "DIFF P1 F5: duplicate row in flags.csv" in lines


def test_reviewer_ignores_unchecked_flags(tmp_path):
    """F2, F7, F8, F9 levels are not rechecked (only F1, F3, F4, F5, F6)."""
    ok, lines = review(_flags_copy(tmp_path, _set_level("P2", "F8", "OK")))
    assert ok, "\n".join(lines)


# Boundaries: the same comparisons as calculate.py (min_dscr 1.25x, benchmark 94%).
def _levels(**kw):
    from review_figures import flag_levels
    f = {"dscr": Dec("1.50"), "noi_variance_pct": Dec("0"), "occupancy": Dec("0.95"),
         "collections_rate": Dec("0.99"), "late_61_plus": Dec("0")}
    f.update({k: Dec(v) for k, v in kw.items()})
    return flag_levels(f, Dec("1.25"), Dec("0.94"))


@pytest.mark.parametrize("kw,flag,want", [
    ({"dscr": "1.25"}, "F1", "AMBER"),            # exactly the minimum: not below it, so AMBER, not RED
    ({"dscr": "1.2499"}, "F1", "RED"),
    ({"dscr": "1.35"}, "F1", "OK"),               # exactly minimum + 0.10: not below it
    ({"dscr": "1.3499"}, "F1", "AMBER"),
    ({"noi_variance_pct": "-0.03"}, "F3", "AMBER"),   # below by exactly 3%: >= 3%
    ({"noi_variance_pct": "-0.0299"}, "F3", "OK"),
    ({"noi_variance_pct": "-0.10"}, "F3", "RED"),     # below by exactly 10%: >= 10%
    ({"occupancy": "0.94"}, "F4", "OK"),          # exactly the benchmark: not below it
    ({"occupancy": "0.89"}, "F4", "AMBER"),       # exactly 5 points below: not more than 5
    ({"occupancy": "0.8899"}, "F4", "RED"),
    ({"collections_rate": "0.97"}, "F5", "OK"),
    ({"collections_rate": "0.95"}, "F5", "AMBER"),
    ({"collections_rate": "0.9499"}, "F5", "RED"),
    ({"late_61_plus": "0.01"}, "F6", "AMBER"),    # any balance
    ({"late_61_plus": "5000"}, "F6", "AMBER"),    # exactly $5,000: not over it
    ({"late_61_plus": "5000.01"}, "F6", "RED"),
])
def test_flag_level_boundaries(kw, flag, want):
    assert _levels(**kw)[flag] == want


@pytest.mark.parametrize("kw,flag", [
    ({"dscr": "1.25"}, "F1"), ({"dscr": "1.35"}, "F1"), ({"noi_variance_pct": "-0.03"}, "F3"),
    ({"noi_variance_pct": "-0.10"}, "F3"), ({"occupancy": "0.94"}, "F4"), ({"occupancy": "0.89"}, "F4"),
    ({"collections_rate": "0.97"}, "F5"), ({"collections_rate": "0.95"}, "F5"),
    ({"late_61_plus": "5000"}, "F6"),
])
def test_boundaries_agree_with_calculate(kw, flag):
    """calculate.py gives the same level at each exact boundary (its float comparisons with EPS)."""
    import calculate as c
    v = float(next(iter(kw.values())))
    bench, mn = 0.94, 1.25
    theirs = {
        "F1": lambda: c.level(c.lt(v, mn + 0.10), c.lt(v, mn)),
        "F3": lambda: c.level(c.ge(-v, 0.03), c.ge(-v, 0.10)),
        "F4": lambda: c.level(c.lt(v, bench), c.lt(v, bench - 0.05)),
        "F5": lambda: c.level(c.lt(v, 0.97), c.lt(v, 0.95)),
        "F6": lambda: c.level(v > 0, v > 5000),
    }[flag]()
    assert _levels(**kw)[flag] == theirs


# ---------- review F12: "Whole portfolio" box (stored PORTFOLIO row, formatted only) ----------
def _db_portfolio_row(month):
    import sqlite3
    import pandas as pd
    con = sqlite3.connect(f"file:{REAL_DB.as_posix()}?mode=ro", uri=True)   # read-only
    try:
        df = pd.read_sql("SELECT * FROM property_month WHERE property_id='PORTFOLIO' AND month=?", con,
                         params=(month,))
    finally:
        con.close()
    assert len(df) == 1
    return df.iloc[0]


def test_portfolio_line_october_2026():
    from peter_words import portfolio_line
    text = portfolio_line(_db_portfolio_row("2026-10"))
    assert text.startswith("Whole portfolio: profit before the loan $291,936 (")
    assert text.endswith(" vs plan); loan safety cushion 1.39x")
    assert portfolio_line(_db_portfolio_row("2026-07")).endswith("(early estimate)")   # section 3 label


def test_dashboard_shows_portfolio_box_october_2026():
    """In-process render (Streamlit AppTest: no server is started); the database is opened read-only."""
    from streamlit.testing.v1 import AppTest
    before = _db_state()
    at = AppTest.from_file(str(ROOT / "app" / "dashboard.py"), default_timeout=60).run()
    assert not at.exception
    at.selectbox[0].set_value("2026-10").run()
    assert not at.exception and at.title[0].value == "Results for October 2026"
    boxes = [m.value for m in at.markdown if "Whole portfolio:" in m.value]
    assert len(boxes) == 1
    assert "&#36;291,936" in boxes[0] and "loan safety cushion 1.39x" in boxes[0]
    assert _db_state() == before
