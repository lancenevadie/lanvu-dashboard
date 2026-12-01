# Sources for data/reference/

Original files are kept outside the repo in `C:\Users\vubal\Projects\itom-final-resources\` (never committed).
Every number here is produced by a script; rerun the script to reproduce it.

## market.csv
Built by `scripts/build_market.py` (helper: `scripts/hud_fmr.py`).

| Column | Value | Source file | Where in the file |
|---|---|---|---|
| hud_fmr_rent (0-4 BR) | 1,582 / 1,648 / 1,931 / 2,431 / 3,091 | `FY26_FMRs_revised.xlsx` (HUD FY2026 Fair Market Rents, revised, effective May 21, 2026), downloaded 2026-11-26 from https://www.huduser.gov/portal/datasets/fmr.html | Sheet `FY26_FMRs_revised`, row for Dallas County, TX (fips 4811399999), hud_area_name "Dallas, TX HUD Metro FMR Area", hud_area_code METRO19100M19100, columns fmr_0 to fmr_4 |
| dallas_apartment_vacancy_benchmark | 0.108 (10.8%) | `DallasPlanoIrvingTX-CHMA-24.pdf` (HUD Comprehensive Housing Market Analysis, Dallas-Plano-Irving, TX, as of July 1, 2024), downloaded 2026-11-26 from https://www.huduser.gov/portal/publications/pdf/DallasPlanoIrvingTX-CHMA-24.pdf | Page 3: "The apartment market currently has a 10.8-percent vacancy rate, increasing from 8.6 percent a year earlier as a record number of apartment units were delivered in the past 12 months (CoStar Group)." Same figure in the "Apartment Market Quick Facts" table on page 28 (2Q 2024). |

| market_occupancy_benchmark | 0.94 (94%) | CRE Daily, "DFW Multifamily Demand Forecast to Triple by Q3 2027", Nov 13, 2026, https://www.credaily.com/?p=225424 (label: "DFW occupancy 94% in Q3 (2026), CRE Daily, Nov 13 2026, citing Colliers data (credaily.com/?p=225424)") | Article text: "Occupancy edged up 10 bps year over year to 94% in Q3." Typed into `scripts/build_market.py` from the article (web page, not parsed). |

Notes
- F4 uses `market_occupancy_benchmark` (Lan's decision, 2026-11-26). The HUD vacancy column stays in the file for reference only.
- Caveat on the occupancy figure: the article names Colliers as the source of the Q3 absorption figure and of the 93.7% Q3 2027 forecast, but does not name a source for the 94% sentence itself, and says "in Q3" without a year (taken as Q3 2026 from the article date).
- The vacancy rate is stored as a fraction (0.108 = 10.8%). It covers the whole Dallas HMA and all apartment classes, as of 2Q 2024.
- For reference only (not used): the Dallas County submarket rate is 9.7% as of 2Q 2024 (page 32: "The apartment market in the Dallas County submarket is also currently balanced, with a 9.7-percent vacancy rate as of the second quarter of 2024, up from 8.3 percent a year earlier and the recent low of 6.3 percent as of the second quarter of 2022 (CoStar Group; Figure 29).").
- HUD's revised FMR workbook has an invalid date in its document properties (`docProps/core.xml`: "2026- 2-19T18:17:31Z"), so Excel libraries refuse to open it. `scripts/hud_fmr.py` reads an in-memory copy without that part; the file on disk is not changed.
- HUD's CHMA vacancy figures cite CoStar Group as the underlying data. We use the number as published by HUD and do not use CoStar directly.

## Loan terms (used in loans.csv)
- `fannie-mae-conventional-term-sheet.pdf` (Fannie Mae Multifamily, Conventional Properties term sheet), downloaded 2026-11-26 from https://multifamily.fanniemae.com/media/document/pdf/conventional-properties-term-sheet. Page 2: "Minimum DSCR 1.25x", "Amortization Up to 30 years", "Maximum LTV 80%", "Term 5 - 30 years".

## properties.csv, loans.csv, budget.csv
Built by `scripts/reference_assumptions.py --save` (approved by Lan, 2026-11-26). Every input in that script is labelled SOURCE or ESTIMATE; every derived figure is computed there.
- Sourced: min DSCR 1.25x, 30-year amortization, 80% max LTV (Fannie Mae term sheet, above); unit counts 48/96/120 (decisions.md D2); rents checked to be above HUD FY2026 FMR for the same bedroom count.
- Property tax: Estimate: 2.24% combined Dallas rate (propertytaxalmanac.com, 2025 adopted rates) x 90% assessment ratio = 2.016% of purchase price per year (Dallas County typically reassesses to purchase price after a sale). Purchase price = starting NOI / cap rate, solved together with the tax.
- All other inputs (names, ZIPs, year built, unit mix, rents, occupancy, other income, expense lines, management fee 3%, cap rates, interest rates, closing costs 2%, seasonal utilities) are estimates for fictional properties.
- Loan amounts are sized so starting DSCR is about 1.50x (P1), 1.55x (P2), 1.30x (P3), by design.
- unit_mix.csv (property_id, bedrooms, units, market_rent) holds the approved unit mix and base asking rent by bedroom (estimates; each rent above HUD FY2026 FMR for its bedroom count). Written by the same script (added in Step 2) so `scripts/generate.py` reads only data/reference/.
- budget.csv covers 2026-07 to 2026-10 and includes the two income lines (needed for F3, NOI vs budget).

## Licence
- HUD data (FMR workbook, CHMA report): US government work, public domain. HUD is credited here and on the dashboard footer as good practice.
- Fannie Mae term sheet: public product information published by Fannie Mae; cited for its loan terms only and not redistributed in this repo.
- Property, loan and budget figures (properties.csv, loans.csv, budget.csv) are generated for a class project and describe fictional properties.

## Rent sanity check (added 2026-11-27 by Claude chat; Lan chose to keep rents as generated)
Weighted average asking rent from unit_mix.csv compared with public market reports. Reference only; no file reads this table.

| Property | Avg rent (unit_mix) | DFW Class A avg ~$1,967 | Submarket avg, all classes, Q2 2026 (likely match) |
|---|---|---|---|
| P1 Halden Flats (75204) | $2,227 | +13% | Intown Dallas $2,243 (-1%) |
| P2 Larkspur Yard (75206) | $2,112 | +7% | East Dallas $1,805 (+17%) |
| P3 Corvel Heights (75219) | $2,185 | +11% | Oak Lawn/Park Cities $2,449 (-11%; kept: oldest building, the underperformer) |

- DFW Class A average = mean of Northmarq Class A rents: $1,959 (Q3 2025), $1,955 (Q4 2025), $1,987 (Q2 2026). Northmarq Market Insights, Dallas-Fort Worth Multifamily (northmarq.com). Only Northmarq publishes a free Class A figure.
- Submarket averages: Transwestern DFW Multifamily Q2 2026 via CRE Daily (credaily.com/?p=222463). ZIP-to-submarket matches are an estimate.
- Context: DFW all-class average rent $1,493 in Q3 2026 (Matthews DFW Multifamily Market Report Q3 2026). HUD FY2026 FMR is the floor (F9).
