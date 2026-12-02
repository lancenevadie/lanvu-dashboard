"""Step 5: Portfolio Pulse dashboard for Peter (AM_PLAYBOOK.md section 7).

Where the rows come from (Step 11 Part B; reader code in scripts/dashboard_db.py): the class MySQL
database when all five DB_ keys in the Streamlit secrets are filled in (one cached pymysql connection over
TLS: encrypted, server certificate not verified; autocommit, one read at a time, SELECT only, cached 60
seconds), otherwise db/portfolio.db opened read-only, exactly as before. If MySQL cannot be reached, a
warning names the error type only and the page uses the local copy; if there is no local copy (the online
app), the page says the class database could not be reached and stops. MySQL holds a copy of
db/portfolio.db made by scripts/copy_to_mysql.py (run by Lan after each approved load).
Every figure was calculated by scripts/calculate.py and approved by Lan before load.py wrote it; this
file only picks, sorts and formats values (rounding per AM_PLAYBOOK.md section 3). Labels are Peter's
words from sections 3 and 7, never column names.

Run (localhost only): .venv\\Scripts\\python.exe -m streamlit run app/dashboard.py --server.address localhost
"""
import html
import sys
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from dashboard_db import DB, mysql_settings, read_db, read_mysql  # noqa: E402
from peter_words import (SCORE_FLAGS, decision_line, f2_lines, line_label, money,  # noqa: E402
                         month_label, pct, plain_lines, portfolio_line, property_status, ratio)

# Online (Streamlit Cloud) there is no db/portfolio.db to fall back to (audit fixes, 2026-11-29).
MYSQL_DOWN_ONLINE = "The class database could not be reached; please try again in a minute."

# AM_PLAYBOOK.md section 7, data-source line (Lan, 2026-11-29), word for word.
SOURCE_MYSQL = "Data source: the class MySQL database (copied from db/portfolio.db after approval)."
SOURCE_LOCAL = "Data source: the local file db/portfolio.db."

# AM_PLAYBOOK.md section 7, word for word.
CANNOT_TELL = ("why a tenant is late; repair needs not yet billed; whether market rents have moved since "
               "HUD's estimate; anything about property value or sale price. The loan safety cushion here is our "
               "estimate from the last three months, measured against an assumed 1.25x loan minimum; the "
               "lender's own test may be calculated differently.")
# AM_PLAYBOOK.md section 1 "Out of scope (say so on the dashboard)", word for word (audit E7).
OUT_OF_SCOPE = ("Running the buildings; annual budgeting and reforecasting; capital project tracking; hold, sell "
                "or refinance models (DCF/IRR); tax and investor legal reporting. The dashboard may FLAG a property "
                "for review but never recommends a sale or refinance.")
FOOTER = ("VBL Residential Partners, LLC is a fictional firm created for a class project; all property data "
          "is generated. Rent check (F9): HUD FY2026 Fair Market Rents. Occupancy benchmark: DFW 94% in Q3 2026 "
          "(CRE Daily, citing Colliers data).")

# "current" = a balance owed with days_past_due 0 (calculate.py bucket); sorted last.
BUCKET_ORDER = {"61+": 0, "31-60": 1, "1-30": 2, "current": 3}
BUCKET_LABEL = {"61+": "61+ days", "31-60": "31–60 days", "1-30": "1–30 days", "current": "Not yet late"}

# Status palette (dataviz reference): colour is never alone; every chip also carries its word and icon.
CHIP = {
    "RED": ("#fde2e1", "#9b1c1c", "#e5484d", "●"),
    "AMBER": ("#fff1d1", "#6b4200", "#fbb315", "▲"),
    "OK": ("#e3f6e6", "#006c10", "#0aac23", "✓"),
}
ACTUAL_COLOR, PLAN_COLOR = "#257de0", "#666666"


# ---------- page-only formatting ----------
def chip(level: str) -> str:
    bg, fg, border, icon = CHIP[level]
    return (f'<span style="background:{bg};color:{fg};border:1px solid {border};border-radius:10px;'
            f'padding:1px 7px;font-size:0.75em;font-weight:600;white-space:nowrap">{icon} {level}</span>')


def loan_payment_line(r) -> str:
    """Outside-person test (Lan, 2026-12-01): the stored monthly_payment under the F1 chip; nothing if missing."""
    v = r.get("monthly_payment")
    if v is None or (isinstance(v, str) and not v.strip()) or pd.isna(v):
        return ""
    return f'<br><span style="font-size:0.8em;color:#666">loan payment {money(float(v))} this month</span>'


def md(text: str) -> str:
    """Escape $ so Streamlit markdown does not read money as maths."""
    return text.replace("$", r"\$")


# ---------- page ----------
st.set_page_config(page_title="Portfolio Pulse", layout="wide")

d, source = None, SOURCE_LOCAL
if mysql_settings():
    try:
        d, source = read_mysql(), SOURCE_MYSQL
    except Exception as e:  # type only: never the message text, host or password
        # (the reader has already closed the connection and cleared the cached one)
        if not DB.exists():  # online: no local copy to show
            st.error(MYSQL_DOWN_ONLINE)
            st.stop()
        st.warning(f"The class database could not be reached ({type(e).__name__}); showing the local copy.")
        d = None
if d is None:
    if not DB.exists():
        st.error("No database yet: db/portfolio.db is missing. Run the monthly review and approve a load first.")
        st.stop()
    try:
        d = read_db()
    except Exception as e:  # e.g. no properties table yet
        st.error(f"The database could not be read ({e}). Re-run an approved load with scripts/load.py.")
        st.stop()

months = sorted(d["pm"].month.unique())
if not months:
    st.error("The database has no loaded months yet.")
    st.stop()
names = dict(zip(d["props"].property_id, d["props"].name))
pids = list(d["props"].property_id)

head_l, head_r = st.columns([4, 1])
with head_r:
    month = st.selectbox("Month", months[::-1], index=0, format_func=month_label)
with head_l:
    st.caption("Portfolio Pulse · VBL Residential Partners, LLC")
    st.title(f"Results for {month_label(month)}")

pm_m = d["pm"][d["pm"].month == month].set_index("property_id")
flags_m = d["flags"][d["flags"].month == month]
lines_m = d["lines"][d["lines"].month == month]
late_m = d["late"][d["late"].month == month]
status = {p: property_status(flags_m[flags_m.property_id == p]) for p in pids}

# 1. The decision
box = st.error if "needs attention" in status.values() else (st.warning if "to watch" in status.values() else st.success)
box(md(decision_line(status, names, pm_m, flags_m, lines_m, sep="  \n")))  # one line per property

# 1b. Whole portfolio (AM_PLAYBOOK.md section 7, review F12): the stored PORTFOLIO row, formatted only;
# no flag colours (the portfolio row carries no flags).
if "PORTFOLIO" in pm_m.index:
    st.markdown(f'<div style="border:1px solid rgba(128,128,128,0.35);border-radius:6px;padding:8px 12px;'
                f'margin:4px 0 12px 0">'
                f'{html.escape(portfolio_line(pm_m.loc["PORTFOLIO"])).replace("Whole portfolio:", "<b>Whole portfolio:</b>", 1)}'
                f'</div>'
                .replace("$", "&#36;"), unsafe_allow_html=True)

early = (pm_m.loc[pids, "annualized_basis"] == "early_estimate").any()

# 2. Property scorecard
st.subheader("Property scorecard")
cols = [("F1", "Loan safety cushion"), ("F2", "Expenses versus plan"), ("F3", "Profit before the loan, versus plan"),
        ("F4", "Units leased"), ("F5", "Rent collected"), ("F6", "Late rent, 61+ days"),
        ("F7", "Rent left on the table"), ("F8", "Renewals coming (60 days)")]


def cell_value(flag, r, fl) -> str:
    if flag == "F1":
        return ratio(r.dscr) + (" <i>(early estimate)</i>" if r.annualized_basis == "early_estimate" else "")
    if flag == "F2":
        n = len(f2_lines(fl.loc["F2", "detail"]))
        return "All lines within plan" if n == 0 else f"{n} line{'s' if n > 1 else ''} over plan"
    if flag == "F3":
        return f"{money(r.noi)} ({pct(r.noi_variance_pct, True)})"
    if flag == "F4":
        return pct(r.occupancy)
    if flag == "F5":
        return pct(r.collections_rate)
    if flag == "F6":
        return money(r.late_61_plus)
    if flag == "F7":
        return pct(r.loss_to_lease_pct)
    return html.escape(str(fl.loc["F8", "value"]))  # e.g. "12 leases (12.5% of units)"


th = "padding:6px 8px;text-align:left;font-size:0.8em;color:#666;border-bottom:1px solid #ddd;vertical-align:bottom"
td = "padding:8px;border-bottom:1px solid #eee;vertical-align:top"
rows = []
STATUS_RANK = {"needs attention": 0, "to watch": 1, "on track": 2}
for pid in sorted(pids, key=lambda p: STATUS_RANK[status[p]]):  # worst first; ties keep property order
    r, fl = pm_m.loc[pid], flags_m[flags_m.property_id == pid].set_index("flag")
    cells = [f'<td style="{td}"><b>{html.escape(names[pid])}</b><br>'
             f'<span style="font-size:0.8em;color:#666">{status[pid]}</span></td>']
    for flag, _ in cols:
        cells.append(f'<td style="{td}">{cell_value(flag, r, fl)}<br>{chip(fl.loc[flag, "level"])}'
                     f'{loan_payment_line(r) if flag == "F1" else ""}</td>')
    cells.append(f'<td style="{td}">{money(r.cash_flow_after_ds)}</td>')
    cells.append(f'<td style="{td}">{pct(r.cash_on_cash)}</td>')
    rows.append("<tr>" + "".join(cells) + "</tr>")
header = (f'<th style="{th}">Property</th>' + "".join(f'<th style="{th}">{lab}</th>' for _, lab in cols)
          + f'<th style="{th}">Cash left for owners this month</th><th style="{th}">Owners\' yearly cash return</th>')
st.markdown(f'<div style="overflow-x:auto"><table style="border-collapse:collapse;width:100%">'
            f'<tr>{header}</tr>{"".join(rows)}</table></div>'.replace("$", "&#36;"), unsafe_allow_html=True)
if early:
    st.caption("Early estimate: fewer than three months of results, so the loan safety cushion and owners' "
               "yearly cash return use this month × 12.")

actions = flags_m[flags_m.level.isin(["RED", "AMBER"]) & flags_m.flag.isin(SCORE_FLAGS)].copy()
if not actions.empty:
    actions["rank"] = actions.level.map({"RED": 0, "AMBER": 1})
    actions = actions.sort_values(["rank", "property_id", "flag"])
    st.markdown("**Suggested actions**")
    st.markdown("\n".join(f"- {chip(a.level)} {html.escape(names[a.property_id])}: {md(html.escape(plain_lines(a.action)))}"
                          for a in actions.itertuples()), unsafe_allow_html=True)

f9 = flags_m[(flags_m.flag == "F9") & (flags_m.level != "OK")]
for a in f9.itertuples():
    st.caption(md(f"Data check: possible typo in the rent roll at {names[a.property_id]} ({a.detail})."))

# 3. NOI vs budget by month
st.subheader("Profit before the loan versus plan, by month")
# Only months up to and including the month picked (audit fixes B1, 2026-11-29).
pm_all = d["pm"][d["pm"].property_id.isin(pids) & (d["pm"].month <= month)].sort_values("month")
# One chart per property in Streamlit columns: side by side on desktop, stacked on a phone.
# Transparent backgrounds so the charts sit on the dark page; title gets its own top margin.
for col, pid in zip(st.columns(len(pids)), pids):
    s = pm_all[pm_all.property_id == pid]
    x = [pd.Period(m, "M").strftime("%b %Y") for m in s.month]
    fig = go.Figure()
    fig.add_trace(go.Bar(x=x, y=s.noi, name="Actual", marker=dict(color=ACTUAL_COLOR, cornerradius=4),
                         customdata=[pct(v, True) for v in s.noi_variance_pct],
                         hovertemplate="%{x}<br>Actual: $%{y:,.0f}<br>Versus plan: %{customdata}<extra></extra>"))
    fig.add_trace(go.Scatter(x=x, y=s.noi_budget, name="Plan", mode="lines+markers",
                             line=dict(color=PLAN_COLOR, width=2, dash="dash"), marker=dict(size=8),
                             hovertemplate="%{x}<br>Plan: $%{y:,.0f}<extra></extra>"))
    fig.update_yaxes(tickprefix="$", tickformat=",.0f", rangemode="tozero", gridcolor="rgba(128,128,128,0.25)")
    fig.update_xaxes(showgrid=False)
    fig.update_layout(title=dict(text=names[pid], x=0, xanchor="left", y=0.97, yanchor="top"),
                      height=320, margin=dict(l=10, r=10, t=50, b=10), bargap=0.45,
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      legend=dict(orientation="h", yanchor="top", y=-0.12, x=0), hovermode="closest")
    with col:
        st.plotly_chart(fig, width="stretch")

# 4. Late rent and F2 lines over plan
left, right = st.columns([3, 2])
with left:
    st.subheader("Late rent, by how late")
    if late_m.empty:
        st.write("No late rent this month.")
    else:
        t = late_m.assign(o=late_m.bucket.map(BUCKET_ORDER)).sort_values(["o", "balance_owed"], ascending=[True, False])
        st.dataframe(pd.DataFrame({
            "Property": t.property_id.map(names), "Unit": t.unit_id,
            "Amount owed": t.balance_owed.map(money), "Days late": t.days_past_due.astype(int),
            "How late": t.bucket.map(BUCKET_LABEL)}), hide_index=True, width="stretch", height=320)
        st.caption(md(" · ".join(f"{names[p]}: {money(pm_m.loc[p].late_61_plus)} 61+ days, "
                              f"{money(pm_m.loc[p].late_31_60)} 31–60, {money(pm_m.loc[p].late_1_30)} 1–30"
                              for p in pids)))
with right:
    st.subheader("Expense lines over plan")
    over = []
    for pid in pids:
        fl = flags_m[(flags_m.property_id == pid) & (flags_m.flag == "F2")]
        for item, level in f2_lines(fl.detail.iloc[0] if len(fl) else None):
            r = lines_m[(lines_m.property_id == pid) & (lines_m.line_item == item)].iloc[0]
            over.append({"Property": names[pid], "Line": line_label(item), "Actual": money(r.actual),
                         "Plan": money(r.budget), "Over plan": f"{money(r.variance)} ({pct(r.variance_pct, True)})",
                         "Level": level})
    if over:
        # Plain HTML table: cells wrap, so "Over plan" always shows in full (desktop and phone).
        heads = ["Property", "Line", "Over plan", "Actual", "Plan", "Level"]  # "Over plan" next to the line
        body = "".join("<tr>" + "".join(f'<td style="{td}">{html.escape(str(o[h]))}</td>' for h in heads) + "</tr>"
                       for o in over)
        head = "".join(f'<th style="{th}">{h}</th>' for h in heads)
        table = (f'<div style="overflow-x:auto"><table style="border-collapse:collapse;width:100%">'
                 f'<tr>{head}</tr>{body}</table></div>')
        st.markdown(table.replace("$", "&#36;"), unsafe_allow_html=True)
    else:
        st.write("No expense line is over plan by 3% and $1,000 or more this month.")

# 5. Limits and footer (AM_PLAYBOOK.md section 7, word for word)
st.divider()
st.markdown(f"**What this data cannot tell you:** {CANNOT_TELL}")
st.markdown(f"**Out of scope:** {OUT_OF_SCOPE}")
st.caption(FOOTER)
st.caption(source)  # AM_PLAYBOOK.md section 7 data-source line
