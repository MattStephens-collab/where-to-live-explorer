"""Search-engine basics on the published pages: valid structured data, canonicals, sitemap."""
import json
import re
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"


def pages():
    return [p for p in SITE.rglob("*.html") if p.name != "404.html" and not p.name.startswith("google")]


def test_every_page_has_canonical_and_valid_structured_data():
    for p in pages():
        text = p.read_text()
        assert 'rel="canonical"' in text, p
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, re.S):
            json.loads(block)


def test_sitemap_lists_indexable_pages_only():
    locs = set(re.findall(r"<loc>([^<]+)</loc>", (SITE / "sitemap.xml").read_text()))
    for p in pages():
        rel = p.relative_to(SITE).as_posix()
        if not rel.endswith("index.html"):
            continue
        url = "https://wheretolivecalc.com/" + rel[: -len("index.html")]
        if "noindex" in p.read_text():
            assert url not in locs, url
        else:
            assert url in locs, url


def test_indexnow_key_file_matches_its_name():
    keys = [f for f in SITE.glob("*.txt") if re.fullmatch(r"[0-9a-f]{32}", f.stem)]
    assert len(keys) == 1 and keys[0].read_text().strip() == keys[0].stem


def test_ranked_pages_have_an_item_list_that_matches_the_table():
    text = (SITE / "rankings" / "cheapest-rent" / "index.html").read_text()
    blocks = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)]
    lists = [b for b in blocks if b["@type"] == "ItemList"]
    assert len(lists) == 1
    first_row = re.search(r'<tbody><tr><td>1</td><td><a href="\.\./\.\./city/([^/]+)/"', text).group(1)
    assert lists[0]["itemListElement"][0]["url"].endswith(f"/city/{first_row}/")
    assert lists[0]["numberOfItems"] == len(lists[0]["itemListElement"])


def test_lastmod_only_moves_when_a_page_changes():
    from analysis import build_pages as bp
    url = f"{bp.SITE_URL}/city/denver-aurora-centennial-co/"
    old = {url: "2026-01-01"}
    bp.CHANGED.clear()
    assert bp.lastmod(url, old) == "2026-01-01"          # same HTML as before: keep the old date
    bp.CHANGED.add("city/denver-aurora-centennial-co/index.html")
    assert bp.lastmod(url, old) == bp.TODAY             # HTML changed: today
    assert bp.lastmod(f"{bp.SITE_URL}/state/new-page/", old) == bp.TODAY   # new page: today
    bp.CHANGED.clear()


def test_footer_shows_data_date_not_build_date():
    text = (SITE / "city" / "denver-aurora-centennial-co" / "index.html").read_text()
    assert "Data updated " in text and "Updated 20" not in text
