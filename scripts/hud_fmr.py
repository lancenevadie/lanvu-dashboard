"""Read the HUD FY2026 FMR (revised) workbook without modifying it.

HUD's FY26_FMRs_revised.xlsx has an invalid date in docProps/core.xml
("2026- 2-19T18:17:31Z"), which makes openpyxl refuse to open it. We copy the
workbook into memory, drop that metadata part, and read the sheet from the copy.
The file on disk is never changed.
"""
import io
import zipfile
from pathlib import Path

import pandas as pd

RESOURCES = Path(r"C:\Users\vubal\Projects\itom-final-resources")
FMR_FILE = RESOURCES / "FY26_FMRs_revised.xlsx"
FMR_SHEET = "FY26_FMRs_revised"


def read_fmr_sheet(path: Path = FMR_FILE, sheet: str = FMR_SHEET) -> pd.DataFrame:
    buf = io.BytesIO()
    with zipfile.ZipFile(path) as src, zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            if item.filename == "docProps/core.xml":
                continue  # the part with the invalid date; not needed for the data
            dst.writestr(item, src.read(item.filename))
    buf.seek(0)
    return pd.read_excel(buf, sheet_name=sheet)
