"""Rank metros for one occupation by a real measure (dollars, rates, counts).

Usage examples:
    python -m analysis.rank_metros
    python -m analysis.rank_metros --job "registered nurses"
    python -m analysis.rank_metros --job 151211 --by unemployment_12mo_avg --min-pop 250000
    python -m analysis.rank_metros --list-jobs data
"""
import argparse

import pandas as pd

from pipeline.db import connect

# measure -> True if bigger is better
MEASURES = {
    "left_after_tax_and_rent": True,
    "take_home_pay": True,
    "median_annual_wage": True,
    "rent_pct_of_take_home": False,
    "employment": True,
    "jobs_per_1000": True,
    "unemployment_12mo_avg": False,
    "unemployment_change_1yr": False,
    "home_price_to_income": False,
}
SHOW = ["name", "median_annual_wage", "take_home_pay", "median_gross_rent",
        "left_after_tax_and_rent", "employment", "unemployment_12mo_avg"]


def find_occupation(conn, text):
    """Accept a 6-digit code or part of a job title."""
    rows = conn.execute(
        """SELECT DISTINCT occupation_code, occupation_name FROM wages
           WHERE occupation_code = ? OR LOWER(occupation_name) LIKE ?
           ORDER BY occupation_name""",
        (text.replace("-", ""), f"%{text.lower()}%"),
    ).fetchall()
    if not rows:
        raise SystemExit(f"No occupation matches '{text}'. Try --list-jobs.")
    exact = [r for r in rows if r[1].lower() == text.lower() or r[0] == text.replace("-", "")]
    return (exact or rows)[0]


def main():
    p = argparse.ArgumentParser(description="Rank metros by a real measure.")
    p.add_argument("--job", default="151211", help="occupation code or title (default: computer systems analysts)")
    p.add_argument("--by", choices=MEASURES, default="left_after_tax_and_rent")
    p.add_argument("--min-pop", type=int, default=1_000_000)
    p.add_argument("--top", type=int, default=10)
    p.add_argument("--list-jobs", metavar="TEXT", help="list occupations whose title contains TEXT")
    args = p.parse_args()

    conn = connect()
    if args.list_jobs:
        for code, name in conn.execute(
                "SELECT DISTINCT occupation_code, occupation_name FROM wages WHERE LOWER(occupation_name) LIKE ?"
                " ORDER BY occupation_name", (f"%{args.list_jobs.lower()}%",)):
            print(code, name)
        return

    code, title = find_occupation(conn, args.job)
    df = pd.read_sql("SELECT * FROM metro_job WHERE occupation_code = ? AND population >= ?",
                     conn, params=(code, args.min_pop))
    df = df.dropna(subset=[args.by]).sort_values(args.by, ascending=not MEASURES[args.by])
    print(f"{title}: metros with {args.min_pop:,}+ people, ranked by {args.by}\n")
    cols = SHOW if args.by in SHOW else SHOW + [args.by]
    print(df[cols].head(args.top).to_string(index=False))


if __name__ == "__main__":
    main()
