"""Build a 2026 take-home pay table for every state using PolicyEngine US.

PolicyEngine (https://policyengine.org) is an open-source model of U.S. federal
and state tax law. For each state we calculate the taxes paid by a single filer
with no dependents, taking the standard deduction, earning wages only, at every
$1,000 step from $0 to $400,000.

Output: data/taxes/take_home_2026.csv (committed to the repo, so the pipeline
and website don't need PolicyEngine installed).

Usage (one-off, once a year when tax law changes):
    pip install policyengine-us
    python -m tools.build_tax_table
"""
import pandas as pd
from policyengine_us import Simulation

from pipeline.config import ROOT

YEAR = 2026
OUT = ROOT / "data" / "taxes" / f"take_home_{YEAR}.csv"
STATES = ["AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL", "GA", "HI", "ID", "IL",
          "IN", "IA", "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE",
          "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD",
          "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY"]


def state_table(state):
    situation = {
        "people": {"you": {"age": {YEAR: 35}}},
        "tax_units": {"tu": {"members": ["you"]}},
        "households": {"h": {"members": ["you"], "state_code": {YEAR: state}}},
        "families": {"f": {"members": ["you"]}},
        "spm_units": {"s": {"members": ["you"]}},
        "marital_units": {"m": {"members": ["you"]}},
        # "axes" asks PolicyEngine to repeat the calculation across a range of salaries
        "axes": [[{"name": "employment_income", "count": 401, "min": 0, "max": 400_000, "period": YEAR}]],
    }
    sim = Simulation(situation=situation)
    calc = lambda var: sim.calculate(var, YEAR)
    df = pd.DataFrame({
        "state": state,
        "salary": calc("employment_income"),
        "federal_income_tax": calc("income_tax"),
        "state_income_tax": calc("state_income_tax"),
        "payroll_tax": calc("employee_social_security_tax") + calc("employee_medicare_tax")
                       + calc("additional_medicare_tax"),
    }).round(0)
    df["take_home"] = df["salary"] - df["federal_income_tax"] - df["state_income_tax"] - df["payroll_tax"]
    return df


def main():
    table = pd.concat([state_table(s) for s in STATES], ignore_index=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    table.astype({c: int for c in table.columns if c != "state"}).to_csv(OUT, index=False)
    print(f"Wrote {len(table)} rows to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
