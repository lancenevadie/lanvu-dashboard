# HANDOFF.md: Continuing this project with Codex or Gemini

Use this when Claude Code or Claude chat runs out of usage. Owner: Lan Vu. Deadline: Wed Dec 2, 2026.
Primary backup: **Codex** (installed and signed in 2026-11-27). Gemini CLI is optional and not set up yet.
Codex reads AGENTS.md and Gemini CLI reads GEMINI.md automatically; both point here.

## 1. When to switch
| Situation | Do this |
|---|---|
| Claude Code conversation is long, slow or forgetful | Not a usage problem. Close it and start a fresh Claude Code session in this folder. |
| Claude Code says the usage limit is reached | Check when it resets. If it resets within a few hours, do a [LAN] task meanwhile (Excel hand check, decisions.md, slides). Otherwise switch using the table below. |
| Claude chat (the reviewer) is out of usage | Use Codex in review mode for the "check" and the Stage Review Pack (section 6). |

## 2. Which tool does which step
| Step | Best backup | Why |
|---|---|---|
| 2 Generator, 4 Pipeline scripts, 5 Dashboard | **Codex** | Plain Python and Streamlit; Codex edits files and runs commands in this folder. |
| 3 Hand check, decisions.md, synthesis | **Lan** (no AI writing for graded writing) | Lan's own work. |
| Reviews, fact checks, report drafting, slide outline | **Codex** in review mode (Gemini later if set up) | A second tool checking the work, recomputing numbers itself. |
| 6 /refresh-portfolio skill, 7 reviewer subagent and hook, 8 broken-file test, 9 Chrome DevTools MCP, the live demo run | **Wait for Claude Code** | Graded on Claude Code features (skills, subagents, MCP). Backups may prepare the Python those steps call, but must NOT write or rewrite anything in .claude/. |
| 10 Proof runs, 11 Cloud bonus | Claude Code first; Codex can fix Python/Streamlit errors | Runs must go through /refresh-portfolio. |

## 3. Start prompt (paste as the first message)

### Codex (run `codex` inside C:\Users\vubal\Projects\portfolio-pulse)
```
You are continuing Lan's ITOM 4336 class project because Claude Code is out of usage.
Read in order: AGENTS.md, HANDOFF.md, CLAUDE.md, AM_PLAYBOOK.md, decisions.md, PROGRESS.md.
Do only the step marked NEXT in PROGRESS.md, and only its automatic (non-[LAN]) items.
Follow every rule in CLAUDE.md. Before writing any file, tell me the plan and the file list and wait for my yes.
When done: run the step's check script, show me the output and git diff --stat, update PROGRESS.md as HANDOFF.md section 5 says, and stop. Do not commit; I commit.
```

### Gemini CLI (run `gemini` inside the same folder)
```
You are a reviewer for Lan's ITOM 4336 class project because Claude is out of usage.
Read in order: GEMINI.md, HANDOFF.md, CLAUDE.md, AM_PLAYBOOK.md, decisions.md, PROGRESS.md.
Task: <the step or file to review>. Recompute the key numbers yourself from the files (do not trust the scripts' printed output), check them against AM_PLAYBOOK.md, and return a findings table: Item | Finding | Severity | Suggested fix | Evidence (file and line).
Do not edit any file unless I say so.
```

## 4. Rules every backup tool follows (same as CLAUDE.md)
1. AM_PLAYBOOK.md is the only source for formulas, flag rules, file layouts and labels. If something is missing, stop and ask Lan.
2. Never edit, move or delete anything in data/raw/. Never edit decisions.md (Lan's words only).
3. Python: `.venv\Scripts\python.exe` only. Never plain `python` (Anaconda).
4. Scripts compute every figure. Never type a number into the dashboard or a report by hand.
5. Stop at every [LAN] item. Never approve, commit, push, send email or write to a database on Lan's behalf.
6. No secrets: the DB password lives only in .env and .streamlit/secrets.toml, which Lan fills in himself. Never print or copy them.
7. Do not create or change files in .claude/ (skills, agents, settings, hooks). Those are built in Claude Code.
8. Course PDFs never go in the repo. No real people's data, no employer data, no CoStar.
9. One step, one check, one commit. Small, reviewable changes.

## 5. Handing back to Claude
- In PROGRESS.md: tick only the finished items, add one Change log line that starts with the tool's name, e.g. "2026-11-28 (Codex): Step 4 scripts written; check passed."
- Add any problem to the troubleshooting log, and any mistake the tool made and Lan caught to the "Agent mistakes caught" table.
- Lan commits with a message that names the tool, e.g. `Step 4: pipeline scripts (Codex)`.
- Save the conversation if the tool can export it to work/transcripts/step-N-<tool>.txt; otherwise paste the final summary there.
- When Claude is back: start a fresh Claude Code session; it reads PROGRESS.md and continues. In Claude chat, say "check" so the backup's work gets an independent review.

## 6. If Claude chat (the reviewer) is out
At the end of each step, start a fresh Codex session and say "Review only: do not edit any file", then give it the Stage Review Pack task:
```
Build a Stage Review Pack for the step just finished: 1) files created or changed and the commit, 2) the actual outputs (tables, numbers), 3) how to verify each key number (formula, source), 4) graded items covered (PROGRESS.md "Graded items key"), 5) decisions and corrections, 6) a challenge prompt for another LLM, 7) open issues. Recompute the key numbers yourself.
```
