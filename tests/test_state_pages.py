"""Checks for the state pages (analysis/state_pages.py)."""
import json
from pathlib import Path

from analysis import state_pages as sp

SITE = Path(__file__).resolve().parent.parent / "site"


def test_states_of_splits_multistate_metros():
    assert sp.states_of("Kansas City, MO-KS Metro Area") == ["MO", "KS"]
    assert sp.states_of("Denver-Aurora-Centennial, CO Metro Area") == ["CO"]


def test_multistate_metro_listed_in_each_state():
    for st in ("missouri", "kansas"):
        assert "Kansas City, MO-KS" in (SITE / "state" / st / "index.html").read_text()


def test_no_wage_tax_states_say_so():
    tax = json.loads((SITE / "data" / "taxes.json").read_text())
    assert round(sp.state_tax(tax, "TX", 60_000)) == 0
    assert "no state income tax on wages" in (SITE / "state" / "texas" / "index.html").read_text()
    assert sp.state_tax(tax, "CA", 100_000) > 0


def test_every_state_and_dc_and_pr_has_a_page():
    pages = {d.name for d in (SITE / "state").iterdir() if d.is_dir()}
    assert len(pages) == 52
