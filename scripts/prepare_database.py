"""Prepare the database: create missing tables, then load the policies if the library is empty.

Runs when the app container starts. Also handy on your own machine:
  python scripts/prepare_database.py
"""
import subprocess
import sys
import time
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import get_database_url  # noqa: E402


def wait_for_database(url: str, attempts: int = 30, delay: float = 2.0) -> None:
    for attempt in range(1, attempts + 1):
        try:
            with psycopg.connect(url, connect_timeout=5):
                return
        except psycopg.OperationalError:
            print(f"Waiting for the database ({attempt}/{attempts})...", flush=True)
            time.sleep(delay)
    sys.exit("The database did not become ready in time.")


def apply_schema(url: str) -> None:
    """The schema file is written so that running it again changes nothing."""
    schema = (ROOT / "sql" / "schema.sql").read_text(encoding="utf-8")
    with psycopg.connect(url) as conn:
        conn.execute(schema)


def policy_chunk_count(url: str) -> int:
    with psycopg.connect(url) as conn:
        return conn.execute("SELECT count(*) FROM policy_chunks").fetchone()[0]


def main() -> int:
    url = get_database_url()
    wait_for_database(url)
    apply_schema(url)

    count = policy_chunk_count(url)
    if count > 0:
        print(f"Policy library ready ({count} chunks).", flush=True)
        return 0

    print("Policy library is empty: loading the policies (the first run downloads the model)...", flush=True)
    result = subprocess.run([sys.executable, str(ROOT / "scripts" / "ingest.py")], cwd=ROOT, check=False)
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
