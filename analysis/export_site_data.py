"""Export the metro_summary view to JSON for the public website (site/).

Usage: python -m analysis.export_site_data
"""
import json
from datetime import date

import pandas as pd

from pipeline.config import ROOT
from pipeline.db import connect

OUT = ROOT / "site" / "data" / "metros.json"


def short_name(name: str) -> str:
    """'Dallas-Fort Worth-Arlington, TX Metro Area' -> 'Dallas-Fort Worth-Arlington, TX'."""
    return name.replace(" Metro Area", "")


def main():
    conn = connect()
    df = pd.read_sql("SELECT * FROM metro_summary", conn)
    acs_year = conn.execute("SELECT MAX(acs_year) FROM metros").fetchone()[0]
    wage_year = conn.execute("SELECT MAX(year) FROM wages").fetchone()[0]
    y, m = conn.execute(
        "SELECT year, month FROM unemployment ORDER BY year DESC, month DESC LIMIT 1").fetchone()
    conn.close()

    df["name"] = df["name"].map(short_name)
    df = df.drop(columns=["primary_state"])
    # Replace NaN with None so it becomes JSON null
    records = df.astype(object).where(df.notna(), None).to_dict(orient="records")

    payload = {
        "generated": date.today().isoformat(),
        "sources": {
            "census_acs_5yr": f"{acs_year - 4}–{acs_year}",
            "bls_wages": f"May {wage_year}",
            "bls_unemployment_through": f"{y}-{m:02d}",
        },
        "metros": records,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, separators=(",", ":")))
    print(f"Wrote {len(records)} metros to {OUT.relative_to(ROOT)} ({OUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
