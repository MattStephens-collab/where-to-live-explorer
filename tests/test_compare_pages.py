"""Checks for the city-vs-city pages (analysis/compare_pages.py)."""
import re
from pathlib import Path

from analysis import compare_pages as cp

SITE = Path(__file__).resolve().parent.parent / "site"


def money(text):
    return int(text.replace("$", "").replace(",", "").replace("−", "-"))


def test_label_uses_first_city_and_state():
    assert cp.label("Denver-Aurora-Centennial, CO Metro Area") == "Denver, CO"
    assert cp.label("Washington-Arlington-Alexandria, DC-VA-MD-WV Metro Area") == "Washington, DC"
    assert cp.label("St. Louis, MO-IL Metro Area") == "St. Louis, MO"


def test_one_page_per_pair_in_alphabetical_order():
    pairs = [d.name for d in (SITE / "compare").iterdir() if d.is_dir()]
    n = cp.TOP_N
    assert len(pairs) == n * (n - 1) // 2
    for p in pairs:
        a, b = p.split("-vs-")
        assert a < b, p


def test_left_over_equals_take_home_minus_a_year_of_rent():
    text = (SITE / "compare" / "austin-tx-vs-denver-co" / "index.html").read_text()
    cells = lambda label: re.search(re.escape(label) + r".*?</td><td[^>]*>([^<]+)</td><td[^>]*>([^<]+)</td>", text).groups()  # noqa: E731
    take = cells("Take-home pay after")
    rent = cells("1-bedroom rent / mo")
    left = cells("Left a year after taxes and 1-bedroom rent")
    for i in range(2):
        assert abs(money(take[i]) - 12 * money(rent[i]) - money(left[i])) <= 1


def test_big_city_pages_link_to_their_comparisons():
    text = (SITE / "city" / "denver-aurora-centennial-co" / "index.html").read_text()
    assert "../../compare/austin-tx-vs-denver-co/" in text
    small = (SITE / "city" / "abilene-tx" / "index.html").read_text()
    assert "/compare/" not in small.split("<footer>")[0].split("</nav>")[1]
