from pathlib import Path

from db_connection import get_conn

if __name__ == "__main__":
    sql = (Path(__file__).parent / "schema.sql").read_text()
    with get_conn() as conn, conn.cursor() as cur:
        cur.execute(sql)
    print("Tables created.")