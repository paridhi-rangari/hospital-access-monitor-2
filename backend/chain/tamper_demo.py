"""Attacker edits log 100 AND rewrites every later fingerprint.
python -m backend.chain.tamper_demo attack | restore"""
import json
import sys
from pathlib import Path

from psycopg2.extras import execute_values

from backend.app.hashing import GENESIS, compute_hash
from backend.db.db_connection import get_conn

BACKUP = Path(__file__).with_name("tamper_backup.json")
TARGET = 100


def rewrite(cur, start):
    cur.execute("SELECT log_id, staff_id, patient_id, action, accessed_at AT TIME ZONE 'UTC', "
                "ip_address, is_emergency FROM access_logs WHERE log_id >= %s ORDER BY log_id", (start,))
    rows = cur.fetchall()
    cur.execute("SELECT log_hash FROM access_logs WHERE log_id < %s ORDER BY log_id DESC LIMIT 1", (start,))
    before = cur.fetchone()
    prev, updates = (before[0] if before else GENESIS), []
    for log_id, staff, patient, action, at, ip, emergency in rows:
        new = compute_hash(prev, log_id, staff, patient, action,
                           at.strftime("%Y-%m-%d %H:%M:%S"), ip, emergency)
        updates.append((log_id, prev, new))
        prev = new
    execute_values(cur, "UPDATE access_logs AS l SET prev_hash = v.p, log_hash = v.h "
                        "FROM (VALUES %s) AS v(id, p, h) WHERE l.log_id = v.id", updates, page_size=1000)


def main():
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "attack" and not BACKUP.exists():
        with get_conn() as conn, conn.cursor() as cur:
            cur.execute("SELECT action FROM access_logs WHERE log_id = %s", (TARGET,))
            original = cur.fetchone()[0]
            BACKUP.write_text(json.dumps({"action": original}))
            cur.execute("UPDATE access_logs SET action = %s WHERE log_id = %s",
                        ("export" if original != "export" else "print", TARGET))
            rewrite(cur, TARGET)
        print("Attack done. Now verify against the blockchain.")
    elif command == "restore" and BACKUP.exists():
        with get_conn() as conn, conn.cursor() as cur:
            cur.execute("UPDATE access_logs SET action = %s WHERE log_id = %s",
                        (json.loads(BACKUP.read_text())["action"], TARGET))
            rewrite(cur, TARGET)
        BACKUP.unlink()
        print("Restored.")
    else:
        print(__doc__, "\nUse 'attack' first, then 'restore'.")


if __name__ == "__main__":
    main()
