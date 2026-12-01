"""Record a new raw month in data/SOURCE.md. LAN RUNS THIS HIMSELF, in his own terminal (like load.py).

data/SOURCE.md is locked against agents (deny rules + hook), so this is the one way a new month gets its
SHA-256 checksums. It:
  - refuses unless stdin is an interactive terminal (a piped "yes" is refused; nothing is written)
  - refuses if the folder is not data/raw/<YYYY-MM>, holds no files, or the month is already listed
  - shows the SHA-256 and size of every file in the folder and asks "Record these in data/SOURCE.md? (yes/no)"
  - on "yes" appends one row per file to the SOURCE.md table, then prints the git command to commit the month
It never changes a file in data/raw. Agents must not run or import it (.claude/settings.json deny rules
and .claude/hooks/protect_raw.py).

Run: .venv\\Scripts\\python.exe scripts\\record_raw.py data\\raw\\2026-12
"""
import sys
from pathlib import Path

from pipeline_common import MONTH_RE, RAW, SOURCE_MD, read_source_checksums, sha256

REFUSED = ("Refused: record_raw.py writes data/SOURCE.md only when Lan types the answer in his own "
           "terminal (stdin is not an interactive terminal). Nothing was written.")


def interactive() -> bool:
    try:
        return bool(sys.stdin) and sys.stdin.isatty()
    except (AttributeError, ValueError, OSError):
        return False


def record_month(folder, source_md: Path = SOURCE_MD, raw_root: Path = RAW, ask=input) -> bool:
    """Return True if rows were appended to source_md, False otherwise (with the reason printed)."""
    if ask is input and not interactive():
        print(REFUSED)
        return False
    folder, source_md = Path(folder), Path(source_md)
    if not folder.is_dir():
        print(f"Refused: {folder} is not a folder. Nothing was written.")
        return False
    month = folder.name
    if not MONTH_RE.match(month) or folder.resolve().parent != Path(raw_root).resolve():
        print(f"Refused: {folder} is not data/raw/<YYYY-MM>. Nothing was written.")
        return False
    files = sorted(p for p in folder.rglob("*") if p.is_file())
    if not files:
        print(f"Refused: {folder} holds no files. Nothing was written.")
        return False
    already = sorted(k for k in read_source_checksums(source_md) if k.startswith(f"{month}/"))
    if already:
        print(f"Refused: {month} is already listed in data/SOURCE.md ({len(already)} file(s), e.g. {already[0]}). "
              f"A recorded month is never re-recorded; report to Lan. Nothing was written.")
        return False

    rows = [(f"raw/{month}/{f.relative_to(folder).as_posix()}", sha256(f), f.stat().st_size) for f in files]
    print(f"Files in {month}:")
    for path, digest, size in rows:
        print(f"  {path}  {digest}  {size} bytes")
    answer = ask("Record these in data/SOURCE.md? (yes/no) ")
    if answer.strip().lower() != "yes":
        print("Not recorded. data/SOURCE.md was not changed.")
        return False

    raw = source_md.read_bytes()
    nl = b"\r\n" if b"\r\n" in raw else b"\n"
    if raw and not raw.endswith(nl):
        raw += nl
    raw += b"".join(f"| {p} | {d} | {s} |".encode("utf-8") + nl for p, d, s in rows)
    source_md.write_bytes(raw)
    print(f"Recorded {len(rows)} file(s) for {month} in data/SOURCE.md.")
    print("Now commit the month in this terminal:")
    print(f"  git add data/raw/{month} data/SOURCE.md")
    print(f'  git commit -m "Raw data {month}"')
    print(f"Then run /refresh-portfolio data/raw/{month}/ in Claude Code.")
    return True


def main(argv) -> int:
    if len(argv) != 2:
        print("usage: record_raw.py <data/raw/YYYY-MM>")
        return 2
    return 0 if record_month(argv[1]) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
