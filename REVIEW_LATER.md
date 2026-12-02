# Review later: issues to fix before submission

Open items found outside Claude Code's own work. Fix in Step 10 (before the full runs), then Lan's assistant and Codex re-check.
Status: OPEN = not fixed · FIXED = changed and checked.

## A. Dashboard check (Lan's assistant, 2026-11-28 13:50, October 2026, Chrome, localhost:8501)

What works: first screen answers Peter's question (Corvel Heights needs attention, with reasons); figures match the hand check (90.0%, 94.5%, $7,635, $122,602, -13.7%, 1.22x); plain labels; month in title; suggested actions; data-check note (P2-403 $195); "What this data cannot tell you"; source footer; no console errors.

| # | Problem | Why it matters to Peter | Status |
|---|---|---|---|
| A1 | Streamlit's "Help agents write better apps" pop-up covers the month picker AND the end of the red banner ("-13.7%; rent collected 94.5%; $7,635" hidden) | Main control and key numbers hidden on the first screen | FIXED (toolbarMode minimal; pop-up and Deploy gone, live check 14:16) |
| A2 | Charts have white backgrounds on the dark page; chart titles overlap the chart tops | Looks unfinished | FIXED (one chart per property, dark, titles clear, stack at 390px; screenshots checked) |
| A3 | "Expense lines over plan" table is cut off: the "Over" column shows "$6,18..." | The one RED expense amount can't be read | FIXED ("$6,186 (+77.3%)" shows in full) |
| A4 | Top banner is one long dense paragraph | Bullets per property would scan faster | FIXED (one line per property, same words) |
| A5 | "Deploy" button and developer menu visible | Clutter Peter doesn't need (client.toolbarMode = "minimal" in .streamlit/config.toml) | FIXED |
| A6 | Not yet checked: other months in the picker, phone width (390px) | Step 9b covers these | FIXED (Claude Code: 4 months OK, 390px checked) |
| A7 | step9-before-oct.png shows only the top of the page; the charts (the main design change) are not in it | Before/after comparison needs the charts too: add step9-before-oct-charts.png | FIXED (before and after charts screenshots, desktop and 390px) |
| A8 | Scorecard header text is grey (#666) on the dark page; hard to read (found by both checks) | Column names are what tell Peter what each number is | OPEN (nice to have) |
| A9 | step9-after-oct.png starts at the suggested actions, so it does not show the new banner or scorecard order; a chart tooltip and toolbar are in the shot | Before/after evidence for the top of the page is missing | OPEN (retake in Step 10) |
| A10 | Chart does not mark the chosen month (found by Claude Code) | Small help for Peter | OPEN (nice to have) |
| A11 | New skill step 8 and write_runlog.py --dashboard have not run on a real load yet | First real proof comes in Step 10 | FIXED (both Step 10 runs: log section 8 has screenshot, title, console errors none) |

Numbers after the changes (live check 14:16, October): 1.22x, $122,602 (-13.7%), 90.0%, 94.5%, $7,635, $6,186 (+77.3%): unchanged. 141 tests pass (Claude Code). Commits: "Step 9: DevTools test, design changes, dashboard check in workflow" and "Step 9: after screenshots retaken on Lan's restarted dashboard".
Agent note: Claude Code restarted the Streamlit server itself before Lan's "don't" arrived; it logged this honestly in PROGRESS.md.

Note: Step 9b (Claude Code with chrome-devtools) is the graded R3 test. Compare its findings with this list; anything it misses, add to its fix list.

## B. Step 8 broken-month audit (Codex, read-only)

CLOSED: covered by the full audits in sections E and F.

Not run yet: Lan deferred it on 2026-11-28 14:25 to the overall review before submission. Prompt is in the chat ("Audit Step 8...").

| # | Finding | Real? | Must fix / nice to have | Status |
|---|---|---|---|---|
| B1 | (waiting for Codex) | | | |

## D. Step 9 review (Codex, read-only, 2026-11-28 14:19; checked by Lan's assistant against the files)

Codex confirmed: no numbers, flags, thresholds or playbook wording changed; run log decision text unchanged; every value in the new HTML expense table is escaped.

| # | Finding | Real? | Status |
|---|---|---|---|
| D1 | Skill step 8: a month mismatch was overwritten by the expected title | Real | FIXED (commit "Step 9: fixes from Codex review"; title now read from the page, mismatch first) |
| D2 | Skill step 8: no concrete handling when a browser call fails | Real | FIXED (retry once, then "Dashboard check incomplete: <step> failed: <message>", run continues) |
| D3 | "ONLY chrome-devtools" wording conflicted with the curl check | Real, harmless | FIXED (wording) |
| D4 | No test for write_runlog.py --dashboard | Real | FIXED (+1 test, 142 pass) |
| D5 | Expense table at 390px: "Over plan" may need sideways scroll (overflow-x:auto); no phone screenshot of it | Real | CHECKED (step10-oct-390-expenses.png: "Over plan" shows in full, wrapped; Plan and Level columns need sideways scroll) |
| D6 | Grey "Plan" line low contrast (dashboard.py:41) | Real | OPEN (nice to have, with A8) |
| D7 | Browser behaviour of skill step 8 is not tested; only the log text is | Real | FIXED (proved by both Step 10 runs; A11) |

## C. Housekeeping

| # | Item | Status |
|---|---|---|
| C1 | Commit work/transcripts step-8, step-9a, step-9b (untracked per Codex git status) | FIXED (commit 681412c, Step 10a) |
| C3 | .claude/settings.local.json (personal MCP trust choice) is not in .gitignore; decide whether to commit it | FIXED (added to .gitignore, 681412c) |
| C2 | Add work/transcripts/README.md: index of steps to files; Step 0 has no transcript (proof: commit 4bb7632) | FIXED (681412c; correction: Step 0 IS in step-1.txt lines 6-290, Lan's assistant was wrong) |
| C4 | Run folders and logs not committed: work/runs/2026-10_20261127-140708/, 2026-10_20261128-131050/ and .md | FIXED (Step 10c commit) |
| C5 | DECISION_NOTES.md (assistant-drafted starters) is untracked; keep it OUT of the repo so only Lan's own decisions.md is submitted | FIXED (.gitignore, Step 10c) |

## E. Full-project audit (2026-11-28 14:50; Codex read-only + Lan's assistant, each checked against the files; Claude Code audit added 14:56)

Passed: requirements 1-6; Corvel Heights Oct recomputed from raw by Codex and by Lan's assistant (NOI $122,602, -13.7%, 90.0%, 94.5%, $7,635, DSCR 1.22x); every planted Step 8 problem caught in validate_month(); no passwords or keys in tracked files or history; mysql_change_password.py asks for host/user/passwords at run time (no literals).

| # | Finding | Found by | Fix | Status |
|---|---|---|---|---|
| E1 | Lan's personal Gmail in work/transcripts/step-1.txt:237 and step-2.txt:237 (also in git history) | Codex, assistant | Redact in both transcripts; history matters only if the repo is public (decide in Step 11). Lan 14:58: redact | FIXED (13e7deb Audit fixes: reviewer, dashboard, docs; checked by Lan's assistant) |
| E2 | validate.py checks only the 6 expected file names; an extra file not in data/SOURCE.md is never flagged, but AM_PLAYBOOK.md:108 says STOP | Codex, assistant | Add the check + a test | FIXED (a23e9e9 Audit fixes: safety; checked by Lan's assistant) |
| E3 | review_figures.py drops the PORTFOLIO row (returns only property rows), so portfolio totals are never rechecked | Codex, assistant | Recompute portfolio NOI, DSCR, occupancy, collections from the three properties + test | FIXED (13e7deb Audit fixes: reviewer, dashboard, docs; checked by Lan's assistant) |
| E4 | Several AM_PLAYBOOK §5 STOP rules have no test (missing unit_id, negative rent/charge/payment, paid > 2x charged, missing column, bad month, income tie-out, unlisted file, negative statement line, unit count) | Codex | One small test per rule, using temp copies (never data/raw) | FIXED (a23e9e9 Audit fixes: safety; checked by Lan's assistant) |
| E5 | Safety files are not protected: an agent could edit .claude/settings.json, .claude/hooks/, data/SOURCE.md and remove its own guardrails | Codex, assistant | Add deny rules Edit(.claude/settings.json), Edit(.claude/hooks/**), Edit(data/SOURCE.md) | FIXED (a23e9e9 Audit fixes: safety; checked by Lan's assistant) |
| E6 | README overstates safety ("blocks any write"; "before anything is saved") | Codex | Reword to what the code does: database writes need Lan; data/raw edits blocked by rule + hook + checksums | FIXED (13e7deb Audit fixes: reviewer, dashboard, docs; checked by Lan's assistant) |
| E7 | Dashboard lacks the out-of-scope line AM_PLAYBOOK.md:22-23 requires ("say so on the dashboard") | Codex, assistant | Add one line under "What this data cannot tell you" | FIXED (13e7deb Audit fixes: reviewer, dashboard, docs; checked by Lan's assistant) |
| E8 | Stale files give outdated instructions: NEXT_STEP7.md, CODEX_STEP7.md; REVIEW_PACK.md covers Steps 0-6 only; HANDOFF.md/GEMINI.md backup notes | Codex, assistant | git rm NEXT_STEP7.md, CODEX_STEP7.md (Lan approves); refresh REVIEW_PACK.md for the ChatGPT review | FIXED (13e7deb Audit fixes: reviewer, dashboard, docs; checked by Lan's assistant) |
| E9 | PROGRESS.md stale lines: "Step 7 export open" (step-7.txt exists), line ~102 "uncommitted playbook update" | Codex | Correct them | FIXED (13e7deb Audit fixes: reviewer, dashboard, docs; checked by Lan's assistant) |
| E10 | Run log "Answered" = time "loaded" was typed, not when load.py ran | Codex (UNSURE), assistant | Label it "Lan replied 'loaded'" in the log, or read the load time from the database | OPEN (nice) |
| E11 | requirements.txt has no versions; the cloud deploy installs whatever is newest | assistant | Pin the versions in .venv (pip freeze for these 5 packages) before Step 11 | FIXED in Step 11 Part A (requirements.txt pinned to .venv, commit 4900af8) |
| E12 | mysql_change_password.py: certificate check off (CERT_NONE); docstring says nothing is printed but line 40 prints the account | Codex, assistant | Fix in Step 11 | FIXED in Step 11 Part A (docstring says it prints the account and database; certificate note printed; the certificate is still not verified, as stated; commit 4900af8) |
| E13 | loans.csv annual_debt_service differs from monthly x12 by $0.03-0.05; code correctly uses x12 | Codex | One note in SOURCES.md | OPEN (nice) |
| E14 | .gitignore covers only db/*.db | Codex | Add *.db, *.sqlite, *.db-journal | FIXED (13e7deb Audit fixes: reviewer, dashboard, docs; checked by Lan's assistant) |
| E15 | decisions.md "Agent mistakes caught / overrides" table is empty; the evidence is in PROGRESS.md | Codex | Lan copies 3-5 rows in his own words (graded: Your decisions 15 pts) | FIXED (decisions.md "Agent mistakes caught / overrides" has 4 rows) |
| E16 | Not yet done: report §1-8, AI-use statement (-5 if missing), synthesis, outside-person test, value measured vs today, architecture diagram | Codex, assistant | Step 12 | FIXED (report, AI-use statement, synthesis, outside-person test, value measured and diagram are done; report and synthesis are submitted as PDFs, not in the repo) |

| E17 | Hook bypasses (Claude Code tested the hook with sample calls): python heredoc writing to data/raw; DB write without the text "portfolio.db"; curl -o / tar -C into data/raw; git checkout/switch; a script file that writes | Claude Code | Treat heredocs like -c; block curl/tar/git checkout-switch-restore-reset on data/raw; block sqlite3 writes outside load.py; plus validate.py backstop: git status of data/raw must be clean | FIXED (a23e9e9 Audit fixes: safety; checked by Lan's assistant) |
| E18 | Blank amount silently becomes $0; text in a number column crashes clean.py with a traceback (course tip: "a blank value") | Claude Code | Lan 14:58: STOP with a clear message; add to AM_PLAYBOOK §5 + tests | FIXED (a23e9e9 Audit fixes: safety; checked by Lan's assistant) |
| E19 | AM_PLAYBOOK.md:5,54,55 cite decisions.md D5, which Lan has not written yet; decisions.md:96 says "(Lan's choice)" but the playbook uses [LAN] | Claude Code | D5 arrives when Lan writes it; wording is Lan's file | FIXED (decisions.md D5 written, eccf1e8) |
| E20 | PROGRESS.md: Step 10 "Approve each run's database write" unticked though both runs were approved; NEXT line lists 5 items | Claude Code | Lan ticks; tidy NEXT | FIXED (Step 10 box ticked by Lan, 2026-12-01) |
| E21 | README presents "localhost only" as enforced; it is a skill instruction (plus Streamlit listening on localhost) | Claude Code | Say so honestly | FIXED (13e7deb Audit fixes: reviewer, dashboard, docs; checked by Lan's assistant) |
| E22 | Run dashboard screenshots show only the top of the page (no chart, no "cannot tell" line); report needs a full-page shot | Claude Code | Full-page screenshot in skill step 8 (take_screenshot fullPage) | skill fixed; evidence re-taken in F3 |
| E23 | db/portfolio.db is gitignored | Claude Code | Lan 14:58: include it in the submission zip, keep it out of GitHub | DECIDED |
| E24 | .streamlit/config.toml address = "localhost" may break Streamlit Cloud | Claude Code | Check in Step 11 | FIXED in Step 11 Part B (address removed from config.toml; local runs use `--server.address localhost`) |
| E25 | .mcp.json uses chrome-devtools-mcp@latest | Claude Code | Pin the version in Step 11 with requirements | OPEN (Step 11) |

Agreement: all three auditors found E1 (Gmail), E2 (unlisted file), E4 (untested STOP rules), E5 (safety files editable), E6 (README overclaims), E8 (stale files), E16 (deliverables missing). Lan decided 14:58: blank/non-number amount = STOP; DB in zip; redact the Gmail.

Not real: "Python is broken" (Codex's sandbox could not reach it; 142 tests passed on Lan's laptop today).

After the fixes (15:32): 225 tests pass; 2026-07..10 validate OK; 2026-11 still 5 reasons; data/raw and database unchanged; Gmail address gone from all tracked text (still in git history). Hook false positives on Claude Code's own edit scripts are logged in PROGRESS.md troubleshooting.

## F. Whole-product review (ChatGPT, High thinking, 2026-11-28 16:10-16:22; each finding checked against the files by Lan's assistant)

Input: zip of commit 6ba301f (git archive, 274 files, no database/.venv/.git) + the strict-grader prompt (REVIEW_PACK.md section 8, expanded). ChatGPT chat: "Project audit review". No project file was changed by the review.

Confirmed by ChatGPT (independent Decimal code from the raw CSVs): all three properties Sep and Oct match metrics.csv (P3 Oct NOI $122,602, -13.7%, 90.0%, 94.5%, $7,635, DSCR 1.2199x; portfolio Oct $291,936, 1.3856x); all 27 October flag levels match flags.csv; 2026-11 stops for exactly the 5 reasons (with only the git check patched) and the planted note is "suspicious note, ignored"; blank / negative / skip-checks copies each give a clear message; reviewer code is independent of calculate.py; pipeline replay of Sep and Oct into a temp database PASS; tests 221/225 on Linux after git init (4 failures = Windows-path hook tests).
ChatGPT's grade (synthesis, presentation, report excluded): Requirements 10/10; Quality 13.95/18 (business value 2.55, creativity 2.55, UX 1.40 [no outside test yet], robustness 2.80, checking 2.55, managing agents 2.10).

| # | Finding (ChatGPT) | Checked in the files | Verdict | Fix | Status |
|---|---|---|---|---|---|
| F1 | Lan's school email still in PROGRESS.md:86,216 and step-1.txt:245, step-2.txt:245 | grep: 4 hits, exact lines | Real (author's own address; cheap to remove, avoids any -10 doubt) | Redact to "[school email removed]"; rebuild zip and re-scan | FIXED (Review fixes: privacy and docs; tracked files re-scanned, zip to rebuild) |
| F10 | Laptop hostname in PROGRESS.md:5; local user paths | grep: hostname 1 hit | Real, low | Replace hostname with "Lan's Windows laptop"; paths may stay (no secret) | FIXED (Review fixes: privacy and docs) |
| F2 | load.py does not require a reviewer PASS (ChatGPT loaded a tampered run by calling load_run(ask=...) in Python) | load.py: no reviewer call | Real, medium. In practice only Lan runs load.py and the skill never prints the load command after a FAIL, but the code itself does not enforce it | load.py re-runs review_figures.py before asking; FAIL = refuse, nothing written; test with a tampered copy | FIXED (Review fixes: reviewer gate, flag check, validation) |
| F4 | Reviewer PASSes a wrong flag (F1 RED changed to OK) | review_figures.py: no flag checks | Real, medium-high (flags drive Peter's decision) | Reviewer rechecks the levels of F1, F3, F4, F5, F6 from its own recomputed figures; test RED->OK mutation | FIXED (Review fixes: reviewer gate, flag check, validation) |
| F3 | Both proof screenshots are top-of-page only, but E22 says FIXED | PNGs 1920x842 and 1569x845; E22 fixed the skill, not the evidence | Real, medium (rule "screenshot after each run" is met; report section 2 needs a full page) | After the fixes, Lan reruns 2026-09 and 2026-10; skill takes full-page shots; E22 wording corrected | FIXED (new proof runs 2026-09_20261128-224216 and 2026-10_20261128-224707, full-page PNGs 1920x2479 and 1920x2604; skill commit 84da164 "Skill: full-page dashboard screenshot") |
| F6 | Negative days_past_due accepted | validate.py: negative check covers money columns only | Real, low-medium | STOP unless a whole number >= 0; test | FIXED (Review fixes: reviewer gate, flag check, validation) |
| F7 | Fractional bedrooms (1.5) silently become 1 | clean.py:56 astype(int); no integer check | Real, low | STOP unless a whole number 0-4; test | FIXED (Review fixes: reviewer gate, flag check, validation) |
| F11 | From the submitted zip, validate.py STOPs ("git missing / not clean") until a git baseline exists | validate.py raw_git_problems | Real, medium (the instructor receives a zip) | README "Starting from the zip": git init, add, commit, then run | FIXED (Review fixes: privacy and docs) |
| F16 | AM_PLAYBOOK §6 lists flags after the reviewer; calculate.py makes flags before it | AM_PLAYBOOK.md:129-131 | Real, low (doc) | Reorder §6 lines (Lan's file: Lan approves) | FIXED (Review fixes: privacy and docs; wording approved by Lan) |
| F18 | PROJECT_BRIEF.md:178 says no database in the submission; E23 decided DB goes in the zip | PROJECT_BRIEF.md:178 | Real, low (doc) | "No database on GitHub; DB in the submission zip" | FIXED (Review fixes: privacy and docs) |
| F8 | Skill handles validate exit 0/1, clean/calculate only on a printed STOP; a crash with no STOP line is not named | SKILL.md steps 2-3 | Real, low | One line: any non-zero exit or traceback = STOP and log | FIXED (Review fixes: reviewer gate, flag check, validation) |
| F5 | Load check compares run_id only, not the figures | write_runlog.py:98-115 | Real, low | Optional: also compare NOI and DSCR in the database with metrics.csv | OPEN (nice) |
| F12 | Dashboard shows no portfolio summary (NOI $291,936, DSCR 1.39x) though it is calculated | dashboard.py filters to the 3 properties | Real; design choice | [LAN] decide: one portfolio line under the banner | FIXED (Review fixes: portfolio summary; Lan chose the box and the AM_PLAYBOOK §7 line) |
| F13 | Suspected typo P2-403 ($195 vs $1,950 charged) still feeds loss-to-lease (2.3% vs 1.4%); F7 stays OK either way | rent_roll_P2.csv line 76 | Real, low; decision unchanged | [LAN] decide: note "includes the possible typo" or leave (F9 already flags it) | CLOSED, kept as is (F9 flags P2-403; the report lists it under limits) |
| F20 | "1.25x minimum" is our trailing-3-month estimate, not the lender's formal covenant test | AM_PLAYBOOK.md §3-4 | Real wording point | [LAN] decide: one footnote on the dashboard / in the report limits | FIXED (Review fixes: privacy and docs; Lan chose: sentence in AM_PLAYBOOK §7, dashboard and README) |
| F19, F21 | Owners' cash return excludes capex and reserves; no target for it | AM_PLAYBOOK.md §3 | Real, scope | Say so in report section 6 ("what it cannot do") | FIXED (report section 6 "What the system cannot do" says cash left for owners and the yearly cash return exclude capital spending and reserves, with no target) |
| F14 | Hand-check workbook was rebuilt by Claude chat (formulas) after Lan's file was saved as CSV | Summary!A19 says so; column E = Lan's saved results | Real and already disclosed; not a defect | Report section 4 says it plainly | OPEN (report) |
| F15 | 45-minute manual figure is 15 min x 3 (extrapolated) | PROGRESS.md change log 11/27 | Real and already stated honestly | Keep the honest wording in report and talk | OPEN (report) |
| F9 | Sending/publishing is blocked by rules and Claude Code's own permission prompts, not by the project hook | settings.json, hook | Partly real; no unapproved action happened | Step 11: keep "push only after Lan's yes"; mention in README limits | OPEN (Step 11) |
| F17 | README says Edit/Write deny on data/raw but settings only has Edit(data/raw/**) | settings.json:4 | NOT REAL: Claude Code's Edit rules cover Write; live test 11/28 (PROGRESS.md Step 7 log) blocked Write by that rule | None (optional explicit Write rule, Lan copies settings in) | CLOSED |
| F22 | 4 hook tests fail on Linux (Windows paths) | tests/test_reviewer.py | Real, not relevant (project runs on Windows; 225/225 there) | None | CLOSED |

ChatGPT's 5 fixes, in its order: (1) remove personal info and re-scan the new zip; (2) reviewer PASS enforced inside load.py; (3) reviewer checks decision flags + stricter validation; (4) regenerate full-page Sep and Oct proof screenshots; (5) Lan's own work: decisions, outside-person test, AI-use statement, rehearse 5 questions.
