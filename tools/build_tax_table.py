"""Build 2026 tax tables for every state (and modeled localities) with PolicyEngine US.

PolicyEngine (https://policyengine.org) is an open-source model of U.S. federal,
state and local tax law. For each "jurisdiction" we calculate federal income tax,
state income tax, local income tax and payroll tax (Social Security + Medicare)
across a grid of wage incomes, for two household types:

  single  one earner, no dependents, standard deduction
  joint   married couple filing jointly, no dependents, standard deduction,
          household wages split evenly between the two earners

Jurisdictions are the 50 states + DC, plus the localities in
data/taxes/localities.csv whose method is "policyengine" (New York City and
Indiana counties). Flat-rate city taxes (Ohio, Michigan, Pittsburgh, ...) are
applied on top later by pipeline/taxes.py and the website.

Output: data/taxes/tax_grid_2026.csv (committed, so the pipeline and website
don't need PolicyEngine installed).

Usage (once a year when tax law changes):
    pip install policyengine-us
    python -m tools.build_tax_table
"""
import csv

import numpy as np
import pandas as pd
from policyengine_us import Simulation

from pipeline.config import ROOT

YEAR = 2026
OUT = ROOT / "data" / "taxes" / f"tax_grid_{YEAR}.csv"
LOCALITIES = ROOT / "data" / "taxes" / "localities.csv"
STATES = ["AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL", "GA", "HI", "ID", "IL",
          "IN", "IA", "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE",
          "NV", "NH", "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD",
          "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY"]
# Salary grid: every $2,500 up to $150,000, then every $10,000 up to $500,000.
SEGMENTS = [(0, 150_000, 61), (160_000, 500_000, 35)]


def simulate(state, filing, lo, hi, count, household_extra=None):
    people = ["you"] if filing == "single" else ["you", "spouse"]
    axes = [{"name": "employment_income", "count": count, "period": YEAR, "index": i,
             "min": lo / len(people), "max": hi / len(people)} for i in range(len(people))]
    household = {"members": people, "state_code": {YEAR: state}}
    household.update(household_extra or {})
    situation = {
        "people": {p: {"age": {YEAR: 35}} for p in people},
        "tax_units": {"tu": {"members": people}},
        "households": {"h": household},
        "families": {"f": {"members": people}},
        "spm_units": {"s": {"members": people}},
        "marital_units": {"m": {"members": people}},
        "axes": [axes],  # vary both earners' wages together
    }
    sim = Simulation(situation=situation)
    tu = lambda v: sim.calculate(v, YEAR)  # tax-unit level, one value per grid point
    per = lambda v: sim.calculate(v, YEAR).reshape(count, len(people)).sum(axis=1)  # sum people
    local = tu("local_income_tax") + tu("local_occupational_tax")
    if state == "MD":  # Maryland county tax is levied with the state return
        local = local + tu("md_local_income_tax_before_refundable_credits")
    return pd.DataFrame({
        "salary": np.linspace(lo, hi, count),
        "federal_income_tax": tu("income_tax"),
        "state_income_tax": tu("state_income_tax"),
        "local_income_tax": local,
        "payroll_tax": per("employee_social_security_tax") + per("employee_medicare_tax")
                       + tu("additional_medicare_tax"),
    })


def jurisdictions():
    jobs = [(s, s, None) for s in STATES]
    with open(LOCALITIES) as f:
        for row in csv.DictReader(f):
            if row["method"] != "policyengine":
                continue
            if row["value"] == "in_nyc":
                jobs.append(("NYC", "NY", {"in_nyc": {YEAR: True}}))
            else:  # an Indiana county, e.g. MARION_COUNTY_IN
                jobs.append((row["value"], row["value"][-2:], {"county_str": {YEAR: row["value"]}}))
    return jobs


def main():
    frames = []
    for name, state, extra in jurisdictions():
        for filing in ("single", "joint"):
            for lo, hi, count in SEGMENTS:
                df = simulate(state, filing, lo, hi, count, extra)
                df.insert(0, "jurisdiction", name)
                df.insert(0, "filing", filing)
                frames.append(df)
        print("done", name)
    table = pd.concat(frames, ignore_index=True)
    num = [c for c in table.columns if c not in ("filing", "jurisdiction")]
    table[num] = table[num].round(0).astype(int)
    table.to_csv(OUT, index=False)
    print(f"Wrote {len(table):,} rows to {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
