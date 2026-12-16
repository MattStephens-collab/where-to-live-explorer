-- Database schema for the Where-to-Live Explorer.
-- Every metro area is identified by its CBSA code: the 5-digit ID the
-- federal government gives each metropolitan area (e.g. 35620 = New York).
-- Using one shared key lets us join Census and BLS data together.

-- One row per metro area, with Census survey (ACS 5-year) numbers.
CREATE TABLE IF NOT EXISTS metros (
    cbsa_code              TEXT PRIMARY KEY,
    name                   TEXT NOT NULL,     -- e.g. "Austin-Round Rock-San Marcos, TX Metro Area"
    primary_state          TEXT,              -- first state in the name, e.g. "TX"
    population             INTEGER,
    median_household_income INTEGER,          -- dollars per year
    median_gross_rent      INTEGER,           -- dollars per month (rent + utilities)
    median_home_value      INTEGER,           -- dollars
    rent_pct_of_income     REAL,              -- median gross rent as % of household income
    acs_year               INTEGER NOT NULL,  -- last year of the 5-year survey window
    loaded_at              TEXT NOT NULL
);

-- Monthly unemployment rate per metro (BLS Local Area Unemployment Statistics).
CREATE TABLE IF NOT EXISTS unemployment (
    cbsa_code   TEXT NOT NULL REFERENCES metros(cbsa_code),
    year        INTEGER NOT NULL,
    month       INTEGER NOT NULL,
    rate_pct    REAL,
    preliminary INTEGER NOT NULL DEFAULT 0,   -- 1 if BLS marks the number as preliminary
    PRIMARY KEY (cbsa_code, year, month)
);

-- Annual median wage per metro and occupation (BLS Occupational Employment and Wage Statistics).
CREATE TABLE IF NOT EXISTS wages (
    cbsa_code         TEXT NOT NULL REFERENCES metros(cbsa_code),
    occupation_code   TEXT NOT NULL,          -- e.g. "151211" = Computer Systems Analysts
    occupation_name   TEXT NOT NULL,
    year              INTEGER NOT NULL,
    median_annual_wage INTEGER,               -- NULL when BLS suppresses the number
    PRIMARY KEY (cbsa_code, occupation_code, year)
);

-- A log of every pipeline run, so we can see what loaded and when.
CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at  TEXT NOT NULL,
    finished_at TEXT,
    step        TEXT NOT NULL,
    rows_loaded INTEGER,
    status      TEXT NOT NULL,                -- 'success' or 'failed'
    message     TEXT
);

-- ---------------------------------------------------------------------------
-- VIEW: one tidy row per metro, ready for analysis and dashboards.
-- A view is a saved query: it always reflects the latest loaded data.
-- ---------------------------------------------------------------------------
DROP VIEW IF EXISTS metro_summary;
CREATE VIEW metro_summary AS
WITH months AS (
    -- Number every month per metro, newest = 1
    SELECT cbsa_code, rate_pct,
           ROW_NUMBER() OVER (PARTITION BY cbsa_code ORDER BY year DESC, month DESC) AS n
    FROM unemployment
),
jobs AS (
    -- BLS metro rates are not seasonally adjusted, so we average 12 months
    SELECT cbsa_code,
           ROUND(AVG(CASE WHEN n BETWEEN 1 AND 12 THEN rate_pct END), 2)  AS unemployment_12mo_avg,
           ROUND(AVG(CASE WHEN n BETWEEN 1 AND 12 THEN rate_pct END)
               - AVG(CASE WHEN n BETWEEN 13 AND 24 THEN rate_pct END), 2) AS unemployment_change_1yr
    FROM months
    GROUP BY cbsa_code
),
pay AS (
    -- Pivot: one column per occupation, latest year only
    SELECT cbsa_code,
           MAX(CASE WHEN occupation_code = '000000' THEN median_annual_wage END) AS wage_all_jobs,
           MAX(CASE WHEN occupation_code = '151211' THEN median_annual_wage END) AS wage_computer_systems_analyst,
           MAX(CASE WHEN occupation_code = '151232' THEN median_annual_wage END) AS wage_it_support,
           MAX(CASE WHEN occupation_code = '152051' THEN median_annual_wage END) AS wage_data_scientist,
           MAX(CASE WHEN occupation_code = '131111' THEN median_annual_wage END) AS wage_management_analyst,
           MAX(CASE WHEN occupation_code = '151244' THEN median_annual_wage END) AS wage_sysadmin
    FROM wages
    WHERE year = (SELECT MAX(year) FROM wages)
    GROUP BY cbsa_code
)
SELECT m.cbsa_code, m.name, m.primary_state, m.population,
       m.median_household_income, m.median_gross_rent, m.median_home_value,
       m.rent_pct_of_income,
       ROUND(1.0 * m.median_home_value / m.median_household_income, 2) AS home_price_to_income,
       j.unemployment_12mo_avg, j.unemployment_change_1yr,
       p.wage_all_jobs, p.wage_computer_systems_analyst, p.wage_it_support,
       p.wage_data_scientist, p.wage_management_analyst, p.wage_sysadmin
FROM metros m
LEFT JOIN jobs j USING (cbsa_code)
LEFT JOIN pay  p USING (cbsa_code);
