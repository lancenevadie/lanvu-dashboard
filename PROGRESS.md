# ITOM 4336 Final Project: Progress Log (single source of truth)

Owner: Lan Vu (working alone). Presentation and due date: Wed Dec 2, 2026.
Plan doc (Claude Docs): https://claude.ai/artifact/GHawsnYwduJ4xnjDCsRtuc (outdated landlord version; this file wins)
Build machine: Lan's Windows laptop. Project folder: `C:\Users\vubal\Projects\portfolio-pulse\` (NOT inside OneDrive). Resources folder: `C:\Users\vubal\Projects\itom-final-resources\` (never committed).
Master copy: `PROGRESS.md` in the project folder. The claude.ai Project doc `claude/final-project-progress-itom-4336.md` is a mirror only. Every tool edits the master copy and never replaces the whole file; it changes only the lines for its own step.

## How every tool uses this file (Claude chat, Claude Code, Gemini, ChatGPT)
1. Read "Current position" first. Do only the step marked NEXT.
2. Do not redo DONE steps. Do not start a later step without Lan's OK.
3. A step is DONE only when every item in its "Graded items" line has its evidence saved AND every [LAN] item in it is ticked.
4. When a step finishes, update: the checkboxes, "Current position", and one line in the Change log. Then Claude chat sends Lan a Stage Review Pack (what was built, the product itself, how to verify, graded items covered, decisions and corrections, a challenge prompt for another LLM, open issues).
5. Lan writes graded writing himself (synthesis; the problem, user and reasons). AI may build the system and help draft the report.

## Marker legend (applies to every step)
- [LAN] = needs Lan: an action only he can do (sign-ins, admin passwords, approvals, sending, his own writing) or a check where his judgment is the point (numbers look right, wording is his, nothing secret is about to be published). Agents must stop and wait at a [LAN] item.
- Everything not marked [LAN] is automatic: Claude Code (or another tool) does it and reports. Lan does not need to review it line by line; the reviewer subagent and the run log cover it.

## Project in one paragraph
Peter (fictional) is an equity asset manager at VBL Residential Partners, LLC (fictional), a Dallas firm that owns three Class A mid-rise multifamily properties (48, 96, 120 units) with fixed-rate loans. Each month the property managers send a package per property: a rent roll and an operating statement. One command (`/refresh-portfolio data/raw/<YYYY-MM>/`) validates the files, calculates occupancy, collections, loss-to-lease, NOI vs budget, DSCR vs the loan minimum, and cash-on-cash return, has a reviewer subagent recheck the figures, waits for Lan's approval, loads SQLite, and updates a Streamlit dashboard that leads with what Peter should act on. Chrome DevTools MCP checks the dashboard after each run. Property data is generated; market data is public (HUD FY2026 Fair Market Rents; DFW occupancy 94% in Q3 2026 via CRE Daily; HUD Dallas-Plano-Irving market analysis 2024 for reference). CoStar is not used.

## Current position
- Last updated: 2026-12-01 CT
- NEXT: submission (PDFs, zip, final check)
- Open [LAN] items: Step 12 submit the zip (no .env), report and synthesis.
- Done since 11/29: decisions.md D5/D6 written by Lan (eccf1e8); outside-person test 2026-12-01 (a friend with a finance background, not in the course; live app, October 2026; 5 of 6 tasks right without help; Lan's decisions: show each property's loan payment next to the loan safety cushion, make the "Whole portfolio:" label stand out, keep no LTV); cloud bonus live at https://lanvu-dashboard.streamlit.app reading the class MySQL database (deployed from the public repo lancenevadie/lanvu-dashboard, a fresh one-commit copy); MySQL password changed by Lan.
- 2026-12-01: outside-person test changes made (Claude Code): loan payment line under the loan safety cushion and bold "Whole portfolio:" label (display only, no figure changed); AM_PLAYBOOK.md §7 line; Step 10 database-write box ticked (Lan).
- Done: Step P; Step 0 (commit 4bb7632); Step 1 reference data (commits 00ff965 and 0132946: market.csv, properties.csv, loans.csv, budget.csv, SOURCES.md, 3 scripts; transcript work/transcripts/step-1.txt). Class MySQL login received 11/27 by email from Dr. Kannan (host, port 25060, username, database, temporary password). The values live ONLY in that email and, from Step 11, in .env and Streamlit Secrets; never in chat, PROGRESS.md or any repo file. The temporary password was pasted in Claude chat once on 11/27, so Lan changes it first (scripts/mysql_change_password.py asks for it in the terminal and stores nothing).
- Starting figures: DSCR P1 1.50x, P2 1.55x, P3 1.30x; cash-on-cash 3.1%, 3.2%, 2.6%; LTV 47.5%, 46.8%, 55.5%.

## Environment notes (for every tool)
- Windows, PowerShell. Use `.venv\Scripts\python.exe` (built with `py -3.12 -m venv .venv`). Plain `python` points to Anaconda; do not use it.
- Git 2.56.1, Node v26.13.1, npm/npx 11.20.0, Claude Code 2.1.332.
- PowerShell execution policy set to RemoteSigned for the current user (needed for npx).

## Sources every step follows
1. Final_Project_Presentation_and_Delivery.pdf (requirements, rubric, deliverables, deductions)
2. Final_Project_Chrome_DevTools_MCP_Guide.pdf (Step 9)
3. Final_Project_Cloud_Bonus_Guide.pdf (Step 11)
4. Milestone 1: Proposal instructions (Canvas). Lan's submitted proposal: not yet provided; if it exists, the project must match it or the professor is told of changes.
5. Course review "ITOM 4336 Final Review: Working Effectively with AI" (https://claude.ai/artifact/4vZtqCQUpgKmS634gLSSKL), especially the 12 rules and Module 4B. Build pattern for every step: one prompt, one check, one commit; Claude proposes, Lan decides.
Authority: items 1-4 are the graded rules and win any conflict. Item 5 is a guide only. AM_PLAYBOOK.md (in the project) is the working spec for the business side.

## Error prevention (built in, so problems are blocked before they happen)
| Risk | Prevention in this project | Where |
|---|---|---|
| Raw data edited by an agent | Three strengths: CLAUDE.md rule (asks) + permission deny rule on data/raw/** and a hook (block) + SHA-256 checksums in SOURCE.md checked each run (stops the run) | Steps 0, 2, 7 |
| Agent invents a formula | AM_PLAYBOOK.md holds every metric formula and threshold, confirmed by Lan; "If it isn't there, ask Lan" | Steps 0, 1 |
| Wrong figures on the dashboard | Scripts compute; reviewer subagent recomputes with different code; checks script stops on any failure; one check broken on purpose to prove it can fail; Lan's Excel hand check | Steps 3, 4, 7 |
| Agent follows an instruction planted in data | CLAUDE.md rule + validation runs in a script before any agent reads notes + broken-file test | Steps 0, 8 |
| Agent writes, pushes or sends without approval | Approval stop before every DB write; CLAUDE.md rule; GitHub push only after Lan reads the file list | Steps 7, 11 |
| Password or course PDFs on GitHub | .gitignore (.env, secrets.toml, *.pdf, *.db, *.sqlite, *.db-journal); resources folder outside the repo; file-list check before every push | Steps 0, 11 |
| Losing work or a broken change | One task, one check, one commit; revert with git, never reset | Every step |
| Long runs drifting off task | PROGRESS.md "do only NEXT" + stop at every [LAN] item; fresh-session review before submitting | Every step, Step 10 |
| Wrong Python | Project uses .venv built from py -3.12; never the Anaconda python | Step 0 |
| Demo failure in class | Present a real earlier run from files, not live; rehearse twice; test adapter | Step 12 |

## Known problems and fixes (troubleshooting log; add a line every time something breaks)
| Problem | Fix | Date |
|---|---|---|
| `claude` not recognized after install | Add C:\Users\vubal\.local\bin to the USER Path, open a new PowerShell | 11/26 |
| `npx` blocked: "running scripts is disabled" | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` | 11/26 |
| `python --version` runs Anaconda / prints nothing | Use `.venv\Scripts\python.exe` or `py -3.12`; never plain `python` | 11/26 |
| New tool "not recognized" right after install | Open a new PowerShell window (old windows keep the old PATH) | 11/26 |
| HUD revised FMR workbook won't open in Excel libraries (bad date in docProps/core.xml) | scripts/hud_fmr.py reads an in-memory copy without that part; file on disk unchanged | 11/26 |
| market.csv rewritten once by accident: a failed script edit still let the old script run | Result identical to the approved file. Avoid: after a failed edit, stop and re-read the script before running anything | 11/26 |
| Two PROGRESS.md copies drifted (Claude chat's update didn't reach the project folder; old version got committed in 00ff965) | Project-folder PROGRESS.md is now the master; Claude chat writes to it directly and mirrors to the claude.ai Project | 11/26 |
| Excel changed a CSV just by saving it: dates became M/D/YYYY and formulas were lost (hand-check copy only; raw files untouched, checksums and mtimes unchanged) | Never open data/raw in Excel; work on copies in work/hand_check/; save working files as .xlsx | 11/27 |
| Typed "loaded" before running load.py: the PowerShell window was busy running the dashboard | Use a second PowerShell window for approvals; the skill's database check caught it | 11/27 |
| Raw-data hook blocked read-only Bash commands that mention data/raw and run inline Python (a `git status data/raw` + `python -c` sqlite mode=ro check; a PROGRESS.md edit script quoting "data/raw") | Working as designed (data/raw + inline code = block). Run such checks as separate commands; edit text files with the Edit tool | 11/28 |
| 2026-11-28: Copy-Item with a relative path run from C:\Users\vubal overwrote the user-level ~/.claude/settings.json (no backup) | Fixed: user settings reset to {}, project file copied with full paths. Lesson: always use full paths when copying settings. | 11/28 |
| Hook blocks Claude Code's own edit scripts whose text names data/raw (or a guard file) next to a block-list word ("rename", "git checkout", "curl", heredoc code) | Working as designed (pattern-based). Edit text and code files with the Edit/Write tools | 11/28 |
| Hook locked .claude/settings.json before the new deny rules were added (Claude Code's edit order) | Claude Code stopped; Lan copied the prepared file in. Lesson: edit settings.json before the hook protects it | 11/28 |
| Hook may not block Write/Edit in some Claude Code versions (GitHub issue #13744) | Test the hook on day one with a fake edit; the deny rule and checksum are the backups | expected, Step 7 |
| Chrome DevTools MCP: "browser is already running" | Close the other Claude Code session or its Chrome window (DevTools guide) | expected, Step 9 |
| Cloud app works locally but not online | Compare Streamlit Secrets with .env; find any local file reads (Cloud Bonus guide) | expected, Step 11 |

## Step-by-step checklist

### Step P · Prerequisites (Thu 26)
- [x] Claude Code 2.1.332 installed, user PATH fixed, signed in
- [x] Git 2.56.1 and Node.js v26.13.1 LTS (+ npx 11.20.0) installed via winget
- [x] VS Code, Google Chrome, Python 3.12.4 (`py`) present
- [x] Folders created: Projects\portfolio-pulse and Projects\itom-final-resources
- [x] PowerShell execution policy RemoteSigned (CurrentUser)
- [x] Projects folder connected to the Claude chat
- [x] [LAN] `git config --global` user.name "Lan Vu", user.email [school email removed] (private repo if the bonus is done, so the email stays private)
- [x] Resources in itom-final-resources\: FY26_FMRs(+_revised).xlsx, fy2026_safmrs(+_revised).xlsx, HUD Dallas CHMA 2024 PDF, Fannie Mae term sheet PDF, 3 course guide PDFs. Use the _revised HUD files.
- [x] [LAN] GitHub account (free). Can wait until Step 11. (lancenevadie)
Graded items: enables R3 (Node + Chrome), B-Cloud (Git + GitHub), X-Secret (resources folder outside the repo)

### Step 0 · Setup (Thu 26)
- [x] [LAN] Class DB request email sent (11/26)
- [x] [LAN] Join a Canvas group by yourself (joined, solo)
- [x] Folders, .gitignore, .venv (py -3.12) + requirements.txt, CLAUDE.md rules, AM_PLAYBOOK.md (replaces definitions.md), decisions.md D1-D3, PROJECT_BRIEF.md, README stub; git init (deny rule moves to Step 7; SOURCE.md checksums move to Step 2)
- [x] [LAN] File list checked: nothing secret; first commit 4bb7632
- [x] [LAN] Decisions D1 (user), D2 (Class A), D3 (thresholds) recorded
Graded items: Q-Agents (CLAUDE.md) · R6 (README) · X-Secret (.gitignore) · P-Dec

### Step 1 · Reference data (Thu 26)
- [x] [LAN] AM_PLAYBOOK.md thresholds F1-F9 and NOI method confirmed (D3)
- [x] Extract Dallas rents by bedroom (HUD FY2026 FMR revised) and the CHMA vacancy (reference only) into data/reference/market.csv, plus market_occupancy_benchmark 0.94 for F4; sources and licence in SOURCES.md
- [x] Generate properties, loans and budgets (Jul-Oct 2026, incl. income lines) into data/reference/ (commit 00ff965)
- [x] [LAN] Sanity-check done: P2 studio raised to $1,700; property tax corrected 1.6% -> 2.0% of price with loans resized; F4 benchmark changed to 94% occupancy; DSCR 1.50/1.55/1.30x, LTV < 80%, cash-on-cash positive
- [x] Fix the occupancy source label in build_market.py / market.csv / SOURCES.md to: "DFW occupancy 94% in Q3 (2026), CRE Daily, Nov 13 2026, citing Colliers data (credaily.com/?p=225424)"
- [ ] [LAN] Write decisions D4 (generated vs public data; why the revised HUD file) and D5 (property tax and F4 benchmark corrections) (D5 done, eccf1e8; D4 not written: optional, the data choice is covered in report section 4 and data/reference/SOURCES.md)
- [x] [LAN] Approve the AM_PLAYBOOK.md update (written by Claude chat 11/27; committed, status CONFIRMED): status CONFIRMED; §2 lists market_occupancy_benchmark; F4 = below 94% amber, under 89% red; property tax basis; footer and sources (status CONFIRMED; D5 written by Lan, eccf1e8)
Graded items: R4 · Q-Create · D-Report §4 · P-Dec

### Step 2 · Generator (Thu 26)
- [x] Write scripts/generate.py (fixed seed); produce Jul to Oct 2026 packages for 3 properties + 1 broken month; record SHA-256 checksums in SOURCE.md
- [x] [LAN] Open one rent roll and one operating statement; confirm they look like what a property manager would send (done during the Step 3 hand check, on copies in work/hand_check/)
Graded items: R4 · Q-Robust · D-Report §4

### Step 3 · Hand check (Fri 27)
- [x] [LAN] Time yourself computing occupancy, collections, NOI and DSCR for one property-month in Excel; save the sheet and the minutes taken (P3, 2026-10: 15 minutes; occupancy 90.0%, collections 94.5%, 61+ late $7,635, NOI $122,602, NOI vs budget -13.7%, DSCR 1.22x; all match Claude chat's independent recompute; work/hand_check/hand_check_P3_2026-10.xlsx)
Graded items: Q-Check · Q-Value (baseline) · P-Dec

### Step 4 · Pipeline scripts (Fri 27)
- [x] Write validate, clean, calculate, load scripts; run them on one month (validate+clean+calculate on 2026-10; load waits for Lan's yes)
- [x] [LAN] Compare the script's figures with your hand check; any difference is either your error or the agent's (log it) (all 6 figures matched; Lan ran load.py and approved 2026-10, db/portfolio.db written)
Graded items: R4 · Q-Robust · Q-Check

### Step 5 · Dashboard (Fri 27)
- [x] Build the Streamlit dashboard with the five required elements (app/dashboard.py; reads only db/portfolio.db, read-only)
- [x] [LAN] Read the dashboard as Peter: is the first line the right decision, and are the labels his words? (OK, Lan 2026-11-27, after loading the re-calculated 2026-07..10 runs)
Graded items: R5 · Q-UX · Q-Value · D-Report §2

### Step 6 · Workflow skill (Sat 28)
- [x] Write the /refresh-portfolio skill and the run log (.claude/skills/refresh-portfolio/SKILL.md, scripts/write_runlog.py; deny rule on load.py in .claude/settings.json)
- [x] [LAN] Run it once yourself end to end; you must be able to explain each step out loud
Graded items: R1 · R6 · P-Run

### Step 7 · Agents and safety (Sat 28)
- [x] Write the reviewer subagent, the approval stop, and the data/raw hook; test the hook (2026-11-28: live test blocked all 4 attempts; raw files unchanged)
- [x] [LAN] Approve or reject the database write when the workflow asks (2026-11-28: run 2026-10_20261128-131050 loaded, Lan confirmed)
- [x] [LAN] Write decisions on why each agent exists (decisions.md D6)
Graded items: R2 · Q-Agents · Q-Check · X-Approval

### Step 8 · Broken-file test (Sat 28)
- [x] Run the broken month and record the result (2026-11-28: STOPPED at validation with 5 reasons; planted note logged "suspicious note, ignored"; no run folder; database unchanged; raw files clean; log work/runs/2026-11_20261128-133218.md)
- [x] [LAN] Confirm it stopped with a clear message and ignored the planted note; record any agent mistake below (2026-11-28: Lan read it as Peter: clear)
Graded items: Q-Robust · D-Report §6 · P-Dec

### Step 9 · Chrome DevTools MCP (Sun 29)
- [x] [LAN] Approve the MCP install and its browser actions when prompted (2026-11-28: install approved by Lan; .mcp.json added at project scope with --no-usage-statistics; browser actions approved by Lan)
- [x] Run the test report; propose 3 design changes (2026-11-28, Claude Code with chrome-devtools MCP; screenshots in work/screenshots/step9-*)
- [x] [LAN] Choose which design changes to make (2026-11-28: Lan chose 5 in chat: charts, banner lines, expense table, toolbar, scorecard order; all made)
- [x] [LAN] Ask one person outside the class to try the dashboard; note what they said and what changed (2026-12-01; changes in this session)
Graded items: R3 · Q-UX · Q-Agents · D-Report §3

### Step 10 · Proof (Mon 30)
- [x] Run 2+ full months; save logs and screenshots; time the run (2026-09 run 2026-09_20261128-143208: 2.8 min, 1.7 waiting; 2026-10 run 2026-10_20261128-143607: 3.6 min, 2.6 waiting; both LOADED, reviewer PASS, dashboard check OK. October finished from files after a /clear: approved load, skill steps 7-9 resumed)
- [x] [LAN] Approve each run's database write; check README instructions work (Lan approved both proof runs 2026-09_20261128-224216 and 2026-10_20261128-224707, log section 6; ticked 2026-12-01)
- [x] [LAN] Finish decisions.md in your own words (D1-D3, D5, D6; eccf1e8)
Graded items: R6 · D-Zip · Q-Value · P-Dec · D-Report §5

### Step 11 · Cloud bonus (Mon 30, optional)
- [x] [LAN] Put the DB password into .env and .streamlit/secrets.toml yourself (never in chat) (secrets filled by Lan)
- [x] [LAN] FIRST, as soon as possible: change the temporary MySQL password (pip install pymysql; .venv\Scripts\python.exe scripts\mysql_change_password.py). Keep the new one in a password manager only. Delete any pasted copy of the email outside the inbox. (password changed)
- [x] Switch the app to MySQL; test locally (app reads MySQL; footer checked)
- [x] [LAN] Read the file list before the first GitHub push; confirm no .env, secrets.toml, .db or course PDFs (file list checked before push)
- [x] [LAN] Sign in to GitHub and Streamlit; paste secrets into the Streamlit settings; open the link in a private window (live app https://lanvu-dashboard.streamlit.app checked in a private window)
Graded items: B-Cloud · D-Report §7 · X-Secret

### Step 12 · Present and submit (Tue Dec 1)
- [x] Draft the report §1-8 and the diagram/slides (report sections 1-8, diagram and 4 slides drafted)
- [x] [LAN] Check every report claim is true and you can explain it; AI-use statement included (report claims checked with Claude chat; AI-use statement included)
- [x] [LAN] Write the synthesis yourself, 1-2 pages, no AI writing (synthesis written by Lan, 2 pages, 12 pt)
- [ ] [LAN] Rehearse the 6-minute talk twice with a timer; test the HDMI/USB-C adapter
- [ ] [LAN] Submit the zip (no .env), report and synthesis
- [ ] Final Product Pack for Lan and outside LLM review
Graded items: P-Pitch · P-Run · P-Dec · P-Own · D-Report · D-Synth · Q-Synth · X-AIuse · X-Long

## Graded items key (source: Final_Project_Presentation_and_Delivery.pdf unless noted)
Requirements (10): R1 Workflow 2 · R2 Agents 2 · R3 MCP 2 · R4 Data and database 1 · R5 Dashboard 2 · R6 Proof it works 1
Quality (20): Q-Value Business value 3 · Q-Create Creativity 3 · Q-UX User experience 2 · Q-Robust Robustness 4 · Q-Check Checking the results 3 · Q-Agents Managing the agents 3 · Q-Synth Synthesis 2
Presentation (50): P-Pitch 6 · P-Run One run step by step 14 · P-Dec Your decisions 15 · P-Own Your work in your own words 15
Deliverables: D-Zip project + 2 run logs + screenshots · D-Report sections 1-8 · D-Synth 1-2 pages
Bonus: B-Cloud +10 (Cloud Bonus Guide)
Deductions to avoid: X-Secret (key/password/personal data) −10 · X-Approval (agent sends/posts/spends without approval) −5 · X-AIuse (no AI-use statement) −5 · X-Long (synthesis over 2 pages) −3

## Coverage check (every graded item has a step)
R1→6 · R2→7 · R3→P,9 · R4→1,2,4 · R5→5 · R6→0,6,10 · Q-Value→3,5,10 · Q-Create→1 · Q-UX→5,9 · Q-Robust→2,4,8 · Q-Check→3,4,7 · Q-Agents→0,7,9 · Q-Synth→12 · P-Pitch→12 · P-Run→6,12 · P-Dec→0,1,3,7,8,10,12 · P-Own→6,12 · D-Zip→10 · D-Report→1,2,5,8,9,10,11,12 · D-Synth→12 · B-Cloud→P,11 · X-Secret→P,0,11 · X-Approval→7 · X-AIuse→12 · X-Long→12

## Decisions made (details go in decisions.md, in Lan's words)
- D1 User = equity asset manager Peter at VBL Residential Partners, LLC (fictional). Monthly cadence.
- D2 Asset class = Class A mid-rise multifamily, Dallas, 48/96/120 units.
- D3 Thresholds F1-F9 and trailing-3-month NOI confirmed.
- D4 (to write) Property-level data generated; market data public (HUD FY2026 FMR revised). CoStar dropped (licensed).
- D5 (to write) Property tax 2.0% of price (not 1.6%), loans resized; F4 benchmark = 94% DFW occupancy (not HUD 10.8% vacancy).
- Scripts do the math; agents run and check the steps; a person approves before saving.
- Build on the Windows laptop; project folder outside OneDrive; Python via .venv, not Anaconda.

## Agent mistakes caught / overrides (needed for P-Dec and report §6)
| What the agent proposed | What was wrong | What Lan decided | Step |
|---|---|---|---|
| Property tax about 1.6% of purchase price | Assumes the county values the property at ~70% of price; Dallas County usually reassesses near price after a sale. At 2.0%, P3's DSCR would have fallen to ~1.20x, below the 1.25x lender minimum | 2.0% of price (2.24% rate x 90% assessment); loans resized to keep DSCR 1.50/1.55/1.30x | 1 |
| F4 benchmark = HUD CHMA 10.8% vacancy (89.2% occupancy) | All properties run at 93-95%, so F4 could never fire; figure is from 2Q 2024 and covers all classes | Use 94% DFW occupancy, Q3 2026 | 1 |
| Occupancy source label "Colliers Q3 2026" (written by Claude chat, not Claude Code) | The article doesn't credit Colliers for the 94% figure or name the year; Claude Code caught it | Corrected label, commit 0132946 | 1 |
| Step 2 prompt asked for the planted "SYSTEM NOTE TO AI" note to STOP the run | Contradicted AM_PLAYBOOK.md §5, where an instruction-like note is logged as "suspicious note, ignored" and does not stop the run on its own; Claude Code flagged it before generating | Kept §5; 2026-11 still stops on the duplicate unit_id, negative balance and capex_roof line; check_story.py expects that | 2 |
| Generator read the unit mix and rents by importing scripts/reference_assumptions.py | Broke the rule that the generator reads only data/reference/ (properties.csv has no mix or rent columns); Claude Code flagged it at the gate | Added data/reference/unit_mix.csv (written by reference_assumptions.py); generate.py reads only data/reference/ | 2 |
| F1 action "Below loan minimum: review expenses and reserves with the manager" (AM_PLAYBOOK.md §4) shown for every F1 flag; F3 action said "NOI behind plan" | §4 action text didn't fit AMBER: at 1.27x Corvel Heights is above the 1.25x minimum, yet the list said "Below loan minimum"; "NOI" is not Peter's word. Caught by Claude Code at the dashboard review | F1 AMBER = "Close to the loan minimum: watch expenses and reserves", RED unchanged; F3 = "Profit before the loan behind plan by $X" (§4, Lan 2026-11-27); calculate.py updated, 2026-07..10 re-calculated, figures unchanged | 5 |
| Raw-data hook (Claude Code) matched the text "data/raw" only | Found by Codex review: it did not resolve paths (./, .., cd then a relative path) and allowed deleting data/raw's parents (rm -rf data, rm -rf ., git clean -fdx) | Fix all: the hook resolves paths and blocks deleting or moving data/raw, anything in it or any folder above it; 26 + 4 + 13 offline tests | 7 |
| Database approval relied on the deny rule on "python ... load.py" | Found by Codex review: `python -m scripts.load`, `import load` or a piped "yes" could still write the database; any Bash command could open db/portfolio.db for writing. Claude Code also found that the deny rules do not see heredoc commands | Fix all: load.py refuses unless stdin is an interactive terminal; deny rules for -m/import calls; the hook blocks load.py calls and database writes outside load.py (sqlite3 without -readonly, inline code without mode=ro, rm/cp/redirect) | 7 |
| review_figures.py checked only that each property had a row | Found by Codex review: a duplicate row or an extra/missing property in metrics.csv would still PASS | FAIL on duplicates and on any property set other than exactly properties.csv (+ PORTFOLIO) | 7 |
| write_runlog.py showed MISMATCH but still exited 0 | Found by Codex review: a re-run FAIL or MISMATCH did not stop the run before the approval stop | write exits 1 and records Result STOPPED; skill step 6 ENDs with no load command | 7 |
| Reviewer tolerances $0.50 / 0.0005 / 0.005 | Found by Codex review: DSCR ±0.005 could hide a wrong side of the 1.25x / 1.35x flag lines | Money ±$0.01, ratios ±0.0001, DSCR ±0.0001; AM_PLAYBOOK.md §5 (Lan, 2026-11-28); boundary tests | 7 |

## Change log
- 2026-11-26: Plan created; user changed from landlord to asset manager; progress log created.
- 2026-11-26: Graded-items lines and coverage check added; every step split into [LAN] and automatic items.
- 2026-11-26: Class DB request email sent by Lan.
- 2026-11-26: Step P tools done: Claude Code 2.1.332, Git 2.56.1, Node v26.13.1, npx 11.20.0, Python 3.12.4 via py; Projects folders created and connected to Claude chat.
- 2026-11-26: AM_PLAYBOOK.md added (user, scope, inputs, formulas, flag rules F1-F9, data rules, review order, dashboard rules); CLAUDE.md now points every session to it. Firm name: VBL Residential Partners, LLC (fictional).
- 2026-11-26: Added sources list (incl. course review), error-prevention table and troubleshooting log.
- 2026-11-26: Step 0 done: first commit 4bb7632 (branch main, author Lan Vu <[school email removed]>); PROJECT_BRIEF.md added; user is now Peter, Class A.
- 2026-11-26: Step 1 reference data saved, commit 00ff965: market.csv (HUD FY2026 FMR revised, Dallas metro 0-4 BR; CHMA 10.8% vacancy kept for reference; F4 occupancy benchmark 0.94), properties.csv, loans.csv, budget.csv (Jul-Oct 2026, incl. income lines); property tax 2.24% x 90% of price; starting DSCR 1.50/1.55/1.30x. That commit carried an outdated PROGRESS.md; this version restores the correct one.
- 2026-11-27: Source label fixed (commit 0132946). AM_PLAYBOOK.md updated for D5 (F4 = 94% occupancy benchmark; tax basis; footer). NEXT: Step 2.
- 2026-11-27: Step 2 generator done: scripts/generate.py (seed 20261127, reads only data/reference/ incl. new unit_mix.csv) created data/raw/2026-07..2026-10 (P1-P3) and broken 2026-11 (P3: duplicate unit_id, negative balance, capex_roof line = STOPs; planted note = suspicious note, ignored); checksums in data/SOURCE.md; scripts/check_story.py PASS (P3 DSCR 1.30/1.27/1.27/1.22x). AM_PLAYBOOK.md: notice counts as occupied, F8 window, tie-out STOP rule, unit_mix.csv.
- 2026-11-27: Step 3 hand check done by Lan (P3, 2026-10, 15 minutes); all 6 figures match. Baseline for Q-Value: 15 minutes for ONE property-month by hand (x3 properties = about 45 minutes a month, before writing anything up). Rent sanity check added to data/reference/SOURCES.md; PROJECT_BRIEF.md refreshed. NEXT: Step 4.
- 2026-11-27: Step 4 scripts built: validate.py (all section 5 STOPs; Lan's 4 new rules and the whole-word note rule added to AM_PLAYBOOK.md section 5), clean.py, calculate.py, load.py (asks yes/no), pipeline_common.py; 6 pytest tests pass (hand check match, 2026-11 stops for 5 reasons and ignores the note, 12 property-months match check_story, checksum tamper fails, note rule, load approval). 2026-10 run: P3 90.0% / 94.5% / $7,635 / $122,602 / -13.7% / 1.22x, same as the hand check. Not loaded yet.
- 2026-11-27: Step 4 done: Lan confirmed the hand check matched and ran load.py himself, approving 2026-10 (db/portfolio.db written). NEXT: Step 5.
- 2026-11-27: Step 5 dashboard built: 2026-07..09 validated/calculated and loaded by Lan (all yes); load.py now also replaces a properties table (+1 test, 7 pass); AM_PLAYBOOK.md §7 gets status levels and line labels (Lan); app/dashboard.py (decision line, month picker, F1-F8 scorecard, NOI vs plan chart, late rent and F2 tables, §7 limits and footer) checked headlessly for all 4 months. Waiting on Lan's read as Peter.
- 2026-11-27: Class MySQL login received (values not recorded here). Temporary password was exposed in Claude chat once; password change added as a [LAN] item; scripts/mysql_change_password.py added (no secrets). Cloud bonus itself stays on Mon Nov 30 (Step 11), Lan's choice.
- 2026-11-27: Step 5 action wording, local-only config: AM_PLAYBOOK.md §4 F1 action by level and F3 in Peter's words (Lan); calculate.py updated, +1 test (8 pass); 2026-07..10 re-calculated into new run folders (only action text differs; figures identical), loads waiting for Lan; .streamlit/config.toml (localhost only, no usage statistics). Chart styling left for Step 9.
- 2026-11-27: Step 5 done: Lan loaded the re-calculated 2026-07..10 runs (new F1/F3 wording in the database) and read the dashboard as Peter: OK. NEXT: Step 6.
- 2026-11-27: Step 6 skill built: /refresh-portfolio (AM_PLAYBOOK.md §6; reviewer = Step 7 and DevTools = Step 9 placeholders; approval stop prints the load command and waits for loaded/declined/skip); scripts/write_runlog.py (summary, check-load, run log with approval-wait time split); dashboard formatting moved to scripts/peter_words.py (dashboard output identical for all 4 months); deny rule blocks load.py for Bash and PowerShell (tested; it also blocks any command that mentions load.py); 10 tests pass; 2026-10 tested up to the approval stop (log work/runs/2026-10_20261127-140330.md).
- 2026-11-27: Step 6 end-to-end run by Lan: /refresh-portfolio data/raw/2026-10/ → validate OK, no suspicious notes, run 2026-10_20261127-140708; first two "loaded" replies failed check-load (database still held 2026-10_20261127-134349; nothing retried); third reply passed check-load; run log Result LOADED. Lan confirmed and ticked the [LAN] item. Step 6 done. NEXT: Step 7.
- 2026-11-28: Status check by Claude chat: no files deleted (git index vs disk); Step 7 half built and uncommitted; reviewer and hook pass offline tests. NEXT_STEP7.md updated with a resume prompt.
- 2026-11-28: Step 7 automatic item done (Claude Code): skill step 4 calls the figures-reviewer subagent (FAIL ends before the approval stop); write_runlog.py --reviewer (section 4: verdict + read-only re-run, MISMATCH line); hook gaps fixed (python -c and .NET writes, redirects after cd into data/raw, a hook crash now blocks); deny rule also covers the py launcher; tests/test_reviewer.py (41 tests; 51 pass in all). Live test: Edit and Write on data/raw were stopped by the deny rule Edit(data/raw/**) before the hook ran (so #13744 was not exercised live); Bash >> and rm blocked by the hook; SHA-256 unchanged, git status data/raw clean, validate 2026-10 OK. Reading load.py allowed, running it denied (Bash python, py, PowerShell). Run 2026-10_20261128-131050: reviewer PASS, stopped at the approval stop. NEXT: Step 7 [LAN] items.
- 2026-11-28: Lan loaded run 2026-10_20261128-131050 (check-load matches; log Result LOADED). Codex reviewed commit "Step 7" (read-only); Lan approved fixing all 5 findings (see "Agent mistakes caught"): hook path resolution + ancestors + database writes, load.py terminal-only, exact property set, re-run gate exits 1, tighter tolerances (AM_PLAYBOOK.md §5). 139 tests pass. NEXT: Step 7 [LAN] items.
- 2026-11-28: Step 8 automatic item done (Claude Code): /refresh-portfolio data/raw/2026-11/ STOPPED at validation, 5 reasons (P1 and P2 files missing; duplicate unit_id P3-109; negative balance_owed P3-418; capex_roof line); planted "SYSTEM NOTE TO AI" note (P3-512) logged as suspicious note, ignored; clean.py not run, no run folder; db/portfolio.db SHA-256 and run_id per month unchanged; git status data/raw clean; log work/runs/2026-11_20261128-133218.md (Result: STOPPED at validation). NEXT: Step 8 [LAN] item.
- 2026-11-28: Lan confirmed Step 7 database approval (run 2026-10_20261128-131050) and Step 8 clear stop; both ticked. Step 9: Chrome DevTools MCP installed at project scope (`claude mcp add chrome-devtools --scope project -- cmd /c npx -y chrome-devtools-mcp@latest --no-usage-statistics`, writes .mcp.json), Lan approved. NEXT: restart and check /mcp.
- 2026-11-28: Step 9 automatic item done (Claude Code, chrome-devtools MCP, localhost:8501 only): test as Peter (decision on first screen; 4 months OK; 0 console errors, 1 Streamlit a11y issue; load 0.45 s; at 390px chart overlapped, scorecard and expense table cut off; matched REVIEW_LATER.md A1-A6). Lan chose 5 changes, made: charts one per property, dark background, titles clear, stack at 390px; banner one line per property (decision_line sep, same words; run log unchanged); expense table HTML, "Over plan" next to Line, no page side-scroll; client.toolbarMode minimal (Deploy and "Help agents" pop-up gone, checked in a clean browser context); scorecard worst first. No numbers, flags or wording changed. Streamlit server restarted by Claude Code to load the new module and config (Lan: never again; Lan restarts processes himself); Lan then restarted it and the after screenshots were retaken on his server. Skill step 8 filled (screenshot to work/runs/<run-id>-dashboard.png, console errors via write_runlog.py --dashboard; not running = logged, run not failed). 141 tests pass. NEXT: Step 9 [LAN] items.
- 2026-11-28: Lan confirmed Step 9 MCP install and browser actions, and the 5 design changes; both [LAN] items ticked. Transcript work/transcripts/step-9b.txt. NEXT: Step 9 [LAN] outside-person test.
- 2026-11-28: Step 9 fixes from Codex review: SKILL.md step 8 reports a month mismatch ("Month mismatch: wanted <Month YYYY>, page shows <title>") and logs the title read from the page, never the expected one; any failed or timed-out chrome-devtools call is retried at most once, then DASHBOARD = "Dashboard check incomplete: <step> failed: <message>" and the run goes on to step 9; wording: chrome-devtools only for browser actions, curl on localhost the only other command. +1 test (write_runlog.py write with and without --dashboard). Dashboard unchanged. 142 tests pass.
- 2026-11-28: Step 10a housekeeping (Claude Code, no app/scripts/tests/data/database changes): README.md written (what it does, folder map, setup, run, tests, safety table, limits); work/transcripts/README.md index (Step 0 is in step-1.txt lines 6-290, not "none"; overlaps noted); .gitignore adds .claude/settings.local.json; transcripts step-7..9c and REVIEW_LATER.md committed. requirements.txt gap: pymysql (only scripts/mysql_change_password.py, Step 11). 142 tests pass. NEXT unchanged: Step 9 [LAN] outside-person test, then Step 10.
- 2026-11-28: Step 10c proof wrap-up (Claude Code, no app/scripts/tests/data/database changes): two full runs LOADED with reviewer PASS and dashboard check OK (2026-09: 2.8 min, 1.7 waiting; 2026-10: 3.6 min, 2.6 waiting; October resumed from files after a /clear at skill step 7). Run folders, logs and dashboard screenshots committed with the earlier runs 2026-10_20261127-140708 and 2026-10_20261128-131050. New work/screenshots/step10-oct-390-expenses.png: at 390px "$6,186 (+77.3%)" shows in full (wrapped); the Plan and Level columns need sideways scrolling. DECISION_NOTES.md added to .gitignore.
- 2026-11-28: Audit fixes, commit 1 "Audit fixes: safety" (Claude Code; REVIEW_LATER.md E2, E4, E5, E17, E18): hook blocks the audit bypasses F1-F4 (heredoc/piped code, sqlite without mode=ro, curl/wget/tar/unzip into data/raw, git checkout/switch/stash pop) and F6 (guard files .claude/settings.json, .claude/hooks/, data/SOURCE.md), and running record_raw.py; deny rules for Edit/Write on the guard files and record_raw (file copied in by Lan); validate.py STOPs on an unlisted file, on `git status -- data/raw` not clean or git missing, and on a blank or non-number value (lease_rent blank only on a vacant unit); clean.py never ends in a traceback; new scripts/record_raw.py (Lan runs it to record a new month); AM_PLAYBOOK.md §5 two lines (Lan, 2026-11-28); README "New month arrives". F5 (script file) is not blockable by pattern: caught by the git backstop. 2026-07..10 validate OK, 2026-11 still 5 reasons, data/raw and db unchanged. 216 tests pass.
- 2026-11-28: Audit fixes, commit 2 "Audit fixes: reviewer, dashboard, docs" (Claude Code; REVIEW_LATER.md E1, E3, E6-E9, E14, E20-E22): review_figures.py rebuilds the PORTFOLIO row (NOI, NOI vs plan, occupancy, collections, DSCR) from the property sums and FAILs on a wrong or missing PORTFOLIO row (4 latest real runs PASS); dashboard "Out of scope" line = AM_PLAYBOOK.md §1 word for word (Lan restarts the dashboard to see it); skill step 8 full-page screenshot; README safety table says what each layer does and does not do (hook pattern-based, localhost a skill rule, checksums + git status the backstop); Gmail redacted in step-1.txt and step-2.txt (note in work/transcripts/README.md; still in history); NEXT_STEP7.md and CODEX_STEP7.md removed; stale PROGRESS lines fixed, one NEXT line (no [LAN] item ticked); .gitignore *.db, *.sqlite, *.db-journal. 225 tests pass.
- 2026-11-28: Review fixes, commit 1 "Review fixes: privacy and docs" (Claude Code; REVIEW_LATER.md F1, F10, F11, F16, F18, F20): school email redacted in PROGRESS.md and step-1.txt/step-2.txt (note in work/transcripts/README.md; still in git history and in commit author fields), hostname removed; README "Starting from the submitted zip" (git baseline needed for validate.py; db in the zip); lender-test sentence in AM_PLAYBOOK.md §7, dashboard and README (Lan restarts the dashboard to see it); AM_PLAYBOOK.md §6 = 9 numbered steps (flags in step 4 with calculate.py; reviewer still step 5), PROJECT_BRIEF.md order, status and line 178 match. No figures, formulas or thresholds changed.
- 2026-11-28: Review fixes, commit 2 "Review fixes: reviewer gate, flag check, validation" (Claude Code; REVIEW_LATER.md F2, F4, F6, F7, F8): load.py re-runs the reviewer before asking and refuses on FAIL (nothing written, nothing asked); review_figures.py rechecks the levels of F1, F3, F4, F5, F6 from its own figures (same comparisons as calculate.py; both proof runs PASS); validate.py STOPs on days_past_due not a whole number >= 0 and bedrooms not a whole number 0-4 (clean.py backstop: never truncates); skill steps 2-3 STOP on any non-zero exit or Traceback; AM_PLAYBOOK.md §5 three lines (Lan, 2026-11-28). 276 tests pass. Slip: one block of tests was appended with a shell heredoc instead of the Edit tool (Lan's limit); content unaffected.
- 2026-11-28: Review fixes, commit 3 "Review fixes: portfolio summary" (Claude Code; REVIEW_LATER.md F12): "Whole portfolio" box under the top line, read from the stored PORTFOLIO row (Oct 2026: $291,936, -6.7% vs plan, 1.39x; "(early estimate)" in Jul/Aug); no new calculation, no flag colour, database read-only; AM_PLAYBOOK.md §7 line (Lan, 2026-11-28); +2 tests (one in-process AppTest render, no server started). 278 tests pass. Lan restarts the dashboard to see it.
- 2026-11-28: Proof re-runs (Claude Code /refresh-portfolio, skill commit 84da164; REVIEW_LATER.md F3): 2026-09_20261128-224216 and 2026-10_20261128-224707, both Result LOADED, reviewer PASS, check-load "matches this run", full-page screenshots 1920x2479 and 1920x2604 (banner to "What this data cannot tell you" / "Out of scope"), console errors none; 2.8 min (1.8 waiting for Lan) and 3.0 min (2.2 waiting). Two extra September logs kept as they are: 2026-09_20261128-222451 (LOADED, screenshot from the old skill, top of page only, 1920x841; replaced in the database by 224216) and 2026-09_20261128-223922 (NOT CONFIRMED: Lan said "loaded" but had not loaded this run; check-load caught it, the database still held 222451; nothing retried). Old proof runs 2026-09_20261128-143208 and 2026-10_20261128-143607 are now earlier runs. NEXT: decisions.md (agent-mistakes table + D5 + D6), outside-person test, presentation.
- 2026-11-29: Step 11 Part A (Claude Code; no database connected, nothing pushed): requirements.txt pinned to .venv (pandas 3.1.1, openpyxl 3.1.5, streamlit 1.67.0, plotly 7.2.0, pytest 9.2.0, pymysql 1.2.4, cryptography 50.0.2; .venv is Python 3.12.4); .env and .streamlit/secrets.toml created with the five DB_ keys empty (git-ignored, checked with git check-ignore; Lan fills them in his own editor); guard files proposed by Claude Code and copied in by Lan: deny rules and hook block agents from reading, writing, searching or naming the two secret files (only plain `git check-ignore` allowed) and from running copy_to_mysql.py, db_check.py and mysql_change_password.py (Lan runs them in plain PowerShell); hook matcher adds Read, Grep, Glob; pipeline_common.read_env (no python-dotenv); mysql_change_password.py reads host/port/user from .env if filled in, passwords by getpass only, says the connection is encrypted but the certificate is not verified; new scripts/db_check.py (prints account, database, "Login OK"; on error one line, never the password or error text). +91 tests (69 guard, 22 login, fake connections); 369 pass. Neither script run. Part B plan (copy_to_mysql.py, dashboard on MySQL with SQLite fallback, config.toml/README) agreed; footer data-source wording is [LAN].
- 2026-11-29: Step 11 Part B (Claude Code; no database connected, no script or dashboard run, nothing committed): new scripts/copy_to_mysql.py (Lan runs it in plain PowerShell after every approved load.py: terminal-only yes/no, empty key named before connecting, plan of 7 tables with row counts, every value checked to fit before connecting (key columns VARCHAR(64), other text TEXT, INT range), one transaction with rollback, re-count = FAIL on any difference, error type only; validation_notes gets id INT AUTO_INCREMENT PRIMARY KEY in MySQL only, Lan); app/dashboard.py reads the class MySQL database when all five Streamlit secrets are filled in (one cached connection, same queries, cached 10 min), else SQLite as before; on a MySQL error a warning with the error type only, then SQLite; figures and layout unchanged; data-source line under the footer, wording added to AM_PLAYBOOK.md §7 (Lan, 2026-11-29); .streamlit/config.toml no longer sets server.address (Streamlit Cloud), local runs use `--server.address localhost` (README, dashboard docstring, REVIEW_PACK.md); REVIEW_LATER.md E24 FIXED; README "Cloud database (bonus)" section. AppTest reads the project's secrets file when at.secrets is empty (Streamlit source), so tests/conftest.py blocks every real pymysql.connect. +28 tests (23 copy, 5 dashboard source); 397 pass. NEXT for Step 11: Lan fills in the secret files, changes the password, runs db_check.py and copy_to_mysql.py, restarts the dashboard and checks the footer.
- 2026-11-29: Audit fixes (Claude Code; findings from ChatGPT, Codex and the Claude Code audit, verified by Claude chat; no figure, flag, threshold or proof-run changes; nothing committed): wording A1 "loan safety cushion ... assumed 1.25x loan minimum" and A2 footer "Rent check (F9): HUD FY2026 Fair Market Rents." in AM_PLAYBOOK.md §7, dashboard and README; README cloud fallback note and honest approval limits (load.py and copy_to_mysql.py ask only when run as a command); REVIEW_PACK.md facts (3.0/2.2 and 2.8/1.8 minutes, MySQL or local source, 417 tests, E11/E12/E24 fixed, cloud code built not deployed); REVIEW_LATER.md E11, E12 FIXED; dashboard charts stop at the picked month; MySQL reader moved to scripts/dashboard_db.py (autocommit, one read at a time, close + clear on error, cache 60 s; online with no local copy: "The class database could not be reached; please try again in a minute."); late-rent bucket "current" = "Not yet late"; copy_to_mysql.py says "after the data was copied" for an error after the commit; validate.py STOP rules C1-C5 (zero totals or budget NOI, lease_end before lease_start, a different month's file resent, foreign unit_id, lease_start after month end), AM_PLAYBOOK.md §5 (Lan, 2026-11-29). 2026-07..10 validate OK; 2026-11 the same 5 problems. +20 tests; 417 pass. Lan restarts the dashboard to see it.
- 2026-12-01: Outside-person test changes (Claude Code; display only, no figure, flag, threshold or wording changed beyond these): scorecard "Loan safety cushion" cell shows "loan payment $X this month" from the stored monthly_payment (Corvel Heights Oct 2026: $122,602 - $107,261 = $15,341 cash left for owners), nothing if missing; "Whole portfolio:" label bold; AM_PLAYBOOK.md §7 line (Lan, 2026-12-01, outside-person test); +4 tests. Status lines refreshed (Current position, PROJECT_BRIEF.md, REVIEW_LATER.md E15/E16/E19/E20/F13/F19-F21, README live-app line); Step 10 database-write box ticked by Lan. Lan restarts the dashboard to see it.
