# Findings

*Data: BLS May 2025 wages for 825 occupations, 2026 federal, state and payroll taxes (PolicyEngine US; single filer, standard deduction), Census ACS 2020–2024 5-year estimates (rent, income, home values), and BLS monthly unemployment through October 2026. Covers the 56 U.S. metros with 1M+ people unless noted. Queries are in [`sql/analysis_questions.sql`](../sql/analysis_questions.sql).*

**"Left after tax and rent"** = take-home pay (salary minus federal income, state income and payroll taxes) minus 12 months of median rent.

## 1. Taxes reshuffle the rankings
Before taxes, San Jose pays computer systems analysts the most by far ($157,140). After taxes and rent, **Providence ($78,961 left)**, **Seattle ($78,643)** and **Dallas–Fort Worth ($75,640)** all come out ahead of San Jose ($74,366). San Jose analysts pay $10,225 in California income tax. Seattle and Dallas analysts pay none, because Washington and Texas have no state income tax.

| Metro | Median salary | Take-home pay | Yearly rent | Left after tax and rent |
|---|---|---|---|---|
| Providence, RI-MA | $128,580 | $94,645 | $15,684 | $78,961 |
| Seattle, WA | $133,690 | $102,643 | $24,000 | $78,643 |
| Dallas–Fort Worth, TX | $122,520 | $95,008 | $19,368 | $75,640 |
| San Jose, CA | $157,140 | $108,446 | $34,080 | $74,366 |
| Houston, TX | $113,440 | $88,635 | $17,160 | $71,475 |

## 2. For the typical worker, Seattle leads
Across all jobs, the median worker in **Seattle** keeps **$35,912** after tax and rent. Next come Washington, DC ($31,272) and Hartford, CT ($31,035). At the bottom are **Riverside, CA ($18,032)**, Orlando ($18,526) and Miami ($18,834), where pay is low relative to rent.

## 3. State income tax ranges from $0 to $4,000+ for a typical worker
A median worker in Portland, OR pays **$4,127** a year in state income tax (6.8% of pay), the most of any large metro. In Texas, Florida, Washington, Nevada and Tennessee, they pay $0.

## 4. Florida and California are hardest on renters
The median renter household in **Miami** spends **37.9%** of its income on rent. Orlando (35.0%) and Riverside, CA (34.4%) follow. 30% is the usual "cost-burdened" line.

## 5. Ohio's job markets improved the most
The 12-month average unemployment rate fell **1.02 points in Columbus**, 0.95 in Cleveland and 0.82 in Cincinnati, compared with the year before.

## 6. Homes are furthest out of reach in coastal California
In Los Angeles, the median home costs **9.1×** the median household income. San Jose (8.9×), Honolulu (8.5×) and San Francisco (8.4×) are close behind. About 3× is the traditional "affordable" benchmark.

## 7. Analyst jobs cluster around government and defense hubs
Computer systems analysts make up the biggest share of jobs in **Lexington Park, MD** and **Huntsville, AL**, at 2.9× the national average for each. Among large metros, **Seattle** has the highest concentration (2.7×).

## Caveats (read before quoting these numbers)
* **Taxes cover a single filer with no dependents** taking the standard deduction. Families, homeowners and people with other income will pay different amounts.
* **City income taxes are not included.** This matters in New York City, Philadelphia and many Ohio cities, so take-home pay there is somewhat lower than shown.
* **Multi-state metros use one state's taxes**, whichever state BLS lists first for the metro (e.g. New York, not New Jersey, for the NYC metro).
* **The data covers different years.** Rent comes from the 2020–2024 survey average, so current rents are likely higher. Wages are from 2025 and taxes from 2026.
* **Puerto Rico** metros have no take-home figures, because the tax model doesn't cover Puerto Rico's tax system.
* **Medians hide a lot.** Pay varies with experience, and rent varies by neighborhood.

## Round 2: city taxes and fresher rents
*Added after the site gained city/county income taxes (`data/taxes/localities.csv`) and HUD FY2026 Fair Market Rents (`pipeline/hud.py`).*

**City and county income taxes cost a computer systems analyst up to $4,209 a year.** Among the 56 metros with 1M+ people, 13 have a local income tax in the main city. These figures assume you live in that city.

| Metro (main city) | Median salary | Local income tax | Share of pay |
|---|---|---|---|
| New York City | $128,340 | $4,209 | 3.3% |
| Philadelphia | $105,050 | $3,929 | 3.7% |
| Baltimore (Maryland county tax) | $108,980 | $3,327 | 3.1% |
| Pittsburgh | $98,550 | $2,956 | 3.0% |
| Columbus | $107,230 | $2,681 | 2.5% |
| Detroit | $103,670 | $2,488 | 2.4% |

**HUD's 2026 Fair Market Rents run above the Census median.** In the big metros, the 2-bedroom Fair Market Rent is a median 16% above the Census 2020–2024 median rent, and the 1-bedroom is about the same as the Census median. The gap is largest in New York (+47%) and Los Angeles (+45%). Part of this is timing: Census rents average 2020–2024, while HUD estimates 2026. The website uses the HUD 1-bedroom figure by default, so it ranks Seattle first for analysts and Providence second. The table in section 1 uses Census rent, which puts Providence first.
