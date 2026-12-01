"""Step 4: every AM_PLAYBOOK.md section 3 metric (per property and portfolio) and section 4 flags F1-F9.

Reads the run folder made by clean.py and writes, into that folder:
  metrics.csv     one row per property + PORTFOLIO (full precision)
  line_items.csv  actual vs budget for every operating statement line
  flags.csv       F1-F9 per property: level RED / AMBER / OK, value, suggested action, detail
  late_units.csv  units with a late balance (for the late-rent table)
  summary.json    rounded headline figures (section 3 rounding) and flags

Annualized NOI (section 3, rule confirmed by Lan 2026-11-27): trailing 3 months x 4 = this month plus
the two before it, read from data/raw. Each earlier month must pass validate first. If the month two
back is before the first month folder in data/raw, it is an "early estimate" (this month x 12). A
needed earlier month that is missing or fails validation STOPS the run.

Run: .venv\\Scripts\\python.exe scripts\\calculate.py work\\runs\\<run-id>
"""
import json
import sys
from datetime import timedelta
from pathlib import Path

import pandas as pd

from clean import read_month
from pipeline_common import (EXPENSE_LINES, INCOME_LINES, MONTH_RE, RAW, load_reference, month_shift,
                             os_name, rr_name)
from validate import validate_month

EPS = 1e-9
ACTIONS = {
    # F1 has one action per level (Lan, 2026-11-27); see action_for().
    "F1": {"AMBER": "Close to the loan minimum: watch expenses and reserves",
           "RED": "Below loan minimum: review expenses and reserves with the manager"},
    "F2": "Ask the manager to explain {lines}",
    "F3": "Profit before the loan behind plan by ${gap:,.0f}",
    "F4": "Leasing behind the Dallas market",
    "F5": "Collections behind: ask for the late-rent plan",
    "F6": "List of units 61+ days late",
    "F7": "Rents below market: review renewal pricing",
    "F8": "Renewals coming: {n} leases",
    "F9": "Possible typo in the rent roll",
}


def action_for(flag: str, lv: str, **fmt) -> str:
    """Suggested action (AM_PLAYBOOK.md section 4) for a flag at level lv; "" when OK."""
    if lv == "OK":
        return ""
    text = ACTIONS[flag]
    return (text[lv] if isinstance(text, dict) else text).format(**fmt)


class CalcError(Exception):
    pass


def lt(a, b) -> bool:
    return a < b - EPS


def ge(a, b) -> bool:
    return a >= b - EPS


def level(amber: bool, red: bool = False) -> str:
    return "RED" if red else ("AMBER" if amber else "OK")


def noi_of(st: pd.DataFrame) -> float:
    act = st.set_index("line_item")["actual"]
    return float(act[INCOME_LINES].sum() - act[EXPENSE_LINES].sum())


def prior_nois(month: str, raw_root: Path) -> tuple[str, dict]:
    """Return (basis, {pid: [noi two months back, noi one month back]}); basis 'trailing_3m' or 'early_estimate'."""
    folders = [p.name for p in Path(raw_root).iterdir() if p.is_dir() and MONTH_RE.match(p.name)]
    earliest = min(folders + [month])
    m2, m1 = month_shift(month, -2), month_shift(month, -1)
    if m2 < earliest:
        return "early_estimate", {}
    out = {}
    for pm in (m2, m1):
        folder = Path(raw_root) / pm
        if not folder.is_dir():
            raise CalcError(f"annualized NOI for {month} needs {pm}, which is missing from {raw_root}")
        problems, _, _ = validate_month(folder)
        if problems:
            raise CalcError(f"annualized NOI for {month} needs {pm}, which fails validation: "
                            + "; ".join(problems))
        for pid, (_, st) in read_month(folder).items():
            out.setdefault(pid, []).append(noi_of(st))
    return "trailing_3m", out


def property_month(rr, st, pid, month, ref, basis, prior):
    props, loans, hud = ref["properties"], ref["loans"], ref["hud"]
    units = int(props.loc[pid, "units"])
    month_end = pd.Period(month, "M").end_time.normalize()

    occ = rr["status"].isin(["occupied", "notice"])
    occupied = int(occ.sum())
    gpr = float(rr["market_rent"].sum())
    ltl = float((rr["market_rent"] - rr["lease_rent"])[occ].clip(lower=0).sum())
    charged, paid = float(rr["charged_this_month"].sum()), float(rr["paid_this_month"].sum())
    dpd, bal = rr["days_past_due"], rr["balance_owed"]
    late = {"late_1_30": float(bal[(dpd >= 1) & (dpd <= 30)].sum()),
            "late_31_60": float(bal[(dpd >= 31) & (dpd <= 60)].sum()),
            "late_61_plus": float(bal[dpd >= 61].sum())}

    act = st.set_index("line_item")["actual"]
    egi = float(act[INCOME_LINES].sum())
    opex = float(act[EXPENSE_LINES].sum())
    noi = egi - opex

    b = ref["budget"]
    b = b[(b["property_id"] == pid) & (b["month"] == month)].set_index("line_item")["budget"]
    if set(b.index) != set(INCOME_LINES + EXPENSE_LINES):
        raise CalcError(f"budget.csv has no complete budget for {pid} {month}")
    noi_budget = float(b[INCOME_LINES].sum() - b[EXPENSE_LINES].sum())

    monthly_payment = float(loans.loc[pid, "monthly_payment"])
    ads = monthly_payment * 12
    ann_noi = (sum(prior[pid]) + noi) * 4 if basis == "trailing_3m" else noi * 12
    equity = float(props.loc[pid, "equity_invested"])
    min_dscr = float(loans.loc[pid, "min_dscr"])

    m = {"month": month, "property_id": pid, "units": units, "occupied_units": occupied,
         "occupancy": occupied / units, "gpr": gpr, "loss_to_lease": ltl, "loss_to_lease_pct": ltl / gpr,
         "charged": charged, "paid": paid, "collections_rate": paid / charged, **late,
         "egi": egi, "opex": opex, "noi": noi, "noi_budget": noi_budget,
         "noi_variance": noi - noi_budget, "noi_variance_pct": (noi - noi_budget) / noi_budget,
         "monthly_payment": monthly_payment, "annual_debt_service": ads, "annualized_noi": ann_noi,
         "annualized_basis": basis, "dscr": ann_noi / ads, "min_dscr": min_dscr,
         "cash_flow_after_ds": noi - monthly_payment, "cash_on_cash": (ann_noi - ads) / equity,
         "equity_invested": equity}

    lines = pd.DataFrame({"month": month, "property_id": pid, "line_item": act.index,
                          "category": st.set_index("line_item")["category"].values,
                          "actual": act.values.astype(float)})
    lines["budget"] = lines["line_item"].map(b).astype(float)
    lines["variance"] = lines["actual"] - lines["budget"]
    lines["variance_pct"] = lines["variance"] / lines["budget"]

    late_units = rr.loc[bal > 0, ["month", "property_id", "unit_id", "balance_owed", "days_past_due"]].copy()
    late_units["bucket"] = pd.cut(late_units["days_past_due"], [-1, 0, 30, 60, 10**6],
                                  labels=["current", "1-30", "31-60", "61+"]).astype(str)

    # ---- section 4 flags ----
    f = []

    def add(flag, lv, value, detail="", **fmt):
        f.append({"month": month, "property_id": pid, "flag": flag, "level": lv, "value": value,
                  "action": action_for(flag, lv, **fmt), "detail": detail})

    dscr = m["dscr"]
    add("F1", level(lt(dscr, min_dscr + 0.10), lt(dscr, min_dscr)),
        f"{dscr:.2f}x vs {min_dscr:.2f}x minimum" + (" (early estimate)" if basis == "early_estimate" else ""))
    exp = lines[lines["category"] == "expense"]
    hits = []
    for _, r in exp.iterrows():
        lv = level(ge(r.variance, 0.03 * r.budget) and ge(r.variance, 1000),
                   ge(r.variance, 0.10 * r.budget) and ge(r.variance, 5000))
        if lv != "OK":
            hits.append((lv, r.line_item, r.variance, r.variance_pct))
    worst = "RED" if any(h[0] == "RED" for h in hits) else ("AMBER" if hits else "OK")
    add("F2", worst, f"{len(hits)} line(s) over budget",
        "; ".join(f"{h[1]} +${h[2]:,.0f} (+{h[3]:.1%}) {h[0]}" for h in hits),
        lines=", ".join(h[1] for h in hits))
    short = -m["noi_variance_pct"]
    add("F3", level(ge(short, 0.03), ge(short, 0.10)),
        f"NOI ${noi:,.0f} vs budget ${noi_budget:,.0f} ({m['noi_variance_pct']:+.1%})",
        gap=-m["noi_variance"])
    bench = ref["occupancy_benchmark"]
    add("F4", level(lt(m["occupancy"], bench), lt(m["occupancy"], bench - 0.05)),
        f"{m['occupancy']:.1%} vs {bench:.0%} market")
    add("F5", level(lt(m["collections_rate"], 0.97), lt(m["collections_rate"], 0.95)),
        f"{m['collections_rate']:.1%}")
    l61 = late["late_61_plus"]
    add("F6", level(l61 > 0, l61 > 5000), f"${l61:,.0f}",
        ", ".join(late_units.loc[late_units["bucket"] == "61+", "unit_id"]))
    add("F7", level(ge(m["loss_to_lease_pct"], 0.03), ge(m["loss_to_lease_pct"], 0.06)),
        f"{m['loss_to_lease_pct']:.1%}")
    ends = pd.to_datetime(rr["lease_end"].replace("", None))
    ending = int(((ends > month_end) & (ends <= month_end + timedelta(days=60))).sum())
    add("F8", level(ge(ending / units, 0.10)), f"{ending} leases ({ending / units:.1%} of units)", n=ending)
    if not set(rr["bedrooms"]) <= set(hud.index):
        raise CalcError(f"{pid} {month}: bedroom count with no HUD FMR: {sorted(set(rr['bedrooms']) - set(hud.index))}")
    h = rr["bedrooms"].map(hud)
    out = rr[rr["lease_rent"].notna() & (lt(rr["lease_rent"], h) | (rr["lease_rent"] > 3 * h + EPS))]
    add("F9", level(len(out) > 0), f"{len(out)} unit(s)",
        ", ".join(f"{u} ${r:,.0f}" for u, r in zip(out["unit_id"], out["lease_rent"])))
    return m, lines, late_units, f


def portfolio_row(rows: list[dict], month: str) -> dict:
    df = pd.DataFrame(rows)
    s = df.select_dtypes("number").sum()
    p = {"month": month, "property_id": "PORTFOLIO"}
    for c in ["units", "occupied_units", "gpr", "loss_to_lease", "charged", "paid", "late_1_30", "late_31_60",
              "late_61_plus", "egi", "opex", "noi", "noi_budget", "noi_variance", "monthly_payment",
              "annual_debt_service", "annualized_noi", "cash_flow_after_ds", "equity_invested"]:
        p[c] = float(s[c])
    p.update({"occupancy": p["occupied_units"] / p["units"], "loss_to_lease_pct": p["loss_to_lease"] / p["gpr"],
              "collections_rate": p["paid"] / p["charged"], "noi_variance_pct": p["noi_variance"] / p["noi_budget"],
              "annualized_basis": df["annualized_basis"].iloc[0], "dscr": p["annualized_noi"] / p["annual_debt_service"],
              "min_dscr": None,
              "cash_on_cash": (p["annualized_noi"] - p["annual_debt_service"]) / p["equity_invested"]})
    return p


def summarize(metrics: pd.DataFrame, flags: pd.DataFrame, run_id: str, notes: list) -> dict:
    """Headline figures with section 3 rounding: money whole dollars, DSCR 2 decimals, percentages 1 decimal."""
    out = {"run_id": run_id, "month": metrics["month"].iloc[0], "properties": {}, "suspicious_notes": notes}
    for _, r in metrics.iterrows():
        d = {"occupancy_pct": round(r.occupancy * 100, 1), "collections_pct": round(r.collections_rate * 100, 1),
             "loss_to_lease_pct": round(r.loss_to_lease_pct * 100, 1), "late_61_plus": round(r.late_61_plus),
             "noi": round(r.noi), "noi_budget": round(r.noi_budget),
             "noi_vs_budget_pct": round(r.noi_variance_pct * 100, 1), "dscr": round(r.dscr, 2),
             "annualized_basis": r.annualized_basis, "cash_flow_after_ds": round(r.cash_flow_after_ds),
             "cash_on_cash_pct": round(r.cash_on_cash * 100, 1)}
        fl = flags[(flags["property_id"] == r.property_id) & (flags["level"] != "OK")]
        d["flags"] = {x.flag: {"level": x.level, "value": x.value, "action": x.action} for x in fl.itertuples()}
        out["properties"][r.property_id] = d
    return out


def calculate_run(run_dir, raw_root: Path = RAW) -> dict:
    run_dir = Path(run_dir)
    meta = json.loads((run_dir / "validation.json").read_text(encoding="utf-8"))
    month, ref = meta["month"], load_reference()
    basis, prior = prior_nois(month, raw_root)
    rows, lines, lates, flags = [], [], [], []
    for pid in ref["properties"].index:
        rr = pd.read_csv(run_dir / "clean" / rr_name(pid), keep_default_na=False,
                         dtype={"lease_start": str, "lease_end": str, "notes": str, "note_check": str})
        rr["lease_rent"] = pd.to_numeric(rr["lease_rent"].replace("", None))
        st = pd.read_csv(run_dir / "clean" / os_name(pid))
        m, li, lu, f = property_month(rr, st, pid, month, ref, basis, prior)
        rows.append(m)
        lines.append(li)
        lates.append(lu)
        flags.extend(f)
    rows.append(portfolio_row(rows, month))
    metrics, flags = pd.DataFrame(rows), pd.DataFrame(flags)
    metrics.to_csv(run_dir / "metrics.csv", index=False)
    pd.concat(lines).to_csv(run_dir / "line_items.csv", index=False)
    pd.concat(lates).to_csv(run_dir / "late_units.csv", index=False)
    flags.to_csv(run_dir / "flags.csv", index=False)
    summary = summarize(metrics, flags, meta["run_id"], meta["suspicious_notes"])
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return {"metrics": metrics, "flags": flags, "summary": summary}


def print_summary(summary: dict) -> None:
    month_label = pd.Period(summary["month"], "M").strftime("%B %Y")
    print(f"\nResults for {month_label}  (run {summary['run_id']})")
    head = f"{'':10}{'Occ':>7}{'Collect':>9}{'LTL':>6}{'61+ late':>10}{'NOI':>11}{'vs bud':>8}{'DSCR':>7}{'CF after DS':>13}{'CoC':>7}"
    print(head)
    for pid, d in summary["properties"].items():
        print(f"{pid:10}{d['occupancy_pct']:>6.1f}%{d['collections_pct']:>8.1f}%{d['loss_to_lease_pct']:>5.1f}%"
              f"{d['late_61_plus']:>10,}{d['noi']:>11,}{d['noi_vs_budget_pct']:>+7.1f}%{d['dscr']:>6.2f}x"
              f"{d['cash_flow_after_ds']:>13,}{d['cash_on_cash_pct']:>6.1f}%")
    basis = next(iter(summary["properties"].values()))["annualized_basis"]
    print(f"(DSCR and CoC use annualized NOI: {'trailing 3 months x 4' if basis == 'trailing_3m' else 'early estimate, month x 12'})")
    print("\nFlags (portfolio row carries no flags):")
    for pid, d in summary["properties"].items():
        if pid == "PORTFOLIO":
            continue
        if not d["flags"]:
            print(f"  {pid}: on track")
        for fl, x in d["flags"].items():
            print(f"  {pid} {fl} {x['level']:5} {x['value']}  ->  {x['action']}")
    notes = summary["suspicious_notes"]
    print(f"\nSuspicious notes: {len(notes) or 'none'}")
    for n in notes:
        print(f"  {n['result']}: {n['file']} {n['unit_id']}: \"{n['note']}\"")


def main(argv) -> int:
    if len(argv) != 2:
        print("usage: calculate.py <run folder>")
        return 2
    try:
        res = calculate_run(argv[1])
    except CalcError as e:
        print(f"STOP: {e}")
        return 1
    print_summary(res["summary"])
    print(f"\nSaved metrics.csv, line_items.csv, flags.csv, late_units.csv, summary.json in {argv[1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
