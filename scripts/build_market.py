"""Step 1: build data/reference/market.csv from public HUD sources.

- HUD FY2026 Fair Market Rents (revised): Dallas, TX HUD Metro FMR Area
  (hud_area_code METRO19100M19100, the FMR area that contains Dallas County), 0-4 bedrooms.
- HUD Dallas-Plano-Irving CHMA (as of July 1, 2024): apartment vacancy rate for the HMA,
  parsed from the sentence on PDF page 3.

Any value that cannot be found is written as "NOT FOUND" and the script exits non-zero.
- Market occupancy benchmark for F4 (Lan's decision, 2026-11-26): 94% DFW occupancy, Q3 2026,
  reported by CRE Daily (credaily.com/?p=225424, Nov 13, 2026). Typed in from the article, not parsed.
  The HUD vacancy stays in the file for reference.

Run: .venv\\Scripts\\python.exe scripts\\build_market.py [output_path]
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from hud_fmr import FMR_FILE, RESOURCES, read_fmr_sheet  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "reference" / "market.csv"
CHMA_FILE = RESOURCES / "DallasPlanoIrvingTX-CHMA-24.pdf"
CHMA_PAGE = 3
DALLAS_COUNTY_FIPS_PREFIX = "48113"  # Texas (48) + Dallas County (113)
MARKET_OCCUPANCY = 0.94
MARKET_OCCUPANCY_SOURCE = "DFW occupancy 94% in Q3 (2026), CRE Daily, Nov 13 2026, citing Colliers data (credaily.com/?p=225424)"
VACANCY_PATTERN = re.compile(
    r"The apartment market currently has a (\d+(?:\.\d+)?)-percent vacancy rate"
)


def dallas_fmr() -> dict:
    df = read_fmr_sheet()
    rows = df[(df["stusps"] == "TX") & df["fips"].astype(str).str.startswith(DALLAS_COUNTY_FIPS_PREFIX)]
    if len(rows) != 1:
        raise SystemExit(f"Expected 1 Dallas County row in {FMR_FILE.name}, found {len(rows)}")
    row = rows.iloc[0]
    print(f"FMR area: {row['hud_area_name']} ({row['hud_area_code']}), county row: {row['countyname']}")
    return {b: (int(row[f"fmr_{b}"]) if pd.notna(row[f"fmr_{b}"]) else "NOT FOUND") for b in range(5)}


def pdftotext_exe() -> str:
    exe = shutil.which("pdftotext")
    if exe:
        return exe
    for guess in (r"C:\Program Files\Git\ucrt64\bin\pdftotext.exe", r"C:\Program Files\Git\mingw64\bin\pdftotext.exe"):
        if Path(guess).exists():
            return guess
    raise SystemExit("pdftotext not found (ships with Git for Windows under ucrt64\\bin)")


def chma_vacancy():
    text = subprocess.run(
        [pdftotext_exe(), "-f", str(CHMA_PAGE), "-l", str(CHMA_PAGE), str(CHMA_FILE), "-"],
        capture_output=True, text=True, check=True,
    ).stdout
    text = re.sub(r"\s+", " ", text)
    m = VACANCY_PATTERN.search(text)
    if not m:
        return "NOT FOUND"
    print(f"CHMA page {CHMA_PAGE}: '{m.group(0)} ...'")
    return round(float(m.group(1)) / 100, 4)


def main() -> int:
    fmr = dallas_fmr()
    vacancy = chma_vacancy()
    source = (
        "HUD FY2026 FMR revised (FY26_FMRs_revised.xlsx, sheet FY26_FMRs_revised, Dallas TX HUD Metro FMR Area); "
        f"vacancy: HUD Dallas-Plano-Irving CHMA 2024, page {CHMA_PAGE}; "
        f"occupancy: {MARKET_OCCUPANCY_SOURCE}"
    )
    as_of = "FMR effective 2026-05-21; vacancy 2Q 2024 (CHMA as of 2024-07-01); occupancy Q3 2026"
    df = pd.DataFrame(
        {
            "bedrooms": list(fmr.keys()),
            "hud_fmr_rent": list(fmr.values()),
            "dallas_apartment_vacancy_benchmark": vacancy,
            "market_occupancy_benchmark": MARKET_OCCUPANCY,
            "source": source,
            "as_of": as_of,
        }
    )
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT
    out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out, index=False)
    print(df[["bedrooms", "hud_fmr_rent", "dallas_apartment_vacancy_benchmark",
              "market_occupancy_benchmark"]].to_string(index=False))
    print(f"Wrote {out}")
    missing = (df == "NOT FOUND").any().any()
    if missing:
        print("NOT FOUND values present: report to Lan", file=sys.stderr)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
