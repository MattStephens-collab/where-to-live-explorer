# Findings: Stage 3 analysis

*Data: Census ACS 2020–2024 5-year estimates (rent, income, home values), BLS May 2025 wages, and BLS monthly unemployment through October 2026. Covers the 56 U.S. metros with 1M+ people unless noted. Queries are in [`sql/analysis_questions.sql`](../sql/analysis_questions.sql).*

## 1. Big paychecks mostly keep up with big rents
For computer systems analysts, **San Jose** leaves the most pay after a year of median rent ($157,140 salary − $34,080 rent = **$123,060**). Next come Providence ($112,896) and Seattle ($109,690). Across all 393 metros, pay and rent rise together: the correlation is 0.63 for analyst wages and 0.69 for all jobs. So expensive cities still tend to come out ahead on raw dollars.

## 2. Raw dollars aren't the whole story
When the job market and home prices count too, using the default fit score (40% pay after rent, 25% low unemployment, 10% improving job market, 25% affordable homes), the Midwest takes the top spots for a computer systems analyst:

| Rank | Metro | Fit score | Salary | Median rent | Unemployment (12-mo avg) | Home price ÷ income |
|---|---|---|---|---|---|---|
| 1 | Cleveland, OH | 79.3 | $101,540 | $1,050 | 3.10% | 3.05 |
| 2 | Cincinnati, OH-KY-IN | 78.9 | $103,450 | $1,105 | 3.64% | 3.19 |
| 3 | Columbus, OH | 76.2 | $107,230 | $1,274 | 3.38% | 3.67 |
| 4 | Indianapolis, IN | 73.7 | $101,890 | $1,191 | 3.08% | 3.33 |
| 5 | Atlanta, GA | 73.0 | $119,090 | $1,672 | 3.38% | 4.10 |

## 3. Ohio's job markets improved the most
Over the past year, the 12-month average unemployment rate fell the most in **Columbus (−1.02 points)**, **Cleveland (−0.95)** and **Cincinnati (−0.82)**.

## 4. Florida and California are hardest on renters
In **Miami**, the median renter household spends **37.9%** of its income on rent, the highest of any large metro. Orlando (35.0%) and Riverside, CA (34.4%) follow. Anything over 30% is the usual "cost-burdened" line.

## 5. Homes are furthest out of reach in coastal California
In Los Angeles, the median home costs **9.1×** the median household income. San Jose (8.9×), Honolulu (8.5×) and San Francisco (8.4×) are close behind. The traditional "affordable" benchmark is about 3×.

## Caveats (read before quoting these numbers)
* **Pay after rent ignores taxes**, utilities beyond rent, and other living costs. It's a comparison tool, not a budget.
* **The data covers different years.** Rent and income come from the 2020–2024 survey average, while wages are from 2025. Since rents rose during that time, recent rent is likely higher than shown. The 2021–2025 Census release will update this.
* **Medians hide a lot.** Neighborhoods within a metro vary widely.
* **Some outliers are worth a closer look.** For example, the BLS shows IT support specialists in Sacramento earning a median of $106,040, 77% above the metro's all-jobs median. That may reflect the large number of state-government IT jobs there.
