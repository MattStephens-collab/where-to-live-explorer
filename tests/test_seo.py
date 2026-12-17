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
