"""The schema and all views build on an empty database, and the analysis queries run."""
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_schema_and_queries_run_on_empty_db():
    conn = sqlite3.connect(":memory:")
    conn.executescript((ROOT / "sql" / "schema.sql").read_text())
    for view in ["metro_summary", "metro_job"]:
        conn.execute(f"SELECT * FROM {view}").fetchall()
    sql = (ROOT / "sql" / "analysis_questions.sql").read_text()
    for stmt in [s for s in sql.split(";") if "select" in s.lower()]:
        conn.execute(stmt).fetchall()
