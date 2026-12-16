"""Checks for the remote-worker pages' math (analysis/remote_pages.py)."""
import json

from analysis import remote_pages as rp
from pipeline.config import ROOT

DATA = ROOT / "site" / "data"


def load():
    return json.loads((DATA / "metros.json").read_text())["metros"], json.loads((DATA / "taxes.json").read_text())


def test_interp_matches_grid_points_and_midpoints():
    xs, ys = [0, 10, 20], [0, 5, 15]
    assert rp.interp(xs, ys, 10) == 5
    assert rp.interp(xs, ys, 15) == 10
    assert rp.interp(xs, ys, 30) == 25  # extends the last slope, like site/app.js


def test_ranked_best_first_and_left_adds_up():
    metros, tax = load()
    rows = rp.rows_for(100_000, metros, tax)
    assert len(rows) > 100
    assert all(a["left"] >= b["left"] for a, b in zip(rows, rows[1:]))
    r = rows[0]
    assert abs(100_000 - r["tax"] - r["rent"] * 12 - r["left"]) < 0.01
    assert all(m["m"]["population"] >= rp.MIN_POP for m in rows)


def test_city_tax_is_added_where_a_city_has_one():
    metros, tax = load()
    by = {m["cbsa_code"]: m for m in metros}
    philly = rp.taxes_single(by["37980"], 100_000, tax)   # Philadelphia: 3.74% wage tax
    assert philly["local"] >= 0.0374 * 100_000 - 1
    # Texas has no state or city income tax
    dallas = rp.taxes_single(by["19100"], 100_000, tax)
    assert dallas["state"] == 0 and dallas["local"] == 0
