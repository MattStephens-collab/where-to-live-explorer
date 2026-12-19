"""Build plain HTML pages that search engines can read, plus sitemap.xml.

The main site draws everything with JavaScript, which search engines index
poorly. These pages put the real numbers straight into the HTML:

  site/best-cities/<job>/      "Best cities for <job>": metros ranked by money left
                               after 2026 taxes and 1-bedroom rent (single filer)
  site/city/<metro>/           a profile of one metro: pay, taxes, rent, prices,
                               unemployment, best-paid and most common jobs
  site/remote/<salary>/        "Best cities for remote workers earning $X" (analysis/remote_pages.py)
  site/compare/<a>-vs-<b>/     two of the largest metros side by side (analysis/compare_pages.py)
  site/best-cities/, site/city/  index pages linking to all of the above
  site/sitemap.xml, site/robots.txt

Every figure comes from the database the pipeline builds (BLS, Census, HUD, BEA,
PolicyEngine taxes). Run after the pipeline:
    python -m analysis.build_pages
Set SITE_URL to change the address used in links (e.g. after adding a custom domain).
"""
import html
import json
import os
import re
import shutil
from datetime import date

import pandas as pd

from pipeline.db import connect
from pipeline.config import ROOT

from analysis import compare_pages, ranking_pages, remote_pages, state_pages

SITE = ROOT / "site"
SITE_URL = os.environ.get("SITE_URL", "https://wheretolivecalc.com").rstrip("/")
MIN_WORKERS = 100   # same default as the site's "jobs in your field" must-have
MIN_METROS = 5      # a job page needs at least this many metros to rank
INDEX_METROS = 15   # smaller job pages are published but kept out of search results (noindex),
                    # since Google demotes thin, near-duplicate pages
TOP_N = 25
# Usage counts: these pages use the same setting as the home page's wtl-analytics tag.
_m = re.search(r'<meta name="wtl-analytics" content="([^"]*)">', (SITE / "index.html").read_text())
ANALYTICS = _m.group(1) if _m else ""
TODAY = date.today().isoformat()
GENERATED = ("best-cities", "city", "compare", "rankings", "state", "remote")
# Pages as they were before this build, so the sitemap's <lastmod> only moves when a page really changes
# (Google stops trusting lastmod on sites where it changes on every rebuild).
OLD_PAGES = {}
CHANGED = set()

e = html.escape


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:80]


def money(v):
    if v is None or pd.isna(v):
        return "—"
    return ("−$" if v < 0 else "$") + f"{abs(round(v)):,}"


def short(name):
    return name.replace(" Metro Area", "")


SECTIONS = {"best-cities": "Best cities by job", "city": "City profiles", "compare": "Compare cities", "rankings": "Rankings", "state": "States",
            "remote": "Remote workers", "about": "About"}


def breadcrumbs(canonical, name):
    """schema.org BreadcrumbList, so search results can show Home > Section > Page."""
    items = [("Where-to-Live Explorer", f"{SITE_URL}/")]
    parts = [p for p in canonical.split("/") if p]
    if parts:
        items.append((SECTIONS.get(parts[0], parts[0]), f"{SITE_URL}/{parts[0]}/"))
    if len(parts) > 1:
        items.append((name, f"{SITE_URL}/{canonical}"))
    data = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": n, "item": u} for i, (n, u) in enumerate(items, 1)]}
    # "</" can't appear inside a script tag
    return json.dumps(data, separators=(",", ":")).replace("</", "<\\/")


def item_list(name, items):
    """schema.org ItemList for a ranked list: [(name, absolute url), ...] in rank order."""
    data = {"@context": "https://schema.org", "@type": "ItemList", "name": name,
            "numberOfItems": len(items),
            "itemListElement": [{"@type": "ListItem", "position": i, "name": n, "url": u} for i, (n, u) in enumerate(items, 1)]}
    return json.dumps(data, separators=(",", ":")).replace("</", "<\\/")


def page(title, description, canonical, body, depth, index=True, name=None, ranked=None):
    """ranked: optional (list name, [(item name, absolute url), ...]) -> adds an ItemList block."""
    up = "../" * depth
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{e(title)}</title>
<meta name="description" content="{e(description)}">
<link rel="canonical" href="{SITE_URL}/{canonical}">{"" if index else chr(10) + '<meta name="robots" content="noindex, follow">'}
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(description)}">
<meta property="og:image" content="{SITE_URL}/og-image.png">
<meta property="og:type" content="article">
<meta property="og:url" content="{SITE_URL}/{canonical}">
<meta property="og:site_name" content="Where-to-Live Explorer">
<meta name="twitter:card" content="summary_large_image">
<script type="application/ld+json">{breadcrumbs(canonical, name or title)}</script>{
    chr(10) + '<script type="application/ld+json">' + item_list(*ranked) + '</script>' if ranked else ""}
<link rel="icon" href="{up}favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{up}apple-touch-icon.png">
<link rel="stylesheet" href="{up}styles.css">
<link rel="stylesheet" href="{up}pages.css">
<meta name="wtl-analytics" content="{e(ANALYTICS)}">
<script src="{up}analytics.js" defer></script>
</head>
<body>
<div class="wrap page">
<nav class="crumbs"><a href="{up}">Where-to-Live Explorer</a> · <a href="{up}best-cities/">Best cities by job</a> · <a href="{up}city/">City profiles</a> · <a href="{up}compare/">Compare cities</a> · <a href="{up}rankings/">Rankings</a> · <a href="{up}remote/">Remote workers</a></nav>
{body}
<footer><p>Data: BLS Occupational Employment &amp; Wage Statistics (May {WAGE_YEAR}), BLS unemployment, HUD FY{FMR_YEAR} Fair Market Rents,
Census ACS 5-year, BEA Regional Price Parities ({RPP_YEAR}), {TAX_YEAR} taxes via PolicyEngine US. Data updated {DATA_DATE}.
<a href="{up}#how">How the numbers work</a> · <a href="https://github.com/MattStephens-collab/where-to-live-explorer">Source code</a></p></footer>
</div>
</body>
</html>
"""


def job_page(code, name, rows, related=()):
    rows = rows.sort_values("left_after_tax_and_fmr_1br", ascending=False)
    top = rows.head(TOP_N)
    best, n = top.iloc[0], len(rows)
    highest = rows.sort_values("median_annual_wage", ascending=False).iloc[0]
    title = f"Best cities for {name} in {TAX_YEAR}: pay after taxes and rent"
    desc = (f"For {name.lower()}, {short(best['name'])} leaves the most after {TAX_YEAR} taxes and rent: "
            f"{money(best['left_after_tax_and_fmr_1br'])} a year, best of {n} U.S. metros.")
    trs = "".join(
        f"<tr><td>{i}</td><td><a href=\"../../city/{slug(short(r['name']))}/\">{e(short(r['name']))}</a></td>"
        f"<td>{'≥' if r['median_top_coded'] else ''}{money(r['median_annual_wage'])}</td><td>{money(r['take_home_pay'])}</td>"
        f"<td>{money(r['fmr_1br'])}</td><td class=\"key\">{money(r['left_after_tax_and_fmr_1br'])}</td>"
        f"<td>{int(r['employment']):,}</td></tr>"
        for i, (_, r) in enumerate(top.iterrows(), 1))
    body = f"""
<h1>Best cities for {e(name)}</h1>
<p class="lede">Ranked by what a typical worker keeps after {TAX_YEAR} federal, state, city and payroll taxes and a year of rent
for a 1-bedroom apartment. Among {n} metro areas with at least {MIN_WORKERS} people in this job,
<b>{e(short(best['name']))}</b> comes out on top with <b>{money(best['left_after_tax_and_fmr_1br'])}</b> a year left over.
The highest pay before taxes is in {e(short(highest['name']))} ({money(highest['median_annual_wage'])}).</p>
<p><a class="btn primary" href="../../#job={code}">Rank cities with your own salary, household and must-haves →</a></p>
<div class="table-wrap always"><table class="ptable">
<thead><tr><th>#</th><th>Metro area</th><th>Median pay</th><th class="opt">Take-home</th><th>Rent / mo</th><th>Left / yr</th><th class="opt">Workers</th></tr></thead>
<tbody>{trs}</tbody></table></div>
<p class="hint">Single filer, standard deduction, living in the main city. Rent is HUD's FY{FMR_YEAR} 1-bedroom Fair Market Rent.
Median pay is the middle of the range: half of workers earn more, half less. "≥" marks pay that BLS caps at its top reporting level.</p>
{related_links("Related jobs", [(n2, f"../../best-cities/{slug(n2)}/") for n2 in related])}
"""
    ranked = (f"Best cities for {name}", [(short(r["name"]), f"{SITE_URL}/city/{slug(short(r['name']))}/") for _, r in top.iterrows()])
    return page(title, desc, f"best-cities/{slug(name)}/", body, 2, index=n >= INDEX_METROS, name=name, ranked=ranked)


def related_links(heading, links):
    if not links:
        return ""
    return f"<h2>{e(heading)}</h2><ul class=\"linklist\">" + "".join(
        f'<li><a href="{u}">{e(n)}</a></li>' for n, u in links) + "</ul>"


def city_page(m, jobs_here, local, nearby=(), compares=()):
    name = short(m["name"])
    allj = jobs_here[jobs_here["occupation_code"] == "000000"]
    a = allj.iloc[0] if len(allj) else None
    eligible = jobs_here[(jobs_here["occupation_code"] != "000000") & (jobs_here["employment"] >= MIN_WORKERS)]
    best_paid = eligible.sort_values("median_annual_wage", ascending=False).head(10)
    common = eligible.sort_values("employment", ascending=False).head(10)
    rpp = m["rpp_all"]
    price_txt = ("about the U.S. average" if pd.notna(rpp) and abs(rpp - 100) < 0.5 else
                 f"{abs(rpp - 100):.0f}% {'above' if rpp > 100 else 'below'} the U.S. average" if pd.notna(rpp) else "not published")
    title = f"{name}: cost of living, pay after taxes and rent ({TAX_YEAR})"
    lead_num = money(a["left_after_tax_and_fmr_1br"]) if a is not None and pd.notna(a["left_after_tax_and_fmr_1br"]) else None
    desc = (f"In {name}, the typical worker earns {money(m['median_wage_all_jobs'])} and keeps {lead_num} a year after taxes and rent. "
            f"1-bedroom rent {money(m['fmr_1br'])}/mo, prices {price_txt}." if lead_num else
            f"{name}: pay, rent, prices and jobs from government data.")

    def job_rows(df):
        return "".join(
            f"<tr><td><a href=\"../../best-cities/{slug(r['occupation_name'])}/\">{e(r['occupation_name'])}</a></td>"
            f"<td>{money(r['median_annual_wage'])}</td><td>{money(r['left_after_tax_and_fmr_1br'])}</td><td class=\"opt\">{int(r['employment']):,}</td></tr>"
            for _, r in df.iterrows())

    stat = lambda v, label: f'<div class="stat"><b>{v}</b><span>{label}</span></div>'
    local_txt = f"<p class=\"hint\">Includes {e(local)} local income tax for people living in the city.</p>" if local else ""
    local_txt += ("<p class=\"hint\">\"Salary for a 1-bedroom\" is the gross pay at which a year of 1-bedroom rent is 30% of income; "
                  "HUD counts households paying more than that for housing as cost burdened. "
                  "<a href=\"../../rankings/salary-needed/\">Compare big cities</a>.</p>")
    unemp = f"{m['unemployment_12mo_avg']:.1f}%" if pd.notna(m["unemployment_12mo_avg"]) else "—"
    body = f"""
<h1>{e(name)}</h1>
<p class="lede">{int(m['population']):,} people. A typical worker here earns <b>{money(m['median_wage_all_jobs'])}</b>{
    f" and keeps <b>{lead_num}</b> a year after {TAX_YEAR} taxes and a 1-bedroom rent" if lead_num else ""}.
Prices overall are {price_txt}.</p>
<p><a class="btn primary" href="../../#city={m['cbsa_code']}">See the full breakdown for your job and salary →</a></p>
<div class="stats">
{stat(money(m['fmr_1br']), f"1-bedroom rent / mo (HUD FY{FMR_YEAR})")}
{stat(money(m['fmr_2br']), "2-bedroom rent / mo")}
{stat(f"{rpp:.1f}" if pd.notna(rpp) else "—", f"price level, U.S. = 100 (BEA {RPP_YEAR})")}
{stat(unemp, "unemployment, 12-month average")}
{stat(money(m['median_home_value']), "median home value")}
{stat(money(a['take_home_pay']) if a is not None else "—", "typical take-home pay, single")}
{stat(money(ranking_pages.salary_needed(m['fmr_1br'])) if pd.notna(m['fmr_1br']) else "—", "salary for a 1-bedroom at 30% of pay")}
</div>
{local_txt}
<h2>Best-paid jobs in {e(name)}</h2>
<div class="table-wrap always"><table class="ptable"><thead><tr><th>Job</th><th>Median pay</th><th>Left after taxes &amp; rent</th><th class="opt">Workers</th></tr></thead>
<tbody>{job_rows(best_paid)}</tbody></table></div>
<h2>Most common jobs in {e(name)}</h2>
<div class="table-wrap always"><table class="ptable"><thead><tr><th>Job</th><th>Median pay</th><th>Left after taxes &amp; rent</th><th class="opt">Workers</th></tr></thead>
<tbody>{job_rows(common)}</tbody></table></div>
<p class="hint">Jobs with at least {MIN_WORKERS} workers here. Single filer, standard deduction, 1-bedroom Fair Market Rent.</p>
{related_links(f"Compare {compare_pages.label(m['name'])} with", [(f"vs {n2}", u) for n2, u in compares])}
{related_links(f"Other metro areas in {state_name(m)}", [(n2, f"../../city/{slug(n2)}/") for n2 in nearby])}
<p><a href="../../state/{slug(state_pages.STATES.get(state_name(m), state_name(m)))}/">All {e(state_pages.STATES.get(state_name(m), state_name(m)))} metro areas side by side →</a></p>
"""
    return page(title, desc, f"city/{slug(name)}/", body, 2, name=name)


def state_name(m):
    return short(m["name"]).split(", ")[-1].split("-")[0]


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    rel = path.relative_to(SITE).as_posix()
    if OLD_PAGES.get(rel) != text:
        CHANGED.add(rel)
    path.write_text(text)


def snapshot_old_pages():
    """Remember every generated page and the old sitemap dates before the folders are rebuilt."""
    for d in GENERATED:
        for f in (SITE / d).rglob("index.html"):
            OLD_PAGES[f.relative_to(SITE).as_posix()] = f.read_text()
    old = (SITE / "sitemap.xml").read_text() if (SITE / "sitemap.xml").exists() else ""
    return dict(re.findall(r"<loc>([^<]+)</loc><lastmod>([^<]+)</lastmod>", old))


def lastmod(url, old_dates):
    """Today if the page is new or its HTML changed in this build; otherwise the date it last changed."""
    rel = url[len(SITE_URL) + 1:] + "index.html"
    if rel.split("/")[0] in GENERATED and (rel in CHANGED or url not in old_dates):
        return TODAY
    return old_dates.get(url, TODAY)


def main():
    global WAGE_YEAR, FMR_YEAR, RPP_YEAR, TAX_YEAR, DATA_DATE
    DATA_DATE = json.loads((SITE / "data" / "metros.json").read_text())["generated"]
    old_dates = snapshot_old_pages()
    conn = connect()
    WAGE_YEAR = conn.execute("SELECT MAX(year) FROM wages").fetchone()[0]
    FMR_YEAR = conn.execute("SELECT MAX(year) FROM fair_market_rents").fetchone()[0]
    RPP_YEAR = conn.execute("SELECT MAX(year) FROM price_parities").fetchone()[0]
    TAX_YEAR = conn.execute("SELECT MAX(tax_year) FROM take_home").fetchone()[0]
    metros = pd.read_sql("SELECT * FROM metro_summary", conn)
    mj = pd.read_sql("""SELECT cbsa_code, name, occupation_code, occupation_name, employment, median_annual_wage,
                               median_top_coded, take_home_pay, fmr_1br, left_after_tax_and_fmr_1br
                        FROM metro_job WHERE median_annual_wage IS NOT NULL""", conn)
    conn.close()

    for d in ("best-cities", "city", "compare", "rankings", "state"):
        shutil.rmtree(SITE / d, ignore_errors=True)
    urls = [f"{SITE_URL}/", f"{SITE_URL}/best-cities/", f"{SITE_URL}/city/"]

    # City-vs-city pages for the largest metros (city pages link to them, so build first)
    cmp_urls, cmp_links = compare_pages.build(page, write, SITE, SITE_URL, (TAX_YEAR, FMR_YEAR, RPP_YEAR, WAGE_YEAR),
                                              slug, short, money, e, metros, mj)

    # Job pages
    ranked = mj[(mj["occupation_code"] != "000000") & (mj["employment"] >= MIN_WORKERS)
                & mj["left_after_tax_and_fmr_1br"].notna()]
    job_links = []
    groups = ranked.groupby(["occupation_code", "occupation_name"])
    published = {code: (name, int(rows["employment"].sum())) for (code, name), rows in groups if len(rows) >= MIN_METROS}
    for (code, name), rows in groups:
        if len(rows) < MIN_METROS:
            continue
        # Related jobs: the biggest other jobs in the same BLS major group (first 2 digits of the code)
        related = [n2 for c2, (n2, w2) in sorted(published.items(), key=lambda kv: -kv[1][1])
                   if c2 != code and c2[:2] == code[:2]][:8]
        write(SITE / "best-cities" / slug(name) / "index.html", job_page(code, name, rows, related))
        if len(rows) >= INDEX_METROS:
            urls.append(f"{SITE_URL}/best-cities/{slug(name)}/")
        job_links.append((name, int(rows["employment"].sum())))

    # City pages
    local = dict(pd.read_csv(ROOT / "data" / "taxes" / "localities.csv", dtype=str)[["cbsa_code", "locality"]].values)
    city_links = []
    metros["_state"] = metros.apply(state_name, axis=1)
    for _, m in metros.iterrows():
        jobs_here = mj[mj["cbsa_code"] == m["cbsa_code"]]
        # Other metros in the same state, biggest first (internal links help people and search engines)
        same = metros[(metros["_state"] == m["_state"]) & (metros["cbsa_code"] != m["cbsa_code"])]
        nearby = [short(n) for n in same.sort_values("population", ascending=False)["name"].head(12)]
        write(SITE / "city" / slug(short(m["name"])) / "index.html",
              city_page(m, jobs_here, local.get(m["cbsa_code"]), nearby, cmp_links.get(m["cbsa_code"], [])))
        urls.append(f"{SITE_URL}/city/{slug(short(m['name']))}/")
        city_links.append(short(m["name"]))

    # Index pages
    jl = "".join(f'<li><a href="{slug(n)}/">{e(n)}</a> <span class="muted">{w:,} workers</span></li>'
                 for n, w in sorted(job_links))
    write(SITE / "best-cities" / "index.html", page(
        f"Best cities for {len(job_links)} jobs ({TAX_YEAR})",
        f"Where each of {len(job_links)} jobs leaves you the most after {TAX_YEAR} taxes and rent, from government data.",
        "best-cities/", f"<h1>Best cities by job</h1><p class=\"lede\">Pick a job to see the metro areas where a typical worker keeps "
        f"the most after {TAX_YEAR} taxes and rent.</p><ul class=\"linklist\">{jl}</ul>", 1))
    by_state = {}
    for n in city_links:
        by_state.setdefault(n.split(", ")[-1].split("-")[0], []).append(n)
    cl = "".join(f"<h2><a href=\"../state/{slug(state_pages.STATES.get(st, st))}/\">{e(state_pages.STATES.get(st, st))}</a></h2><ul class=\"linklist\">" + "".join(
        f'<li><a href="{slug(n)}/">{e(n)}</a></li>' for n in sorted(names)) + "</ul>" for st, names in sorted(by_state.items()))
    write(SITE / "city" / "index.html", page(
        f"Cost of living and pay in {len(city_links)} U.S. metro areas",
        "Rent, prices, taxes, pay and jobs for every U.S. metro area, from government data.",
        "city/", f"<h1>City profiles</h1><p class=\"lede\">Rent, prices, taxes, pay and jobs for every metro area, grouped by state.</p>{cl}", 1))

    urls += cmp_urls
    urls += state_pages.build(page, write, SITE, SITE_URL, (TAX_YEAR, FMR_YEAR, RPP_YEAR, WAGE_YEAR),
                              slug, short, money, e, metros, mj)
    urls += ranking_pages.build(page, write, SITE, SITE_URL, (TAX_YEAR, FMR_YEAR, RPP_YEAR, WAGE_YEAR),
                                slug, short, money, e, metros, mj)

    # Remote-worker pages (same salary everywhere)
    shutil.rmtree(SITE / "remote", ignore_errors=True)
    urls += remote_pages.build(page, write, SITE, SITE_URL, TAX_YEAR, FMR_YEAR, slug, short, money, e)
    urls.append(f"{SITE_URL}/about/")  # hand-written page (site/about/index.html)

    sitemap = "".join(f"<url><loc>{u}</loc><lastmod>{lastmod(u, old_dates)}</lastmod></url>" for u in urls)
    write(SITE / "sitemap.xml", f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sitemap}</urlset>\n')
    write(SITE / "robots.txt", f"User-agent: *\nAllow: /\nSitemap: {SITE_URL}/sitemap.xml\n")
    print(f"{len(CHANGED)} pages changed in this build")
    print(f"Wrote {len(job_links)} job pages, {len(city_links)} city pages, {len(cmp_urls) - 1} comparisons and a sitemap with {len(urls)} URLs")


if __name__ == "__main__":
    main()
