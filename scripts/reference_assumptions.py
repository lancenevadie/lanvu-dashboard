"""Step 1 Part B: generated portfolio assumptions for 3 fictional Class A mid-rise properties.

Every input below is labelled SOURCE or ESTIMATE. All derived figures (rents, NOI, payment,
DSCR, cash-on-cash) are computed here, never typed in by hand.

Run without arguments to print the proposal (nothing is saved).
Run with --save (only after Lan approves) to write properties.csv, loans.csv and budget.csv.
"""
import math
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "data" / "reference"
MONTHS = ["2026-07", "2026-08", "2026-09", "2026-10"]
EXPENSE_LINES = ["payroll", "repairs_maintenance", "utilities", "marketing", "admin",
                 "management_fee", "property_tax", "insurance"]
MIN_DSCR = 1.25          # SOURCE: Fannie Mae conventional term sheet, "Minimum DSCR 1.25x"
AMORT_YEARS = 30         # SOURCE: Fannie Mae term sheet, "Amortization: up to 30 years"
MAX_LTV = 0.80           # SOURCE: Fannie Mae term sheet, "Maximum LTV 80%" (used as a check only)
CLOSING_COST_PCT = 0.02  # ESTIMATE: acquisition closing costs paid with equity
MGMT_FEE_PCT = 0.03      # ESTIMATE: third-party management fee, % of money collected
TAX_RATE = 0.0224        # ESTIMATE: combined Dallas rate (propertytaxalmanac.com, 2025 adopted rates)
ASSESSMENT_RATIO = 0.90  # ESTIMATE: assessed value / purchase price (Dallas County reassesses after a sale)
TAX_PCT_OF_PRICE = TAX_RATE * ASSESSMENT_RATIO  # = 2.016% of purchase price per year

# ---- property inputs (all ESTIMATE unless noted) ----------------------------------------
PROPERTIES = [
    dict(
        property_id="P1", name="Halden Flats", zip="75204", units=48, year_built=2021,
        mix={0: 6, 1: 26, 2: 14, 3: 2},                       # bedrooms: units
        rent={0: 1750, 1: 1950, 2: 2750, 3: 3600},            # market (asking) rent per month
        occupancy=0.95, loss_to_lease=0.02, collections=0.985,
        other_income_per_unit=150,                            # $/unit/month: parking, pets, fees, utility bill-back
        opex_per_unit_year=dict(payroll=2100, repairs_maintenance=600, utilities=1000, marketing=300,
                                admin=500, insurance=850),
        cap_rate=0.050, interest_rate=0.0575, target_dscr=1.50,
    ),
    dict(
        property_id="P2", name="Larkspur Yard", zip="75206", units=96, year_built=2019,
        mix={0: 10, 1: 50, 2: 30, 3: 6},
        rent={0: 1700, 1: 1825, 2: 2500, 3: 3250},
        occupancy=0.95, loss_to_lease=0.02, collections=0.985,
        other_income_per_unit=150,
        opex_per_unit_year=dict(payroll=1750, repairs_maintenance=700, utilities=1000, marketing=250,
                                admin=425, insurance=850),
        cap_rate=0.050, interest_rate=0.0560, target_dscr=1.55,
    ),
    dict(
        property_id="P3", name="Corvel Heights", zip="75219", units=120, year_built=2016,
        mix={0: 12, 1: 62, 2: 38, 3: 8},
        rent={0: 1700, 1: 1875, 2: 2600, 3: 3350},
        occupancy=0.93, loss_to_lease=0.025, collections=0.98,
        other_income_per_unit=140,
        opex_per_unit_year=dict(payroll=1600, repairs_maintenance=800, utilities=1050, marketing=225,
                                admin=400, insurance=850),
        cap_rate=0.0525, interest_rate=0.0610, target_dscr=1.30,
    ),
]
# Seasonal utilities budget (ESTIMATE): Dallas summer cooling load in Jul/Aug.
UTILITIES_SEASON = {"2026-07": 1.15, "2026-08": 1.15, "2026-09": 0.95, "2026-10": 0.75}


def monthly_payment(principal: float, annual_rate: float, years: int) -> float:
    r, n = annual_rate / 12, years * 12
    return principal * r / (1 - (1 + r) ** -n)


def hud_fmr() -> dict:
    m = pd.read_csv(REF / "market.csv")
    return dict(zip(m["bedrooms"], m["hud_fmr_rent"]))


def compute(p: dict) -> dict:
    units = sum(p["mix"].values())
    assert units == p["units"], f"{p['property_id']}: unit mix sums to {units}, not {p['units']}"
    gpr_month = sum(p["mix"][b] * p["rent"][b] for b in p["mix"])
    rental_collected = gpr_month * p["occupancy"] * (1 - p["loss_to_lease"]) * p["collections"]
    other = p["other_income_per_unit"] * units
    egi = rental_collected + other
    opex = {k: v * units / 12 for k, v in p["opex_per_unit_year"].items()}
    opex["management_fee"] = MGMT_FEE_PCT * egi
    # Property tax = TAX_PCT_OF_PRICE x price, and price = NOI / cap rate, so solve together:
    # NOI = NOI_before_tax / (1 + TAX_PCT_OF_PRICE / cap_rate)
    noi_before_tax_year = (egi - sum(opex.values())) * 12
    noi_year = noi_before_tax_year / (1 + TAX_PCT_OF_PRICE / p["cap_rate"])
    opex["property_tax"] = (noi_before_tax_year - noi_year) / 12
    opex_total = sum(opex.values())
    noi_month = egi - opex_total
    assert abs(noi_month * 12 - noi_year) < 0.01
    # Loan sized so starting DSCR lands near the design target, rounded down to $25k
    factor = monthly_payment(1, p["interest_rate"], AMORT_YEARS)
    loan = math.floor(noi_year / (p["target_dscr"] * 12 * factor) / 25_000) * 25_000
    pmt = monthly_payment(loan, p["interest_rate"], AMORT_YEARS)
    ads = pmt * 12
    price = noi_year / p["cap_rate"]
    equity = price * (1 + CLOSING_COST_PCT) - loan
    return dict(units=units, gpr_month=gpr_month, rental_collected=rental_collected, other=other,
                egi=egi, opex=opex, opex_total=opex_total, noi_month=noi_month, noi_year=noi_year,
                loan=loan, pmt=pmt, ads=ads, price=price, equity=equity, ltv=loan / price,
                dscr=noi_year / ads, coc=(noi_year - ads) / equity)


def check_rents_above_hud(fmr: dict) -> list[str]:
    problems = []
    for p in PROPERTIES:
        for b, r in p["rent"].items():
            if r <= fmr[b]:
                problems.append(f"{p['property_id']} {b}BR rent {r} not above HUD FMR {fmr[b]}")
    return problems


def proposal_table(results: dict, fmr: dict) -> pd.DataFrame:
    rows = {}
    def add(label, fn, src):
        rows[(label, src)] = [fn(p, results[p["property_id"]]) for p in PROPERTIES]
    add("Name", lambda p, r: p["name"], "Estimate (fictional)")
    add("ZIP", lambda p, r: p["zip"], "Estimate (real Dallas ZIP)")
    add("Units", lambda p, r: r["units"], "Lan (D2)")
    add("Year built", lambda p, r: p["year_built"], "Estimate")
    add("Mix 0/1/2/3 BR", lambda p, r: "/".join(str(p["mix"][b]) for b in range(4)), "Estimate")
    for b in range(4):
        add(f"Market rent {b}BR (HUD {fmr[b]:,})", lambda p, r, b=b: f"{p['rent'][b]:,} ({p['rent'][b]/fmr[b]:.0%})",
            "Estimate; HUD floor = source")
    add("Occupancy / LTL / collections", lambda p, r: f"{p['occupancy']:.0%} / {p['loss_to_lease']:.1%} / {p['collections']:.1%}", "Estimate")
    add("Other income $/unit/mo", lambda p, r: p["other_income_per_unit"], "Estimate")
    add("EGI / month", lambda p, r: f"{r['egi']:,.0f}", "Computed")
    for k in EXPENSE_LINES:
        src = {"management_fee": "Estimate (3% of EGI)",
               "property_tax": "Estimate: 2.24% combined Dallas rate (propertytaxalmanac.com, 2025 adopted rates) "
                               "x 90% assessment ratio"}.get(k, "Estimate")
        add(f"Budget {k} / mo", lambda p, r, k=k: f"{r['opex'][k]:,.0f}", src)
    add("OpEx / month", lambda p, r: f"{r['opex_total']:,.0f}", "Computed")
    add("Expense ratio", lambda p, r: f"{r['opex_total']/r['egi']:.1%}", "Computed")
    add("Cap rate (for price)", lambda p, r: f"{p['cap_rate']:.2%}", "Estimate")
    add("Implied price", lambda p, r: f"{r['price']:,.0f}", "Computed")
    add("Loan amount", lambda p, r: f"{r['loan']:,.0f}", "Computed to target DSCR")
    add("LTV", lambda p, r: f"{r['ltv']:.1%}", f"Computed; max {MAX_LTV:.0%} = Fannie Mae")
    add("Interest rate (fixed)", lambda p, r: f"{p['interest_rate']:.2%}", "Estimate")
    add("Amortization", lambda p, r: f"{AMORT_YEARS} yrs", "Fannie Mae (up to 30)")
    add("Monthly payment", lambda p, r: f"{r['pmt']:,.0f}", "Computed")
    add("Min DSCR", lambda p, r: f"{MIN_DSCR:.2f}x", "Fannie Mae term sheet")
    add("Equity invested", lambda p, r: f"{r['equity']:,.0f}", "Computed (price + 2% costs - loan)")
    add("Starting NOI / year", lambda p, r: f"{r['noi_year']:,.0f}", "Computed")
    add("Starting DSCR", lambda p, r: f"{r['dscr']:.2f}x", "Computed")
    add("Cash-on-cash", lambda p, r: f"{r['coc']:.1%}", "Computed")
    df = pd.DataFrame(rows, index=[p["property_id"] for p in PROPERTIES]).T
    df.index.names = ["Assumption", "Basis"]
    return df


def save(results: dict) -> None:
    pd.DataFrame([dict(property_id=p["property_id"], name=p["name"], zip=p["zip"], units=p["units"],
                       year_built=p["year_built"], **{"class": "A, mid-rise"},
                       equity_invested=round(results[p["property_id"]]["equity"]))
                  for p in PROPERTIES]).to_csv(REF / "properties.csv", index=False)
    pd.DataFrame([dict(property_id=p["property_id"], original_balance=results[p["property_id"]]["loan"],
                       interest_rate=p["interest_rate"], amortization_years=AMORT_YEARS,
                       monthly_payment=round(results[p["property_id"]]["pmt"], 2),
                       annual_debt_service=round(results[p["property_id"]]["pmt"] * 12, 2),
                       min_dscr=MIN_DSCR) for p in PROPERTIES]).to_csv(REF / "loans.csv", index=False)
    rows = []
    for p in PROPERTIES:
        r = results[p["property_id"]]
        for m in MONTHS:
            util = r["opex"]["utilities"] * UTILITIES_SEASON[m]
            lines = dict(rental_income_collected=r["rental_collected"], other_income=r["other"],
                         **{k: (util if k == "utilities" else r["opex"][k]) for k in EXPENSE_LINES})
            rows += [dict(property_id=p["property_id"], month=m, line_item=k, budget=round(v))
                     for k, v in lines.items()]
    pd.DataFrame(rows).to_csv(REF / "budget.csv", index=False)
    pd.DataFrame([dict(property_id=p["property_id"], bedrooms=b, units=n, market_rent=p["rent"][b])
                  for p in PROPERTIES for b, n in sorted(p["mix"].items())]).to_csv(REF / "unit_mix.csv", index=False)
    print("Saved properties.csv, loans.csv, budget.csv, unit_mix.csv")


def main() -> int:
    fmr = hud_fmr()
    problems = check_rents_above_hud(fmr)
    if problems:
        print("STOP: " + "; ".join(problems))
        return 1
    results = {p["property_id"]: compute(p) for p in PROPERTIES}
    pd.set_option("display.width", 200)
    print(proposal_table(results, fmr).to_string())
    if "--save" in sys.argv:
        save(results)
    return 0


if __name__ == "__main__":
    sys.exit(main())
