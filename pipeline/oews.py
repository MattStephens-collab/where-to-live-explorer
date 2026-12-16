"""Wages and job counts for every occupation in every metro (BLS OEWS).

BLS blocks automated downloads of its bulk files, and its API serves only a
few series per request, which isn't enough for 800+ occupations x 393 metros.
So once a year (when BLS publishes new OEWS data each spring):

  1. Download https://www.bls.gov/oes/special-requests/oesmYYma.zip in a browser
     (YY = data year, e.g. 25 for May 2025).
  2. Run:  python -m pipeline.oews path/to/oesmYYma.zip
     This writes a compact file, data/oews/oews_metro_YYYY.csv.gz, which is
     committed to the repo.

The monthly pipeline then loads that compact file into the database.
"""
import sys
import zipfile
from pathlib import Path

import pandas as pd

from pipeline.config import ROOT

OEWS_DIR = ROOT / "data" / "oews"
TOP_CODE = "#"  # BLS: wage is at or above the top of its published range


def _num(series):
    return pd.to_numeric(series.astype(str).str.replace(",", ""), errors="coerce")


def build_compact_file(zip_path):
    """Read the BLS bulk ZIP and write a small CSV of the columns we use."""
    with zipfile.ZipFile(zip_path) as z:
        name = next(n for n in z.namelist() if n.endswith(".xlsx") and "/MSA_" in n)
        year = 2000 + int(Path(zip_path).name[4:6])
        with z.open(name) as f:
            raw = pd.read_excel(f, dtype=str)

    raw = raw[raw["O_GROUP"].isin(["total", "detailed"])]
    df = pd.DataFrame({
        "cbsa_code": raw["AREA"],
        "prim_state": raw["PRIM_STATE"],
        "occupation_code": raw["OCC_CODE"].str.replace("-", ""),
        "occupation_name": raw["OCC_TITLE"],
        "year": year,
        "employment": _num(raw["TOT_EMP"]),
        "jobs_per_1000": _num(raw["JOBS_1000"]),
        "location_quotient": _num(raw["LOC_QUOTIENT"]),
        "wage_pct25": _num(raw["A_PCT25"]),
        "median_annual_wage": _num(raw["A_MEDIAN"]),
        "wage_pct75": _num(raw["A_PCT75"]),
        "median_top_coded": (raw["A_MEDIAN"] == TOP_CODE).astype(int),
    })
    OEWS_DIR.mkdir(parents=True, exist_ok=True)
    out = OEWS_DIR / f"oews_metro_{year}.csv.gz"
    df.to_csv(out, index=False)
    print(f"Wrote {len(df):,} rows ({df.occupation_code.nunique()} occupations) to {out.relative_to(ROOT)}")
    return out


def latest_compact_file():
    files = sorted(OEWS_DIR.glob("oews_metro_*.csv.gz"))
    if not files:
        raise RuntimeError("No OEWS file in data/oews/. See pipeline/oews.py for how to make one.")
    return files[-1]


def run(conn):
    """Load the newest compact OEWS file into the wages table."""
    path = latest_compact_file()
    df = pd.read_csv(path, dtype={"cbsa_code": str, "occupation_code": str})
    df = df[df["cbsa_code"].isin({r[0] for r in conn.execute("SELECT cbsa_code FROM metros")})]
    df = df.astype(object).where(df.notna(), None)

    cols = ["cbsa_code", "occupation_code", "occupation_name", "year", "employment",
            "jobs_per_1000", "location_quotient", "wage_pct25", "median_annual_wage",
            "wage_pct75", "median_top_coded"]
    conn.execute("DELETE FROM wages WHERE year = ?", (int(df["year"].iloc[0]),))
    conn.executemany(
        f"INSERT INTO wages ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
        df[cols].itertuples(index=False, name=None),
    )
    # BLS assigns each multi-state metro a primary state; use it for state taxes.
    states = df[["prim_state", "cbsa_code"]].drop_duplicates()
    conn.executemany("UPDATE metros SET tax_state = ? WHERE cbsa_code = ?",
                     states.itertuples(index=False, name=None))
    conn.commit()
    return len(df), path.name


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python -m pipeline.oews path/to/oesmYYma.zip")
    build_compact_file(sys.argv[1])
