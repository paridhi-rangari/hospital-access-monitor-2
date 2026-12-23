from pathlib import Path

from db_connection import get_conn

MIGRATIONS = Path(__file__).parent / "migrations"

if __name__ == "__main__":
    with get_conn() as conn, conn.cursor() as cur:
        for sql_file in sorted(MIGRATIONS.glob("*.sql")):
            cur.execute(sql_file.read_text())
            print("Applied", sql_file.name)