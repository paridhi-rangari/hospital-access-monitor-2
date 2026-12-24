from psycopg2.extras import RealDictCursor

from backend.db.db_connection import get_conn


def query(sql, params=None, one=False):
    """Run a SELECT and return the rows as dictionaries."""
    conn = get_conn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, params)
            return cur.fetchone() if one else cur.fetchall()
    finally:
        conn.close()


def execute(sql, params=None, one=False):
    """Run an INSERT or UPDATE, save it, and optionally return one RETURNING row."""
    conn = get_conn()
    try:
        with conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, params)
            return cur.fetchone() if one else None
    finally:
        conn.close()
