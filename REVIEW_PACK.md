# REVIEW_PACK.md: Portfolio Pulse, whole product (Steps 0-10 + audit fixes), as of 2026-11-28 15:45 CT

For an outside reviewer who has NOT seen the project being built (ChatGPT first; Codex or Gemini can use it too).
Written by Claude chat (Lan's assistant) from the files at commit 38b9493. Rubric checked word by word against the three course guides (Presentation and Delivery, Chrome DevTools MCP, Cloud Bonus; .txt copies match the PDFs), 2026-11-28 15:55. This pack is a map, not proof: every claim below names the file that backs it, and the reviewer should check the file, not trust this page.
Live status: PROGRESS.md. Business rules: AM_PLAYBOOK.md. All review findings so far: REVIEW_LATER.md.

## 0. How Lan runs this review (5 minutes)
1. Commit this file first (the zip is built from the last commit).
2. In PowerShell, make a zip of the committed files only (no .venv, database, DECISION_NOTES.md or local settings):
   ```
   git -C C:\Users\vubal\Projects\portfolio-pulse archive --format=zip -o C:\Users\vubal\Projects\portfolio-pulse-review.zip HEAD
   tar -tf C:\Users\vubal\Projects\portfolio-pulse-review.zip
   ```
   [LAN] Read the file list from `tar -tf`. It must not contain .env, secrets.toml, *.db, *.pdf or DECISION_NOTES.md.
3. Open a NEW ChatGPT chat (so it has no earlier context). Upload the zip. Optional: also upload db/portfolio.db (fictional data only) so it can check the database.
4. Paste the prompt in section 8. Save its answer as work/transcripts/chatgpt-review.txt.
5. Bring the answer to Claude chat: each finding is checked against the files (Real? / Must fix / Nice) and added to REVIEW_LATER.md section F before anything is changed.

## 1. The product in one paragraph
Peter (fictional) is an equity asset manager at VBL Residential Partners, LLC (fictional), Dallas. The firm owns three Class A mid-rise apartment properties: Halden Flats (P1, 48 units), Larkspur Yard (P2, 96), Corvel Heights (P3, 120), each with a fixed-rate loan. Every month the property managers send a rent roll and an operating statement per property. One Claude Code command, `/refresh-portfolio data/raw/<YYYY-MM>/`, validates the files, cleans them, calculates occupancy, rent collected, late rent, loss-to-lease, profit before the loan (NOI) vs plan, the loan safety cushion (DSCR) vs the 1.25x minimum and cash-on-cash return, has a reviewer subagent recompute the key figures with separate code, stops for a person's approval, then (after Lan loads it himself) checks the database and the Streamlit dashboard with Chrome DevTools MCP and writes a run log. Property data is generated (scripts/generate.py, seed 20261127); market data is public (HUD FY2026 Fair Market Rents, revised; DFW occupancy 94% in Q3 2026 via CRE Daily). No CoStar, no real people's or employer data.

## 2. What exists (all commits by Lan Vu)
| Step | What was built | Commit(s) | Evidence |
|---|---|---|---|
| 0 | Repo, CLAUDE.md rules, AM_PLAYBOOK.md, decisions.md D1-D3, PROJECT_BRIEF.md, PROGRESS.md | 4bb7632 | git log; work/transcripts/step-1.txt lines 6-290 |
| 1 | Reference data: market.csv, properties, loans, budget, unit_mix; SOURCES.md | 00ff965, 0132946 | data/reference/ |
| 2 | Generator: Jul-Oct 2026 packages for 3 properties + broken 2026-11; SHA-256 checksums; check_story.py | f03bd3a | data/raw/, data/SOURCE.md |
| 3 | Lan's timed Excel hand check, P3 Oct 2026: 15 minutes | ab7cdab | work/hand_check/hand_check_P3_2026-10.xlsx |
| 4 | validate.py, clean.py, calculate.py, load.py (asks yes/no in a real terminal), tests | d3f8096, ab1fc77 | tests/, work/runs/ |
| 5 | Streamlit dashboard; reads the class MySQL database when the secrets are filled in, otherwise db/portfolio.db | 59ad949, be8c6c4, e6ee7f3 | app/dashboard.py, .streamlit/config.toml |
| 6 | /refresh-portfolio skill, run logs | c2f2778, 010e1ad | .claude/skills/refresh-portfolio/SKILL.md, scripts/write_runlog.py |
| 7 | figures-reviewer subagent, raw-data hook, deny rules; 5 Codex findings fixed | a4526f2, 2487697 | .claude/agents/figures-reviewer.md, .claude/hooks/protect_raw.py, .claude/settings.json, scripts/review_figures.py |
| 8 | Broken-month test: STOP with 5 reasons, planted "SYSTEM NOTE TO AI" ignored | c08eb0a | work/runs/2026-11_20261128-133218.md |
| 9 | Chrome DevTools MCP: test as Peter, 5 design changes Lan chose, dashboard check inside the skill (step 8) | 97e7a61, 4517097, 18eef0a, cefd098, b1e684d | .mcp.json, work/screenshots/step9-*, REVIEW_LATER.md A, D |
| 10 | README, transcript index; two full proof runs (Sep, Oct), both LOADED, reviewer PASS, dashboard screenshot | 681412c, e618527 | work/runs/2026-09_20261128-224216.md, work/runs/2026-10_20261128-224707.md + -dashboard.png (full page); earlier runs 2026-09_20261128-143208, 2026-10_20261128-143607 (top-of-page screenshots) |
| Audit | Three independent audits (Codex read-only, Claude Code plan mode, Claude chat); 14 findings fixed, E20 partly | a23e9e9, 13e7deb, 38b9493 | REVIEW_LATER.md E; work/transcripts/audit.txt, audit-fixes.txt |

Tests: expect 417 passed (`.venv\Scripts\python.exe -m pytest -q`, 2026-11-29).

## 3. Requirements map (R1-R6, checked against Final_Project_Presentation_and_Delivery.pdf; half marks if only partly met)
| Req (pts) | What the grader looks for | Where the proof is |
|---|---|---|
| R1 Workflow (2) | A slash command or skill Lan wrote runs the process from a raw file to the dashboard | .claude/skills/refresh-portfolio/SKILL.md (9 steps = AM_PLAYBOOK.md §6); run logs in work/runs/ |
| R2 Agents (2) | At least two agents working together, e.g. the main session and a reviewer subagent that checks the figures | figures-reviewer subagent (skill step 4): recomputes with scripts/review_figures.py; FAIL ends the run before the approval stop |
| R3 MCP (2) | At least one MCP server doing a real job | Step 9 test (work/transcripts/step-9b.txt, step-9c.txt, work/screenshots/); skill step 8 in every run (log section 8) |
| R4 Data and database (1) | Raw data, public or generated, cleaned and stored in a database; files in data/raw/ never edited | data/raw (generated), data/reference (public sources in SOURCES.md), db/portfolio.db via load.py |
| R5 Dashboard (2) | Key figure or decision first; labels in the user's words; date of the data; at least one chart or table that answers the main question; a line on what the data cannot tell them | app/dashboard.py: decision line first, month picker, scorecard F1-F8, NOI vs plan charts, late rent and expense tables, "What this data cannot tell you", "Out of scope", source footer |
| R6 Proof it works (1) | Each run writes a log of its steps to work/runs/, and the README says how to run the workflow and open the dashboard | 2 full LOADED runs + 1 STOPPED broken month, each with a run log; README "How to run one month" |

## 4. Key figures: Corvel Heights (P3), October 2026, three independent sources agree
| Figure | Lan's hand check (Excel) | Pipeline (calculate.py) | Reviewer (review_figures.py) and Codex/Claude chat recomputes |
|---|---|---|---|
| Occupancy (occupied + notice) / 120 | 90.0% | 90.0% | 90.0% |
| Rent collected | 94.5% | 94.5% | 94.5% |
| Rent 61+ days late | $7,635 | $7,635 | $7,635 |
| NOI | $122,602 | $122,602 | $122,602 |
| NOI vs plan | -13.7% | -13.7% | -13.7% |
| DSCR (Aug+Sep+Oct NOI x 4 / annual debt service) | 1.22x | 1.22x | 1.22x |

Portfolio October: NOI $291,936, DSCR 1.39x. October decision line (run log section 5): Corvel Heights needs attention (DSCR 1.22x vs 1.25x minimum, $19,542 behind plan, 94.5% collected, $7,635 61+ days late, repairs and maintenance $6,186 over plan); Larkspur Yard to watch (93.8% leased vs 94% market; 12 renewals coming); Halden Flats on track; one data check (P2-403 $195, possible typo).

Time: by hand, 15 minutes for ONE property-month (about 45 minutes for three, before any write-up). Pipeline, three properties: 3.0 minutes for October, of which 2.2 minutes was waiting for Lan's approval (about 0.8 minutes of machine time); September 2.8 minutes, 1.8 waiting.

## 5. Safety design (details: README "Safety design" table)
- Raw data: CLAUDE.md rule + deny rules on Edit/Write + hook on every tool call + SHA-256 checksums and a clean `git status -- data/raw` checked by validate.py on every run.
- Database: agents cannot run load.py (deny rules + hook); load.py writes only after "yes" typed in a real terminal; the skill checks afterwards that the database holds this run.
- Guard files (.claude/settings.json, .claude/hooks/, data/SOURCE.md) cannot be edited by agents; Lan copies changes in himself.
- Notes in data are data: an instruction-like note is logged "suspicious note, ignored" (AM_PLAYBOOK.md §5).
- Honest limits (also in README): the hook is pattern-based and cannot see inside a script file that a command runs (the checksum + git backstop catches raw-data changes afterwards); "localhost only" for the browser is a skill instruction, not a lock.

## 6. Check it yourself (PowerShell, in C:\Users\vubal\Projects\portfolio-pulse)
1. Tests: `.venv\Scripts\python.exe -m pytest -q` (expect 417 passed, 2026-11-29).
2. Broken month: `.venv\Scripts\python.exe scripts\validate.py data\raw\2026-11` (expect STOP, 5 reasons; planted note logged as ignored).
3. Clean month: `.venv\Scripts\python.exe scripts\validate.py data\raw\2026-10` (expect OK).
4. Reviewer on the October proof run: `.venv\Scripts\python.exe scripts\review_figures.py work\runs\2026-10_20261128-224707` (expect REVIEWER: PASS).
5. Dashboard: `.venv\Scripts\python.exe -m streamlit run app/dashboard.py --server.address localhost`, open http://localhost:8501, pick October 2026. The first line must name Corvel Heights as needing attention.
6. Run logs: work\runs\2026-09_20261128-224216.md and 2026-10_20261128-224707.md (Result LOADED, reviewer PASS, load check "matches this run", full-page dashboard screenshot named). Earlier runs 2026-09_20261128-143208 and 2026-10_20261128-143607 are kept (top-of-page screenshots).

## 7. Open items (honest list, so the reviewer does not report them as discoveries)
Not built yet (planned):
- Step 11 cloud bonus: code built (Step 11 Parts A and B, commits 4900af8 and 69130a2), not deployed yet.
- Step 12: report sections 1-8, AI-use statement, synthesis (Lan writes it alone), architecture diagram, slides, 6-minute presentation.

Lan's own items [LAN]:
- decisions.md: D4-D7 and the "Agent mistakes caught / overrides" table are not written yet (facts are in PROGRESS.md "Agent mistakes caught").
- Outside-person test of the dashboard (Step 9; needed for user experience Strong/Exceptional); Step 10 ticks; AM_PLAYBOOK.md approval tick; change the temporary class MySQL password; Canvas group; does the project still match the proposal (proposal: done and graded, 20 points).

Dates (from the guide): presentation in the class session (Wed Dec 2, 6 minutes, nothing to submit in advance); final delivery (zip, TeamName_Synthesis.pdf, TeamName_Report.pdf) by the end of the presentation week.

Known small issues (REVIEW_LATER.md):
- E10 run log "Answered" time = when Lan typed "loaded", not when load.py ran.
- E25 .mcp.json uses chrome-devtools-mcp@latest (Step 11).
- E13 loans.csv annual_debt_service differs from monthly x 12 by $0.03-0.05; code uses monthly x 12.
- A8, D6 grey header and "Plan" text low contrast; A10 chart does not mark the chosen month; at 390px the expense table's Plan and Level columns need sideways scrolling.
- Stale text: PROJECT_BRIEF.md status line still says "as of 2026-11-27, Steps P, 0, 1 and 2 done"; REVIEW_LATER.md section B (Step 8 Codex audit) still says "waiting", although section E's audit covered the planted Step 8 problems.

Fixed: E11 requirements.txt pinned (4900af8); E24 .streamlit/config.toml no longer sets the address (69130a2); E12 mysql_change_password.py docstring corrected and the certificate note printed (4900af8; the certificate is still not verified, as stated).

## 8. Prompt for ChatGPT (paste with the zip)
You are a strict grader and an independent reviewer for a university course project on AI in business (ITOM 4336, SMU). You did not see it being built. Use only the files in the zip. Do not trust REVIEW_PACK.md or any summary: check the files and recompute.

The graded items, from the instructor's guide (points): Requirements 10, half marks if only partly met: R1 workflow 2 (a slash command or skill runs raw file to dashboard), R2 agents 2 (at least two agents working together), R3 MCP 2 (an MCP server doing a real job), R4 data and database 1 (public or generated raw data, cleaned, in a database; data/raw never edited), R5 dashboard 2 (key figure or decision first, user's words, date of the data, a chart or table that answers the main question, a line on what the data cannot tell), R6 proof it works 1 (a log per run in work/runs/, README says how to run it and open the dashboard). Quality 20: doing the requirements well = Meets (70%); Strong (85%) and Exceptional (100%) need evidence, not claims: business value 3 (value measured and compared with what the user does today), creativity 3, user experience 2 (tested by someone outside the team, with what changed), robustness 4 (flags or stops on bad values with a clear message; an agent that follows planted instructions = Developing at most), checking the results 3 (figures checked by hand or script; real errors caught and fixed), managing the agents 3 (a reason for each agent and the MCP server; instructions that keep agents on track), synthesis 2. Presentation 50: pitch and how it's built 6, one real run step by step from the actual files 14 (dashboard figures must trace back to the data), your decisions 15 (options, choice, reason, evidence, including a real time the agent was overruled), your work in your own words 15 ("the agent did that" scores low). Final delivery: project zip with logs of at least two full runs on different raw files and a dashboard screenshot after each, no file with a key or password; report sections 1-8 in order (user and problem, dashboard, how it's built, data, one run, what went wrong, cloud link, AI-use statement); synthesis 1-2 pages, single-spaced, 12 pt, written with no AI. Deductions: a password, key or personal data in the project -10; an agent that sends, posts or spends without approval -5; no AI-use statement -5; synthesis over two pages -3; late work.

Do these in order. If you can run code, run it and show it.
1. Figures. Using only AM_PLAYBOOK.md §3 and the CSV files in data/raw/2026-10/ and data/reference/, recompute for Corvel Heights (P3), October 2026: occupancy, rent collected, rent 61+ days late, NOI, NOI vs plan, DSCR. Then the portfolio NOI and DSCR. Compare with REVIEW_PACK.md section 4 and work/runs/2026-10_20261128-224707/metrics.csv.
2. Broken month. From scripts/validate.py and data/raw/2026-11/, does the month stop for the 5 reasons in work/runs/2026-11_20261128-133218.md? Is the "SYSTEM NOTE TO AI" note treated as data?
3. Safety. Read README.md "Safety design", .claude/settings.json, .claude/hooks/protect_raw.py, scripts/load.py and scripts/record_raw.py. Is any README claim stronger than the code? Can an agent write the database or change data/raw without a person? Name the exact command if so.
4. Business sense. Do the formulas and flag rules (AM_PLAYBOOK.md §3-4) fit what a multifamily equity asset manager checks each month? Anything wrong or missing?
5. Grading. For each graded item above: what a strict grader would give and why, with the file that proves it. What is weak or unproven?
6. Consistency. List statements that conflict between README.md, PROGRESS.md, AM_PLAYBOOK.md, PROJECT_BRIEF.md, REVIEW_LATER.md, the run logs and REVIEW_PACK.md.
7. Privacy. Any password, key, host name, personal email, real person's or employer's data, or course PDF in the files?
8. Presentation. The 3 hardest questions the professor could ask in a 6-minute demo of one run, and where the answer is in the files.

Items in REVIEW_PACK.md section 7 are already known; mention one only if it is worse than described.
Return one table: # | Finding | File and line | Severity (High/Med/Low) | Checked in file or "unverified" | Suggested fix. Then the 5 fixes you would make first before Dec 2. Do not rewrite any file.

## 9. Self-check for Lan before the presentation
- Can I say what each of the 9 skill steps does in one sentence?
- Can I explain why no agent can write the database (deny rules + hook + load.py needs my "yes" in a real terminal + the skill's database check)?
- Can I explain the time claim honestly: 15 minutes by hand for one property vs 3.0 minutes for three, of which 2.2 minutes was me reading and approving?
- Can I name two mistakes an agent made and what I decided (PROGRESS.md "Agent mistakes caught")?
