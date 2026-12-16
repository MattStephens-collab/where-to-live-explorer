"""Settings shared by every part of the pipeline.

Keys are read from environment variables, never written in the code,
so they can't leak when the code is published on GitHub.
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = ROOT / "data" / "where_to_live.db"
SCHEMA_PATH = ROOT / "sql" / "schema.sql"


def _load_dotenv() -> None:
    """Read KEY=value lines from a local .env file, if there is one.

    This lets you keep keys in a .env file on your own computer.
    Values already set in the environment win.
    """
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip())


_load_dotenv()
CENSUS_API_KEY = os.environ.get("CENSUS_API_KEY", "")
BLS_API_KEY = os.environ.get("BLS_API_KEY", "")

# --- Census (American Community Survey, 5-year estimates) -------------------
# The newest year we try first; the pipeline falls back to older years
# until it finds one the Census Bureau has published.
ACS_LATEST_YEAR_TO_TRY = 2025

# Census variable code -> our column name.
ACS_VARIABLES = {
    "B01003_001E": "population",
    "B19013_001E": "median_household_income",
    "B25064_001E": "median_gross_rent",
    "B25077_001E": "median_home_value",
    "B25071_001E": "rent_pct_of_income",
}

# --- BLS ---------------------------------------------------------------------
# Occupations to pull wages for (SOC code -> name). "000000" is all jobs.
# Add or remove occupations here to change what the explorer covers.
OCCUPATIONS = {
    "000000": "All occupations",
    "151211": "Computer Systems Analysts",
    "151232": "Computer User Support Specialists",
    "152051": "Data Scientists",
    "131111": "Management Analysts",
    "151244": "Network and Computer Systems Administrators",
}

# How many years of monthly unemployment data to keep.
UNEMPLOYMENT_YEARS = 3
# How many years of annual wage data to request. Note: the BLS API only
# serves the most recent year of OEWS wages, so history builds up over time.
WAGE_YEARS = 3
