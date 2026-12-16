"""Turn each median salary into 2026 take-home pay.

Uses two committed files:
  data/taxes/tax_grid_YYYY.csv   federal, state, local and payroll tax at a grid
                                 of salaries for every state (and New York City
                                 and Indiana counties), built with PolicyEngine US
                                 by tools/build_tax_table.py
  data/taxes/localities.csv      the main city/county income tax for metros that
                                 have one: either a PolicyEngine jurisdiction or a
                                 flat rate on wages, with its official source

Salaries between grid points are linearly interpolated. City taxes assume you
live in the metro's main city (suburbs often have different or no city tax).
"""
import numpy as np
import pandas as pd

from pipeline.config import ROOT

TAX_DIR = ROOT / "data" / "taxes"
PARTS = ["federal_income_tax", "state_income_tax", "local_income_tax", "payroll_tax"]


def load_grid():
    files = sorted(TAX_DIR.glob("tax_grid_*.csv"))
    if not files:
        raise RuntimeError("No tax grid in data/taxes/. Run: python -m tools.build_tax_table")
    year = int(files[-1].stem.split("_")[-1])
    return year, pd.read_csv(files[-1])


def load_localities():
    return pd.read_csv(TAX_DIR / "localities.csv", dtype={"cbsa_code": str})


def estimate(grid, jurisdiction, salaries, filing="single", flat_local_rate=0.0):
    """Taxes for an array of salaries in one jurisdiction."""
    g = grid[(grid["jurisdiction"] == jurisdiction) & (grid["filing"] == filing)].sort_values("salary")
    out = pd.DataFrame({"salary": salaries})
    for part in PARTS:
        out[part] = np.interp(salaries, g["salary"], g[part])
    out["local_income_tax"] += np.asarray(salaries) * flat_local_rate
    out[PARTS] = out[PARTS].round()
    out["take_home_pay"] = out["salary"] - out[PARTS].sum(axis=1)
    return out


def jurisdiction_for(tax_state, locality):
    """Which grid rows and flat rate apply to a metro."""
    if locality is not None and locality["method"] == "policyengine":
        return ("NYC" if locality["value"] == "in_nyc" else locality["value"]), 0.0
    if locality is not None and locality["method"] == "flat":
        return tax_state, float(locality["value"])
    return tax_state, 0.0


def run(conn):
    year, grid = load_grid()
    localities = load_localities().set_index("cbsa_code")
    conn.execute("DELETE FROM local_taxes")
    conn.executemany(
        "INSERT INTO local_taxes (cbsa_code, locality, method, value, source) VALUES (?, ?, ?, ?, ?)",
        localities.reset_index()[["cbsa_code", "locality", "method", "value", "source"]]
        .itertuples(index=False, name=None))

    wages = pd.read_sql(
        """SELECT w.cbsa_code, w.occupation_code, w.median_annual_wage AS salary, m.tax_state
           FROM wages w JOIN metros m USING (cbsa_code)
           WHERE w.year = (SELECT MAX(year) FROM wages) AND w.median_annual_wage IS NOT NULL""",
        conn,
    )
    known = set(grid["jurisdiction"])
    skipped = wages[~wages["tax_state"].isin(known)]  # Puerto Rico: not in the tax model
    wages = wages[wages["tax_state"].isin(known)]

    parts = []
    for (cbsa, state), group in wages.groupby(["cbsa_code", "tax_state"]):
        locality = localities.loc[cbsa] if cbsa in localities.index else None
        juris, rate = jurisdiction_for(state, locality)
        est = estimate(grid, juris, group["salary"].to_numpy(), flat_local_rate=rate)
        est.index = group.index
        parts.append(pd.concat([group[["cbsa_code", "occupation_code"]], est], axis=1))
    result = pd.concat(parts)
    result["tax_year"] = year

    conn.execute("DELETE FROM take_home WHERE tax_year = ?", (year,))
    cols = ["cbsa_code", "occupation_code", "tax_year", "salary"] + PARTS + ["take_home_pay"]
    conn.executemany(
        f"INSERT INTO take_home ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
        result[cols].astype(object).itertuples(index=False, name=None),
    )
    conn.commit()
    note = f"{year} tax rules, single filer"
    if len(skipped):
        note += f"; {skipped['cbsa_code'].nunique()} Puerto Rico metros skipped"
    return len(result), note
