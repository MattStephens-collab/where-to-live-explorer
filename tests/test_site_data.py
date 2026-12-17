"""Checks on the files the website loads (site/data), so a bad export can't ship."""
import json
import math
from pathlib import Path

import pytest

DATA = Path(__file__).resolve().parents[1] / "site" / "data"


def load(name):
    # json.loads accepts NaN, which browsers reject, so refuse it here
    return json.loads((DATA / name).read_text(), parse_constant=lambda c: pytest.fail(f"{name} contains {c}"))


def test_metros():
    m = load("metros.json")
    metros = m["metros"]
    assert len(metros) >= 380
    codes = [x["cbsa_code"] for x in metros]
    assert len(set(codes)) == len(codes)
    for x in metros:
        assert x["population"] > 0
        assert "unemployment_history" not in x  # lives in details/<cbsa>.json, loaded on demand
    assert set(m["sources"]) >= {"census_acs_5yr", "bls_wages", "hud_fmr", "tax_year", "bea_rpp"}


def test_every_metro_has_a_details_file_with_history():
    metros = load("metros.json")["metros"]
    lengths = set()
    for x in metros:
        d = load(f"details/{x['cbsa_code']}.json")
        lengths.add(len(d["unemployment_history"]))
    assert len(lengths) == 1  # every metro's months line up


def test_rents_and_prices_are_plausible():
    for x in load("metros.json")["metros"]:
        if x["fmr_1br"] is not None:
            assert 400 < x["fmr_1br"] < 5000, x["name"]
            assert x["fmr_2br"] >= x["fmr_1br"], x["name"]
        if x["rpp_all"] is not None:
            assert 75 < x["rpp_all"] < 130, x["name"]


def test_every_job_has_a_file_with_the_listed_fields():
    occ = load("occupations.json")
    assert any(j["code"] == "000000" for j in occ["jobs"])
    for j in occ["jobs"][:50]:
        data = load(f"jobs/{j['code']}.json")
        assert "median_annual_wage" in data["fields"]
        assert all(len(v) == len(data["fields"]) for v in data["metros"].values())


def test_tax_table_lines_up():
    t = load("taxes.json")
    n = len(t["salary"])
    assert t["salary"] == sorted(t["salary"])
    for jur in t["jurisdictions"].values():
        for filing in ("single", "joint"):
            for part in ("federal", "state", "local", "payroll"):
                assert len(jur[filing][part]) == n
    for cbsa, loc in t["localities"].items():
        assert ("rate" in loc) != ("jurisdiction" in loc)
        if "jurisdiction" in loc:
            assert loc["jurisdiction"] in t["jurisdictions"]


def test_map_points_match_metros():
    mp = load("map.json")
    codes = {x["cbsa_code"] for x in load("metros.json")["metros"]}
    assert set(mp["points"]) <= codes
    assert len(mp["points"]) >= 380
    for x, y in mp["points"].values():
        assert 0 <= x <= mp["width"] and 0 <= y <= mp["height"]
        assert not math.isnan(x)
