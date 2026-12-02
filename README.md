# Portfolio Pulse

## What it does and for whom
Portfolio Pulse is a monthly portfolio dashboard for **Peter**, an equity asset manager at **VBL Residential Partners, LLC**, a Dallas firm that owns three Class A mid-rise apartment properties (48, 96 and 120 units) with fixed-rate loans. Peter and the firm are fictional, and all property data is generated for a class project (`scripts/generate.py`, seed 20261127). Market data is public: HUD FY2026 Fair Market Rents and the DFW 94% occupancy figure for Q3 2026.

Each month the property managers send a rent roll and an operating statement for each property. One Claude Code command checks the files, calculates occupancy, rent collected, rent left on the table, profit before the loan vs plan, the loan safety cushion (DSCR) and owners' cash return. A reviewer agent then rechecks the figures, and the run stops for a person's approval before anything is written to the database. The dashboard opens with what Peter should act on this month.

All formulas, flag rules and dashboard labels are in [AM_PLAYBOOK.md](AM_PLAYBOOK.md).

## Folder map
| Folder / file | What is in it |
|---|---|
| `AM_PLAYBOOK.md` | The rules: metrics, formulas, flags F1-F9, data checks, review order, dashboard wording |
| `CLAUDE.md`, `PROGRESS.md` | Rules for Claude Code; step-by-step progress log |
| `decisions.md` | Lan's decisions and reasons |
| `data/raw/<YYYY-MM>/` | Monthly packages (generated, never edited). 2026-07 to 2026-10 are clean; 2026-11 is broken on purpose |
| `data/SOURCE.md` | SHA-256 checksum of every raw file |
| `data/reference/` | Properties, loans, budget, unit mix, market benchmarks, with sources (`SOURCES.md`) |
| `scripts/` | The Python that produces every figure: `validate.py`, `clean.py`, `calculate.py`, `review_figures.py`, `write_runlog.py`, `load.py`, plus generator and helper scripts |
| `app/dashboard.py` | Streamlit dashboard (read-only: reads the class MySQL database when the secrets are filled in, otherwise `db/portfolio.db`) |
| `db/portfolio.db` | SQLite database (not in git) |
| `.claude/skills/refresh-portfolio/` | The `/refresh-portfolio` command |
| `.claude/agents/figures-reviewer.md` | Reviewer subagent |
| `.claude/hooks/protect_raw.py`, `.claude/settings.json` | Safety hook and deny rules |
| `.mcp.json` | Chrome DevTools MCP server (project scope) |
| `tests/` | pytest tests |
| `work/runs/` | One folder and one log (`<run-id>.md`) per run |
| `work/hand_check/` | Lan's hand check of one property-month in Excel |
| `work/screenshots/`, `work/transcripts/` | Dashboard screenshots; Claude Code session exports (see `work/transcripts/README.md`) |

## Starting from the submitted zip
The zip has no `.git` folder and no `.venv`. `db/portfolio.db` IS in the zip (2026-07 to 2026-10 already loaded), so the dashboard opens right away; `.gitignore` keeps it out of git.
1. Unzip to a folder outside OneDrive and open PowerShell in it.
2. Create the environment and install the packages:
   ```
   py -3.12 -m venv .venv
   .venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
3. Make a git baseline. This is needed because `validate.py` checks `git status` of `data/raw` and stops if git is missing or the files are not committed:
   ```
   git init
   git add -A
   git commit -m "baseline"
   ```
   (If git asks who you are, run `git config user.name "<name>"` and `git config user.email "<email>"` first.)
4. Then follow the normal steps below: "How to run one month" and "How to run the tests".

## Setup (Windows, PowerShell, in the project folder)
```
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```
Always use `.venv\Scripts\python.exe`. Never use plain `python` (on this laptop it is Anaconda's Python, not the project's).

## New month arrives
`data/SOURCE.md` and `data/raw/` are locked for agents, and `validate.py` stops on any raw file that is not recorded in `data/SOURCE.md` and committed to git. So a person records each new month first:
1. Save the property managers' files to `data/raw/<YYYY-MM>/` (never open them in Excel).
2. Run this yourself in your own PowerShell window. It shows each file's SHA-256 and asks `Record these in data/SOURCE.md? (yes/no)`. It refuses a pipe (no real terminal) and a month that is already listed.
   ```
   .venv\Scripts\python.exe scripts\record_raw.py data\raw\<YYYY-MM>
   ```
3. Commit the month (record_raw.py prints this command):
   ```
   git add data/raw/<YYYY-MM> data/SOURCE.md
   git commit -m "Raw data <YYYY-MM>"
   ```
4. In Claude Code: `/refresh-portfolio data/raw/<YYYY-MM>/` (next section).

## How to run one month
1. Start the dashboard in its own PowerShell window and leave it running (the flag keeps it on this computer only):
   ```
   .venv\Scripts\python.exe -m streamlit run app/dashboard.py --server.address localhost
   ```
   Open http://localhost:8501.
2. In Claude Code (opened in the project folder), type:
   ```
   /refresh-portfolio data/raw/<YYYY-MM>/
   ```
   for example `/refresh-portfolio data/raw/2026-10/`. It validates, cleans, calculates, has the reviewer recheck the figures, and shows a short summary.
3. **Approval stop.** Claude Code is not allowed to save to the database. It prints a command and waits. Lan runs it himself in his own PowerShell window and answers `yes` or `no`:
   ```
   .venv\Scripts\python.exe scripts\load.py work\runs\<run-id>
   ```
4. Back in Claude Code, reply `loaded` (or `declined` / `skip`). Claude Code checks that the database holds this run, checks the dashboard with Chrome DevTools, and writes the run log to `work/runs/<run-id>.md`.

## How to run the tests
```
.venv\Scripts\python.exe -m pytest -q
```
The tests never connect to a real database (fake connections only; `tests/conftest.py` blocks any real MySQL login).

## Cloud database (bonus)
Live app: https://lanvu-dashboard.streamlit.app (reads the class MySQL database; deployed from a public copy of the committed files).
The dashboard can read the class MySQL database instead of the local file. Lan does every step himself, in plain PowerShell in the project folder, never inside Claude Code:
1. Fill in `.env` and `.streamlit/secrets.toml` yourself, in your own editor: the five keys `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` from the professor's email. Never paste them in a chat. Both files are git-ignored.
2. Change the starting password (it asks for the current and new passwords, hidden):
   ```
   .venv\Scripts\python.exe scripts\mysql_change_password.py
   ```
3. Put the NEW password in both files, then check the login (prints the account, the database and `Login OK`):
   ```
   .venv\Scripts\python.exe scripts\db_check.py
   ```
4. Copy the data after every approved `load.py`. It shows the plan (7 tables, row counts), checks every value fits, and asks `yes/no`; it replaces each table in full:
   ```
   .venv\Scripts\python.exe scripts\copy_to_mysql.py
   ```
5. Restart the dashboard yourself and check that the footer says "Data source: the class MySQL database (copied from db/portfolio.db after approval)." If the database cannot be reached, the page says so and shows the local copy (on your laptop; online there is no local copy, so the page shows an error instead).

The connection is encrypted, but the server certificate is not verified. Agents are blocked (hook and deny rules in `.claude/`) from running these three scripts and from reading, writing or searching the two secret files.

Like `load.py`, `copy_to_mysql.py` asks a person only when it runs as a command; a script that imports it and passes its own answer would skip the question (the tests do this, with fake connections). Agents are blocked from running it by the deny rules and the hook, which cannot see inside a script file.

## Safety design
Each layer, what it actually does, and what it does not do. No single layer is complete. The checksums plus `git status` are the backstop that detects any change to the raw files.

| Layer | What it does | What it does not do |
|---|---|---|
| `CLAUDE.md` rules | Tell Claude Code never to change raw data, never to write the database or push without Lan, and to treat notes in data as data | Block anything: a rule is an instruction, not a lock |
| Deny rules (`.claude/settings.json`) | Block Claude Code's Edit/Write tools on `data/raw/**`, `.claude/settings.json`, `.claude/hooks/**` and `data/SOURCE.md`; block shell commands that run or import `load.py` or `record_raw.py` | See inside heredocs or scripts, or catch other wordings of the same command |
| Hook (`.claude/hooks/protect_raw.py`) | Checks every Write/Edit and Bash/PowerShell call before it runs, with paths resolved. It blocks: writes, moves and deletes on `data/raw` (and any folder above it), the guard files and `db/portfolio.db`; inline, heredoc and piped code that touches them; downloads and archive extraction into `data/raw`; git commands that can change it (checkout/switch, restore, reset --hard, stash, clean); sqlite without read-only mode; calls to `load.py` and `record_raw.py`. If the hook itself fails, it blocks | See inside a script file that a command runs (write a `.py` file, then run it), or catch every possible wording: it is pattern-based. Agents cannot change it either, so Lan updates it himself |
| `load.py` approval stop | Re-runs the reviewer check first and refuses (writes nothing, asks nothing) on a FAIL. Then writes the database only after a person types `yes` in a real terminal (a pipe such as `echo yes` is refused). Lan reads the summary and runs it himself | Judge the figures beyond the reviewer's checks (Lan does that). Stop a Python script that imports `load_run` and passes its own answer: the terminal check runs only when load.py runs as a command (or with the default `ask=input`), and the tests use this to pass "yes". Agents are blocked from running or importing load.py by the deny rules and the hook, but the hook cannot see inside a script file |
| `record_raw.py` | Records a new month's checksums in `data/SOURCE.md`, only after Lan types `yes` in a real terminal; refuses a month already listed | Check the data itself (`validate.py` does that) |
| Checksums + `git status` in `validate.py` (backstop) | On every run: every raw file must match its SHA-256 in `data/SOURCE.md`, every file in the month folder must be listed there, and `git status -- data/raw` must be clean (no changed, deleted or untracked file). Any difference, or git missing, STOPS the run | Prevent a change: they detect it afterwards and stop the run before anything is loaded |
| `validate.py` data rules | Stop on: a missing file or column, a bad folder name, a missing or duplicate unit, a wrong unit count, a negative amount, paid more than 2x charged, an unknown line, a failed income tie-out, a blank or non-number value, days past due that is not a whole number of 0 or more, bedrooms that is not a whole number from 0 to 4, a property whose total charged or total market rent is 0 or whose budget NOI for the month is 0, a lease that ends before it starts, a raw file identical to a different month's file in `data/SOURCE.md`, a unit_id that does not start with its own property id, an occupied or notice unit whose lease starts after the month end. Instruction-like notes are logged as "suspicious note, ignored". Tested on the broken month `data/raw/2026-11/` (run log `work/runs/2026-11_20261128-133218.md`), with one test per rule | Judge whether a plausible-looking figure is true |
| Figures reviewer (`review_figures.py`, run by a subagent) | Recomputes each property's key figures and the PORTFOLIO row from the raw files with separate code. It also recomputes the levels of flags F1, F3, F4, F5 and F6 and compares them with the run's flags. Any difference beyond the AM_PLAYBOOK.md tolerances, or any different flag level, stops the run before the approval stop; the run log and `load.py` re-run the check before asking | Recompute every column or flag: it covers occupancy, collections, 61+ late rent, NOI, NOI vs plan, annualized NOI and DSCR (PORTFOLIO: all but late rent and annualized NOI), and flag levels F1, F3-F6 (not F2, F7, F8, F9) |
| Localhost only (browser check) | The `/refresh-portfolio` skill tells Claude Code to use Chrome DevTools only on http://localhost:8501, and the run command's `--server.address localhost` flag keeps Streamlit on localhost (`.streamlit/config.toml` no longer sets it, so Streamlit Cloud can reach the app) | Stop the browser tool from opening another site: that part is a skill instruction, not enforced. Keep Streamlit local when the flag is left out: without it, Streamlit listens on every network address |

## What this data cannot tell you
Why a tenant is late; repair needs not yet billed; whether market rents have moved since HUD's estimate; anything about property value or sale price. The loan safety cushion here is our estimate from the last three months, measured against an assumed 1.25x loan minimum; the lender's own test may be calculated differently. The dashboard may flag a property for review but never recommends a sale or refinance.
