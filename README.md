# Where-to-Live Explorer

See what you'd actually keep after taxes and rent in 393 U.S. metro areas, for 800+ jobs, using free government data and an open-source tax model.

> **Status:** Stages 1–4 and the round 2 upgrades built. **Live site:** https://wheretolivecalc.com/ (also at https://mattstephens-collab.github.io/where-to-live-explorer/, which redirects)

## Goal
Help anyone weighing a move answer: *"Where would my paycheck go furthest, and where is my field hiring?"*, with real dollar amounts and rates rather than made-up scores.

## Roadmap
| Stage | What | Status |
|---|---|---|
| 1 | Set up repo and cloud development workflow | ✅ Done |
| 2 | Automated pipeline: Census + BLS data → SQLite | ✅ Done |
| 3 | SQL/Python analysis of pay, taxes, rent and jobs | ✅ Done: see [FINDINGS](analysis/FINDINGS.md) |
| 4 | Public website (GitHub Pages) | ✅ Done |
| 4b | All 800+ occupations, 2026 take-home pay, rankings on real numbers only | ✅ Done |
| 4c | Your own salary (single or couple), city detail pages, compare up to 3 cities, map, city/county income taxes, HUD 2026 rents, mobile redesign | ✅ Done |
| 5 | Power BI dashboard, social content test, 2021–2025 Census update | ⏳ Planned |

## Data sources (all public)
| Source | What we use | Refreshed |
|---|---|---|
| [Census Bureau, American Community Survey 5-year](https://www.census.gov/data/developers/data-sets/acs-5year.html) | Population, median household income, rent, home value | Yearly (December) |
| [BLS Local Area Unemployment Statistics](https://www.bls.gov/lau/) | Monthly unemployment rate by metro | Monthly |
| [BLS Occupational Employment and Wage Statistics](https://www.bls.gov/oes/) | Pay (25th/50th/75th percentile) and job counts for 825 occupations in every metro | Yearly (spring) |
| [PolicyEngine US](https://policyengine.org) (open-source tax model) | 2026 federal income, state income and payroll taxes by state and salary | Yearly (tax law changes) |
| [HUD Fair Market Rents](https://www.huduser.gov/portal/datasets/fmr.html) | FY2026 rent for a modest 1- and 2-bedroom apartment, by county, population-weighted to each metro | Yearly (fall) |
| [BEA Regional Price Parities](https://www.bea.gov/data/prices-inflation/regional-price-parities-state-and-metro-area) | Cost of living vs. U.S. average (all items, goods, rent, utilities, other services) for 387 metros | Yearly (December), downloaded automatically |
| Official city and state tax pages (listed in `data/taxes/localities.csv`) | City/county income tax rates for 37 metros: NYC, Indiana counties, Ohio and Michigan cities, Philadelphia, Pittsburgh, Kansas City, St. Louis, Louisville, Lexington | Yearly |
| [Census Gazetteer](https://www.census.gov/geographies/reference-files/time-series/geo/gazetteer-files.html) + [us-atlas](https://github.com/topojson/us-atlas) | Metro locations and state outlines for the map | Rarely |

## How it works
```
Census API ──────────┐
BLS API ─────────────┤
BLS OEWS bulk file ──┼─> Python (extract, clean) ─> SQLite database ─> SQL analysis
PolicyEngine taxes ──┘                                              └─> GitHub Pages website
```
* **Metro areas** are matched across sources by their federal CBSA code.
* Loads are **upserts**, so re-running the pipeline never creates duplicates.
* Every run is logged in a `pipeline_runs` table.
* **Take-home pay** = salary − federal income tax − state income tax − city/county income tax − Social Security & Medicare. `tools/build_tax_table.py` runs PolicyEngine for every state, NYC and 12 Indiana counties, for single filers and married couples filing jointly, at 96 salary points from $0 to $500K (`data/taxes/tax_grid_2026.csv`). The website interpolates between points, so any salary works. Flat city rates (Ohio, Michigan, Philadelphia and others) come from `data/taxes/localities.csv`, each with its official source link.
* **Households:** "Just me" files single. "Couple, 1 income" files jointly with one earner. "Couple, 2 incomes" files jointly with both partners earning the same pay (in median mode, twice the local median).
* **Ranking:** one measure ranks best to worst. Several measures rank by each city's average place across them (equal weight, every place shown). Must-have limits (minimum job count, unemployment, rent share, home prices, cost of living) remove cities first. No made-up scores.
* **Search-friendly pages:** `analysis/build_pages.py` writes a plain HTML page for every job ("Best cities for registered nurses") and every metro (rent, prices, pay, top jobs), plus `sitemap.xml` and `robots.txt`, so search engines can index real numbers without running JavaScript. The monthly refresh rebuilds them. Set `SITE_URL` after adding a custom domain.
* **Map:** `tools/map/build_map.mjs` (Node, d3-geo) projects every metro's location once into `site/data/map.json`, so the website draws the map without any mapping library.
* A **GitHub Actions** workflow re-runs the pipeline monthly, exports the website data (`site/data/`), and redeploys the site, with no manual steps.
* **Once a year** (each fall), HUD publishes new Fair Market Rents. HUD also blocks automated downloads, so the Excel file is downloaded in a browser and converted with `python -m pipeline.hud FYxx_FMRs.xlsx YYYY` into `data/hud/fmr_metro_YYYY.csv`.
* **Once a year** (each spring), BLS publishes new OEWS wages. BLS blocks automated downloads of its bulk file, so it's downloaded in a browser and converted with `python -m pipeline.oews oesmYYma.zip` into a compact file committed under `data/oews/`.
* The **website** (`site/index.html`, `site/app.js`, `site/styles.css`) is plain HTML + JavaScript with no frameworks or server. Each job's data is a separate ~20 KB file, loaded only when picked.

## Sharing and usage counts

- **Share / Save as picture** (city sheet): `site/share.js` draws a 1200×630 summary card on a `<canvas>` in the browser, from the same numbers shown on screen. On phones, Share opens the system share menu with the picture and link; on computers it copies a one-line summary plus the link. The link carries every setting in the URL, so the person who opens it sees the same view.
- **Usage counts** (`site/analytics.js`): off until the `wtl-analytics` meta tag in `site/index.html` is filled in, for example `goatcounter:yourcode` ([GoatCounter](https://www.goatcounter.com), free for non-commercial use) or `plausible:yourdomain.com`. Neither uses cookies. Events counted: `city_open`, `compare_add`, `view`, `share`, `save_image`. Add `?debug` to the page address to see events in the browser console.
- **Search engines**: the home page carries schema.org `Dataset` markup naming the government sources.

## Run it yourself
1. Get free API keys: [Census](https://api.census.gov/data/key_signup.html) and [BLS](https://data.bls.gov/registrationEngine/).
2. Copy `.env.example` to `.env` and paste in your keys.
3. Run:
   ```
   pip install -r requirements.txt
   python -m pipeline.run_pipeline
   ```
4. Open `data/where_to_live.db` with [DB Browser for SQLite](https://sqlitebrowser.org/). The `metro_summary` view has one row per metro, and `metro_job` has one row per metro and job.
5. Rank metros by any real measure:
   ```
   python -m analysis.rank_metros --job "registered nurses" --by left_after_tax_and_rent
   python -m analysis.rank_metros --list-jobs analyst
   ```

## What's in the database (December 2026)
| Table | Rows | Coverage |
|---|---|---|
| `metros` | 393 | Every U.S. metro area, ACS 2020–2024 5-year estimates |
| `unemployment` | ~13,000 | Monthly rate for all 393 metros, Jan 2024 – Oct 2026 |
| `wages` | 141,408 | May 2025 pay and job counts, 825 occupations × 393 metros (where BLS publishes them) |
| `take_home` | 138,153 | 2026 taxes and take-home pay for each median salary (Puerto Rico excluded) |

## Lessons learned
*(Updated as the project goes.)*
* **Work around blocked tools without breaking policy.** My work laptop blocked developer tools, so I used a cloud-based workflow and reviewed changes on GitHub.
* **Government APIs need keys now.** Both the Census and BLS APIs refused anonymous requests. Keys live in environment variables and GitHub secrets, never in the code.
* **Data sources don't always agree on IDs.** BLS files some multi-state metros under a different state than the one listed first in the Census name (e.g. Davenport, IA-IL is filed under Illinois). The first run missed 2 metros; trying every state in the name fixed it.
* **Seasonality matters.** BLS metro unemployment isn't seasonally adjusted, so I compare 12-month averages instead of single months.
* **APIs have limits.** The BLS API allows only a limited number of series per day, which isn't enough for 825 jobs × 393 metros (about 300,000 series). I switched to BLS's annual bulk file, which has the same numbers in one download.
* **Respect data providers' rules.** BLS blocks bots that don't identify themselves, so the yearly file is downloaded by hand instead of faking a browser.
* **Scores hide the story; real numbers tell it.** An early version ranked metros with a 0–100 weighted score. Real dollar figures (what you keep after taxes and rent) are easier to explain and to trust.
* **Taxes change the answer.** San Jose pays analysts the most, but after California income tax and rent, Providence, Seattle and Dallas come out ahead.

## Tests
`python -m pytest tests` checks the tax tables against hand-checked PolicyEngine values, the HUD and BEA converters, the database schema and analysis queries, and every file the website loads (no `NaN`, rents and prices in plausible ranges, map points inside the map). `RUN_BROWSER_TESTS=1` also opens the site in headless Chrome at iPhone and desktop sizes. GitHub Actions runs all of it on every pull request (`.github/workflows/ci.yml`).
