"""Ranked lists of large metros on one measure each: "Cheapest big cities for rent", etc.

Each list sorts every metro with at least MIN_POP people by a single published
number (or a plain ratio of two, shown with both inputs). No scores, no weights.

  site/rankings/<list>/   one page per measure, all qualifying metros in order
  site/rankings/          index

Called from analysis/build_pages.py.
"""
import pandas as pd

MIN_POP = 500_000
AFFORD_SHARE = 0.30   # HUD counts a household as "cost burdened" when housing takes more than 30% of income


COL_LABEL = {"fmr_1br": "1-bedroom rent / mo", "salary_needed": "Salary needed", "left_all": "Left / yr",
             "median_wage_all_jobs": "Median pay", "rpp_all": "Price level (U.S. = 100)",
             "unemployment_12mo_avg": "Unemployment", "home_price_to_income": "Home value ÷ income"}


def salary_needed(fmr_1br):
    """Gross pay at which a year of 1-bedroom Fair Market Rent is 30% of pay."""
    return fmr_1br * 12 / AFFORD_SHARE


def lists(tax_year, fmr_year, rpp_year, wage_year):
    """(slug, title, h1, measure column, ascending?, value formatter key, explainer, extra columns)."""
    return [
        ("cheapest-rent", f"Cheapest big cities for rent: 1-bedroom Fair Market Rent ({fmr_year})",
         "Cheapest big cities for rent", "fmr_1br", True, "money_mo",
         f"HUD's FY{fmr_year} Fair Market Rent for a 1-bedroom: what a modest apartment costs, utilities included, across the metro.",
         [("median_gross_rent", "Census median rent", "money_mo"), ("rpp_housing", "Housing price level", "num")]),
        ("salary-needed", f"Salary needed to afford a 1-bedroom in big U.S. cities ({fmr_year})",
         "Salary needed to afford a 1-bedroom", "salary_needed", True, "money",
         f"The gross pay at which a year of HUD's FY{fmr_year} 1-bedroom Fair Market Rent is 30% of income. HUD counts households "
         "paying more than 30% of income for housing as cost burdened.",
         [("fmr_1br", "1-bedroom rent / mo", "money_mo"), ("median_wage_all_jobs", "Median pay, all jobs", "money")]),
        ("most-left-over", f"Where a typical worker keeps the most after taxes and rent ({tax_year})",
         "Where a typical worker keeps the most", "left_all", False, "money",
         f"Median pay for all jobs (BLS, May {wage_year}) minus {tax_year} federal, state, city and payroll taxes for a single filer "
         "and a year of 1-bedroom Fair Market Rent.",
         [("median_wage_all_jobs", "Median pay", "money"), ("fmr_1br", "Rent / mo", "money_mo")]),
        ("highest-pay", f"Big U.S. cities with the highest typical pay ({wage_year})",
         "Highest typical pay", "median_wage_all_jobs", False, "money",
         f"Median annual pay across all jobs (BLS Occupational Employment and Wage Statistics, May {wage_year}). Before taxes.",
         [("left_all", "Left after taxes & rent", "money"), ("rpp_all", "Price level", "num")]),
        ("lowest-cost-of-living", f"Big U.S. cities with the lowest cost of living ({rpp_year} price levels)",
         "Lowest cost of living", "rpp_all", True, "num",
         f"BEA Regional Price Parity for {rpp_year}: prices for everything, rent included, with the U.S. average at 100. "
         "95 means prices run 5% below average.",
         [("rpp_housing", "Housing price level", "num"), ("rpp_goods", "Goods price level", "num")]),
        ("lowest-unemployment", "Big U.S. cities with the lowest unemployment (12-month average)",
         "Lowest unemployment", "unemployment_12mo_avg", True, "pct",
         "BLS Local Area Unemployment Statistics, averaged over the latest 12 months so one odd month doesn't skew it.",
         [("unemployment_change_1yr", "Change vs prior 12 months", "pp"), ("total_jobs", "Jobs (BLS)", "int")]),
        ("most-affordable-homes", "Big U.S. cities where homes cost the least compared with income",
         "Most affordable homes", "home_price_to_income", True, "x",
         "Census ACS median home value divided by median household income. 4.0 means a typical home costs four years of a typical household's income.",
         [("median_home_value", "Median home value", "money"), ("median_household_income", "Median household income", "money")]),
    ]


def build(page, write, site, site_url, years, slug, short, money, e, metros, mj):
    tax_year, fmr_year, rpp_year, wage_year = years
    alljobs = mj[mj["occupation_code"] == "000000"].set_index("cbsa_code")["left_after_tax_and_fmr_1br"]
    df = metros[metros["population"] >= MIN_POP].copy()
    df["left_all"] = df["cbsa_code"].map(alljobs)
    df["salary_needed"] = df["fmr_1br"].map(salary_needed)

    def fmt(v, kind):
        if v is None or pd.isna(v):
            return "—"
        return {"money": money(v), "money_mo": money(v), "num": f"{v:.1f}", "pct": f"{v:.1f}%",
                "pp": f"{v:+.1f} pts", "int": f"{int(v):,}", "x": f"{v:.1f}×"}[kind]

    urls, index = [f"{site_url}/rankings/"], []
    all_lists = lists(tax_year, fmr_year, rpp_year, wage_year)
    for key, title, h1, col, asc, kind, explain, extra in all_lists:
        rows = df[df[col].notna()].sort_values(col, ascending=asc)
        n = len(rows)
        first, last = rows.iloc[0], rows.iloc[-1]
        unit = "/mo" if kind == "money_mo" else ""
        trs = "".join(
            f"<tr><td>{i}</td><td><a href=\"../../city/{slug(short(r['name']))}/\">{e(short(r['name']))}</a></td>"
            f"<td class=\"key\">{fmt(r[col], kind)}</td>" +
            "".join(f"<td class=\"opt\">{fmt(r[c], k)}</td>" for c, _, k in extra) + "</tr>"
            for i, (_, r) in enumerate(rows.iterrows(), 1))
        head = "".join(f'<th class="opt">{e(lbl)}</th>' for _, lbl, _ in extra)
        word = "lowest" if asc else "highest"
        lede = (f"Of the {n} U.S. metro areas with at least {MIN_POP:,} people, <b>{e(short(first['name']))}</b> has the {word}: "
                f"<b>{fmt(first[col], kind)}{unit}</b>. <b>{e(short(last['name']))}</b> is at the other end with "
                f"{fmt(last[col], kind)}{unit}.")
        desc = (f"{short(first['name'])} ranks first at {fmt(first[col], kind)}{unit}; "
                f"{short(last['name'])} is last at {fmt(last[col], kind)}{unit}. All {n} metros over {MIN_POP // 1000}K people, from government data.")
        others = "".join(f'<li><a href="../{k2}/">{e(h2)}</a></li>' for k2, _, h2, *_ in all_lists if k2 != key)
        body = f"""
<h1>{e(h1)}</h1>
<p class="lede">{lede}</p>
<p>{e(explain)}</p>
<div class="table-wrap always"><table class="ptable">
<thead><tr><th>#</th><th>Metro area</th><th>{e(COL_LABEL[col])}</th>{head}</tr></thead>
<tbody>{trs}</tbody></table></div>
<p class="hint">Metro areas with at least {MIN_POP:,} people (Census ACS 5-year). Click a metro for its full profile.</p>
<p><a class="btn primary" href="../../">Rank cities for your own job and salary →</a></p>
<h2>Other rankings</h2><ul class="linklist">{others}</ul>
"""
        ranked = (h1, [(short(r["name"]), f"{site_url}/city/{slug(short(r['name']))}/") for _, r in rows.iterrows()])
        write(site / "rankings" / key / "index.html", page(title, desc, f"rankings/{key}/", body, 2, name=h1, ranked=ranked))
        urls.append(f"{site_url}/rankings/{key}/")
        index.append((key, h1, short(first["name"]), fmt(first[col], kind) + unit))

    li = "".join(f'<li><a href="{k}/">{e(h)}</a> <span class="muted">#1: {e(c)}, {v}</span></li>' for k, h, c, v in index)
    write(site / "rankings" / "index.html", page(
        f"Big U.S. cities ranked by rent, pay, prices and jobs ({tax_year})",
        f"{len(index)} rankings of the {len(df)} largest U.S. metro areas, each on one published number: rent, pay, prices, unemployment, home prices.",
        "rankings/", f"<h1>Rankings</h1><p class=\"lede\">Each list ranks the {len(df)} metro areas with at least {MIN_POP:,} people "
        f"on one published number. No blended scores.</p><ul class=\"linklist\">{li}</ul>", 1))
    return urls
