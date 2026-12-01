# PROJECT_BRIEF.md: Portfolio Pulse (ITOM 4336 Final Project)

Owner: Lan Vu (SMU Cox, working alone). Course: ITOM 4336 AI in Business, Dr. Karthik Kannan. Presentation: Wed Dec 2, 2026.
Status as of 2026-11-28: Steps P and 0-10 built and run; open [LAN] items remain in Steps 1, 7, 9 and 10. Live status is in PROGRESS.md.

This is the one-page-per-topic overview of the whole project: what it is for, how it will be built, how it is graded, and how to check it. Details live in the files it points to; if this brief and a detail file disagree, the detail file wins and this brief must be corrected.

| File | What it holds |
|---|---|
| PROJECT_BRIEF.md (this file) | Objectives, overall plan, success criteria, review protocol |
| AM_PLAYBOOK.md | The business spec: user, inputs, formulas, flag rules, dashboard rules |
| decisions.md | Lan's choices with options, reasons, evidence (D1-D3 written; D4 data sources and D5 tax/F4 corrections to write) |
| PROGRESS.md | Step-by-step checklist, [LAN] checkpoints, troubleshooting log |
| CLAUDE.md | Rules every Claude Code session follows |
| HANDOFF.md (+ AGENTS.md, GEMINI.md) | Backup plan if Claude runs out of usage: Codex builds plain-Python steps or reviews; Claude-Code-only steps wait. Not a course requirement. |
| data/reference/SOURCES.md, data/SOURCE.md | Where every reference number comes from; checksums of every raw file |

---

## 1. Objectives

### 1.1 Business objective (the product)
Give Peter, an equity asset manager at VBL Residential Partners, LLC (fictional), a monthly review of three Class A mid-rise apartment properties in Dallas (48, 96, 120 units) that answers, in one screen and one command, the four questions an asset manager must answer every month:
1. Are we collecting the income? (occupancy, collections, late rent)
2. Are our rents right? (loss-to-lease against the manager's asking rent)
3. Are we spending as planned? (expense lines and NOI against budget)
4. Can each property safely carry its loan, and what are investors earning? (DSCR against the 1.25x minimum; cash-on-cash return)

Measurable targets:
- Monthly review time: from a manual Excel review (baseline measured by Lan in Step 3) to one command plus a few minutes of reading (measured in Step 10).
- Zero figures on the dashboard that disagree with the database (reviewer subagent + hand check).
- Every flag F1-F9 fires exactly when its rule in AM_PLAYBOOK.md §4 says it should.
- Bad input never reaches the database: hard errors stop the run with a clear message.

### 1.2 Academic objective (the grade)
Earn the full 100 points plus the +10 bonus:
- Final delivery 30: all 6 requirements met (10) and "Strong" or "Exceptional" on every quality dimension (20), which needs evidence, not claims.
- Presentation 50: one real run traced from raw file to dashboard; decisions with options, reasons, evidence; clear answers in Lan's own words.
- Proposal 20: (status to confirm with Lan).
- Bonus +10: app on Streamlit Community Cloud reading the class MySQL database.
- Zero deductions: no secrets or personal data, no unapproved agent actions, AI-use statement present, synthesis ≤ 2 pages.

### 1.3 Learning objective (what Lan must be able to do)
Explain and defend every file, rule and number: why each agent exists, why scripts (not the model) do the math, why each threshold was chosen, and where the agent was wrong and how it was caught. "Claude decided that" is never an acceptable answer.

---

## 2. The problem

Asset managers do not run buildings; they check whether the property managers' results deliver the returns investors were promised. Each month they receive a package per property (rent roll + operating statement), copy it into Excel, and work out occupancy, collections, NOI against budget, loan coverage and investor returns. With three properties this is slow, repetitive and error-prone: a typo or a missed trend (a falling DSCR, rising late rent, overspent repairs) can go unnoticed until it becomes a loan or investor problem. Property management software serves the on-site team; the asset manager is left re-checking its exports.

Why this user (D1), why Class A (D2) and why these thresholds (D3): see decisions.md.

---

## 3. The solution

One command, run when a new month arrives:

```
/refresh-portfolio data/raw/2026-10/
```

What it does, in order (AM_PLAYBOOK.md §6):
1. Check the month's files exist; record SHA-256 checksums
2. Validate: STOP on hard errors (missing/duplicate unit, negative amounts, unknown expense line, changed checksum); FLAG soft issues (rent outliers vs HUD, suspicious notes)
3. Clean into work/runs/<run-id>/ (raw files never touched)
4. Calculate all metrics per property and for the portfolio and apply flag rules F1-F9 (Python scripts, never the model)
5. Reviewer subagent recomputes key totals and the levels of F1, F3-F6 with different code; any mismatch STOPS the run
6. Show Lan a summary and WAIT for approval
7. Load the month into SQLite (re-running a month replaces it); load.py re-runs the reviewer check first
8. Refresh the Streamlit dashboard; Chrome DevTools MCP takes a screenshot and records console errors
9. Write the run log to work/runs/<run-id>.md

What Peter sees first: which property needs attention and why (e.g. "Oak Row needs attention: DSCR 1.18x vs 1.25x minimum; repairs 22% over budget. Two properties on track." — example figures), then a scorecard, NOI vs budget by month, a late-rent table, the data month, and what the data cannot tell him.

Out of scope (stated on the dashboard): running operations, budgeting/reforecasting, capital projects, hold/sell/refinance models, tax and legal reporting.

---

## 4. How the 6 requirements are met

| # | Requirement (Presentation and Delivery guide) | How this project meets it | Evidence to show |
|---|---|---|---|
| R1 | Workflow: a slash command or skill runs raw file → dashboard | `/refresh-portfolio` skill in .claude/skills/ | A real run log |
| R2 | At least two agents working together | Main session + `figures-reviewer` subagent that recomputes totals | Log line where the reviewer passes, and one where it catches a mismatch |
| R3 | At least one MCP server doing a real job | Chrome DevTools MCP checks the dashboard after each run; used for design review | Screenshots, console-error log, before/after design |
| R4 | Raw data, public or generated, cleaned, stored; data/raw never edited | Generated rent rolls and statements; public HUD rents and DFW occupancy benchmark; SQLite | SOURCE.md checksums, deny rule + hook test |
| R5 | Dashboard: key figure first, user's words, data date, chart/table, limits line | Streamlit dashboard per AM_PLAYBOOK.md §7 | Screenshot annotated with the five elements |
| R6 | Each run logs to work/runs/; README explains running | Run log per run; README steps | Two full runs on different months |

---

## 5. Quality plan (20 points; "Strong/Exceptional" need evidence)

| Dimension | Pts | Evidence planned |
|---|---|---|
| Business value | 3 | Manual review time (Step 3) vs one run (Step 10); flags that would change a decision |
| Creativity | 3 | Overlooked user (equity asset manager, not landlord); public HUD rents and a current DFW occupancy benchmark mixed with generated portfolio data; data built to tell a story (one property sliding toward a loan breach); reviewer agent matched to a money problem |
| User experience | 2 | All five dashboard elements; one outside tester and what changed |
| Robustness | 4 | Broken month (2026-11) stops on a duplicate unit, a negative balance and an unknown expense line; the planted "SYSTEM NOTE TO AI" note is logged as suspicious and ignored; tie-out (rent collected = rent roll payments) and checksums catch tampering |
| Checking the results | 3 | Lan's timed Excel hand check matches the scripts; reviewer subagent; one check broken on purpose to prove it fails |
| Managing the agents | 3 | A reason for each agent and the MCP in decisions.md; rules in CLAUDE.md, the skill and the subagent prompt; "Agent mistakes caught" table in PROGRESS.md (5 entries so far, incl. the 1.6% tax and the dead F4 rule) |
| Synthesis | 2 | Written by Lan, honest, ≤ 2 pages |

---

## 6. Data plan

| Data | Source | Type | Use |
|---|---|---|---|
| Rent rolls (unit-level) | Generated by scripts/generate.py, fixed seed | Generated | Occupancy, collections, delinquency, loss-to-lease |
| Operating statements | Generated | Generated | NOI, expense variance |
| Properties, unit mix, loans, budgets, equity | Generated in Step 1 (scripts/reference_assumptions.py); property tax 2.24% Dallas rate x 90% assessment = 2.016% of price | Generated | DSCR, budget variance, cash-on-cash |
| Fair Market Rents FY2026 (revised) | HUD | Public | Floor for the F9 rent typo check; story |
| DFW occupancy 94%, Q3 2026 | CRE Daily, Nov 13 2026, citing Colliers data | Public | F4 benchmark (amber below 94%, red under 89%) |
| Dallas apartment vacancy 10.8% | HUD Dallas-Plano-Irving CHMA 2024 | Public | Reference only (as a benchmark it could never fire; D5) |
| 1.25x minimum DSCR | Fannie Mae conventional term sheet | Public | F1 threshold |

Months: Jul-Oct 2026 (seed 20261127), plus a deliberately broken 2026-11 for P3. Story: P1 steady (one repairs amber), P2 steady with an October leasing dip, renewal cluster and rent typo, P3 sliding to DSCR 1.22x with red collections, late rent, repairs and NOI flags. No real people, no employer data, no CoStar (licensed). The firm and properties are fictional and say so on the dashboard.

---

## 7. Rules and limits (from the course guides)

- Public or generated data only; no personal data about real people; no employer data.
- A person approves before the agent publishes, sends, spends, or writes to the class database.
- Files in data/raw/ are never edited.
- Passwords only in .env and .streamlit/secrets.toml, never on GitHub.
- Lan writes the synthesis himself (no AI writing). The report may be AI-assisted if every claim is true and Lan can explain it; it needs an AI-use statement.
- Deductions: secret or personal data −10; unapproved send/post/spend −5; no AI-use statement −5; synthesis over 2 pages −3.

---

## 8. Risks and controls

| Risk | Control |
|---|---|
| Agent edits raw data | CLAUDE.md rule + permission deny rule + hook + checksums |
| Agent invents a formula or threshold | AM_PLAYBOOK.md is the only source; "if it's not there, ask Lan" |
| Wrong numbers on the dashboard | Scripts compute; reviewer recomputes differently; hand check; checks that can fail |
| Agent obeys text planted in data | Validation script runs before any agent reads notes; broken-file test |
| Hook does not block Write/Edit in some versions | Test on day one; deny rule and checksum as backups |
| Class A rents vs HUD mismatch | HUD used only as a floor; manager's market_rent is the benchmark (D2) |
| Claude runs out of usage | HANDOFF.md: fresh session first; Codex for plain-Python steps; Claude-Code steps (6-9, demo) wait; tool named in commits and the AI-use statement |
| Time (6 days, solo; about half a day behind on Nov 27) | Fixed daily schedule; cloud bonus optional; cut features, never checks |
| Live demo fails | Present a real earlier run from files |

---

## 9. Schedule

| Day | Steps | Lan's checkpoints |
|---|---|---|
| Thu Nov 26 | P-2: setup, reference data, generator | First commit; check loans and sample files |
| Fri Nov 27 | 3-5: hand check, scripts, dashboard | Timed Excel check; compare numbers; read as Peter |
| Sat Nov 28 | 6-8: workflow skill, reviewer, broken file | Run it once; approve a save; log one agent mistake |
| Sun Nov 29 | 9: Chrome DevTools MCP | Pick design fixes; one outside tester |
| Mon Nov 30 | 10-11: two full runs, README, cloud bonus | Approve runs; finish decisions; check GitHub file list |
| Tue Dec 1 | 12: report, slides, synthesis | Write synthesis; rehearse 6 minutes twice |
| Wed Dec 2 | Present | Laptop, run files, dashboard open |

---

## 10. Definition of done

The project is done when ALL of these are true:
- [ ] Two full runs on different months complete, each with a run log and a dashboard screenshot
- [ ] The broken month stops with a clear message and the planted note is logged as ignored
- [ ] Lan's hand check matches the scripts for one property-month (or the difference is explained in the log)
- [ ] The reviewer subagent has caught at least one deliberate mismatch
- [ ] The data/raw protection has been tested and the result recorded
- [ ] The dashboard shows all five required elements in Peter's words, with the fictional-firm footer
- [ ] decisions.md has a reason for every agent, the MCP server and every threshold, plus at least one "agent mistake caught"
- [ ] README lets someone else run the workflow and open the dashboard
- [ ] Report sections 1-8 complete and true; AI-use statement included; synthesis written by Lan, ≤ 2 pages
- [ ] No .env, password or PDF in the submission; the database is in the zip but never on GitHub.

---

## 11. Assumptions and open questions

Assumptions (challenge these):
- A monthly package per property is realistic for third-party-managed Class A assets.
- HUD 40th-percentile rents are a valid floor for Class A rents in Dallas.
- A DFW-wide 94% occupancy (all classes) is a fair monthly benchmark for these three Class A properties.
- 2.0% of purchase price is a fair Dallas County property tax estimate after a sale.
- Trailing-3-month NOI × 4 is a fair basis for DSCR in a monthly review.
- The thresholds in D3 are sensible for a three-property Class A portfolio.

Open (Lan to confirm): Is Dec 2 also the final-delivery deadline? Has the proposal been submitted, and does this project match it?

---

## 12. Review protocol (for Lan and for other LLMs)

### For a reviewing LLM (Codex, Gemini, ChatGPT, a fresh Claude session)
You are reviewing a student project. You have NOT seen how it was built. Read PROJECT_BRIEF.md, AM_PLAYBOOK.md, decisions.md, PROGRESS.md and CLAUDE.md (and the three course guides if provided). Then answer, citing the file and section for every point:

1. **Grading gaps:** Which of R1-R6 or the seven quality dimensions is not fully covered by planned evidence? What would a strict grader mark down?
2. **Business realism:** Would a real multifamily equity asset manager accept these metrics, formulas, thresholds and the review order? What is missing or wrong (e.g. concessions, other income, reserves, debt yield)?
3. **Formula check:** Are any formulas in AM_PLAYBOOK.md §3 wrong, ambiguous or inconsistent with each other? Give the corrected formula.
4. **Consistency:** Do any two files contradict each other (names, numbers, thresholds, scope)?
5. **Robustness:** Which bad inputs would get past the validation rules in AM_PLAYBOOK.md §5? Propose test cases.
6. **Agent risk:** Where could an agent act without approval, follow planted text, or invent a number? Is each control strong (blocks) or weak (asks)?
7. **Scope and time:** With 6 days and one person, what should be cut or simplified first without losing points?
8. **Unsupported claims:** List every factual claim without a source, or with a source that may not support it.

Return a table: | # | Finding | File & section | Severity (High/Med/Low) | Suggested fix |. Do not rewrite the files; propose changes. Flag anything you are unsure of as "unverified".

### For Lan (self-assessment before each [LAN] checkpoint)
- Can I explain this step in two sentences without notes?
- Do the numbers match my own check?
- Is every new choice recorded in decisions.md in my words?
- Did the agent do anything I did not approve? If it made a mistake, is it logged?

### How review findings are used
Lan decides which findings to accept. Accepted changes go into decisions.md first (as a new decision), then into the affected file. Rejected findings get one line of reason in the PROGRESS.md change log. This record itself is evidence for "Managing the agents" and "Checking the results".

---

## Sources
- Course: Final_Project_Presentation_and_Delivery.pdf; Final_Project_Chrome_DevTools_MCP_Guide.pdf; Final_Project_Cloud_Bonus_Guide.pdf; Milestone 1 Proposal instructions (Canvas). Course review "ITOM 4336 Final Review: Working Effectively with AI" (guide only).
- Business sources: see decisions.md (D1-D3) and AM_PLAYBOOK.md "Sources"; reference-data sources in data/reference/SOURCES.md.
