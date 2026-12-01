# Decisions

Every important choice in this project, in Lan's words: the options, the choice, why, the evidence, and what it changes in the build.

**How to use this file**
- **Lan:** add a decision the day you make it, not at the end. Keep the "Why" in your own words; you will say it out loud at the presentation (decisions are 15 of the 50 presentation points).
- **Claude Code / any agent:** read this file before building. A decision here overrides any default you would choose. Never add, edit or delete a decision yourself; propose it to Lan instead.
- **Changing a decision:** do not delete the old one. Add a new entry that says "Replaces D#" and why it changed.
- **Agent mistakes and overrides** (a time Lan caught or overruled the agent) go in the last section; the presentation and report section 6 need at least one.

## Summary

| # | Date | Decision | Choice | Build impact |
|---|---|---|---|---|
| D1 | 2026-11-26 | Who the user is | Equity asset manager (Peter, VBL Residential Partners, LLC, fictional) | AM_PLAYBOOK.md §1, §3-4 |
| D2 | 2026-11-26 | Asset class | Class A mid-rise, Dallas, 48 / 96 / 120 units | AM_PLAYBOOK.md §1, Market benchmarks, F9 |
| D3 | 2026-11-26 | Flag thresholds and NOI method | Recommended levels F1-F9; NOI = trailing 3 months x 4 | AM_PLAYBOOK.md §3-4 |
| D5 | 2026-11-26 | Property tax and occupancy benchmark | Tax 2.24% x 90% = 2.016% of price; F4 = DFW 94% occupancy | budget.csv, loans.csv, AM_PLAYBOOK.md Market benchmarks |
| D6 | 2026-11-28 | A second agent checks the figures | figures-reviewer subagent; load.py re-checks it | review_figures.py, SKILL.md step 4, load.py |

---

## D1 · Who the user is (2026-11-26)

**Options considered**
- (a) A small landlord checking a weekly rent roll
- (b) A property manager running daily operations
- (c) An equity asset manager reviewing monthly reports for the owners

**Choice:** (c) Peter, an equity asset manager at VBL Residential Partners, LLC (a fictional Dallas firm). He works for the equity investors, not the lender.

**Why:** A landlord only asks who paid rent this month. An equity asset manager has to answer a harder question: is each property still delivering the returns the investors were promised? That means checking NOI against budget, loan safety (DSCR) and cash-on-cash return every month, which makes it a more useful problem to automate than a rent check.

**Why not the others:** (a) a rent check is too narrow to show real business value; (b) property managers already run daily operations in their own software, while the asset manager is the one left checking their reports.

**Evidence**
- Multifamily AM job postings describe exactly this monthly work: reviewing operating statements and budget variance, tracking NOI and cash flow, and holding property managers accountable with data ([Paylocity multifamily analyst](https://recruiting.paylocity.com/Recruiting/Jobs/Details/4344124); [Tarantino Properties AM](https://recruiting.paylocity.com/Recruiting/Jobs/Details/4324891); [Larson Capital AM](https://recruiting.paylocity.com/Recruiting/Jobs/Details/4408507)).
- Role guide: property managers run the property; asset managers check whether operations deliver the investment results ([Rentana](https://www.rentana.io/blog/what-does-a-multifamily-asset-manager-do)).

**What this means for the build**
- Every dashboard label, flag and message is written for Peter, an investor-side reviewer, not for an on-site manager.
- The system reviews and flags; it never runs operations (no tenant contact, no rent collection).
- Spec: AM_PLAYBOOK.md §1 (user and scope) and §3-4 (metrics and flags).

---

## D2 · Asset class (2026-11-26)

**Options considered**
- (a) Class A mid-rise
- (b) Class B garden-style (Claude's suggestion)
- (c) Class C older value-add

**Choice:** (a) Three Class A mid-rise apartment properties in Dallas: 48, 96 and 120 units (264 units in total).

**Why:** DFW has strong renter demand because people keep moving here and jobs keep growing, while new apartment supply is shrinking because high interest rates and construction costs have cut new construction starts. That makes Class A a good long-term hold over the next 5 years, with a better exit if rates fall and investors start buying apartments again.

**Trade-offs I accept**
- Class A rents sit above HUD's market rents (HUD is the 40th percentile of the whole Dallas market), so HUD can only be a floor for typo checks, not Class A "market rent".
- DFW is still absorbing the recent wave of new buildings, and concessions are common at suburban Class A properties, so occupancy and loss-to-lease flags may fire.
- The exit view is a forecast ("if rates fall"), not a fact.

**Evidence**
- In-migration: more than 70,000 net new residents moved to DFW in 2025, about 70% of population growth ([Marcus & Millichap DFW 2Q26](https://www.marcusmillichap.com/research/market-report/dallas-fort-worth/dallas-fort-worth-2q26-multifamily-market-report)).
- Supply shrinking: the DFW construction pipeline has contracted for 13 straight quarters (Colliers, via [CRE Daily](https://www.credaily.com/?p=225424)); US multifamily starts in Q1 2026 were the lowest since 2011, citing high financing and development costs (CoStar/Apartments.com, via [Commercial Observer](https://commercialobserver.com/?p=568641)).
- Still working through supply: concessions widespread across suburban Class A ([CRE Daily](https://www.credaily.com/briefs/dfw-multifamily-market-shows-signs-of-recovery-in-2026/)).

**What this means for the build**
- Generated rents must be Class A level: above HUD FY2026 Fair Market Rent for the same bedroom count.
- `market_rent` in each rent roll (the manager's asking rent) is the benchmark for loss-to-lease; HUD is used only for flag F9 and the story.
- Spec: AM_PLAYBOOK.md §1, "Market benchmarks", flag F9.

---

## D3 · Flag thresholds and NOI method (2026-11-26)

**Options considered:** for each flag F1-F9, a stricter, recommended or looser level; for annualizing NOI, this month x 12, trailing 3 months x 4, or year-to-date average x 12.

**Choice:** the recommended level for every flag, and NOI = trailing 3 months x 4 (July and August use month x 12, labelled "early estimate").

| Flag | Amber | Red |
|---|---|---|
| F1 DSCR | below 1.35x | below 1.25x |
| F2 Expense line vs budget | over by 3% and $1,000 | over by 10% and $5,000 |
| F3 NOI vs budget | 3% below | 10% below |
| F4 Occupancy vs Dallas market | below market | 5 points below market |
| F5 Collections | below 97% | below 95% |
| F6 Rent 61+ days late | any balance | over $5,000 per property |
| F7 Loss-to-lease | 3% or more | 6% or more |
| F8 Leases ending in 60 days | 10% or more of units | — |
| F9 Rent typo check | below HUD or above 3x HUD | — |

**Why:** A red flag should mean "act this month", so it needs to be big in both percent and dollars; amber gives an early warning. DSCR keeps a 0.10x cushion above the 1.25x loan minimum so Peter sees trouble a month or two before it becomes a loan problem. A 3-month NOI stops one large repair bill from setting off a false loan alarm.

**Evidence**
- 1.25x minimum DSCR for conventional multifamily loans ([Fannie Mae term sheet](https://multifamily.fanniemae.com/media/document/pdf/conventional-properties-term-sheet)).
- Owner reports commonly explain any budget variance over 3% or $1,000 ([BiggerPockets thread on monthly owner reports](https://biggerpockets.com/forums/32/topics/975093-monthly-asset-management-review-process)).
- All other levels are Lan's business judgment, marked "(Lan's choice)" in the playbook.

**What this means for the build**
- Scripts must apply exactly these thresholds; any change goes here first as a new decision.
- Spec: AM_PLAYBOOK.md §3 (Annualized NOI) and §4 (F1-F9).

---

## D5 · Property tax and the occupancy benchmark (2026-11-26)

**Options considered**
- Property tax: (a) the agent's ~1.6% of purchase price, or (b) 2.24% Dallas rate x 90% assessment = 2.016% of price
- F4 occupancy benchmark: (c) HUD's 10.8% Dallas vacancy (2024, all classes), or (d) DFW 94% occupancy, Q3 2026 (CRE Daily, citing Colliers)

**Choice:** (b) and (d). The loans were resized for the higher tax.

**Why:** 
1. Property Tax
I revised the property tax assumption because the agent's estimated effective tax rate of approximately 1.6% was lower than the calculated effective rate of 2.016%. The actual combined rate is approximately 2.24%, which includes the City of Dallas, Dallas County, Dallas ISD, Parkland Hospital, and Dallas College. Assuming an assessed value of 90% of the purchase price, the effective property tax rate is 2.016%, providing a more realistic assumption for the property's operating expenses.
2. Occupancy Benchmark
I selected the 94% occupancy benchmark because it is more recent and relevant to the portfolio's reporting period. HUD's mid-2024 data reflected a period of elevated vacancy driven by record apartment deliveries, whereas the 94% benchmark reflects the DFW multifamily market in Q3 2026.
Additionally, HUD's implied occupancy rate of 89.2% would set the threshold too low to be useful. The properties were initially operating at approximately 93–95% occupancy. However, Corvel Heights' occupancy declined to 90.8% in September and 90.0% in October. Under HUD's benchmark, even the portfolio's worst-performing property would not trigger the occupancy flag. Therefore, the 94% benchmark is more effective at identifying underperformance and providing Peter with actionable information.

**Evidence**
- work/transcripts/step-1.txt, around line 720 (the agent's proposal and my correction)
- With the real 2.0% tax on loans sized for 1.6%, Corvel Heights would have started near 1.20x, below the 1.25x minimum (PROGRESS.md line 197); resized loans start it at 1.30x
- With HUD's 10.8% vacancy (89.2% occupancy), F4 could never fire: all three properties run 93-95% leased (Claude Code's warning, step-1.txt line 699)
- data/reference/SOURCES.md (2.24% rate, propertytaxalmanac.com, 2025)

**What this means for the build**
- budget.csv property tax = 2.016% of price; AM_PLAYBOOK.md "Market benchmarks"

---

## D6 · A second agent checks the figures (2026-11-28)

**Options considered**
- (a) Trust the main agent's numbers
- (b) A reviewer subagent that recomputes the key figures with separate code

**Choice:** (b): figures-reviewer subagent runs scripts/review_figures.py; load.py re-runs it before asking me.

**Why:** 
**1. Why Independent Verification Is Necessary**

I implemented an independent reviewer because relying on the main agent to check its own calculations creates a risk of repeating the same errors or overlooking incorrect assumptions. Although the reviewer is also a Claude subagent, it independently recalculates the figures using different code (`scripts/review_figures.py`) rather than reusing the main agent's calculations. This reduces the risk of repeating the same calculation errors. If an incorrect NOI or DSCR reaches Peter, he could misjudge a property's financial performance, overlook debt repayment risks, or make inappropriate investment decisions.

**2. Evidence That the Verification Works**

I ran the automated tests using pytest, with all 417 tests passing. The automated tests in `tests/test_reviewer.py` intentionally introduce discrepancies to verify that the controls work. A $1,000 change in NOI caused the reviewer to return a FAIL, while a $1 discrepancy caused `load.py` to reject the data. Additionally, ChatGPT independently recalculated the figures and matched every result. These tests demonstrate that the verification process can detect discrepancies, prevent incorrect data from reaching the dashboard, and independently confirm the accuracy of the tested calculations.

**Evidence**
- tests/test_reviewer.py: NOI changed by $1,000 -> reviewer FAIL; NOI +$1 -> load.py refuses
- ChatGPT's outside recompute matched every figure (REVIEW_LATER.md section F)
- The database check caught my "loaded" for a run I had not loaded (2026-09_20261128-223922, NOT CONFIRMED)

---

## Agent mistakes caught / overrides

| Date | What the agent did | How Lan caught it | What changed |
|---|---|---|---|
| 2026-11-26 | Set property tax at about 1.6% of purchase price | I checked it at Step 1: Dallas County reassesses close to the sale price | 2.24% x 90% = 2.016%; loans resized (D5) |
| 2026-11-26 | Used HUD's 10.8% vacancy for F4, so the flag could never fire | Claude Code warned me; I chose the new benchmark | F4 uses DFW 94% occupancy, Q3 2026 (D5) |
| 2026-11-28 | The raw-data hook missed paths like ./ and deleting a parent folder | A Codex read-only review I asked for | Hook resolves paths and protects parent folders; tests added |
| 2026-11-28 | Restarted the Streamlit dashboard by itself during Step 9 | I saw it in the session transcript | New rule: I start and stop processes myself |
