"""BEA Regional Price Parities (RPPs): how expensive each metro is versus the U.S. average.

An RPP of 110 means prices in that metro are 10% above the national average (100).
BEA publishes an all-items index plus four parts: goods, housing (rents),
utilities and other services. We use the latest year for every metro.

The bulk file needs no key: https://apps.bea.gov/regional/zip/MARPP.zip
The pipeline downloads it each run and saves a compact copy to data/bea/, so the
site still builds from the committed copy if BEA is unreachable.
Source: https://www.bea.gov/data/prices-inflation/regional-price-parities-state-and-metro-area
"""
import io
import zipfile

import pandas as pd
import requests

from pipeline.config import ROOT

BEA_DIR = ROOT / "data" / "bea"
URL = "https://apps.bea.gov/regional/zip/MARPP.zip"
PARTS = {1: "rpp_all", 2: "rpp_goods", 3: "rpp_housing", 4: "rpp_utilities", 5: "rpp_other"}


def build_compact_file(zip_bytes):
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        name = next(n for n in z.namelist() if n.startswith("MARPP_MSA") and n.endswith(".csv"))
        raw = pd.read_csv(z.open(name), dtype=str, encoding="latin1")
    raw = raw[raw["LineCode"].notna()].copy()
    raw["cbsa_code"] = raw["GeoFIPS"].str.strip().str.strip('"')
    raw = raw[raw["cbsa_code"].str.fullmatch(r"\d{5}") & ~raw["cbsa_code"].isin(["00000", "00999"])]
    years = [c for c in raw.columns if c.isdigit()]
    latest = max(y for y in years if pd.to_numeric(raw[y], errors="coerce").notna().any())
    raw["part"] = raw["LineCode"].astype(int).map(PARTS)
    out = raw.pivot(index="cbsa_code", columns="part", values=latest).reset_index()
    for c in PARTS.values():
        out[c] = pd.to_numeric(out[c], errors="coerce").round(1)
    out.insert(1, "year", int(latest))
    BEA_DIR.mkdir(parents=True, exist_ok=True)
    path = BEA_DIR / f"rpp_metro_{latest}.csv"
    out[["cbsa_code", "year", *PARTS.values()]].to_csv(path, index=False)
    print(f"   wrote {len(out)} metros to {path.relative_to(ROOT)}")


def run(conn):
    try:
        res = requests.get(URL, timeout=60)
        res.raise_for_status()
        build_compact_file(res.content)
    except Exception as err:  # keep going with the committed copy
        print(f"   BEA download failed ({err}); using the saved copy")
    files = sorted(BEA_DIR.glob("rpp_metro_*.csv"))
    if not files:
        raise RuntimeError("No BEA file in data/bea/.")
    df = pd.read_csv(files[-1], dtype={"cbsa_code": str})
    known = {r[0] for r in conn.execute("SELECT cbsa_code FROM metros")}
    df = df[df["cbsa_code"].isin(known)]
    cols = ["cbsa_code", "year", *PARTS.values()]
    conn.execute("DELETE FROM price_parities")
    conn.executemany(
        f"INSERT INTO price_parities ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
        df[cols].astype(object).where(df[cols].notna(), None).itertuples(index=False, name=None),
    )
    conn.commit()
    return len(df), files[-1].name
