"""Checks for the optional revenue settings (site/support.json + site/support.js).

The rules they protect: everything ships switched off, a switched-on paid link must be a real
https link, and every paid link is shown with the disclosure line and rel="sponsored".
"""
import json
import os
from pathlib import Path

import pytest

SITE = Path(__file__).resolve().parents[1] / "site"
CONFIG = json.loads((SITE / "support.json").read_text())


def test_config_shape():
    assert CONFIG["disclosure"].strip(), "paid links need a disclosure line"
    ids = [link["id"] for link in CONFIG["city_links"]]
    assert len(ids) == len(set(ids))
    for link in CONFIG["city_links"]:
        assert isinstance(link["enabled"], bool)
        assert link["label"].strip()
        if link["enabled"]:
            assert link["url"].startswith("https://"), f"{link['id']} is on but has no https link"


def test_paid_links_ship_switched_off():
    # The shop link (product_url) is the site's own product, not a paid partner link.
    assert not CONFIG["tips_url"] and not CONFIG["newsletter_url"]
    assert not any(link["enabled"] for link in CONFIG["city_links"])


def test_support_js_marks_paid_links():
    js = (SITE / "support.js").read_text()
    assert 'rel="sponsored noopener nofollow"' in js
    assert "partner-disclosure" in js


# ---- in a real browser (opt-in, like tests/test_browser.py) ----
browser_only = pytest.mark.skipif(os.environ.get("RUN_BROWSER_TESTS") != "1", reason="browser tests are opt-in")


@pytest.fixture(scope="module")
def site():
    import functools
    import http.server
    import threading
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(SITE))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/"
    server.shutdown()


def open_first_city(browser, url, config=None):
    page = browser.new_page(viewport={"width": 1280, "height": 900})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    if config is not None:
        page.route("**/support.json*", lambda route: route.fulfill(json=config))
    page.goto(url)
    page.wait_for_selector("#rows tr[data-cbsa]")
    page.locator("#rows tr[data-cbsa]").first.click()
    page.wait_for_selector("#detail[open]")
    page.wait_for_timeout(300)
    return page, errors


@browser_only
def test_switched_off_by_default(site):
    from playwright.sync_api import sync_playwright
    config = json.loads(json.dumps(CONFIG))
    config.update(tips_url="", newsletter_url="", product_url="")
    with sync_playwright() as p:
        b = p.chromium.launch(**({"executable_path": os.environ["CHROME_PATH"]} if os.environ.get("CHROME_PATH") else {}))
        page, errors = open_first_city(b, site, config)
        assert page.locator("#detail-partners").is_hidden()
        assert page.locator("footer [data-support-links]").is_hidden()
        assert not errors, errors
        b.close()


@browser_only
def test_switched_on_shows_labeled_links(site):
    from playwright.sync_api import sync_playwright
    config = json.loads(json.dumps(CONFIG))
    config["tips_url"] = "https://example.com/tip"
    config["city_links"][0].update(enabled=True, url="https://example.com/move?to={city}")
    with sync_playwright() as p:
        b = p.chromium.launch(**({"executable_path": os.environ["CHROME_PATH"]} if os.environ.get("CHROME_PATH") else {}))
        page, errors = open_first_city(b, site, config)
        box = page.locator("#detail-partners")
        assert box.is_visible()
        link = box.locator("a").first
        assert link.get_attribute("rel") == "sponsored noopener nofollow"
        assert link.get_attribute("href").startswith("https://example.com/move?to=")
        assert config["disclosure"] in box.inner_text()
        assert box.locator("a").count() == 1  # links still switched off stay hidden
        page.click("#detail-close")
        assert page.locator('footer [data-support-links] a[data-support="tips"]').inner_text() == config["tips_label"]
        assert not errors, errors
        b.close()
