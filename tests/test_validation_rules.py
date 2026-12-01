"""Audit E2, E4, E18 (2026-11-28): one small test per AM_PLAYBOOK.md section 5 STOP rule, the git backstop,
clean.py never ending in a traceback, and scripts/record_raw.py refusing when it must.

Non-destructive: every month folder here is a COPY of data/raw/2026-10 inside pytest's tmp_path, checked
against a temp SOURCE.md holding the copy's own checksums (so only the rule under test fires). data/raw,
data/SOURCE.md and db/portfolio.db are only ever read.
"""
import csv
import io
import shutil
import subprocess
import sys

import pytest

import validate
from clean import CleanError, normalize_rent_roll
from pipeline_common import RAW, ROOT, SOURCE_MD, read_csv_text, sha256
from record_raw import record_month
from validate import raw_git_problems, validate_month

RR1, OS1 = "rent_roll_P1.csv", "operating_statement_P1.csv"


# ---------- helpers ----------
def month_copy(tmp_path, name="2026-10"):
    folder = tmp_path / name
    shutil.copytree(RAW / "2026-10", folder)
    return folder


def source_for(folder, path=None):
    """A temp SOURCE.md listing every file in `folder` with its current checksum."""
    path = path or folder.parent / "SOURCE.md"
    rows = [f"| raw/{folder.name}/{f.name} | {sha256(f)} | {f.stat().st_size} |"
            for f in sorted(folder.iterdir()) if f.is_file()]
    path.write_text("| Path | SHA-256 | Bytes |\n|---|---|---|\n" + "\n".join(rows) + "\n", encoding="utf-8")
    return path


def read_rows(f):
    with open(f, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def write_rows(f, rows, fields=None):
    with open(f, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields or list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def set_cell(f, key_col, key, col, value):
    rows = read_rows(f)
    hits = [r for r in rows if r[key_col] == key]
    assert hits, f"{key} not in {f.name}"
    hits[0][col] = value
    write_rows(f, rows)


def first_unit(folder, status="occupied"):
    return next(r for r in read_rows(folder / RR1) if r["status"] == status)


def problems_after(tmp_path, change, name="2026-10"):
    folder = month_copy(tmp_path, name)
    change(folder)
    problems, _, _ = validate_month(folder, source_md=source_for(folder))
    return problems


# ---------- the untouched copy passes (this includes blank lease_rent on vacant units) ----------
def test_untouched_copy_passes_and_vacant_blank_lease_rent_is_allowed(tmp_path):
    folder = month_copy(tmp_path)
    vacant = [r for r in read_rows(folder / RR1) if r["status"] == "vacant"]
    assert vacant and all(r["lease_rent"] == "" for r in vacant)
    assert validate_month(folder, source_md=source_for(folder))[0] == []


# ---------- one test per section 5 rule ----------
def test_missing_unit_id(tmp_path):
    p = problems_after(tmp_path, lambda f: set_cell(f / RR1, "unit_id", "P1-101", "unit_id", ""))
    assert f"{RR1}: 1 row(s) with missing unit_id" in p


@pytest.mark.parametrize("col", ["lease_rent", "charged_this_month", "paid_this_month"])
def test_negative_rent_charge_payment(tmp_path, col):
    def change(f):
        u = first_unit(f)
        set_cell(f / RR1, "unit_id", u["unit_id"], col, "-" + u[col])
    p = problems_after(tmp_path, change)
    assert any(x.startswith(f"{RR1}: negative {col} on unit P1-") for x in p), p


def test_paid_more_than_twice_charged(tmp_path):
    def change(f):
        u = first_unit(f)
        set_cell(f / RR1, "unit_id", u["unit_id"], "paid_this_month", str(3 * int(u["charged_this_month"])))
    p = problems_after(tmp_path, change)
    assert any(x.startswith(f"{RR1}: paid more than 2x charged on unit P1-") for x in p), p


def test_missing_column(tmp_path):
    def change(f):
        rows = read_rows(f / RR1)
        write_rows(f / RR1, [{k: v for k, v in r.items() if k != "notes"} for r in rows])
    assert problems_after(tmp_path, change) == [f"{RR1}: required column(s) missing: notes"]


def test_bad_folder_name(tmp_path):
    assert problems_after(tmp_path, lambda f: None, name="2026-13") == ["folder name '2026-13' is not YYYY-MM"]


def test_income_tie_out(tmp_path):
    def change(f):
        row = next(r for r in read_rows(f / OS1) if r["line_item"] == "rental_income_collected")
        set_cell(f / OS1, "line_item", "rental_income_collected", "actual", str(int(row["actual"]) + 1))
    p = problems_after(tmp_path, change)
    assert len(p) == 1 and p[0].startswith("P1: tie-out fails: rental_income_collected"), p


def test_unlisted_file(tmp_path):
    folder = month_copy(tmp_path)
    md = source_for(folder)
    (folder / "extra.csv").write_text("x\n", encoding="utf-8")
    assert validate_month(folder, source_md=md)[0] == ["2026-10/extra.csv: not listed in data/SOURCE.md"]


def test_negative_statement_line(tmp_path):
    p = problems_after(tmp_path, lambda f: set_cell(f / OS1, "line_item", "payroll", "actual", "-100"))
    assert p == [f"{OS1}: negative actual on line payroll"]


def test_unit_count(tmp_path):
    def change(f):
        rows = read_rows(f / RR1)
        vacant = next(i for i, r in enumerate(rows) if r["status"] == "vacant")  # paid 0: tie-out unchanged
        write_rows(f / RR1, rows[:vacant] + rows[vacant + 1:])
    assert problems_after(tmp_path, change) == [f"{RR1}: 47 distinct unit_ids, properties.csv says 48 units"]


# ---------- blank or non-number value (E18, Lan 2026-11-28) ----------
@pytest.mark.parametrize("col", ["lease_rent", "charged_this_month", "balance_owed", "days_past_due", "bedrooms"])
def test_blank_value_in_rent_roll(tmp_path, col):
    def change(f):
        set_cell(f / RR1, "unit_id", first_unit(f)["unit_id"], col, "")
    p = problems_after(tmp_path, change)
    assert any(x.startswith(f"{RR1}: {col} is blank on unit P1-") for x in p), p


def test_blank_value_in_statement(tmp_path):
    p = problems_after(tmp_path, lambda f: set_cell(f / OS1, "line_item", "payroll", "actual", ""))
    assert p == [f"{OS1}: actual is blank on line payroll"]


def test_text_in_number_column_rent_roll(tmp_path):
    def change(f):
        set_cell(f / RR1, "unit_id", first_unit(f)["unit_id"], "market_rent", "abc")
    p = problems_after(tmp_path, change)
    assert any(x.startswith(f"{RR1}: market_rent is not a number on unit P1-") and "('abc')" in x for x in p), p


def test_text_in_number_column_statement(tmp_path):
    p = problems_after(tmp_path, lambda f: set_cell(f / OS1, "line_item", "payroll", "actual", "12,000"))
    assert p == [f"{OS1}: actual is not a number on line payroll ('12,000')"]


# ---------- whole numbers (review F6/F7, Lan 2026-11-28) ----------
@pytest.mark.parametrize("col,value,rule", [
    ("days_past_due", "-3", "a whole number of 0 or more"),
    ("days_past_due", "12.5", "a whole number of 0 or more"),
    ("bedrooms", "1.5", "a whole number from 0 to 4"),
    ("bedrooms", "5", "a whole number from 0 to 4"),
    ("bedrooms", "-1", "a whole number from 0 to 4"),
])
def test_whole_number_columns_stop(tmp_path, col, value, rule):
    unit = {}

    def change(f):
        unit["id"] = first_unit(f)["unit_id"]
        set_cell(f / RR1, "unit_id", unit["id"], col, value)
    p = problems_after(tmp_path, change)
    assert p == [f"{RR1}: {col} is not {rule} on unit {unit['id']} ({value!r})"]


@pytest.mark.parametrize("col,value", [("days_past_due", "0"), ("days_past_due", "75"), ("bedrooms", "0"),
                                       ("bedrooms", "4"), ("bedrooms", "2.0")])
def test_whole_number_columns_allow_valid_values(tmp_path, col, value):
    p = problems_after(tmp_path, lambda f: set_cell(f / RR1, "unit_id", first_unit(f)["unit_id"], col, value))
    assert p == []


@pytest.mark.parametrize("col", ["days_past_due", "bedrooms"])
def test_clean_never_truncates_a_fraction(tmp_path, col):
    folder = month_copy(tmp_path)
    set_cell(folder / RR1, "unit_id", first_unit(folder)["unit_id"], col, "1.5")
    with pytest.raises(CleanError, match=f"{col} is not a whole number"):
        normalize_rent_roll(read_csv_text(folder / RR1), "P1", "2026-10")


# ---------- robustness rules C1-C5 (audit fixes, Lan 2026-11-29) ----------
@pytest.mark.parametrize("col,what", [("charged_this_month", "rent collected"),
                                      ("market_rent", "rent left on the table")])
def test_c1_total_is_zero(tmp_path, col, what):
    def change(f):
        rows = read_rows(f / RR1)
        for r in rows:
            r[col] = "0"
        write_rows(f / RR1, rows)
    p = problems_after(tmp_path, change)
    assert f"P1: total {col} is 0; {what} cannot be calculated" in p, p


def test_c1_budget_noi_is_zero(tmp_path, monkeypatch):
    real = validate.load_reference

    def zero_budget():
        ref = real()
        b = ref["budget"].copy()
        rows = (b.property_id == "P1") & (b.month == "2026-10")
        b.loc[rows, "budget"] = 0.0
        ref["budget"] = b
        return ref
    monkeypatch.setattr(validate, "load_reference", zero_budget)
    assert problems_after(tmp_path, lambda f: None) == [
        "P1: budget NOI for 2026-10 is 0 in budget.csv; profit versus plan cannot be calculated"]


def test_c2_lease_end_before_lease_start(tmp_path):
    unit = {}

    def change(f):
        u = first_unit(f)
        unit.update(u)
        set_cell(f / RR1, "unit_id", u["unit_id"], "lease_end", "2025-12-01")
    p = problems_after(tmp_path, change)
    assert p == [f"{RR1}: lease_end is before lease_start on unit {unit['unit_id']} "
                 f"({unit['lease_start']!r} to '2025-12-01')"]


def test_c3_file_identical_to_another_months_file(tmp_path):
    folder = month_copy(tmp_path)
    md = source_for(folder)
    with open(md, "a", encoding="utf-8") as fh:  # the same rent roll was recorded for September too
        fh.write(f"| raw/2026-09/rent_roll_P1.csv | {sha256(folder / RR1)} | 1 |\n")
    assert validate_month(folder, source_md=md)[0] == [
        "2026-10/rent_roll_P1.csv: same SHA-256 as 2026-09/rent_roll_P1.csv in data/SOURCE.md "
        "(a different month's file sent again)"]


def test_c4_unit_id_of_another_property(tmp_path):
    def change(f):
        set_cell(f / RR1, "unit_id", first_unit(f)["unit_id"], "unit_id", "P2-115")
    assert problems_after(tmp_path, change) == [f"{RR1}: unit_id does not start with P1- on unit P2-115"]


def test_c5_lease_starts_after_month_end(tmp_path):
    unit = {}

    def change(f):
        unit["id"] = first_unit(f)["unit_id"]
        set_cell(f / RR1, "unit_id", unit["id"], "lease_start", "2026-11-15")
    assert problems_after(tmp_path, change) == [
        f"{RR1}: lease_start is after the month end (2026-10-31) on occupied or notice unit "
        f"{unit['id']} ('2026-11-15')"]


def test_c5_lease_starting_on_the_last_day_is_allowed(tmp_path):
    p = problems_after(tmp_path, lambda f: set_cell(f / RR1, "unit_id", first_unit(f)["unit_id"],
                                                    "lease_start", "2026-10-31"))
    assert p == []


def test_c5_vacant_unit_is_not_checked(tmp_path):
    p = problems_after(tmp_path, lambda f: set_cell(f / RR1, "unit_id", first_unit(f, "vacant")["unit_id"],
                                                    "lease_start", "2026-12-01"))
    assert p == []


# ---------- git backstop (E17 F5: a script that writes raw is caught here) ----------
def _git(repo, *args):
    subprocess.run(["git", "-c", "user.name=test", "-c", "user.email=test@example.invalid", "-C", str(repo), *args],
                   check=True, capture_output=True)


@pytest.fixture
def temp_repo(tmp_path):
    repo = tmp_path / "repo"
    (repo / "data" / "raw" / "2026-10").mkdir(parents=True)
    (repo / "data" / "raw" / "2026-10" / "a.csv").write_text("a\n", encoding="utf-8")
    _git(repo, "init", "-q")
    _git(repo, "add", ".")
    _git(repo, "commit", "-q", "-m", "init")
    return repo


def test_git_backstop_clean_repo_passes(temp_repo):
    assert raw_git_problems(temp_repo) == []


def test_git_backstop_changed_file_stops(temp_repo):
    (temp_repo / "data" / "raw" / "2026-10" / "a.csv").write_text("changed by a script\n", encoding="utf-8")
    p = raw_git_problems(temp_repo)
    assert len(p) == 1 and "git status of data/raw is not clean" in p[0] and "a.csv" in p[0]


def test_git_backstop_untracked_file_stops(temp_repo):
    (temp_repo / "data" / "raw" / "2026-10" / "new.csv").write_text("x\n", encoding="utf-8")
    assert "new.csv" in raw_git_problems(temp_repo)[0]


def test_git_missing_stops(tmp_path, monkeypatch):
    monkeypatch.setattr(validate.shutil, "which", lambda name: None)
    folder = month_copy(tmp_path)
    p = validate_month(folder, source_md=source_for(folder))[0]
    assert p == ["git is not available (not found on PATH); cannot confirm data/raw is unchanged"]


# ---------- clean.py: never a traceback on bad data ----------
def test_clean_cli_stops_without_traceback(tmp_path):
    folder = month_copy(tmp_path)
    set_cell(folder / RR1, "unit_id", first_unit(folder)["unit_id"], "bedrooms", "two")
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "clean.py"), str(folder)],
                       capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 1 and "STOP" in r.stdout and "bedrooms is not a number" in r.stdout
    assert "Traceback" not in r.stderr + r.stdout


def test_normalize_raises_clean_error_not_traceback(tmp_path):
    folder = month_copy(tmp_path)
    set_cell(folder / RR1, "unit_id", first_unit(folder)["unit_id"], "bedrooms", "two")
    with pytest.raises(CleanError, match="bedrooms is blank or not a number"):
        normalize_rent_roll(read_csv_text(folder / RR1), "P1", "2026-10")


# ---------- scripts/record_raw.py (Lan runs it; temp files only) ----------
@pytest.fixture
def new_month(tmp_path):
    raw = tmp_path / "raw"
    folder = raw / "2026-12"
    folder.mkdir(parents=True)
    (folder / "rent_roll_P1.csv").write_text("unit_id\nP1-101\n", encoding="utf-8")
    md = tmp_path / "SOURCE.md"
    md.write_bytes(SOURCE_MD.read_bytes())
    return raw, folder, md


def test_record_raw_refuses_without_a_terminal(new_month, monkeypatch, capsys):
    raw, folder, md = new_month
    before = md.read_bytes()
    monkeypatch.setattr(sys, "stdin", io.StringIO("yes\n"))
    assert record_month(folder, source_md=md, raw_root=raw) is False
    assert "Refused" in capsys.readouterr().out
    assert md.read_bytes() == before


def test_record_raw_refuses_a_month_already_listed(tmp_path, capsys):
    raw = tmp_path / "raw"
    folder = raw / "2026-10"
    shutil.copytree(RAW / "2026-10", folder)
    md = tmp_path / "SOURCE.md"
    md.write_bytes(SOURCE_MD.read_bytes())
    asked = []
    assert record_month(folder, source_md=md, raw_root=raw, ask=lambda q: asked.append(q) or "yes") is False
    assert "already listed" in capsys.readouterr().out
    assert asked == [] and md.read_bytes() == SOURCE_MD.read_bytes()


def test_record_raw_appends_on_yes_only(new_month, capsys):
    raw, folder, md = new_month
    before = md.read_bytes()
    assert record_month(folder, source_md=md, raw_root=raw, ask=lambda q: "no") is False
    assert md.read_bytes() == before
    assert record_month(folder, source_md=md, raw_root=raw, ask=lambda q: "yes") is True
    f = folder / "rent_roll_P1.csv"
    nl = "\r\n" if b"\r\n" in before else "\n"
    assert md.read_bytes()[len(before):] == f"| raw/2026-12/rent_roll_P1.csv | {sha256(f)} | {f.stat().st_size} |{nl}".encode()
    assert "git add data/raw/2026-12 data/SOURCE.md" in capsys.readouterr().out
