"""Small helpers for talking to the SQLite database."""
import sqlite3
from datetime import datetime, timezone

from pipeline.config import DB_PATH, SCHEMA_PATH


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    """Open the database (creating it if needed) and make sure tables exist."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA_PATH.read_text())
    return conn


def log_run(conn, step, started_at, status, rows_loaded=None, message=None):
    """Record one pipeline step in the pipeline_runs table."""
    conn.execute(
        "INSERT INTO pipeline_runs (started_at, finished_at, step, rows_loaded, status, message)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (started_at, now_utc(), step, rows_loaded, status, message),
    )
    conn.commit()
