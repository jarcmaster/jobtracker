"""
db.py — database connection helpers for Angelica Job Tracker

Why this file exists:
  Centralizing MySQL access keeps SQL and connection rules in one place.
  Other modules import get_connection() or run_query() instead of repeating
  connection code.

Why environment variables (not hardcoded host/user/password):
  - Secrets never belong in source code (git history, screenshots, leaks).
  - .env is gitignored; each machine (laptop vs Docker) can set DB_HOST differently.
  - Production can inject the same variable names without changing Python files.

Why parameterized queries (%s placeholders):
  - User input is passed separately from the SQL string so the driver escapes it.
  - This prevents SQL injection: malicious input cannot become extra SQL commands.

Why commit():
  - INSERT/UPDATE/DELETE change data on the server; MySQL waits for COMMIT
    (with autocommit off) or relies on autocommit=True (default in connector).
  - We explicitly commit after writes so changes are persisted immediately.

Why close cursor and connection:
  - Cursors and connections hold server resources; closing them avoids leaks
    and "too many connections" errors under load.
"""

import os
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable, Optional

import mysql.connector
from mysql.connector import Error as MySQLError
from dotenv import load_dotenv

# Same directory as db.py = project root. override=True so DB_NAME in .env beats a stale OS env.
_PROJECT_ROOT = Path(__file__).resolve().parent
load_dotenv(_PROJECT_ROOT / ".env", override=True)


def _db_config() -> dict:
    """
    Build a dict mysql.connector.connect() understands.

    Raises KeyError if required vars are missing — fail fast at startup
    rather than mysterious None errors later.
    """
    required = ("DB_HOST", "DB_USER", "DB_PASSWORD", "DB_NAME")
    missing = [k for k in required if not os.environ.get(k)]
    if missing:
        raise RuntimeError(
            f"Missing environment variables: {', '.join(missing)}. "
            "Copy .env.example to .env and fill in values."
        )
    return {
        "host": os.environ["DB_HOST"],
        "port": int(os.environ.get("DB_PORT", "3306")),
        "user": os.environ["DB_USER"],
        "password": os.environ["DB_PASSWORD"],
        "database": os.environ["DB_NAME"],
        "autocommit": False,  # we commit explicitly after writes for clarity
    }


def get_connection():
    """
    Open one MySQL connection.

    Callers that use this directly must close the connection (try/finally)
    or use get_cursor() below which closes resources in a finally block.
    """
    return mysql.connector.connect(**_db_config())


@contextmanager
def get_cursor(dictionary: bool = True):
    """
    Context manager: yields a cursor and guarantees cleanup.

    dictionary=True → each row becomes a dict like {"id": 1, "email": "..."}
    which matches how Flask templates expect to read row fields.

    Flow:
      1) connect
      2) yield cursor
      3) on success inside 'with' block, caller may commit via connection
      4) always close cursor and connection in finally
    """
    conn = get_connection()
    cur = conn.cursor(dictionary=dictionary)
    try:
        yield conn, cur
    finally:
        try:
            cur.close()
        except MySQLError:
            pass
        try:
            conn.close()
        except MySQLError:
            pass


def fetch_all(
    sql: str,
    params: Optional[Iterable[Any]] = None,
) -> list:
    """
    Run a SELECT (or any query that returns rows), return list of dict rows.

    params: tuple/list of values bound to %s placeholders in sql.
    """
    params = params or ()
    with get_cursor() as (conn, cur):
        cur.execute(sql, params)
        rows = cur.fetchall()
        return list(rows)


def fetch_one(
    sql: str,
    params: Optional[Iterable[Any]] = None,
) -> Optional[dict]:
    """Return one row as dict, or None if no match."""
    params = params or ()
    with get_cursor() as (conn, cur):
        cur.execute(sql, params)
        row = cur.fetchone()
        return row


def execute_write(
    sql: str,
    params: Optional[Iterable[Any]] = None,
) -> int:
    """
    Run INSERT/UPDATE/DELETE, commit, return lastrowid if insert (else 0).

    lastrowid is useful after INSERT to redirect to the new application's detail page.
    """
    params = params or ()
    with get_cursor() as (conn, cur):
        cur.execute(sql, params)
        conn.commit()
        return int(cur.lastrowid or 0)


def execute_write_returning_id(sql: str, params: Optional[Iterable[Any]] = None) -> int:
    """Alias clarity for inserts that need the new primary key."""
    return execute_write(sql, params)
