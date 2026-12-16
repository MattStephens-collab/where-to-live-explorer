"""Export the database to small JSON files for the public website (site/).

  site/data/metros.json         one record per metro (housing, unemployment)
  site/data/occupations.json    the job list for the search box
  site/data/jobs/<code>.json    pay, taxes and job counts per metro for one job

Splitting jobs into one file each keeps the page fast: the browser only
downloads the job the visitor picks (~20 KB) instead of all 825 at once.

Usage: python -m analysis.export_site_data
"""
import json
import shutil
from datetime import date

import pandas as pd

from pipeline.config import ROOT
from pipeline.db import connect

OUT = ROOT / "site" / "data"


def clean(value):
    """NaN -> None (JSON null); whole floats -> int to keep files small."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, separators=(",", ":")))


def main():
    conn = connect()
    acs_year = conn.execute("SELECT MAX(acs_year) FROM metros").fetchone()[0]
    wage_year = conn.execute("SELECT MAX(year) FROM wages").fetchone()[0]
    tax_year = conn.execute("SELECT MAX(tax_year) FROM take_home").fetchone()[0]
    y, m = conn.execute(
        "SELECT year, month FROM unemployment ORDER BY year DESC, month DESC LIMIT 1").fetchone()

    # --- metros ---------------------------------------------------------------
    metros = pd.read_sql("SELECT * FROM metro_summary", conn)
    metros["name"] = metros["name"].str.replace(" Metro Area", "", regex=False)
    write_json(OUT / "metros.json", {
        "generated": date.today().isoformat(),
        "sources": {
            "census_acs_5yr": f"{acs_year - 4}–{acs_year}",
            "bls_wages": f"May {wage_year}",
            "tax_year": tax_year,
            "bls_unemployment_through": f"{y}-{m:02d}",
        },
        "metros": [{k: clean(v) for k, v in r.items()} for r in metros.to_dict("records")],
    })

    # --- jobs -----------------------------------------------------------------
    jobs = pd.read_sql(
        """SELECT w.occupation_code, w.occupation_name, w.cbsa_code, w.median_annual_wage,
                  w.median_top_coded, w.employment, w.jobs_per_1000, w.location_quotient,
                  t.federal_income_tax, t.state_income_tax, t.payroll_tax, t.take_home_pay
           FROM wages w
           LEFT JOIN take_home t USING (cbsa_code, occupation_code)
           WHERE w.year = ?""", conn, params=(wage_year,))
    conn.close()

    shutil.rmtree(OUT / "jobs", ignore_errors=True)
    fields = ["median_annual_wage", "take_home_pay", "federal_income_tax", "state_income_tax",
              "payroll_tax", "employment", "jobs_per_1000", "location_quotient", "median_top_coded"]
    catalog = []
    for (code, name), g in jobs.groupby(["occupation_code", "occupation_name"]):
        write_json(OUT / "jobs" / f"{code}.json", {
            "fields": fields,
            "metros": {r.cbsa_code: [clean(getattr(r, f)) for f in fields] for r in g.itertuples()},
        })
        catalog.append({
            "code": code,
            "name": "All jobs (median worker)" if code == "000000" else name,
            "us_employment": int(g["employment"].sum()),
            "metros_with_pay": int(g["median_annual_wage"].notna().sum()),
        })
    # Leave out jobs BLS publishes only hourly pay for (e.g. actors): nothing to rank.
    catalog = [c for c in catalog if c["metros_with_pay"] > 0]
    catalog.sort(key=lambda c: (c["code"] != "000000", c["name"]))
    write_json(OUT / "occupations.json", catalog)
    size = sum(f.stat().st_size for f in OUT.rglob("*.json")) // 1024
    print(f"Wrote {len(metros)} metros and {len(catalog)} searchable jobs to site/data ({size:,} KB total)")


if __name__ == "__main__":
    main()
