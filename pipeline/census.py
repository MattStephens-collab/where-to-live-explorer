"""Extract + transform + load metro-area data from the Census Bureau API.

Source: American Community Survey (ACS) 5-year estimates.
Docs:   https://www.census.gov/data/developers/data-sets/acs-5year.html
"""
import re

import requests

from pipeline import config
from pipeline.db import now_utc

BASE_URL = "https://api.census.gov/data/{year}/acs/acs5"
GEOGRAPHY = "metropolitan statistical area/micropolitan statistical area:*"


def _to_number(value, as_type=int):
    """Census marks missing values with big negative codes like -666666666."""
    if value is None:
        return None
    try:
        number = float(value)
    except ValueError:
        return None
    if number < 0:
        return None
    return as_type(number)


def _primary_state(name: str):
    """'Dallas-Fort Worth-Arlington, TX Metro Area' -> 'TX'."""
    match = re.search(r",\s*([A-Z]{2})", name)
    return match.group(1) if match else None


def fetch_metros():
    """Download the newest published ACS 5-year table for all metro areas.

    Returns (year, rows), where rows is a list of dicts.
    """
    if not config.CENSUS_API_KEY:
        raise RuntimeError("CENSUS_API_KEY is not set. See .env.example.")

    params = {
        "get": "NAME," + ",".join(config.ACS_VARIABLES),
        "for": GEOGRAPHY,
        "key": config.CENSUS_API_KEY,
    }
    # Try the newest year first; Census releases each year's data in December.
    for year in range(config.ACS_LATEST_YEAR_TO_TRY, config.ACS_LATEST_YEAR_TO_TRY - 4, -1):
        resp = requests.get(BASE_URL.format(year=year), params=params, timeout=60)
        if resp.status_code == 200 and resp.text.lstrip().startswith("["):
            table = resp.json()
            header, data = table[0], table[1:]
            rows = [dict(zip(header, r)) for r in data]
            return year, rows
        print(f"  ACS {year} not available (HTTP {resp.status_code}), trying an earlier year")
    raise RuntimeError("Could not find a published ACS 5-year dataset.")


def transform(year, raw_rows):
    """Keep metro areas only (drop smaller 'Micro Areas') and clean the values."""
    loaded_at = now_utc()
    cleaned = []
    for r in raw_rows:
        name = r["NAME"]
        if not name.endswith("Metro Area"):
            continue
        cleaned.append({
            "cbsa_code": r["metropolitan statistical area/micropolitan statistical area"],
            "name": name,
            "primary_state": _primary_state(name),
            "population": _to_number(r["B01003_001E"]),
            "median_household_income": _to_number(r["B19013_001E"]),
            "median_gross_rent": _to_number(r["B25064_001E"]),
            "median_home_value": _to_number(r["B25077_001E"]),
            "rent_pct_of_income": _to_number(r["B25071_001E"], float),
            "acs_year": year,
            "loaded_at": loaded_at,
        })
    return cleaned


def load(conn, rows):
    """Insert or update each metro (an 'upsert'), so re-running is safe."""
    conn.executemany(
        """
        INSERT INTO metros (cbsa_code, name, primary_state, population,
            median_household_income, median_gross_rent, median_home_value,
            rent_pct_of_income, acs_year, loaded_at)
        VALUES (:cbsa_code, :name, :primary_state, :population,
            :median_household_income, :median_gross_rent, :median_home_value,
            :rent_pct_of_income, :acs_year, :loaded_at)
        ON CONFLICT(cbsa_code) DO UPDATE SET
            name = excluded.name,
            primary_state = excluded.primary_state,
            population = excluded.population,
            median_household_income = excluded.median_household_income,
            median_gross_rent = excluded.median_gross_rent,
            median_home_value = excluded.median_home_value,
            rent_pct_of_income = excluded.rent_pct_of_income,
            acs_year = excluded.acs_year,
            loaded_at = excluded.loaded_at
        """,
        rows,
    )
    conn.commit()
    return len(rows)


def run(conn):
    year, raw = fetch_metros()
    rows = transform(year, raw)
    count = load(conn, rows)
    return count, f"ACS 5-year {year}"
