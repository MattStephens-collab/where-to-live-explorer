"""Run the whole pipeline: Census first (it defines the list of metros), then
BLS unemployment, BLS wages for every occupation, and take-home pay.

Usage (from the project folder):
    python -m pipeline.run_pipeline
"""
import sys

from pipeline import bea, bls, census, hud, oews, taxes
from pipeline.db import connect, log_run, now_utc


def run_step(conn, name, func):
    started = now_utc()
    print(f"-> {name}")
    try:
        result = func()
        count, note = result if isinstance(result, tuple) else (result, None)
        log_run(conn, name, started, "success", count, note)
        print(f"   loaded {count} rows" + (f" ({note})" if note else ""))
        return True
    except Exception as exc:  # log the failure, keep going with other steps
        log_run(conn, name, started, "failed", None, str(exc)[:500])
        print(f"   FAILED: {exc}")
        return False


def main():
    conn = connect()
    ok = run_step(conn, "census_metros", lambda: census.run(conn))

    metros = conn.execute("SELECT cbsa_code, name FROM metros").fetchall()
    if not metros:
        print("No metros in the database yet, so the BLS steps are skipped.")
        sys.exit(1)

    ok &= run_step(conn, "census_main_cities", lambda: census.run_main_cities(conn))
    ok &= run_step(conn, "bls_unemployment", lambda: bls.load_unemployment(conn, metros))
    ok &= run_step(conn, "oews_wages", lambda: oews.run(conn))
    ok &= run_step(conn, "hud_fair_market_rents", lambda: hud.run(conn))
    ok &= run_step(conn, "bea_price_parities", lambda: bea.run(conn))
    ok &= run_step(conn, "take_home_pay", lambda: taxes.run(conn))
    conn.close()
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
