# Where-to-Live Explorer

Compare U.S. metro areas by what matters to you, including rent, pay in your field, and job market strength, using free government data.

> **Status:** Stage 2 of 4 (data pipeline) in progress.

## Goal
Help anyone weighing a move answer: *"Where would my paycheck go furthest, and where is my field hiring?"*

## Roadmap
| Stage | What | Status |
|---|---|---|
| 1 | Set up repo and cloud development workflow | ✅ Done |
| 2 | Automated pipeline: Census + BLS data → SQLite | 🔨 In progress |
| 3 | SQL/Python analysis and a "fit score" that ranks metros | ⏳ Planned |
| 4 | Dashboard (Power BI + public web version) and write-up | ⏳ Planned |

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
BLS API ────┘
```
* **Metro areas** are matched across sources by their federal CBSA code.
* Loads are **upserts**, so re-running the pipeline never creates duplicates.
* Every run is logged in a `pipeline_runs` table.
* A **GitHub Actions** workflow re-runs the pipeline monthly.

## Run it yourself
1. Get free API keys: [Census](https://api.census.gov/data/key_signup.html) and [BLS](https://data.bls.gov/registrationEngine/).
2. Copy `.env.example` to `.env` and paste in your keys.
3. Run:
   ```
   pip install -r requirements.txt
   python -m pipeline.run_pipeline
   ```
4. Open `data/where_to_live.db` with [DB Browser for SQLite](https://sqlitebrowser.org/).

## Lessons learned
*(Updated as the project goes.)*
* My work laptop blocked developer tools, so I used a cloud-based workflow instead.
