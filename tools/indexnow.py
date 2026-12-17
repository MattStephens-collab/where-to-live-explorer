"""Tell Bing (and other IndexNow search engines) which pages exist, right after a deploy.

IndexNow is a free protocol: we publish a key file at the site root (site/<key>.txt)
and POST our URLs with that key. Bing then crawls them sooner. Google doesn't use
IndexNow; it reads sitemap.xml through Search Console.

Run:  python tools/indexnow.py            (submits every URL in site/sitemap.xml)
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"
HOST = "wheretolivecalc.com"


def find_key():
    for f in SITE.glob("*.txt"):
        text = f.read_text().strip()
        if re.fullmatch(r"[0-9a-f]{32}", text) and f.stem == text:
            return text
    raise SystemExit("No IndexNow key file (site/<32 hex chars>.txt) found.")


def main():
    key = find_key()
    urls = re.findall(r"<loc>([^<]+)</loc>", (SITE / "sitemap.xml").read_text())
    body = json.dumps({"host": HOST, "key": key, "keyLocation": f"https://{HOST}/{key}.txt",
                       "urlList": urls[:10000]}).encode()
    req = urllib.request.Request("https://api.indexnow.org/indexnow", data=body,
                                 headers={"Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            print(f"IndexNow: submitted {len(urls)} URLs, HTTP {resp.status}")
    except urllib.error.HTTPError as err:
        # 202 = accepted, key not checked yet; 4xx = bad key or URLs. Never fail the deploy over it.
        print(f"IndexNow: HTTP {err.code} {err.reason}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
