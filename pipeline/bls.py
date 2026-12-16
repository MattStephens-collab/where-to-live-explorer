"""Extract + transform + load jobs data from the Bureau of Labor Statistics API.

Two BLS programs are used:
  * LAUS (Local Area Unemployment Statistics): monthly unemployment rate by metro
  * OEWS (Occupational Employment and Wage Statistics): annual wages by metro and job
Docs: https://www.bls.gov/developers/
"""
import re
from datetime import date

import requests

from pipeline import config

API_URL = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
SERIES_PER_REQUEST = 50  # BLS limit with a registered key

# BLS builds unemployment series IDs from a 2-digit state code (FIPS code).
STATE_FIPS = {
    "AL": "01", "AK": "02", "AZ": "04", "AR": "05", "CA": "06", "CO": "08", "CT": "09",
    "DE": "10", "DC": "11", "FL": "12", "GA": "13", "HI": "15", "ID": "16", "IL": "17",
    "IN": "18", "IA": "19", "KS": "20", "KY": "21", "LA": "22", "ME": "23", "MD": "24",
    "MA": "25", "MI": "26", "MN": "27", "MS": "28", "MO": "29", "MT": "30", "NE": "31",
    "NV": "32", "NH": "33", "NJ": "34", "NM": "35", "NY": "36", "NC": "37", "ND": "38",
    "OH": "39", "OK": "40", "OR": "41", "PA": "42", "RI": "44", "SC": "45", "SD": "46",
    "TN": "47", "TX": "48", "UT": "49", "VT": "50", "VA": "51", "WA": "53", "WV": "54",
    "WI": "55", "WY": "56", "PR": "72",
}


def unemployment_series_id(state_abbr, cbsa_code):
    # LAU + MT (metro) + state + CBSA + 000000 + 03 (unemployment rate)
    return f"LAUMT{STATE_FIPS[state_abbr]}{cbsa_code}00000003"


def wage_series_id(cbsa_code, occupation_code):
    # OE + U (not seasonally adjusted) + M (metro) + area (7 digits)
    # + industry 000000 (all) + occupation + 13 (annual median wage)
    return f"OEUM00{cbsa_code}000000{occupation_code}13"


def _to_number(value, as_type=float):
    """BLS uses symbols like '-' or '#' when a number is suppressed or top-coded."""
    try:
        return as_type(float(value.replace(",", "")))
    except (ValueError, AttributeError):
        return None


def fetch_series(series_ids, start_year, end_year):
    """Ask BLS for many series, 50 at a time. Returns {series_id: [data points]}."""
    if not config.BLS_API_KEY:
        raise RuntimeError("BLS_API_KEY is not set. See .env.example.")
    results, missing = {}, []
    for i in range(0, len(series_ids), SERIES_PER_REQUEST):
        batch = series_ids[i:i + SERIES_PER_REQUEST]
        payload = {
            "seriesid": batch,
            "startyear": str(start_year),
            "endyear": str(end_year),
            "registrationkey": config.BLS_API_KEY,
        }
        resp = requests.post(API_URL, json=payload, timeout=120)
        resp.raise_for_status()
        body = resp.json()
        if body.get("status") != "REQUEST_SUCCEEDED":
            raise RuntimeError(f"BLS request failed: {body.get('message')}")
        for series in body["Results"]["series"]:
            if series["data"]:
                results[series["seriesID"]] = series["data"]
            else:
                missing.append(series["seriesID"])
    if missing:
        print(f"  BLS had no data for {len(missing)} of {len(series_ids)} series requested")
    return results


def _states_in_name(name):
    """'Davenport-Moline-Rock Island, IA-IL Metro Area' -> ['IA', 'IL']."""
    match = re.search(r",\s*([A-Z]{2}(?:-[A-Z]{2})*)", name)
    return match.group(1).split("-") if match else []


def load_unemployment(conn, metros):
    """metros: list of (cbsa_code, name).

    BLS files a metro that spans several states under one of them, usually
    the first one in its name, but not always (Davenport, IA-IL is filed
    under Illinois). So we ask for every state in the name and keep
    whichever one BLS has.
    """
    end_year = date.today().year
    start_year = end_year - config.UNEMPLOYMENT_YEARS + 1
    id_to_cbsa = {
        unemployment_series_id(state, cbsa): cbsa
        for cbsa, name in metros
        for state in _states_in_name(name) if state in STATE_FIPS
    }
    data = fetch_series(list(id_to_cbsa), start_year, end_year)
    rows = []
    for series_id, points in data.items():
        for p in points:
            if not p["period"].startswith("M") or p["period"] == "M13":  # M13 = annual average
                continue
            preliminary = any(f.get("code") == "P" for f in p.get("footnotes", []) if f)
            rows.append((id_to_cbsa[series_id], int(p["year"]), int(p["period"][1:]),
                         _to_number(p["value"]), int(preliminary)))
    conn.executemany(
        """INSERT INTO unemployment (cbsa_code, year, month, rate_pct, preliminary)
           VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(cbsa_code, year, month) DO UPDATE SET
               rate_pct = excluded.rate_pct, preliminary = excluded.preliminary""",
        rows,
    )
    conn.commit()
    return len(rows)


def load_wages(conn, metros):
    end_year = date.today().year
    start_year = end_year - config.WAGE_YEARS
    id_to_key = {
        wage_series_id(cbsa, occ): (cbsa, occ)
        for cbsa, _ in metros for occ in config.OCCUPATIONS
    }
    data = fetch_series(list(id_to_key), start_year, end_year)
    rows = []
    for series_id, points in data.items():
        cbsa, occ = id_to_key[series_id]
        for p in points:
            rows.append((cbsa, occ, config.OCCUPATIONS[occ], int(p["year"]),
                         _to_number(p["value"], int)))
    conn.executemany(
        """INSERT INTO wages (cbsa_code, occupation_code, occupation_name, year, median_annual_wage)
           VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(cbsa_code, occupation_code, year) DO UPDATE SET
               median_annual_wage = excluded.median_annual_wage""",
        rows,
    )
    conn.commit()
    return len(rows)
