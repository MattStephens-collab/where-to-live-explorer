"""Export the database to small JSON files for the public website (site/).

  site/data/metros.json         one record per metro: housing, rents, prices, unemployment
  site/data/details/<cbsa>.json  per metro, loaded when a city is opened: top jobs, unemployment history
  site/data/occupations.json    the job list, grouped by field, for the drop-down menus
  site/data/jobs/<code>.json    pay and job counts per metro for one job
  site/data/details/<cbsa>.json top-paying and most common jobs in one metro
  site/data/taxes.json          2026 tax tables + city/county tax rules, so the
                                browser can work out take-home pay for any salary
  site/data/map.json            built separately by tools/map/build_map.mjs

The browser only downloads what a visitor needs (one job file, one metro
detail file), which keeps the site fast on phones.

Usage: python -m analysis.export_site_data
"""
import json
import shutil
from datetime import date

import pandas as pd

from pipeline.census import place_label
from pipeline.config import ROOT
from pipeline.db import connect
from pipeline.taxes import load_grid, load_localities

OUT = ROOT / "site" / "data"

# Standard Occupational Classification (SOC) major groups: first 2 digits of the code
SOC_GROUPS = {
    "11": "Management", "13": "Business & finance", "15": "Computers & math",
    "17": "Architecture & engineering", "19": "Science", "21": "Community & social service",
    "23": "Legal", "25": "Education & library", "27": "Arts, media & sports",
    "29": "Healthcare practitioners", "31": "Healthcare support", "33": "Protective service",
    "35": "Food service", "37": "Building & grounds maintenance", "39": "Personal care & service",
    "41": "Sales", "43": "Office & admin support", "45": "Farming, fishing & forestry",
    "47": "Construction & extraction", "49": "Installation, maintenance & repair",
    "51": "Production", "53": "Transportation & moving",
}


def clean(value):
    """NaN -> None (JSON null); whole floats -> int to keep files small."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, separators=(",", ":"), allow_nan=False))


def export_metros(conn, sources):
    metros = pd.read_sql("SELECT * FROM metro_summary", conn)
    metros["name"] = metros["name"].str.replace(" Metro Area", "", regex=False)
    unemp = pd.read_sql("SELECT cbsa_code, year, month, rate_pct FROM unemployment ORDER BY year, month", conn)
    first = unemp[["year", "month"]].iloc[0]
    # One column per month so every metro's list lines up on the same months.
    # A month BLS did not publish (e.g. Oct 2025, during the federal shutdown) stays null.
    unemp["ym"] = unemp["year"] * 100 + unemp["month"]
    wide = unemp.pivot_table(index="cbsa_code", columns="ym", values="rate_pct")
    all_months = sorted(unemp["ym"].unique())
    wide = wide.reindex(columns=all_months)
    history = {code: [clean(v) for v in row] for code, row in wide.iterrows()}
    records = []
    for r in metros.to_dict("records"):
        rec = {k: clean(v) for k, v in r.items()}
        # "Seattle city, Washington" -> "Seattle", for labels on the site
        rec["main_city_name"] = place_label(r["main_city_name"]) if isinstance(r.get("main_city_name"), str) else None
        records.append(rec)
    write_json(OUT / "metros.json", {
        "generated": date.today().isoformat(),
        "sources": sources,
        "unemployment_history_start": f"{int(first.year)}-{int(first.month):02d}",
        "metros": records,
    })
    return len(records), history


def export_jobs(conn, wage_year):
    jobs = pd.read_sql(
        """SELECT occupation_code, occupation_name, cbsa_code, median_annual_wage, median_top_coded,
                  wage_pct25, wage_pct75, employment, jobs_per_1000, location_quotient
           FROM wages WHERE year = ?""", conn, params=(wage_year,))
    shutil.rmtree(OUT / "jobs", ignore_errors=True)
    fields = ["median_annual_wage", "wage_pct25", "wage_pct75", "employment",
              "jobs_per_1000", "location_quotient", "median_top_coded"]
    catalog = []
    for (code, name), g in jobs.groupby(["occupation_code", "occupation_name"]):
        if g["median_annual_wage"].notna().sum() == 0:
            continue  # BLS publishes only hourly pay for a few jobs (e.g. actors)
        write_json(OUT / "jobs" / f"{code}.json", {
            "fields": fields,
            "metros": {r.cbsa_code: [clean(getattr(r, f)) for f in fields] for r in g.itertuples()},
        })
        catalog.append({
            "code": code,
            "name": "All jobs (typical worker)" if code == "000000" else name,
            "group": "All" if code == "000000" else SOC_GROUPS.get(code[:2], "Other"),
            "us_employment": int(g["employment"].sum()),
            "metros_with_pay": int(g["median_annual_wage"].notna().sum()),
        })
    catalog.sort(key=lambda c: (c["code"] != "000000", c["group"], c["name"]))
    write_json(OUT / "occupations.json", {"groups": list(SOC_GROUPS.values()), "jobs": catalog})
    return jobs, len(catalog)


def export_details(jobs, history):
    """Per metro: the 10 best-paid jobs (with 100+ workers), the 10 most common jobs, and the
    monthly unemployment history. These load only when someone opens that city, which keeps
    metros.json (loaded by every visitor) about a third smaller."""
    shutil.rmtree(OUT / "details", ignore_errors=True)
    detailed = jobs[jobs["occupation_code"] != "000000"]
    groups = dict(tuple(detailed.groupby("cbsa_code")))
    for cbsa in sorted(set(groups) | set(history)):
        g = groups.get(cbsa, detailed.iloc[0:0])
        paid = g[(g["employment"] >= 100) & g["median_annual_wage"].notna()]
        top_paid = paid.nlargest(10, "median_annual_wage")
        common = g.dropna(subset=["employment"]).nlargest(10, "employment")
        pick = lambda df: [[r.occupation_code, r.occupation_name, clean(r.median_annual_wage),
                            clean(r.employment)] for r in df.itertuples()]
        write_json(OUT / "details" / f"{cbsa}.json", {"top_paid": pick(top_paid), "most_common": pick(common),
                                                      "unemployment_history": history.get(cbsa, [])})


def export_taxes():
    year, grid = load_grid()
    salaries = sorted(grid["salary"].unique())
    out = {"year": year, "salary": [int(s) for s in salaries], "jurisdictions": {}, "localities": {}}
    for (juris, filing), g in grid.groupby(["jurisdiction", "filing"]):
        g = g.sort_values("salary")
        out["jurisdictions"].setdefault(juris, {})[filing] = {
            "federal": g["federal_income_tax"].tolist(),
            "state": g["state_income_tax"].tolist(),
            "local": g["local_income_tax"].tolist(),
            "payroll": g["payroll_tax"].tolist(),
        }
    for r in load_localities().itertuples():
        out["localities"][r.cbsa_code] = (
            {"name": r.locality, "jurisdiction": "NYC" if r.value == "in_nyc" else r.value, "source": r.source}
            if r.method == "policyengine" else
            {"name": r.locality, "rate": float(r.value), "source": r.source})
    write_json(OUT / "taxes.json", out)


def main():
    conn = connect()
    acs_year = conn.execute("SELECT MAX(acs_year) FROM metros").fetchone()[0]
    wage_year = conn.execute("SELECT MAX(year) FROM wages").fetchone()[0]
    fmr_year = conn.execute("SELECT MAX(year) FROM fair_market_rents").fetchone()[0]
    y, m = conn.execute(
        "SELECT year, month FROM unemployment ORDER BY year DESC, month DESC LIMIT 1").fetchone()
    rpp_year = conn.execute("SELECT MAX(year) FROM price_parities").fetchone()[0]
    tax_year, _ = load_grid()
    sources = {
        "census_acs_5yr": f"{acs_year - 4}–{acs_year}",
        "bls_wages": f"May {wage_year}",
        "hud_fmr": f"FY{fmr_year}",
        "tax_year": tax_year,
        "bea_rpp": rpp_year,
        "bls_unemployment_through": f"{y}-{m:02d}",
    }
    n_metros, history = export_metros(conn, sources)
    jobs, n_jobs = export_jobs(conn, wage_year)
    conn.close()
    export_details(jobs, history)
    export_taxes()
    size = sum(f.stat().st_size for f in OUT.rglob("*.json")) // 1024
    print(f"Wrote {n_metros} metros, {n_jobs} jobs, metro details and tax tables to site/data ({size:,} KB)")


if __name__ == "__main__":
    main()
