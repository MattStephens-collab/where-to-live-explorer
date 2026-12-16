"""Turn each median salary into 2026 take-home pay.

Uses data/taxes/take_home_YYYY.csv (built by tools/build_tax_table.py with
PolicyEngine US): taxes for a single filer in every state at every $1,000 of
salary. Salaries in between are linearly interpolated, which is accurate to a
few dollars because taxes change smoothly within each $1,000 step.
"""
import numpy as np
import pandas as pd

from pipeline.config import ROOT

TAX_DIR = ROOT / "data" / "taxes"
TAX_PARTS = ["federal_income_tax", "state_income_tax", "payroll_tax"]


def load_tax_table():
    files = sorted(TAX_DIR.glob("take_home_*.csv"))
    if not files:
        raise RuntimeError("No tax table in data/taxes/. Run: python -m tools.build_tax_table")
    path = files[-1]
    year = int(path.stem.split("_")[-1])
    return year, pd.read_csv(path)


def estimate_taxes(table, state, salaries):
    """Return a DataFrame of tax parts for each salary in one state."""
    st = table[table["state"] == state].sort_values("salary")
    out = {"salary": salaries}
    for part in TAX_PARTS:
        out[part] = np.interp(salaries, st["salary"], st[part]).round()
    df = pd.DataFrame(out)
    df["take_home_pay"] = df["salary"] - df[TAX_PARTS].sum(axis=1)
    return df


def run(conn):
    year, table = load_tax_table()
    wages = pd.read_sql(
        """SELECT w.cbsa_code, w.occupation_code, w.median_annual_wage AS salary, m.tax_state
           FROM wages w JOIN metros m USING (cbsa_code)
           WHERE w.year = (SELECT MAX(year) FROM wages) AND w.median_annual_wage IS NOT NULL""",
        conn,
    )
    # Puerto Rico has its own tax system that the model doesn't cover; leave it blank.
    known = set(table["state"])
    skipped = wages[~wages["tax_state"].isin(known)]
    wages = wages[wages["tax_state"].isin(known)]

    parts = []
    for state, group in wages.groupby("tax_state"):
        est = estimate_taxes(table, state, group["salary"].to_numpy())
        est.index = group.index
        parts.append(pd.concat([group[["cbsa_code", "occupation_code"]], est], axis=1))
    result = pd.concat(parts)
    result["tax_year"] = year

    conn.execute("DELETE FROM take_home WHERE tax_year = ?", (year,))
    cols = ["cbsa_code", "occupation_code", "tax_year", "salary"] + TAX_PARTS + ["take_home_pay"]
    conn.executemany(
        f"INSERT INTO take_home ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})",
        result[cols].astype(object).itertuples(index=False, name=None),
    )
    conn.commit()
    note = f"{year} tax rules"
    if len(skipped):
        note += f"; {skipped['cbsa_code'].nunique()} Puerto Rico metros skipped"
    return len(result), note
