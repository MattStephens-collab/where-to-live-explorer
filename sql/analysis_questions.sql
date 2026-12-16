-- Business questions answered with SQL, using the metro_summary and metro_job views.
-- Every answer is a real number (dollars, percentages, counts), never a made-up score.
-- Large metros only (1M+ people) unless noted, so the lists are useful to most people.

-- Q1. Where does a Computer Systems Analyst keep the most money after taxes and rent?
SELECT name, median_annual_wage, take_home_pay,
       median_gross_rent * 12 AS yearly_rent, left_after_tax_and_rent
FROM metro_job
WHERE occupation_code = '151211' AND population >= 1000000
ORDER BY left_after_tax_and_rent DESC
LIMIT 10;

-- Q2. Same question for the typical worker (median pay across all jobs).
SELECT name, median_annual_wage, take_home_pay, left_after_tax_and_rent
FROM metro_job
WHERE occupation_code = '000000' AND population >= 1000000
ORDER BY left_after_tax_and_rent DESC
LIMIT 10;

-- Q3. How much do state income taxes cost the typical worker?
SELECT name, tax_state, median_annual_wage, state_income_tax,
       ROUND(100.0 * state_income_tax / median_annual_wage, 1) AS state_tax_pct_of_pay
FROM metro_job
WHERE occupation_code = '000000' AND population >= 1000000
ORDER BY state_income_tax DESC
LIMIT 10;

-- Q4. Which large metros are hardest on renters?
--     Rent as a share of household income. 30%+ is the usual "cost-burdened" line.
SELECT name, median_gross_rent, median_household_income, rent_pct_of_income
FROM metro_summary
WHERE population >= 1000000
ORDER BY rent_pct_of_income DESC
LIMIT 10;

-- Q5. Where is the job market getting better?
--     Change in the 12-month average unemployment rate vs. the year before.
SELECT name, unemployment_12mo_avg, unemployment_change_1yr
FROM metro_summary
WHERE population >= 1000000
ORDER BY unemployment_change_1yr ASC
LIMIT 10;

-- Q6. Where are homes most out of reach?
--     Median home value / median household income (about 3 is traditionally "affordable").
SELECT name, median_home_value, median_household_income, home_price_to_income
FROM metro_summary
WHERE population >= 1000000
ORDER BY home_price_to_income DESC
LIMIT 10;

-- Q7. Where are Computer Systems Analyst jobs most concentrated? (all metro sizes)
--     Location quotient: 1.0 = national average share of jobs, 2.0 = twice the average.
SELECT name, employment, jobs_per_1000, location_quotient
FROM metro_job
WHERE occupation_code = '151211' AND employment >= 500
ORDER BY location_quotient DESC
LIMIT 10;
