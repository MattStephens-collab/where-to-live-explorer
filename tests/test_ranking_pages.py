"""Checks for the ranking list pages (analysis/ranking_pages.py)."""
import re
from pathlib import Path

from analysis import ranking_pages as rp

SITE = Path(__file__).resolve().parent.parent / "site"


def key_values(text):
    vals = re.findall(r'<td class="key">([^<]+)</td>', text)
    return [float(v.replace("$", "").replace(",", "").replace("%", "").replace("×", "")) for v in vals if v != "—"]


def test_salary_needed_is_rent_over_30_percent():
    assert rp.salary_needed(1500) == 60_000


def test_every_list_is_sorted_by_its_one_number():
    for key, _, _, col, asc, *_ in rp.lists(2026, 2026, 2025, 2025):
        vals = key_values((SITE / "rankings" / key / "index.html").read_text())
        assert len(vals) > 50, key
        assert vals == sorted(vals, reverse=not asc), key


def test_city_page_shows_salary_needed():
    text = (SITE / "city" / "denver-aurora-centennial-co" / "index.html").read_text()
    assert "$70,160" in text and "salary for a 1-bedroom at 30% of pay" in text   # $1,754 x 12 / 0.30
