-- Database schema for the Where-to-Live Explorer.
-- Every metro area is identified by its CBSA code: the 5-digit ID the
-- federal government gives each metropolitan area (e.g. 35620 = New York).
-- Using one shared key lets us join Census and BLS data together.

-- One row per metro area, with Census survey (ACS 5-year) numbers.
CREATE TABLE IF NOT EXISTS metros (
    cbsa_code              TEXT PRIMARY KEY,
    name                   TEXT NOT NULL,     -- e.g. "Austin-Round Rock-San Marcos, TX Metro Area"
    primary_state          TEXT,              -- first state in the name, e.g. "TX"
    tax_state              TEXT,              -- BLS's primary state for the metro, used for state taxes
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

-- Pay and job counts per metro and occupation (BLS Occupational Employment and Wage Statistics).
CREATE TABLE IF NOT EXISTS wages (
    cbsa_code          TEXT NOT NULL REFERENCES metros(cbsa_code),
    occupation_code    TEXT NOT NULL,         -- e.g. "151211" = Computer Systems Analysts; "000000" = all jobs
    occupation_name    TEXT NOT NULL,
    year               INTEGER NOT NULL,
    employment         INTEGER,               -- number of people in this job in this metro
    jobs_per_1000      REAL,                  -- this job's share of all jobs in the metro, per 1,000
    location_quotient  REAL,                  -- 1.0 = national average concentration; 2.0 = twice as concentrated
    wage_pct25         INTEGER,               -- 25th percentile annual wage
    median_annual_wage INTEGER,               -- NULL when BLS suppresses or top-codes it
    wage_pct75         INTEGER,
    median_top_coded   INTEGER NOT NULL DEFAULT 0,  -- 1 if the median is above BLS's top published value
    PRIMARY KEY (cbsa_code, occupation_code, year)
);

-- HUD Fair Market Rents: 40th-percentile gross rent by bedroom count, current fiscal year.
CREATE TABLE IF NOT EXISTS fair_market_rents (
    cbsa_code TEXT NOT NULL,
    year      INTEGER NOT NULL,
    fmr_0     INTEGER,   -- studio
    fmr_1     INTEGER,   -- 1 bedroom
    fmr_2     INTEGER,   -- 2 bedrooms
    fmr_3     INTEGER,
    fmr_4     INTEGER,
    PRIMARY KEY (cbsa_code, year)
);

-- BEA Regional Price Parities: price level vs. U.S. average (= 100), latest year.
CREATE TABLE IF NOT EXISTS price_parities (
    cbsa_code     TEXT PRIMARY KEY,
    year          INTEGER NOT NULL,
    rpp_all       REAL,   -- all items
    rpp_goods     REAL,
    rpp_housing   REAL,   -- rents
    rpp_utilities REAL,
    rpp_other     REAL    -- other services
);

-- Census median rent for each metro's first-named city (e.g. Seattle in
-- Seattle-Tacoma-Bellevue), so visitors can compare the city with the whole metro.
CREATE TABLE IF NOT EXISTS main_cities (
    cbsa_code          TEXT PRIMARY KEY,
    city_name          TEXT NOT NULL,     -- Census place name, e.g. "Seattle city, Washington"
    population         INTEGER,
    median_gross_rent  INTEGER,           -- dollars per month (rent + utilities), all renters
    acs_year           INTEGER NOT NULL
);

-- Main-city / county income taxes (see data/taxes/localities.csv for sources).
CREATE TABLE IF NOT EXISTS local_taxes (
    cbsa_code TEXT PRIMARY KEY,
    locality  TEXT NOT NULL,     -- e.g. "Columbus"
    method    TEXT NOT NULL,     -- 'flat' (rate on wages) or 'policyengine'
    value     TEXT NOT NULL,     -- the flat rate, or the PolicyEngine jurisdiction
    source    TEXT
);

-- 2026 taxes and take-home pay for each metro's median salary in each occupation.
-- Single filer, no dependents, standard deduction, wages only, living in the main city.
CREATE TABLE IF NOT EXISTS take_home (
    cbsa_code          TEXT NOT NULL,
    occupation_code    TEXT NOT NULL,
    tax_year           INTEGER NOT NULL,
    salary             INTEGER NOT NULL,
    federal_income_tax INTEGER,
    state_income_tax   INTEGER,
    local_income_tax   INTEGER,               -- main city/county income tax, where one applies
    payroll_tax        INTEGER,
    take_home_pay      INTEGER,
    PRIMARY KEY (cbsa_code, occupation_code, tax_year)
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
-- VIEW metro_summary: one tidy row per metro (housing + job market).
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
fmr AS (
    SELECT cbsa_code, fmr_1 AS fmr_1br, fmr_2 AS fmr_2br, year AS fmr_year
    FROM fair_market_rents
    WHERE year = (SELECT MAX(year) FROM fair_market_rents)
),
all_jobs AS (
    SELECT cbsa_code, employment AS total_jobs, median_annual_wage AS median_wage_all_jobs
    FROM wages
    WHERE occupation_code = '000000' AND year = (SELECT MAX(year) FROM wages)
)
SELECT m.cbsa_code, m.name, m.tax_state, m.population,
       m.median_household_income, m.median_gross_rent, m.median_home_value,
       m.rent_pct_of_income, f.fmr_1br, f.fmr_2br, f.fmr_year, lt.locality AS local_tax_locality,
       pp.rpp_all, pp.rpp_goods, pp.rpp_housing, pp.rpp_utilities, pp.rpp_other, pp.year AS rpp_year,
       ROUND(1.0 * m.median_home_value / m.median_household_income, 2) AS home_price_to_income,
       j.unemployment_12mo_avg, j.unemployment_change_1yr,
       a.total_jobs, a.median_wage_all_jobs,
       mc.city_name AS main_city_name, mc.population AS main_city_population,
       mc.median_gross_rent AS main_city_rent
FROM metros m
LEFT JOIN jobs j USING (cbsa_code)
LEFT JOIN all_jobs a USING (cbsa_code)
LEFT JOIN fmr f USING (cbsa_code)
LEFT JOIN local_taxes lt USING (cbsa_code)
LEFT JOIN price_parities pp USING (cbsa_code)
LEFT JOIN main_cities mc USING (cbsa_code);

-- ---------------------------------------------------------------------------
-- VIEW metro_job: one row per metro x occupation, with real-dollar measures.
-- ---------------------------------------------------------------------------
DROP VIEW IF EXISTS metro_job;
CREATE VIEW metro_job AS
SELECT s.cbsa_code, s.name, s.tax_state, s.population,
       w.occupation_code, w.occupation_name,
       w.employment, w.jobs_per_1000, w.location_quotient,
       w.median_annual_wage, w.median_top_coded,
       t.federal_income_tax, t.state_income_tax, t.local_income_tax, t.payroll_tax, t.take_home_pay,
       s.median_gross_rent, s.fmr_1br,
       t.take_home_pay - s.fmr_1br * 12                                AS left_after_tax_and_fmr_1br,
       t.take_home_pay - s.median_gross_rent * 12                     AS left_after_tax_and_rent,
       ROUND(100.0 * s.median_gross_rent * 12 / t.take_home_pay, 1)  AS rent_pct_of_take_home,
       s.unemployment_12mo_avg, s.unemployment_change_1yr,
       s.median_home_value, s.home_price_to_income
FROM wages w
JOIN metro_summary s USING (cbsa_code)
LEFT JOIN take_home t ON t.cbsa_code = w.cbsa_code AND t.occupation_code = w.occupation_code
WHERE w.year = (SELECT MAX(year) FROM wages);
