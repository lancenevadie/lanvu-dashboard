"""Peter's words: shared formatting for the dashboard and the run log (no calculations).

Takes figures already calculated by scripts/calculate.py (from the run folder or the database) and turns
them into the text Peter reads: rounding per AM_PLAYBOOK.md section 3, labels from sections 3 and 7, and
the status levels from section 7. Moved unchanged from app/dashboard.py in Step 6 so that both say
exactly the same thing.
"""
import re

import pandas as pd

# AM_PLAYBOOK.md section 7 line labels (Lan, 2026-11-27).
LINE_LABELS = {
    "rental_income_collected": "Rental income collected", "other_income": "Other income",
    "payroll": "Payroll", "repairs_maintenance": "Repairs and maintenance", "utilities": "Utilities",
    "marketing": "Marketing", "admin": "Administration", "management_fee": "Management fee",
    "property_tax": "Property tax", "insurance": "Insurance",
}
SCORE_FLAGS = ["F1", "F2", "F3", "F4", "F5", "F6", "F7", "F8"]
NUMBER_WORDS = {1: "One", 2: "Two", 3: "Three"}


# ---------- formatting only (AM_PLAYBOOK.md section 3 rounding) ----------
def money(x) -> str:
    return f"-${abs(x):,.0f}" if round(x) < 0 else f"${x:,.0f}"


def pct(x, signed=False) -> str:
    return f"{x:+.1%}" if signed else f"{x:.1%}"


def ratio(x) -> str:
    return f"{x:.2f}x"


def month_label(m: str) -> str:
    return pd.Period(m, "M").strftime("%B %Y")


def line_label(item: str) -> str:
    return LINE_LABELS.get(item, item)


def plain_lines(text: str) -> str:
    """Swap line_item names inside stored text for their labels."""
    for k, v in LINE_LABELS.items():
        text = re.sub(rf"\b{k}\b", v.lower(), text)
    return text


def join_names(names: list) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def f2_lines(detail) -> list:
    """F2 detail is 'line +$X (+Y%) LEVEL; ...' written by calculate.py: return [(line_item, level)]."""
    if not isinstance(detail, str) or not detail.strip():
        return []
    return [(p.split()[0], p.split()[-1]) for p in detail.split(";") if p.strip()]


# ---------- status and the decision line ----------
def reasons(level, pm_row, flags_p, lines_p) -> list:
    """The flags at one level (RED or AMBER), in Peter's words with this month's values."""
    out = []
    fl = flags_p.set_index("flag")
    lv = fl["level"]
    if lv.get("F1") == level:
        out.append(f"loan safety cushion {ratio(pm_row.dscr)} vs {ratio(pm_row.min_dscr)} minimum"
                   + (" (early estimate)" if pm_row.annualized_basis == "early_estimate" else ""))
    if lv.get("F3") == level:
        out.append(f"profit before the loan {money(-pm_row.noi_variance)} behind plan "
                   f"({pct(pm_row.noi_variance_pct, True)})")
    if lv.get("F5") == level:
        out.append(f"rent collected {pct(pm_row.collections_rate)}")
    if lv.get("F6") == level:
        out.append(f"{money(pm_row.late_61_plus)} rent 61+ days late")
    if lv.get("F4") == level:
        bench = re.search(r"vs (\S+) market", str(fl.loc["F4", "value"]))
        out.append(f"units leased {pct(pm_row.occupancy)}" + (f" vs {bench.group(1)} Dallas market" if bench else ""))
    if lv.get("F7") == level:
        out.append(f"rent left on the table {pct(pm_row.loss_to_lease_pct)} of market rent")
    if lv.get("F2") == level:
        for item, item_level in f2_lines(fl.loc["F2", "detail"]):
            if item_level == level:
                r = lines_p[lines_p.line_item == item].iloc[0]
                out.append(f"{line_label(item).lower()} {money(r.variance)} over plan ({pct(r.variance_pct, True)})")
    if lv.get("F8") == level:
        out.append(f"renewals coming: {fl.loc['F8', 'value']}")
    return out


def decision_line(status: dict, names: dict, pm_m, flags_m, lines_m, sep: str = " ") -> str:
    """First line for Peter (markdown bold on the lead clause).

    sep joins the per-property sentences: " " (run log, one line) or "  \\n" (dashboard, one line each).
    The wording is the same either way."""
    parts = []
    attention = [p for p, s in status.items() if s == "needs attention"]
    watch = [p for p, s in status.items() if s == "to watch"]
    on_track = [p for p, s in status.items() if s == "on track"]
    for pid in attention:
        found = reasons("RED", pm_m.loc[pid], flags_m[flags_m.property_id == pid], lines_m[lines_m.property_id == pid])
        parts.append(f"**{names[pid]} needs attention:** " + "; ".join(found) + ".")
    if not attention:
        parts.append("**No property needs attention this month.**")
    for pid in watch:
        found = reasons("AMBER", pm_m.loc[pid], flags_m[flags_m.property_id == pid], lines_m[lines_m.property_id == pid])
        parts.append(f"{names[pid]} to watch: " + "; ".join(found) + ".")
    if on_track:
        n = len(on_track)
        word = NUMBER_WORDS.get(n, str(n))
        parts.append(f"{word} {'property' if n == 1 else 'properties'} on track "
                     f"({join_names([names[p] for p in on_track])}).")
    return sep.join(parts)


def portfolio_line(pm_row) -> str:
    """The "Whole portfolio" box (AM_PLAYBOOK.md section 7, review F12): the PORTFOLIO row as stored,
    formatted only (no calculation, no flag level: the portfolio row carries no flags)."""
    return (f"Whole portfolio: profit before the loan {money(pm_row.noi)} "
            f"({pct(pm_row.noi_variance_pct, True)} vs plan); loan safety cushion {ratio(pm_row.dscr)}"
            + (" (early estimate)" if pm_row.annualized_basis == "early_estimate" else ""))  # section 3 label


def property_status(flags_p) -> str:
    """AM_PLAYBOOK.md section 7 (Lan, 2026-11-27): F1-F8 only; F9 never changes the level."""
    levels = set(flags_p.loc[flags_p.flag.isin(SCORE_FLAGS), "level"])
    return "needs attention" if "RED" in levels else ("to watch" if "AMBER" in levels else "on track")
