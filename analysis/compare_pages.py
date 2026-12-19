"""City-vs-city pages: "Denver vs Austin: pay, taxes and rent compared".

People deciding between two places search for exactly that pair, so each page
puts the two largest-city profiles side by side, from the same database the
rest of the site uses:

  site/compare/<a>-vs-<b>/   one page per pair of the TOP_N largest metros
                             (names in alphabetical order, so each pair has one URL)
  site/compare/              index of every pair

Every number is a published government figure or the site's own tax math:
BLS pay, HUD rent, Census, BEA price levels, BLS unemployment, and 2026 taxes
from the PolicyEngine grid (same interpolation as the interactive site, via
analysis/remote_pages.taxes_single). Called from analysis/build_pages.py.
"""
import json
from itertools import combinations

import pandas as pd

from analysis.remote_pages import taxes_single

TOP_N = 30                 # the 30 largest metros -> 435 pairs
SAME_PAY = [60_000, 100_000]
JOBS_SHOWN = 8
MIN_WORKERS = 100


def label(name):
    """'Denver-Aurora-Centennial, CO Metro Area' -> 'Denver, CO' (first city, first state)."""
    city, _, states = name.replace(" Metro Area", "").partition(", ")
    return f"{city.split('-')[0]}, {states.split('-')[0]}"


def top_metros(metros):
    return metros.sort_values("population", ascending=False).head(TOP_N)


def pair_slug(slug, a, b):
    x, y = sorted([slug(label(a)), slug(label(b))])
    return f"{x}-vs-{y}"


def build(page, write, site, site_url, years, slug, short, money, e, metros, mj):
    """Write every pair page plus the index. Returns (urls, links_by_cbsa) where links_by_cbsa maps
    a metro's code to [(other label, url path from a city page)] for the city pages to link to."""
    tax_year, fmr_year, rpp_year, wage_year = years
    big = top_metros(metros)
    tax = json.loads((site / "data" / "taxes.json").read_text())
    js = {m["cbsa_code"]: m for m in json.loads((site / "data" / "metros.json").read_text())["metros"]}
    alljobs = mj[mj["occupation_code"] == "000000"].set_index("cbsa_code")
    jobs = mj[(mj["occupation_code"] != "000000") & (mj["employment"] >= MIN_WORKERS)]
    national = jobs.groupby("occupation_code")["employment"].sum().sort_values(ascending=False)

    def a_val(code, col):
        return alljobs[col].get(code) if code in alljobs.index else None

    def pct(v):
        return "—" if v is None or pd.isna(v) else f"{v:.1f}%"

    def num1(v):
        return "—" if v is None or pd.isna(v) else f"{v:.1f}"

    def diff_word(x, y, more="more", less="less"):
        return more if x > y else less

    urls, links = [f"{site_url}/compare/"], {}
    index_rows = []
    for (_, a), (_, b) in combinations(big.iterrows(), 2):
        if slug(label(a["name"])) > slug(label(b["name"])):
            a, b = b, a
        la, lb = label(a["name"]), label(b["name"])
        ca, cb = a["cbsa_code"], b["cbsa_code"]
        ps = pair_slug(slug, a["name"], b["name"])
        left_a, left_b = a_val(ca, "left_after_tax_and_fmr_1br"), a_val(cb, "left_after_tax_and_fmr_1br")
        th_a, th_b = a_val(ca, "take_home_pay"), a_val(cb, "take_home_pay")

        def row(lbl, va, vb, key=False):
            cls = ' class="key"' if key else ""
            return f"<tr><td>{lbl}</td><td{cls}>{va}</td><td{cls}>{vb}</td></tr>"

        local = lambda m: e(m["local_tax_locality"]) if isinstance(m["local_tax_locality"], str) else "none"  # noqa: E731
        main_rent = lambda m: money(m["main_city_rent"]) if pd.notna(m["main_city_rent"]) else "—"  # noqa: E731
        table = "".join([
            row("People in the metro area", f"{int(a['population']):,}", f"{int(b['population']):,}"),
            row("Median pay, all jobs", money(a["median_wage_all_jobs"]), money(b["median_wage_all_jobs"])),
            row(f"Take-home pay after {tax_year} taxes (single)", money(th_a), money(th_b)),
            row(f"1-bedroom rent / mo (HUD FY{fmr_year})", money(a["fmr_1br"]), money(b["fmr_1br"])),
            row("2-bedroom rent / mo", money(a["fmr_2br"]), money(b["fmr_2br"])),
            row("Median rent in the main city (Census)", main_rent(a), main_rent(b)),
            row("Left a year after taxes and 1-bedroom rent", money(left_a), money(left_b), key=True),
            row(f"Price level, U.S. = 100 (BEA {rpp_year})", num1(a["rpp_all"]), num1(b["rpp_all"])),
            row("Housing price level, U.S. = 100", num1(a["rpp_housing"]), num1(b["rpp_housing"])),
            row("Unemployment, 12-month average", pct(a["unemployment_12mo_avg"]), pct(b["unemployment_12mo_avg"])),
            row("Median home value (Census)", money(a["median_home_value"]), money(b["median_home_value"])),
            row("City income tax", local(a), local(b)),
        ])

        # Same paycheck in both places (remote work or a transfer)
        same = ""
        ja, jb = js.get(ca), js.get(cb)
        if ja and jb:
            trs = ""
            for s in SAME_PAY:
                ta, tb = taxes_single(ja, s, tax), taxes_single(jb, s, tax)
                if ta is None or tb is None:
                    continue
                la_, lb_ = s - ta["total"] - ja["fmr_1br"] * 12, s - tb["total"] - jb["fmr_1br"] * 12
                trs += (f"<tr><td>{money(s)} salary</td><td>{money(ta['total'])} taxes<br><b>{money(la_)}</b> left</td>"
                        f"<td>{money(tb['total'])} taxes<br><b>{money(lb_)}</b> left</td></tr>")
            if trs:
                same = (f"<h2>Same paycheck, different city</h2><p>If your pay doesn't change when you move (remote work or a transfer), "
                        f"only taxes and rent differ. Per year, after {tax_year} taxes and a 1-bedroom rent:</p>"
                        f'<div class="table-wrap always"><table class="ptable"><thead><tr><th></th><th>{e(la)}</th><th>{e(lb)}</th></tr></thead>'
                        f"<tbody>{trs}</tbody></table></div>")

        # Common jobs found in both metros
        ja_jobs = jobs[jobs["cbsa_code"] == ca].set_index("occupation_code")
        jb_jobs = jobs[jobs["cbsa_code"] == cb].set_index("occupation_code")
        shared = [c for c in national.index if c in ja_jobs.index and c in jb_jobs.index][:JOBS_SHOWN]
        job_trs = "".join(
            f"<tr><td><a href=\"../../best-cities/{slug(ja_jobs.at[c, 'occupation_name'])}/\">{e(ja_jobs.at[c, 'occupation_name'])}</a></td>"
            f"<td>{money(ja_jobs.at[c, 'median_annual_wage'])}<br><span class=\"muted\">{money(ja_jobs.at[c, 'left_after_tax_and_fmr_1br'])} left</span></td>"
            f"<td>{money(jb_jobs.at[c, 'median_annual_wage'])}<br><span class=\"muted\">{money(jb_jobs.at[c, 'left_after_tax_and_fmr_1br'])} left</span></td></tr>"
            for c in shared)

        if left_a is not None and left_b is not None and pd.notna(left_a) and pd.notna(left_b):
            hi, lo = (la, lb) if left_a >= left_b else (lb, la)
            gap = abs(left_a - left_b)
            lead = ((f"A typical worker earns <b>{money(a['median_wage_all_jobs'])}</b> in {e(la)} and "
                    f"<b>{money(b['median_wage_all_jobs'])}</b> in {e(lb)}. After {tax_year} taxes and a year of 1-bedroom rent, "
                    f"that leaves <b>{money(left_a)}</b> in {e(la)} and <b>{money(left_b)}</b> in {e(lb)}: ")
                    + (f"{money(gap)} a year more in {e(hi)}." if gap >= 500 else "close to a tie."))
            desc = (f"{la} vs {lb}: typical pay {money(a['median_wage_all_jobs'])} vs {money(b['median_wage_all_jobs'])}, "
                    f"1-bedroom rent {money(a['fmr_1br'])} vs {money(b['fmr_1br'])}/mo, "
                    f"{money(left_a)} vs {money(left_b)} left a year after {tax_year} taxes and rent.")
        else:
            lead = f"Pay, rent, taxes and prices in {e(la)} and {e(lb)}, side by side."
            desc = f"{la} vs {lb}: pay, rent, taxes, prices and jobs compared, from government data."
        rent_word = diff_word(a["fmr_1br"], b["fmr_1br"], "higher", "lower")
        rent_pct = abs(a["fmr_1br"] / b["fmr_1br"] - 1) * 100 if b["fmr_1br"] else 0
        rent_line = (f"A modest 1-bedroom costs {money(a['fmr_1br'])} a month in {e(la)}, {rent_pct:.0f}% {rent_word} than "
                     f"{money(b['fmr_1br'])} in {e(lb)}." if rent_pct >= 1 else
                     f"A modest 1-bedroom costs about the same in both: around {money(a['fmr_1br'])} a month.")

        title = f"{la.split(',')[0]} vs {lb.split(',')[0]}: cost of living, pay and rent compared ({tax_year})"
        body = f"""
<h1>{e(la)} vs {e(lb)}</h1>
<p class="lede">{lead} {rent_line}</p>
<p><a class="btn primary" href="../../#view=compare&amp;cmp={ca},{cb}">Compare them with your own job and salary →</a></p>
<div class="table-wrap always"><table class="ptable cmp2">
<thead><tr><th></th><th><a href="../../city/{slug(short(a['name']))}/">{e(la)}</a></th><th><a href="../../city/{slug(short(b['name']))}/">{e(lb)}</a></th></tr></thead>
<tbody>{table}</tbody></table></div>
<p class="hint">Metro-wide figures for the {e(short(a['name']))} and {e(short(b['name']))} metro areas. Taxes are for a single filer
with the standard deduction, living in the main city. Fair Market Rent is HUD's figure for a modest apartment, utilities included.
"Price level" is BEA's Regional Price Parity: 110 means prices run 10% above the U.S. average.</p>
{same}
<h2>Pay for common jobs</h2>
<p>Median pay (BLS, May {wage_year}) and what's left a year after taxes and 1-bedroom rent, for the most common jobs found in both.</p>
<div class="table-wrap always"><table class="ptable"><thead><tr><th>Job</th><th>{e(la)}</th><th>{e(lb)}</th></tr></thead>
<tbody>{job_trs}</tbody></table></div>
"""
        rel_a = [(label(o["name"]), pair_slug(slug, a["name"], o["name"])) for _, o in big.iterrows() if o["cbsa_code"] not in (ca, cb)][:6]
        rel_b = [(label(o["name"]), pair_slug(slug, b["name"], o["name"])) for _, o in big.iterrows() if o["cbsa_code"] not in (ca, cb)][:6]
        body += (f"<h2>Compare {e(la)} with</h2><ul class=\"linklist\">" +
                 "".join(f'<li><a href="../{p}/">{e(la)} vs {e(n)}</a></li>' for n, p in rel_a) + "</ul>"
                 f"<h2>Compare {e(lb)} with</h2><ul class=\"linklist\">" +
                 "".join(f'<li><a href="../{p}/">{e(lb)} vs {e(n)}</a></li>' for n, p in rel_b) + "</ul>")
        write(site / "compare" / ps / "index.html", page(title, desc, f"compare/{ps}/", body, 2, name=f"{la} vs {lb}"))
        urls.append(f"{site_url}/compare/{ps}/")
        index_rows.append((la, lb, ps))
        links.setdefault(ca, []).append((lb, f"../../compare/{ps}/"))
        links.setdefault(cb, []).append((la, f"../../compare/{ps}/"))

    by_city = {}
    for la, lb, ps in index_rows:
        by_city.setdefault(la, []).append((lb, ps))
        by_city.setdefault(lb, []).append((la, ps))
    sections = "".join(
        f"<h2>{e(c)}</h2><ul class=\"linklist\">" +
        "".join(f'<li><a href="{ps}/">{e(c)} vs {e(o)}</a></li>' for o, ps in sorted(others)) + "</ul>"
        for c, others in sorted(by_city.items()))
    write(site / "compare" / "index.html", page(
        f"Compare U.S. cities: cost of living, pay and rent ({tax_year})",
        f"Side-by-side pay, {tax_year} taxes, rent, prices and jobs for every pair of the {TOP_N} largest U.S. metro areas.",
        "compare/", f"<h1>Compare two cities</h1><p class=\"lede\">Pay, taxes, rent, prices and jobs side by side for every pair "
        f"of the {TOP_N} largest U.S. metro areas ({len(index_rows)} pairs). Pick a city, then the one you're weighing it against.</p>{sections}", 1))
    return urls, links
