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
