"""Step 7: PreToolUse hook. data/raw/ is read-only and db/portfolio.db is written only by load.py,
which Lan runs himself (CLAUDE.md "Data rules" and "Approvals").

Claude Code sends the tool call as JSON on stdin. This script exits 2 (block, reason on stderr) when:
  - Write / Edit / MultiEdit / NotebookEdit targets a file inside data/raw, or db/portfolio.db
  - a Bash / PowerShell command would change data/raw or the database. Paths are resolved first
    (./, .., ~, $VARS, Git Bash /c/..., and "cd X" earlier in the same command), so:
      * delete / move / git clean|checkout|restore|reset --hard|stash|rm|mv / find -delete on
        data/raw, anything inside it, OR ANY FOLDER ABOVE IT (data/, the project root, C:\\, a glob
        such as data/* or *) is blocked; the same for db/portfolio.db and db/
      * writes into data/raw or db/portfolio.db: > or >> redirects, tee, touch, sed -i, Set-Content,
        cp / Copy-Item destination, ...
  - the command mentions data/raw and uses a write verb, inline code (python -c, node -e,
    powershell -Command, [IO.File]::...), or a redirect/copy after a cd into data/raw
  - an interpreter runs or imports load.py or record_raw.py (python ... load.py, -m scripts.load,
    import load, load_run, record_raw; also inside a heredoc, which the settings.json deny rules
    do not see). Only Lan runs these two, in his own terminal.
  - Step 11 (Lan, 2026-11-29): an interpreter runs or imports copy_to_mysql.py, db_check.py or
    mysql_change_password.py (script path, -m, import/from ... import). Lan runs them himself, in
    plain PowerShell, never inside Claude Code. pytest on tests/test_db_check.py etc. stays allowed.
  - Step 11 (Lan, 2026-11-29): the secret files .env (any folder; also .env.<suffix>) and
    secrets.toml (any folder) hold the class database password. Agents never open them:
      * Read / Write / Edit / MultiEdit / NotebookEdit on such a file
      * Grep or Glob whose path, glob or pattern points at one (Grep's search text is not checked)
      * any Bash / PowerShell command that names one (cat, type, more, gc, Get-Content,
        Select-String, findstr, grep, inline code, cp, git add -f, ...). Only exception: every
        part of the command is `git check-ignore ...` (proves the files are ignored; prints no content)
  - the sqlite3 CLI without -readonly (any database file), or code that uses sqlite without
    "mode=ro" (whether or not it names portfolio.db, e.g. `from pipeline_common import DB`)
  - "code" means inline code (-c / -e / -Command), an interpreter fed by a heredoc (<<EOF, <<<),
    or a pipe into an interpreter reading stdin (... | python -); audit E17 F1, 2026-11-28
  - downloads and archives into data/raw: curl -o, wget -O/-P, tar -C/-f, unzip -d, 7z, robocopy,
    Expand-Archive, Invoke-WebRequest -OutFile (any argument, or the current folder, inside data/raw)
  - git checkout / switch to any ref or path (they can change data/raw; only "-b/-c <new branch>"
    is allowed), git stash other than list/show, reset --hard/--merge/--keep, restore, clean
  - inline code calls a delete/rename API on a quoted path that is protected or above it
  - anything goes wrong inside this hook (a crash never means "allow")
Reading (cat, ls, grep, sha256sum, Get-Content, sqlite3 -readonly, mode=ro) and copying OUT of
data/raw stay allowed. Exit 0 = allow (the normal permission rules still apply).
This hook is pattern-based: it cannot see inside a script file that a command runs (write a .py
file, then run it), and other wordings may slip past it. Backups if it fails: the deny rules in
.claude/settings.json, load.py refusing to write without an interactive terminal, and validate.py
on every run: the SHA-256 checksums in data/SOURCE.md plus `git status -- data/raw` must be clean.
A broad Grep over the whole project relies on ripgrep skipping git-ignored files (.env and
secrets.toml are in .gitignore); the Read(**/.env) and Read(**/secrets.toml) deny rules are the backup.
"""
import json
import os
import re
import sys
from pathlib import Path

PROJECT = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path(__file__).resolve().parents[2])


def _norm(p) -> str:
    return os.path.normcase(os.path.realpath(str(p)))


RAW = _norm(PROJECT / "data" / "raw")
DB = _norm(PROJECT / "db" / "portfolio.db")
# audit E5/E17 F6 (2026-11-28): the guards themselves are protected too, so an agent cannot remove them
PROTECTED = {RAW: "data/raw", DB: "db/portfolio.db",
             _norm(PROJECT / ".claude" / "settings.json"): ".claude/settings.json",
             _norm(PROJECT / ".claude" / "hooks"): ".claude/hooks",
             _norm(PROJECT / "data" / "SOURCE.md"): "data/SOURCE.md"}

FILE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}
SHELL_TOOLS = {"Bash", "PowerShell"}
SEARCH_TOOLS = {"Grep", "Glob"}

RAW_MENTION = re.compile(r"data[\\/]+raw", re.I)
DB_MENTION = re.compile(r"portfolio\.db", re.I)
WRITE_VERBS = re.compile(
    r"(?<![\w-])("
    r"rm|rmdir|del|erase|unlink|shred|mv|move|ren|rename|touch|truncate|tee|dd|chmod|chown|"
    r"remove-item|clear-content|move-item|rename-item|set-content|add-content|out-file|new-item|"
    r"sed\s+(-\w*\s+)*-i\w*|"
    r"curl|wget|tar|unzip|7z|7za|robocopy|rsync|expand-archive|invoke-webrequest|iwr|start-bitstransfer|"
    r"git\s+(checkout|switch|restore|clean|rm|mv|reset|stash)"
    r")(?![\w-])", re.I)
REDIRECT = re.compile(r"\d?>>?\s*(\"[^\"]*\"|'[^']*'|[^\s;|&]+)")
COPY = re.compile(r"(?<![\w-])(cp|copy|copy-item)(?![\w-])", re.I)
INLINE_CODE = re.compile(
    r"(?<![\w-])(python[\w.]*|py|node|perl|ruby|powershell|pwsh)(\.exe)?[\"']?\s+(-\S+\s+)*-(c|e|command)(?![\w-])"
    r"|\[(system\.)?io\.\w+\]::", re.I)
DELETE_API = re.compile(r"rmtree|os\.remove|\bunlink|rmdir|removedirs|\brename|\.replace\(|remove-item|\.delete\(",
                        re.I)
# an interpreter as a command word (python, python.exe, .venv/Scripts/python.exe, py -3), not "x.py"
INTERPRETER = re.compile(r"(?:^|[\s;&|(/\\\"'])(python[\w.]*|py)(\.exe)?(?=[\"']?(\s|$))", re.I)
# Step 11 (Lan, 2026-11-29): the scripts that touch the class MySQL database; Lan runs them himself.
# Matched as a script path, -m module, or import; "test_db_check.py" (pytest) does not match.
LAN_ONLY = r"(copy_to_mysql|db_check|mysql_change_password)"
LOAD_CALL = re.compile(r"load\.py|scripts\.load\b|\bimport\s+load\b|\bfrom\s+load\s+import|load_run|record_raw"
                       rf"|(?<!\w){LAN_ONLY}\.py\b"
                       rf"|-m\s+(scripts\.)?{LAN_ONLY}\b"
                       rf"|\bimport\s+(scripts\.)?{LAN_ONLY}\b"
                       rf"|\bfrom\s+(scripts\.)?{LAN_ONLY}\s+import\b"
                       rf"|\bfrom\s+scripts\s+import\s+{LAN_ONLY}\b",
                       re.I)
# audit E17 F1: code fed to an interpreter through a heredoc / here-string, or piped into one on stdin
CODE_INTERP = re.compile(r"(?:^|[\s;&|(/\\\"'])(python[\w.]*|py|node|perl|ruby|powershell|pwsh|bash|sh)(\.exe)?"
                         r"(?=[\"']?(\s|$))", re.I)
HEREDOC = re.compile(r"<<<|<<-?\s*[\"']?\w+")
PIPE_TO_INTERP = re.compile(r"\|\s*(?:[^\s|;&]*[\\/])?(python[\w.]*|py|node|perl|ruby|powershell|pwsh|bash|sh)"
                            r"(\.exe)?[\"']?(\s+-\S*)*\s*(-\s*)?($|[;&|)\n])", re.I)
SQLITE = re.compile(r"sqlite", re.I)
GUARD_MENTION = re.compile(r"data[\\/]+SOURCE\.md|\.claude[\\/]+(settings\.json|hooks)|protect_raw\.py", re.I)
# Step 11 (Lan, 2026-11-29): the secret files. ".env" as its own name (also .env.local, .env.bak), never
# ".venv", "os.environ", "$env:PATH" or "process.env.X"; "secrets.toml" anywhere.
SECRET_MENTION = re.compile(r"(?<![\w.$-])\.env(?![\w-])|secrets\.toml", re.I)
FETCH_ARCHIVE = {"curl", "wget", "tar", "unzip", "7z", "7za", "robocopy", "rsync", "expand-archive",
                 "invoke-webrequest", "iwr", "start-bitstransfer"}
CD_INTO_RAW = re.compile(r"(?<![\w-])(cd|pushd|chdir|set-location|sl)\s+[^;|&\n]*data[\\/]+raw", re.I)
NULL_TARGETS = {"/dev/null", "$null", "nul"}

CD_VERBS = {"cd", "pushd", "chdir", "set-location", "sl"}
DELETE_VERBS = {"rm", "rmdir", "rd", "del", "erase", "unlink", "shred", "mv", "move", "ren", "rename",
                "remove-item", "ri", "move-item", "mi", "rename-item", "rni", "clear-content", "clc"}
WRITE_ARG_VERBS = {"touch", "truncate", "tee", "chmod", "chown", "ln", "install", "set-content",
                   "add-content", "out-file", "new-item", "ni"}
COPY_VERBS = {"cp", "copy", "copy-item", "cpi", "xcopy", "rsync"}
WRAPPERS = {"sudo", "command", "builtin", "nohup", "time", "env", "&", "xargs"}


# ---------- paths ----------
def resolve(text: str, cwd: str):
    p = text.strip().strip("\"'")
    if not p:
        return None
    p = os.path.expandvars(os.path.expanduser(p))
    if re.match(r"^/[a-zA-Z](/|$)", p):  # Git Bash style /c/Users/...
        p = p[1] + ":" + (p[2:] or "/")
    if not os.path.isabs(p):
        p = os.path.join(cwd or str(PROJECT), p)
    return _norm(p)


def _inside(full: str, root: str) -> bool:
    return full == root or full.startswith(root.rstrip(os.sep) + os.sep)


def _above(full: str, root: str) -> bool:
    return root.startswith(full.rstrip(os.sep) + os.sep)


def is_secret_file(path: str) -> bool:
    """Step 11: a file named .env / .env.<suffix> or secrets.toml, in any folder."""
    name = os.path.basename(str(path).strip().strip("\"'").replace("\\", "/").rstrip("/")).lower()
    return name == ".env" or name.startswith(".env.") or name == "secrets.toml"


def hit(arg: str, cwd: str, destructive: bool) -> str:
    """Name of the protected path that `arg` would change, or ""."""
    if not arg or arg.startswith("-"):
        return ""
    text = arg.strip().strip("\"'")
    glob = re.search(r"[*?\[]", text)
    if glob:  # a glob can match anything under its fixed prefix
        base = text[:glob.start()]
        text = base if base.endswith(("/", "\\")) or not base else os.path.dirname(base) or "."
        if not base:
            text = "."
    full = resolve(text, cwd)
    if not full:
        return ""
    for root, name in PROTECTED.items():
        if _inside(full, root):
            return name
        if (destructive or glob) and _above(full, root):
            return f"{name} (via {arg}, a folder above it)"
    return ""


# ---------- shell parsing ----------
def split_segments(command: str) -> list:
    """Split on ; | & && || and newlines outside quotes. 2>&1-style fd copies are dropped first."""
    command = re.sub(r"\d*>&\d+", " ", command)
    out, cur, quote = [], [], None
    for ch in command:
        if quote:
            cur.append(ch)
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
            cur.append(ch)
        elif ch in ";|&\n":
            out.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    out.append("".join(cur))
    return [s.strip() for s in out if s.strip()]


def tokens(segment: str) -> list:
    """Whitespace split outside quotes; quotes removed; backslashes kept (Windows paths)."""
    out, cur, quote, started = [], [], None, False
    for ch in segment:
        if quote:
            if ch == quote:
                quote = None
            else:
                cur.append(ch)
        elif ch in "\"'":
            quote, started = ch, True
        elif ch.isspace():
            if cur or started:
                out.append("".join(cur))
            cur, started = [], False
        else:
            cur.append(ch)
    if cur or started:
        out.append("".join(cur))
    return out


def verb_of(tok: str) -> str:
    v = os.path.basename(tok.replace("\\", "/")).lower()
    return v[:-4] if v.endswith(".exe") else v


def only_check_ignore(command: str) -> bool:
    """True when every part of the command is `git check-ignore ...` (no redirect, no other command)."""
    if REDIRECT.search(command) or HEREDOC.search(command):
        return False
    segs = split_segments(command)
    for seg in segs:
        toks = tokens(seg)
        if len(toks) < 2 or verb_of(toks[0]) != "git" or toks[1].lower() != "check-ignore":
            return False
    return bool(segs)


def segment_reason(seg: str, cwd: str) -> tuple:
    """(reason, new cwd) for one command segment, with paths resolved against cwd."""
    for target in REDIRECT.findall(seg):
        name = hit(target, cwd, destructive=False)
        if name and target.strip("\"'").lower() not in NULL_TARGETS:
            return f"the command redirects output into {name}", cwd
    toks = [t for t in tokens(REDIRECT.sub(" ", seg))]
    while toks and (verb_of(toks[0]) in WRAPPERS or re.match(r"^\w+=", toks[0])):
        toks = toks[1:]
    if not toks:
        return "", cwd
    verb, args = verb_of(toks[0]), toks[1:]
    plain = [a for a in args if not a.startswith("-")]

    if verb in CD_VERBS:
        dest = next((a for a in plain if a.lower() != "/d"), None)
        new = resolve(dest, cwd) if dest else _norm(Path.home())
        return "", new or cwd
    if verb in DELETE_VERBS:
        for a in plain:
            name = hit(a, cwd, destructive=True)
            if name:
                return f"'{verb}' would delete or move {name}", cwd
    if verb in WRITE_ARG_VERBS or (verb == "sed" and any(re.match(r"-\w*i", a) for a in args)) or verb == "dd":
        for a in plain + [a[3:] for a in args if a.startswith("of=")]:
            name = hit(a, cwd, destructive=False)
            if name:
                return f"'{verb}' would write into {name}", cwd
    if verb in COPY_VERBS and plain:
        named = [args[i + 1] for i, a in enumerate(args[:-1]) if a.lower() == "-destination"]
        dest = named[-1] if named else plain[-1]
        name = hit(dest, cwd, destructive=False)
        if name:
            return f"'{verb}' would copy into {name}", cwd
    if verb in FETCH_ARCHIVE:  # E17 F3: any argument (or flag value) or the current folder inside a protected path
        cands = ["."]
        for a in args:
            cands.append(a.split("=", 1)[1] if a.startswith("-") and "=" in a else a)
            if re.match(r"^-[a-zA-Z]..", a) and not a.startswith("--"):
                cands.append(a[2:])
        for a in cands:
            name = hit(a, cwd, destructive=False) if a and not a.startswith("-") else ""
            if name:
                return f"'{verb}' would write into {name}", cwd
    if verb == "find" and ("-delete" in args or any(a in ("-exec", "-execdir") for a in args)):
        starts = []
        for a in args:
            if a.startswith("-"):
                break
            starts.append(a)
        for a in starts or ["."]:
            name = hit(a, cwd, destructive=True)
            if name:
                return f"'find' with -delete/-exec on {name}", cwd
    if verb == "git":
        rest, gcwd = list(args), cwd
        while rest and rest[0].startswith("-"):
            if rest[0] == "-C" and len(rest) > 1:
                gcwd = resolve(rest[1], cwd) or cwd
                rest = rest[2:]
            else:
                rest = rest[1:]
        sub, sargs = (rest[0].lower(), rest[1:]) if rest else ("", [])
        paths = [a for a in sargs if not a.startswith("-")]
        flags = [a for a in sargs if a.startswith("-")]
        targets = []
        if sub in ("checkout", "switch"):  # E17 F4: any ref or path can change data/raw
            new_branch = len(sargs) == 2 and sargs[0] in ("-b", "-c") and not sargs[1].startswith("-")
            if sargs and not new_branch:
                targets = ["."]
        elif sub in ("rm", "mv"):
            targets = paths
        elif sub == "clean" and not any(f in ("-n", "--dry-run") for f in flags):
            targets = paths or ["."]
        elif sub == "reset" and any(f in ("--hard", "--merge", "--keep") for f in flags):
            targets = ["."]
        elif sub == "stash" and (not paths or paths[0] not in ("list", "show")):
            targets = ["."]
        elif sub == "restore":
            targets = paths
        for a in targets:
            name = hit(a, gcwd, destructive=True)
            if name:
                return f"'git {sub}' would change {name}", cwd
    low = [a.lower() for a in args]
    if verb == "sqlite3" and "-readonly" not in low and not set(low) <= {"-version", "--version", "-help", "--help"}:
        return "the sqlite3 command opens a database for writing (only load.py, run by Lan, writes it)", cwd
    return "", cwd


def shell_reason(command: str, cwd: str) -> str:
    cwd = cwd or str(PROJECT)
    norm_cmd = os.path.normcase(command)
    raw_mentioned = RAW_MENTION.search(command) or RAW in norm_cmd
    code = (INLINE_CODE.search(command)
            or (CODE_INTERP.search(command) and HEREDOC.search(command))
            or PIPE_TO_INTERP.search(command))

    # 0. Step 11: the secret files are never named in a command, except by `git check-ignore`
    secret = SECRET_MENTION.search(command)
    if secret and not only_check_ignore(command):
        return (f"the command names {secret.group(0)} (a secret file with the database password; "
                f"agents never open, print, search or copy it)")

    # 1. coarse rules: data/raw named in the command at all
    if raw_mentioned:
        verb = WRITE_VERBS.search(command)
        if verb:
            return f"the command mentions data/raw and uses '{verb.group(1).strip()}'"
        if code:
            return f"the command mentions data/raw and runs inline code ('{code.group(0).strip()}')"
        cd_raw = CD_INTO_RAW.search(command)
        if cd_raw:
            for target in REDIRECT.findall(command):
                if target.strip("\"'").lower() not in NULL_TARGETS:
                    return f"the command changes into data/raw and redirects output to {target}"
            if COPY.search(command):
                return "the command changes into data/raw and copies a file"

    # 1b. the guards themselves (audit E5/E17 F6): named together with a write verb or code
    guard = GUARD_MENTION.search(command)
    if guard:
        verb = WRITE_VERBS.search(command)
        if verb or code:
            return (f"the command mentions {guard.group(0)} (a protected guard file) and uses "
                    f"'{(verb or code).group(0).strip()}'")

    # 2. the database: only load.py, run by Lan in his own terminal, writes it
    if INTERPRETER.search(command) and LOAD_CALL.search(command):
        return ("the command runs or imports load.py, record_raw.py, copy_to_mysql.py, db_check.py or "
                "mysql_change_password.py (only Lan runs them, in his own terminal)")
    if code and SQLITE.search(command) and "mode=ro" not in command:  # E17 F2: with or without "portfolio.db"
        return "the command runs code that uses sqlite without mode=ro (read-only)"
    if DB_MENTION.search(command):
        if code and "mode=ro" not in command:
            return "the command runs inline code on db/portfolio.db without mode=ro (read-only)"
        verb = WRITE_VERBS.search(command)
        if verb:
            return f"the command mentions db/portfolio.db and uses '{verb.group(1).strip()}'"

    # 3. inline code that deletes or renames a protected path or a folder above it
    if code and DELETE_API.search(command):
        literals = re.findall(r"\"([^\"]*)\"", command) + re.findall(r"'([^']*)'", command)
        for s in literals:  # single and double quotes scanned separately: 'data' inside "..." counts
            if s and not re.search(r"[\s(;]", s):
                name = hit(s, cwd, destructive=True)
                if name:
                    return f"inline code would delete or rename {name}"

    # 4. resolved paths, segment by segment, following cd
    for seg in split_segments(command):
        reason, cwd = segment_reason(seg, cwd)
        if reason:
            return reason
    return ""


def search_reason(tool: str, tin: dict) -> str:
    """Step 11: Grep / Glob that point at a secret file (path, glob, or Glob's pattern)."""
    fields = [tin.get("path") or "", tin.get("glob") or ""]
    if tool == "Glob":
        fields.append(tin.get("pattern") or "")
    for f in fields:
        if f and (SECRET_MENTION.search(f) or is_secret_file(f)):
            return f"{tool} on {f}: secret files (.env, secrets.toml) are never searched by agents"
    return ""


def decide(event: dict) -> str:
    """Return a block reason, or "" to allow."""
    tool = event.get("tool_name", "")
    tin = event.get("tool_input") or {}
    cwd = event.get("cwd") or str(PROJECT)
    if tool in FILE_TOOLS or tool == "Read":
        target = tin.get("file_path") or tin.get("notebook_path") or ""
        if target and is_secret_file(target):  # Step 11: read, write or edit, any folder
            return f"{tool} on {target}: secret files (.env, secrets.toml) are filled in by Lan only"
        if tool == "Read":
            return ""
        for base in (cwd, str(PROJECT)):
            full = resolve(target, base)
            if not full:
                continue
            if _inside(full, RAW):
                return f"{tool} on {target}: files in data/raw are never changed"
            if full == DB:
                return f"{tool} on {target}: only load.py writes the database"
            for root, name in PROTECTED.items():
                if _inside(full, root):
                    return f"{tool} on {target}: {name} is a guard file; only Lan changes it"
        return ""
    if tool in SEARCH_TOOLS:
        return search_reason(tool, tin)
    if tool in SHELL_TOOLS:
        return shell_reason(tin.get("command", ""), cwd)
    return ""


def main() -> int:
    try:
        event = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace"))
    except Exception as e:  # unreadable input: block rather than guess
        print(f"BLOCKED by .claude/hooks/protect_raw.py: could not read the tool call ({e})", file=sys.stderr)
        return 2
    try:
        reason = decide(event)
    except Exception as e:  # a crash must never mean "allow" (exit 1 is non-blocking in Claude Code)
        reason = f"the hook could not check this call ({type(e).__name__}: {e})"
    if reason:
        print(f"BLOCKED by .claude/hooks/protect_raw.py: data/raw, data/SOURCE.md, .claude/settings.json and "
              f".claude/hooks are read-only for agents, only load.py writes db/portfolio.db, and the secret "
              f"files (.env, secrets.toml) are Lan's only (CLAUDE.md). "
              f"{reason}. Do not retry another way; report this to Lan.",
              file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
