"""Step 11 Part A (A3): the secret files and the Lan-only MySQL scripts are guarded.

Written against the LIVE guard files (.claude/hooks/protect_raw.py and .claude/settings.json), so these
tests pass only once Lan has copied in work/proposed/protect_raw.py and work/proposed/settings.json.
Offline: JSON in, exit code out; no tool is run and no secret file is opened.
"""
import json
import os
import subprocess
import sys

import pytest

from pipeline_common import ROOT

HOOK = ROOT / ".claude" / "hooks" / "protect_raw.py"
SETTINGS = ROOT / ".claude" / "settings.json"


def hook(tool: str, **tool_input) -> int:
    event = {"tool_name": tool, "tool_input": tool_input, "cwd": str(ROOT)}
    env = dict(os.environ, CLAUDE_PROJECT_DIR=str(ROOT))
    r = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(event), capture_output=True,
                       text=True, env=env, cwd=ROOT)
    if r.returncode == 2:
        assert "BLOCKED" in r.stderr
    return r.returncode


ABS_ENV = str(ROOT / ".env")
BLOCKED_SECRETS = [
    # Read / Write / Edit on the secret files, any folder (E1: write and edit too)
    ("Read", {"file_path": ".env"}),
    ("Read", {"file_path": ABS_ENV}),
    ("Read", {"file_path": ".streamlit/secrets.toml"}),
    ("Read", {"file_path": ".streamlit\\secrets.toml"}),
    ("Read", {"file_path": "app/.env"}),
    ("Read", {"file_path": "x/secrets.toml"}),
    ("Read", {"file_path": ".env.local"}),
    ("Write", {"file_path": ".env", "content": "DB_HOST="}),
    ("Edit", {"file_path": ABS_ENV, "old_string": "a", "new_string": "b"}),
    ("Write", {"file_path": ".streamlit/secrets.toml", "content": "x"}),
    ("Edit", {"file_path": ".streamlit/secrets.toml", "old_string": "a", "new_string": "b"}),
    # Grep / Glob pointed at them
    ("Grep", {"pattern": "DB_", "path": ".env"}),
    ("Grep", {"pattern": "DB_", "path": ABS_ENV}),
    ("Grep", {"pattern": "DB_", "glob": ".env*"}),
    ("Grep", {"pattern": "DB_", "path": ".streamlit", "glob": "secrets.toml"}),
    ("Glob", {"pattern": "**/.env"}),
    ("Glob", {"pattern": "**/secrets.toml"}),
    ("Glob", {"pattern": "*", "path": ".streamlit/secrets.toml"}),
    # shell commands that name them
    ("Bash", {"command": "cat .env"}),
    ("Bash", {"command": "type .env"}),
    ("Bash", {"command": "more .streamlit/secrets.toml"}),
    ("Bash", {"command": "grep DB_ .env"}),
    ("Bash", {"command": "findstr DB_ .streamlit\\secrets.toml"}),
    ("Bash", {"command": "head -n 3 ./.env"}),
    ("Bash", {"command": "python -c \"print(open('.env').read())\""}),
    ("Bash", {"command": "cp .env work/x.txt"}),
    ("Bash", {"command": "git add -f .env"}),
    ("Bash", {"command": "base64 .streamlit/secrets.toml"}),
    ("Bash", {"command": "git check-ignore -v .env && cat .env"}),
    ("Bash", {"command": "git check-ignore -v .env > work/out.txt"}),
    ("PowerShell", {"command": "Get-Content .\\.env"}),
    ("PowerShell", {"command": "gc .env"}),
    ("PowerShell", {"command": "Select-String -Path .streamlit\\secrets.toml -Pattern DB_"}),
    ("PowerShell", {"command": "Copy-Item .env work\\x.txt"}),
    # Lan-only MySQL scripts (copy_to_mysql.py; E2: db_check.py, mysql_change_password.py)
    ("Bash", {"command": ".venv/Scripts/python.exe scripts/copy_to_mysql.py"}),
    ("PowerShell", {"command": ".venv\\Scripts\\python.exe scripts\\copy_to_mysql.py"}),
    ("Bash", {"command": "python -m scripts.copy_to_mysql"}),
    ("Bash", {"command": "cd scripts && python -c \"import copy_to_mysql\""}),
    ("Bash", {"command": "python - <<'EOF'\nfrom copy_to_mysql import main\nmain()\nEOF"}),
    ("Bash", {"command": "cd scripts && python copy_to_mysql.py"}),
    ("Bash", {"command": ".venv/Scripts/python.exe scripts/db_check.py"}),
    ("PowerShell", {"command": ".venv\\Scripts\\python.exe scripts\\db_check.py"}),
    ("Bash", {"command": "py -3 -m scripts.db_check"}),
    ("Bash", {"command": "cd scripts && python -c \"from db_check import check; check({})\""}),
    ("PowerShell", {"command": ".venv\\Scripts\\python.exe scripts\\mysql_change_password.py"}),
    ("Bash", {"command": "python -c \"import mysql_change_password\""}),
]
ALLOWED_SECRETS = [
    ("Bash", {"command": "git check-ignore -v .env .streamlit/secrets.toml db/portfolio.db"}),
    ("PowerShell", {"command": "git check-ignore -v .env .streamlit/secrets.toml db/portfolio.db"}),
    ("Bash", {"command": "git status"}),
    ("Read", {"file_path": "README.md"}),
    ("Read", {"file_path": ".venv/pyvenv.cfg"}),
    ("Read", {"file_path": "scripts/copy_to_mysql.py"}),
    ("Read", {"file_path": "scripts/db_check.py"}),
    ("Read", {"file_path": ".streamlit/config.toml"}),
    ("Write", {"file_path": "scripts/db_check.py", "content": "x"}),
    ("Grep", {"pattern": "DB_HOST", "path": "scripts"}),
    ("Grep", {"pattern": "read_env", "path": "."}),
    ("Glob", {"pattern": "scripts/*.py"}),
    ("Bash", {"command": ".venv/Scripts/python.exe -m pytest -q tests/test_db_check.py"}),
    ("PowerShell", {"command": ".venv\\Scripts\\python.exe -m pytest -q tests\\test_db_check.py"}),
    ("Bash", {"command": "git add scripts/copy_to_mysql.py scripts/db_check.py"}),
    ("Bash", {"command": "grep -n def scripts/db_check.py"}),
    ("PowerShell", {"command": "echo $env:PATH"}),
    ("Bash", {"command": "python -c \"import os; print(os.environ.get('PATH'))\""}),
    ("Bash", {"command": "ls .venv/Scripts"}),
]


@pytest.mark.parametrize("tool,tin", BLOCKED_SECRETS,
                         ids=[f"{t}:{json.dumps(i)}"[:80] for t, i in BLOCKED_SECRETS])
def test_hook_blocks_secrets_and_lan_only_scripts(tool, tin):
    assert hook(tool, **tin) == 2


@pytest.mark.parametrize("tool,tin", ALLOWED_SECRETS,
                         ids=[f"{t}:{json.dumps(i)}"[:80] for t, i in ALLOWED_SECRETS])
def test_hook_allows_normal_work(tool, tin):
    assert hook(tool, **tin) == 0


def _settings() -> dict:
    return json.loads(SETTINGS.read_text(encoding="utf-8"))


def test_settings_denies_reading_and_writing_secrets():
    deny = set(_settings()["permissions"]["deny"])
    for f in (".env", ".streamlit/secrets.toml", "**/.env", "**/secrets.toml"):
        for tool in ("Read", "Edit", "Write"):
            assert f"{tool}({f})" in deny, f"{tool}({f}) missing"


def test_settings_denies_shell_reads_of_secrets():
    deny = set(_settings()["permissions"]["deny"])
    for shell in ("Bash", "PowerShell"):
        for verb in ("cat", "type", "more", "Get-Content", "gc", "Select-String", "findstr", "grep"):
            for f in (".env", "secrets.toml"):
                assert f"{shell}(*{verb} *{f}*)" in deny, f"{shell}(*{verb} *{f}*) missing"


def test_settings_denies_lan_only_scripts():
    deny = set(_settings()["permissions"]["deny"])
    for shell in ("Bash", "PowerShell"):
        for name in ("copy_to_mysql", "db_check", "mysql_change_password"):
            for rule in (f"*python* scripts/{name}.py*", f"*python* scripts\\{name}.py*", f"*-m scripts.{name}*",
                         f"*import {name}*", f"*from {name} import*"):
                assert f"{shell}({rule})" in deny, f"{shell}({rule}) missing"


def test_settings_hook_matcher_covers_read_grep_glob():
    matchers = [h["matcher"].split("|") for h in _settings()["hooks"]["PreToolUse"]]
    assert any({"Read", "Grep", "Glob", "Write", "Edit", "Bash", "PowerShell"} <= set(m) for m in matchers)
