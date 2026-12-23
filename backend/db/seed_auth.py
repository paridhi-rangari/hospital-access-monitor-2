import os

import bcrypt

from db_connection import get_conn


def main():
    password = os.getenv("DEMO_PASSWORD")
    if not password:
        raise SystemExit("DEMO_PASSWORD is missing in .env")

    with get_conn() as conn, conn.cursor() as cur:
        cur.execute("SELECT staff_id, role FROM staff ORDER BY staff_id")
        for staff_id, role in cur.fetchall():
            hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()
            cur.execute(
                "UPDATE staff SET username = %s, password_hash = %s WHERE staff_id = %s",
                (f"{role}{staff_id}", hashed, staff_id),
            )
        cur.execute("SELECT DISTINCT ON (role) username, role FROM staff ORDER BY role, staff_id")
        print("Logins ready. Example usernames:")
        for username, role in cur.fetchall():
            print(f"  {username}  ({role})")


if __name__ == "__main__":
    main()