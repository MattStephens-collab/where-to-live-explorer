"""Checks on the 2026 tax grid and how the pipeline reads it."""
import numpy as np
import pytest

from pipeline import taxes


@pytest.fixture(scope="module")
def grid():
    year, g = taxes.load_grid()
    assert year == 2026
    return g


def test_grid_covers_every_state_both_filings(grid):
    states = set(grid["jurisdiction"])
    assert {"TX", "CA", "NY", "NYC", "DC", "MARION_COUNTY_IN"} <= states
    assert set(grid["filing"]) == {"single", "joint"}
    # every jurisdiction has the same salary points for each filing status
    counts = grid.groupby(["jurisdiction", "filing"]).size()
    assert counts.nunique() == 1


def test_no_state_income_tax_in_texas(grid):
    est = taxes.estimate(grid, "TX", np.array([50_000, 150_000]))
    assert (est["state_income_tax"] == 0).all()


def test_payroll_tax_is_7_65_percent_below_the_wage_base(grid):
    est = taxes.estimate(grid, "TX", np.array([50_000]))
    assert est["payroll_tax"].iloc[0] == pytest.approx(50_000 * 0.0765, abs=2)


def test_spot_checks_from_policyengine(grid):
    # values checked by hand when the grid was built (tools/build_tax_table.py)
    assert taxes.estimate(grid, "TX", np.array([50_000]))["federal_income_tax"].iloc[0] == pytest.approx(3_820, abs=2)
    assert taxes.estimate(grid, "NYC", np.array([100_000]))["local_income_tax"].iloc[0] == pytest.approx(3_175, abs=2)
    assert taxes.estimate(grid, "TX", np.array([100_000]), filing="joint")["federal_income_tax"].iloc[0] == pytest.approx(7_640, abs=2)


def test_taxes_rise_with_pay(grid):
    salaries = np.arange(20_000, 500_001, 10_000)
    for j in ["CA", "NY", "TX", "NYC"]:
        total = taxes.estimate(grid, j, salaries)[taxes.PARTS].sum(axis=1).to_numpy()
        assert (np.diff(total) > 0).all(), j


def test_flat_city_rate_is_added(grid):
    base = taxes.estimate(grid, "OH", np.array([100_000]))
    columbus = taxes.estimate(grid, "OH", np.array([100_000]), flat_local_rate=0.025)
    assert columbus["local_income_tax"].iloc[0] - base["local_income_tax"].iloc[0] == pytest.approx(2_500, abs=1)
    assert columbus["take_home_pay"].iloc[0] == pytest.approx(base["take_home_pay"].iloc[0] - 2_500, abs=1)


def test_jurisdiction_for_localities():
    assert taxes.jurisdiction_for("NY", {"method": "policyengine", "value": "in_nyc"}) == ("NYC", 0.0)
    assert taxes.jurisdiction_for("IN", {"method": "policyengine", "value": "MARION_COUNTY_IN"}) == ("MARION_COUNTY_IN", 0.0)
    assert taxes.jurisdiction_for("OH", {"method": "flat", "value": "0.025"}) == ("OH", 0.025)
    assert taxes.jurisdiction_for("TX", None) == ("TX", 0.0)


def test_localities_file_is_complete():
    loc = taxes.load_localities()
    assert loc["cbsa_code"].str.fullmatch(r"\d{5}").all()
    assert loc["cbsa_code"].is_unique
    assert loc["source"].str.startswith("http").all()
    flat = loc[loc["method"] == "flat"]["value"].astype(float)
    assert ((flat > 0) & (flat < 0.05)).all()
