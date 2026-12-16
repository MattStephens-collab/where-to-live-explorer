"""HUD Fair Market Rents (FMRs): current-year rents for every metro.

FMRs are HUD's estimate of the 40th-percentile gross rent (rent + utilities)
for a standard-quality unit, by number of bedrooms, published each fiscal year.
They are more current than the Census survey's median rent, which averages
five years.

HUD blocks automated downloads, so once a year (each fall, for the next fiscal year):
  1. Download the county-level FMR file in a browser from
     https://www.huduser.gov/portal/datasets/fmr.html  (e.g. FY26_FMRs_revised.xlsx)
  2. Run:  python -m pipeline.hud path/to/FY26_FMRs_revised.xlsx 2026
     This writes data/hud/fmr_metro_2026.csv (committed to the repo).

HUD publishes FMRs for counties (towns in New England). We combine them into
one value per metro, weighting each county by its population.
"""
import sys

import pandas as pd

from pipeline.config import ROOT

HUD_DIR = ROOT / "data" / "hud"
BEDROOMS = ["fmr_0", "fmr_1", "fmr_2", "fmr_3", "fmr_4"]


def build_compact_file(xlsx_path, year):
    # calamine reads HUD's file, whose metadata trips up the default Excel reader
    raw = pd.read_excel(xlsx_path, dtype=str, engine="calamine")
    raw = raw[raw["metro"] == "1"].copy()
    raw["cbsa_code"] = raw["hud_area_code"].str[5:10]  # "METRO35620M35620" -> "35620"
    for col in ["pop2023"] + BEDROOMS:
        raw[col] = pd.to_numeric(raw[col], errors="coerce")

    def weighted(group):
        w = group["pop2023"]
        return pd.Series({c: round((group[c] * w).sum() / w.sum()) for c in BEDROOMS})

    out = raw.groupby("cbsa_code").apply(weighted, include_groups=False).reset_index()
    out.insert(1, "year", int(year))
    HUD_DIR.mkdir(parents=True, exist_ok=True)
    path = HUD_DIR / f"fmr_metro_{year}.csv"
    out.to_csv(path, index=False)
    print(f"Wrote {len(out)} metros to {path.relative_to(ROOT)}")


def run(conn):
    files = sorted(HUD_DIR.glob("fmr_metro_*.csv"))
    if not files:
        raise RuntimeError("No HUD file in data/hud/. See pipeline/hud.py.")
    df = pd.read_csv(files[-1], dtype={"cbsa_code": str})
    known = {r[0] for r in conn.execute("SELECT cbsa_code FROM metros")}
    df = df[df["cbsa_code"].isin(known)]
    conn.execute("DELETE FROM fair_market_rents WHERE year = ?", (int(df["year"].iloc[0]),))
    cols = ["cbsa_code", "year"] + BEDROOMS
    conn.executemany(
        f"INSERT INTO fair_market_rents ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
        df[cols].astype(object).itertuples(index=False, name=None),
    )
    conn.commit()
    return len(df), files[-1].name


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: python -m pipeline.hud path/to/FYxx_FMRs.xlsx YEAR")
    build_compact_file(sys.argv[1], sys.argv[2])
