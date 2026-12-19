"""State pages: every metro area in one state, side by side.

  site/state/<state>/   all metros that reach into the state, biggest first, plus the
                        state's 2026 income tax at two salaries
  site/state/           index

A metro that crosses state lines (Kansas City, MO-KS) is listed in each state it
reaches; its take-home pay uses the state of its main city, the same as the rest
of the site. Called from analysis/build_pages.py.
"""
import json

import pandas as pd

from analysis.remote_pages import interp

STATES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California", "CO": "Colorado",
    "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia", "FL": "Florida", "GA": "Georgia",
    "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas",
    "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts",
    "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi", "MO": "Missouri", "MT": "Montana",
    "NE": "Nebraska", "NV": "Nevada", "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico",
    "NY": "New York", "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma",
    "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
    "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia", "WA": "Washington",
    "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming", "PR": "Puerto Rico",
}
TAX_SALARIES = [60_000, 100_000]


def states_of(name):
    """'Kansas City, MO-KS Metro Area' -> ['MO', 'KS']"""
    return name.replace(" Metro Area", "").split(", ")[-1].split("-")


def state_tax(tax, st, salary):
    """State income tax only (no city tax), single filer, from the same PolicyEngine grid as the site."""
    j = tax["jurisdictions"].get(st)
    if not j:
        return None
    return interp(tax["salary"], j["single"]["state"], salary)


def build(page, write, site, site_url, years, slug, short, money, e, metros, mj):
    tax_year, fmr_year, rpp_year, wage_year = years
    tax = json.loads((site / "data" / "taxes.json").read_text())
    alljobs = mj[mj["occupation_code"] == "000000"].set_index("cbsa_code")
    df = metros.copy()
    df["left_all"] = df["cbsa_code"].map(alljobs["left_after_tax_and_fmr_1br"])
    df["take_home"] = df["cbsa_code"].map(alljobs["take_home_pay"])
    by_state = {}
    for _, m in df.iterrows():
        for st in states_of(m["name"]):
            by_state.setdefault(st, []).append(m)

    def pct(v):
        return "—" if pd.isna(v) else f"{v:.1f}%"

    def num(v):
        return "—" if pd.isna(v) else f"{v:.1f}"

    urls, index = [f"{site_url}/state/"], []
    for st, rows in sorted(by_state.items(), key=lambda kv: STATES.get(kv[0], kv[0])):
        sname = STATES.get(st, st)
        rows = sorted(rows, key=lambda m: -m["population"])
        n = len(rows)
        trs = "".join(
            f"<tr><td><a href=\"../../city/{slug(short(m['name']))}/\">{e(short(m['name']))}</a></td>"
            f"<td class=\"opt\">{int(m['population']):,}</td><td>{money(m['median_wage_all_jobs'])}</td>"
            f"<td>{money(m['fmr_1br'])}</td><td class=\"key\">{money(m['left_all'])}</td>"
            f"<td class=\"opt\">{num(m['rpp_all'])}</td><td class=\"opt\">{pct(m['unemployment_12mo_avg'])}</td></tr>"
            for m in rows)
        biggest = rows[0]
        facts = [f"{n} metro area{'s reach' if n != 1 else ' reaches'} into {e(sname)}; the {'largest' if n != 1 else 'only one'} is <b>{e(short(biggest['name']))}</b>"
                 f" ({int(biggest['population']):,} people)."]
        if n > 1:
            cheap = min(rows, key=lambda m: m["fmr_1br"] if pd.notna(m["fmr_1br"]) else 1e9)
            pricey = max(rows, key=lambda m: m["fmr_1br"] if pd.notna(m["fmr_1br"]) else -1)
            facts.append(f"A 1-bedroom runs from <b>{money(cheap['fmr_1br'])}</b> a month in {e(short(cheap['name']))} "
                         f"to <b>{money(pricey['fmr_1br'])}</b> in {e(short(pricey['name']))}.")
            withleft = [m for m in rows if pd.notna(m["left_all"])]
            if withleft:
                best = max(withleft, key=lambda m: m["left_all"])
                facts.append(f"A typical worker keeps the most in <b>{e(short(best['name']))}</b>: "
                             f"{money(best['left_all'])} a year after {tax_year} taxes and rent.")
        taxes = [(s, state_tax(tax, st, s)) for s in TAX_SALARIES]
        if all(t is not None for _, t in taxes):
            if all(round(t) == 0 for _, t in taxes):
                tax_line = f"<p>{e(sname)} has no state income tax on wages in {tax_year}.</p>"
            else:
                tax_line = ("<p>State income tax in " + f"{tax_year}, single filer: " +
                            ", ".join(f"<b>{money(t)}</b> on {money(s)}" for s, t in taxes) +
                            ". Some cities add their own; the city pages include it.</p>")
        else:
            tax_line = ""
        desc = (f"All {n} metro area{'s' if n != 1 else ''} in {sname} side by side: pay, 1-bedroom rent, "
                f"what's left after {tax_year} taxes and rent, prices and unemployment, from government data.")
        title = f"Cost of living in {sname} cities: pay, rent and taxes ({tax_year})"
        body = f"""
<h1>{e(sname)}: cities compared</h1>
<p class="lede">{' '.join(facts)}</p>
{tax_line}
<div class="table-wrap always"><table class="ptable">
<thead><tr><th>Metro area</th><th class="opt">People</th><th>Median pay</th><th>1-bed rent / mo</th><th>Left / yr</th>
<th class="opt">Prices (U.S. = 100)</th><th class="opt">Unemployment</th></tr></thead>
<tbody>{trs}</tbody></table></div>
<p class="hint">Median pay across all jobs (BLS, May {wage_year}); "Left" is that pay minus {tax_year} taxes for a single filer and a year of
HUD FY{fmr_year} 1-bedroom rent. Prices are BEA {rpp_year} Regional Price Parities. Metro areas that cross state lines are listed in
each state they reach; their taxes use the state of the main city.</p>
<p><a class="btn primary" href="../../">Rank every city for your own job and salary →</a></p>
"""
        write(site / "state" / slug(sname) / "index.html", page(title, desc, f"state/{slug(sname)}/", body, 2, name=sname))
        urls.append(f"{site_url}/state/{slug(sname)}/")
        index.append((sname, n))

    li = "".join(f'<li><a href="{slug(s)}/">{e(s)}</a> <span class="muted">{n} metro area{"s" if n != 1 else ""}</span></li>'
                 for s, n in index)
    write(site / "state" / "index.html", page(
        f"Cost of living by state: every metro area compared ({tax_year})",
        f"Pay, rent, {tax_year} taxes, prices and unemployment for the metro areas in each U.S. state, side by side.",
        "state/", f"<h1>States</h1><p class=\"lede\">Pick a state to see all of its metro areas side by side.</p>"
        f"<ul class=\"linklist\">{li}</ul>", 1))
    return urls
