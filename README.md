# Where-to-Live Explorer

Compare U.S. metro areas by what matters to you, including rent, pay in your field, and job market strength, using free government data.

> **Status:** Stages 1–4 built. **Live site:** https://mattstephens-collab.github.io/where-to-live-explorer/

## Goal
Help anyone weighing a move answer: *"Where would my paycheck go furthest, and where is my field hiring?"*

## Roadmap
| Stage | What | Status |
|---|---|---|
| 1 | Set up repo and cloud development workflow | ✅ Done |
| 2 | Automated pipeline: Census + BLS data → SQLite | ✅ Done |
| 3 | SQL/Python analysis and a "fit score" that ranks metros | ✅ Done: see [FINDINGS](analysis/FINDINGS.md) |
| 4 | Public website (GitHub Pages) | ✅ Done |
| 5 | Power BI dashboard, social content test, 2021–2025 Census update | ⏳ Planned |

## Data sources (all public)
| Source | What we use | Refreshed |
|---|---|---|
| [Census Bureau, American Community Survey 5-year](https://www.census.gov/data/developers/data-sets/acs-5year.html) | Population, median household income, rent, home value | Yearly (December) |
| [BLS Local Area Unemployment Statistics](https://www.bls.gov/lau/) | Monthly unemployment rate by metro | Monthly |
| [BLS Occupational Employment and Wage Statistics](https://www.bls.gov/oes/) | Median annual wage by metro and occupation | Yearly (spring) |

## How it works
```
Census API ─┐
            ├─> Python (extract, clean) ─> SQLite database ─> analysis & dashboard
BLS API ────┘                                              └─> GitHub Pages website
```
* **Metro areas** are matched across sources by their federal CBSA code.
* Loads are **upserts**, so re-running the pipeline never creates duplicates.
* Every run is logged in a `pipeline_runs` table.
* A **GitHub Actions** workflow re-runs the pipeline monthly, exports `site/data/metros.json`, and redeploys the website, with no manual steps.
* The **website** (`site/index.html`) is plain HTML + JavaScript with no frameworks or server. It recomputes the fit score in the browser as you move the sliders, using the same percentile method as `analysis/fit_score.py`.

## Run it yourself
1. Get free API keys: [Census](https://api.census.gov/data/key_signup.html) and [BLS](https://data.bls.gov/registrationEngine/).
2. Copy `.env.example` to `.env` and paste in your keys.
3. Run:
   ```
   pip install -r requirements.txt
   python -m pipeline.run_pipeline
   ```
4. Open `data/where_to_live.db` with [DB Browser for SQLite](https://sqlitebrowser.org/). The `metro_summary` view has one tidy row per metro.
5. Rank metros for your own priorities:
   ```
   python -m analysis.fit_score --job data_scientist --pay 50 --jobs 30 --trend 0 --homes 20
   ```

## Fit score
Each metro gets four 0–100 percentile scores, combined using weights you choose:
| Sub-score | Measure | Better when |
|---|---|---|
| Pay after rent | Your job's median salary − 12 × median rent | Higher |
| Job market | 12-month average unemployment | Lower |
| Job trend | Change in unemployment vs. the prior year | Falling |
| Home affordability | Median home value ÷ median household income | Lower |

Percentiles put dollars, percentages, and ratios on the same 0–100 scale, so the weights mean what they say.

## What's in the database (first run, December 2026)
| Table | Rows | Coverage |
|---|---|---|
| `metros` | 393 | Every U.S. metro area, ACS 2020–2024 5-year estimates |
| `unemployment` | ~13,000 | Monthly rate for all 393 metros, Jan 2024 – Oct 2026 |
| `wages` | 2,210 | May 2025 median wage, 6 occupations; some small-metro values suppressed by BLS |

## Lessons learned
*(Updated as the project goes.)*
* **Work around blocked tools without breaking policy.** My work laptop blocked developer tools, so I used a cloud-based workflow and reviewed changes on GitHub.
* **Government APIs need keys now.** Both the Census and BLS APIs refused anonymous requests. Keys live in environment variables and GitHub secrets, never in the code.
* **Data sources don't always agree on IDs.** BLS files some multi-state metros under a different state than the one listed first in the Census name (e.g. Davenport, IA-IL is filed under Illinois). The first run missed 2 metros; trying every state in the name fixed it.
* **Seasonality matters.** BLS metro unemployment isn't seasonally adjusted, so I compare 12-month averages instead of single months.
* **APIs have limits.** The BLS API serves only the latest year of wage data, so wage history builds up run by run.
