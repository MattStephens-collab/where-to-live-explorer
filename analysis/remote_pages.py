"""Pages for remote workers: "If my pay stays the same, where do I keep the most?"

For a fixed salary (the same in every city), each metro differs only in taxes and rent.
These pages rank metros by what's left after 2026 federal, state, city and payroll
taxes and a year of HUD 1-bedroom Fair Market Rent, for a single filer.

They read the same JSON files the main site uses (site/data/metros.json and taxes.json)
and repeat the site's tax math (linear interpolation on the PolicyEngine grid), so a page
and the interactive site always show the same number for the same settings.
Called from analysis/build_pages.py.
"""
import json

SALARIES = [50_000, 75_000, 100_000, 125_000, 150_000, 200_000]
MIN_POP = 250_000   # metros smaller than this are left off, so the list stays relevant to most movers
TOP_N = 25
BIG_N = 15          # also show the 15 largest metros, since many remote workers want a big city


def interp(xs, ys, x):
    """Same as interp() in site/app.js."""
    if x <= xs[0]:
        return ys[0] * (x / (xs[0] or 1))
    if x >= xs[-1]:
        return ys[-1] + (ys[-1] - ys[-2]) / (xs[-1] - xs[-2]) * (x - xs[-1])
    lo, hi = 0, len(xs) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if xs[mid] <= x:
            lo = mid
        else:
            hi = mid
    t = (x - xs[lo]) / (xs[hi] - xs[lo])
    return ys[lo] + t * (ys[hi] - ys[lo])


def taxes_single(metro, gross, tax):
    """Single filer, living in the main city (city tax on): same as taxesFor() in site/app.js."""
    st = metro.get("tax_state")
    if not st or st not in tax["jurisdictions"]:
        return None  # Puerto Rico has no tax figures
    loc = tax["localities"].get(metro["cbsa_code"])
    jur, flat = st, 0.0
    if loc:
        if loc.get("jurisdiction"):
            jur = loc["jurisdiction"]
        else:
            flat = loc.get("rate") or 0.0
    grid = (tax["jurisdictions"].get(jur) or tax["jurisdictions"][st])["single"]
    at = lambda k: interp(tax["salary"], grid[k], gross)  # noqa: E731
    t = {"federal": at("federal"), "state": at("state"), "local": at("local") + flat * gross, "payroll": at("payroll")}
    t["total"] = sum(t.values())
    return t


def rows_for(salary, metros, tax):
    out = []
    for m in metros:
        if (m.get("population") or 0) < MIN_POP or not m.get("fmr_1br"):
            continue
        t = taxes_single(m, salary, tax)
        if t is None:
            continue
        rent = m["fmr_1br"] * 12
        left = salary - t["total"] - rent
        out.append({"m": m, "tax": t["total"], "rent": m["fmr_1br"], "left": left, "rpp": m.get("rpp_all")})
    return sorted(out, key=lambda r: -r["left"])


def build(page, write, site, site_url, tax_year, fmr_year, slug, short, money, e):
    metros = json.loads((site / "data" / "metros.json").read_text())["metros"]
    tax = json.loads((site / "data" / "taxes.json").read_text())
    urls = [f"{site_url}/remote/"]
    links = []

    def fmt_rpp(v):
        return "—" if v is None else f"{v:.1f}"

    def table(rows):
        trs = "".join(
            f"<tr><td>{i}</td><td><a href=\"../../city/{slug(short(r['m']['name']))}/\">{e(short(r['m']['name']))}</a></td>"
            f"<td>{money(r['tax'])}</td><td>{money(r['rent'])}</td><td class=\"key\">{money(r['left'])}</td>"
            f"<td class=\"opt\">{money(r['left'] / 12)}</td><td class=\"opt\">{fmt_rpp(r['rpp'])}</td></tr>"
            for i, r in rows)
        return ("<div class=\"table-wrap always\"><table class=\"ptable\"><thead><tr><th>#</th><th>Metro area</th>"
                "<th>Taxes / yr</th><th>Rent / mo</th><th>Left / yr</th><th class=\"opt\">Left / mo</th>"
                "<th class=\"opt\">Prices (U.S. = 100)</th></tr></thead>"
                f"<tbody>{trs}</tbody></table></div>")

    for salary in SALARIES:
        rows = rows_for(salary, metros, tax)
        if not rows:
            continue
        k = f"{salary // 1000}k"
        best, worst, n = rows[0], rows[-1], len(rows)
        ranked = list(enumerate(rows, 1))
        biggest = sorted(ranked, key=lambda ir: -(ir[1]["m"]["population"] or 0))[:BIG_N]
        biggest.sort(key=lambda ir: ir[0])
        gap = best["left"] - worst["left"]
        others = " · ".join(f'<a href="../{s // 1000}k/">{money(s)}</a>' for s in SALARIES if s != salary)
        title = f"Best cities for remote workers earning {money(salary)} ({tax_year})"
        desc = (f"On a {money(salary)} remote salary, {short(best['m']['name'])} leaves you {money(best['left'])} a year after "
                f"{tax_year} taxes and rent, {money(gap)} more than {short(worst['m']['name'])}. All {n} large U.S. metros ranked.")
        body = f"""
<h1>Best cities for remote workers earning {money(salary)}</h1>
<p class="lede">If your pay stays the same wherever you live, only taxes and rent change. On {money(salary)} a year,
<b>{e(short(best['m']['name']))}</b> leaves the most: <b>{money(best['left'])}</b> a year ({money(best['left'] / 12)} a month)
after {tax_year} federal, state, city and payroll taxes and a 1-bedroom rent. <b>{e(short(worst['m']['name']))}</b> leaves the least,
{money(worst['left'])}. That's a difference of <b>{money(gap)}</b> a year for the same job.</p>
<p><a class="btn primary" href="../../#salary={salary}&amp;pop={MIN_POP}&amp;min_jobs=0">Try your own salary, household and must-haves →</a></p>
<h2>Top {TOP_N} of {n} metro areas</h2>
{table(ranked[:TOP_N])}
<h2>The {BIG_N} largest metro areas</h2>
<p class="hint" style="margin-top:0">Numbers are each metro's place among all {n}.</p>
{table(biggest)}
<p class="hint">Single filer, standard deduction, living in the main city (cities like New York, Philadelphia and Detroit add
their own income tax; suburbs often don't). Rent is HUD's FY{fmr_year} 1-bedroom Fair Market Rent. "Prices" is BEA's
Regional Price Parity: 110 means prices, including rent, run 10% above the U.S. average. Metros with at least
{MIN_POP:,} people. Some states tax remote work for an out-of-state employer differently; check your situation.</p>
<p>Other salaries: {others}</p>
"""
        ranked = (f"Best cities for remote workers earning {money(salary)}",
                  [(short(r["m"]["name"]), f"{site_url}/city/{slug(short(r['m']['name']))}/") for _, r in ranked[:TOP_N]])
        write(site / "remote" / k / "index.html", page(title, desc, f"remote/{k}/", body, 2, ranked=ranked))
        urls.append(f"{site_url}/remote/{k}/")
        links.append((salary, best))

    li = "".join(f'<li><a href="{s // 1000}k/">{money(s)} a year</a> <span class="muted">best: {e(short(b["m"]["name"]))}, '
                 f'{money(b["left"])} left</span></li>' for s, b in links)
    write(site / "remote" / "index.html", page(
        f"Best cities for remote workers by salary ({tax_year})",
        f"Where a remote salary goes furthest after {tax_year} taxes and rent, for pay from $50,000 to $200,000.",
        "remote/", f"<h1>Best cities for remote workers</h1><p class=\"lede\">Keep the same paycheck and move: "
        f"these pages rank large U.S. metros by what's left after {tax_year} taxes and rent. Pick a salary.</p>"
        f"<ul class=\"linklist\">{li}</ul>", 1))
    return urls
