"""Rank metro areas with a personal "fit score" from 0 to 100.

Each metro gets four sub-scores, each a percentile (0 = worst, 100 = best)
compared with the other metros:

  pay_after_rent      your job's median salary minus a year of median rent
  job_market          12-month average unemployment (lower is better)
  job_trend           change in unemployment over the past year (falling is better)
  home_affordability  median home value / median household income (lower is better)

The fit score is a weighted average of the four, using weights you choose.

Usage examples:
    python -m analysis.fit_score
    python -m analysis.fit_score --job data_scientist --min-pop 500000
    python -m analysis.fit_score --pay 60 --jobs 20 --trend 0 --homes 20 --top 15
"""
import argparse

import pandas as pd

from pipeline.db import connect

JOBS = {
    "computer_systems_analyst": "wage_computer_systems_analyst",
    "it_support": "wage_it_support",
    "data_scientist": "wage_data_scientist",
    "management_analyst": "wage_management_analyst",
    "sysadmin": "wage_sysadmin",
    "all_jobs": "wage_all_jobs",
}


def percentile(series, higher_is_better=True):
    """Turn raw values into 0-100 percentile ranks."""
    ranks = series.rank(pct=True, ascending=higher_is_better)
    return (ranks * 100).round(1)


def score_metros(df, job="computer_systems_analyst", weights=None, min_pop=0):
    weights = weights or {"pay_after_rent": 40, "job_market": 25, "job_trend": 10, "home_affordability": 25}
    wage_col = JOBS[job]

    df = df[(df["population"] >= min_pop) & df[wage_col].notna()].copy()
    df["salary"] = df[wage_col]
    df["pay_after_rent"] = df[wage_col] - df["median_gross_rent"] * 12

    df["s_pay_after_rent"] = percentile(df["pay_after_rent"], higher_is_better=True)
    df["s_job_market"] = percentile(df["unemployment_12mo_avg"], higher_is_better=False)
    df["s_job_trend"] = percentile(df["unemployment_change_1yr"], higher_is_better=False)
    df["s_home_affordability"] = percentile(df["home_price_to_income"], higher_is_better=False)

    total = sum(weights.values())
    df["fit_score"] = sum(df[f"s_{k}"] * w for k, w in weights.items()) / total
    df["fit_score"] = df["fit_score"].round(1)
    df["rank"] = df["fit_score"].rank(ascending=False, method="min").astype(int)
    return df.sort_values("fit_score", ascending=False)


def load_summary():
    conn = connect()
    df = pd.read_sql("SELECT * FROM metro_summary", conn)
    conn.close()
    return df


def main():
    parser = argparse.ArgumentParser(description="Rank metros by personal fit.")
    parser.add_argument("--job", choices=JOBS, default="computer_systems_analyst")
    parser.add_argument("--min-pop", type=int, default=1_000_000, help="smallest metro to include")
    parser.add_argument("--pay", type=float, default=40, help="weight for pay after rent")
    parser.add_argument("--jobs", type=float, default=25, help="weight for low unemployment")
    parser.add_argument("--trend", type=float, default=10, help="weight for improving job market")
    parser.add_argument("--homes", type=float, default=25, help="weight for affordable homes")
    parser.add_argument("--top", type=int, default=10)
    args = parser.parse_args()

    weights = {"pay_after_rent": args.pay, "job_market": args.jobs,
               "job_trend": args.trend, "home_affordability": args.homes}
    ranked = score_metros(load_summary(), args.job, weights, args.min_pop)
    cols = ["rank", "name", "fit_score", "salary", "median_gross_rent",
            "pay_after_rent", "unemployment_12mo_avg", "home_price_to_income"]
    print(ranked[cols].head(args.top).to_string(index=False))


if __name__ == "__main__":
    main()
