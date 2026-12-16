-- Business questions answered with SQL, using the metro_summary view.
-- Run these in DB Browser for SQLite, or with: python -m analysis.findings

-- Q1. Where does a Computer Systems Analyst's pay go furthest?
--     "Pay after rent" = median salary minus 12 months of median rent.
--     Large metros only (1M+ people) so the list is useful to most people.
SELECT name,
       wage_computer_systems_analyst                                   AS salary,
       median_gross_rent * 12                                          AS yearly_rent,
       wage_computer_systems_analyst - median_gross_rent * 12          AS pay_after_rent
FROM metro_summary
WHERE population >= 1000000 AND wage_computer_systems_analyst IS NOT NULL
ORDER BY pay_after_rent DESC
LIMIT 10;

-- Q2. Which large metros are hardest on renters?
--     Rent as a share of income: 30%+ is the usual "cost-burdened" line.
SELECT name, median_gross_rent, median_household_income, rent_pct_of_income
FROM metro_summary
WHERE population >= 1000000
ORDER BY rent_pct_of_income DESC
LIMIT 10;

-- Q3. Where is the job market getting better or worse?
--     Change in the 12-month average unemployment rate vs. the year before.
SELECT name, unemployment_12mo_avg, unemployment_change_1yr
FROM metro_summary
WHERE population >= 1000000
ORDER BY unemployment_change_1yr ASC   -- most improved first
LIMIT 10;

-- Q4. How big is the IT pay premium?
--     IT support pay vs. the median for all jobs in the same metro.
SELECT name, wage_it_support, wage_all_jobs,
       ROUND(100.0 * (wage_it_support - wage_all_jobs) / wage_all_jobs, 1) AS it_support_premium_pct
FROM metro_summary
WHERE population >= 1000000 AND wage_it_support IS NOT NULL
ORDER BY it_support_premium_pct DESC
LIMIT 10;

-- Q5. Owning vs. renting: where are homes most out of reach?
--     Median home value divided by median household income (3 or less is traditionally "affordable").
SELECT name, median_home_value, median_household_income, home_price_to_income
FROM metro_summary
WHERE population >= 1000000
ORDER BY home_price_to_income DESC
LIMIT 10;
