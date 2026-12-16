"""Open the real site in headless Chrome at phone and desktop sizes and check that it works.

Runs in CI (RUN_BROWSER_TESTS=1). Locally: RUN_BROWSER_TESTS=1 pytest tests/test_browser.py
(set CHROME_PATH to use an installed Chrome instead of Playwright's own).
"""
import functools
import http.server
import os
import threading
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(os.environ.get("RUN_BROWSER_TESTS") != "1", reason="browser tests are opt-in")
SITE = Path(__file__).resolve().parents[1] / "site"


@pytest.fixture(scope="module")
def base_url():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(SITE))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/"
    server.shutdown()


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        kw = {"executable_path": os.environ["CHROME_PATH"]} if os.environ.get("CHROME_PATH") else {}
        b = p.chromium.launch(**kw)
        yield b
        b.close()


SIZES = {
    "iphone": dict(viewport={"width": 390, "height": 664}, is_mobile=True, has_touch=True),
    "desktop": dict(viewport={"width": 1280, "height": 900}),
}


@pytest.mark.parametrize("size", SIZES)
def test_list_city_sheet_and_compare(browser, base_url, size):
    ctx = browser.new_context(**SIZES[size])
    page = ctx.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base_url)
    rows = "#cards .mcard" if size == "iphone" else "#rows tr[data-cbsa]"
    page.wait_for_selector(rows)
    assert page.locator(rows).count() == 25

    # city sheet opens tall enough to read and scrolls to the end
    page.locator(rows).first.click()
    page.wait_for_selector("#detail[open]")
    box = page.locator("#detail").bounding_box()
    assert box["height"] > 0.6 * SIZES[size]["viewport"]["height"]
    page.click("#detail-close")

    # multi-measure ranking keeps the # column in order
    page.goto(base_url + "#rank=left,unemployment_12mo_avg")
    page.reload()
    page.wait_for_selector(rows)
    first = page.locator(rows).first.inner_text()
    assert "#1" in first or first.startswith("1")

    # compare view renders a table
    page.goto(base_url + "#view=compare&cmp=19740,12420")
    page.reload()
    page.wait_for_selector(".cmp-table")
    assert not errors, errors
    ctx.close()
