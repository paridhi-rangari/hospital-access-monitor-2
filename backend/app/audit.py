from datetime import datetime, timezone

from backend.app.hashing import GENESIS, compute_hash
from backend.db.db_connection import get_conn


def write_access_log(staff_id, patient_id, action, ip_address, is_emergency=False):
    """Save one access log and link it to the end of the hash chain."""
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    conn = get_conn()
    try:
        with conn, conn.cursor() as cur:
            # One writer at a time, so two simultaneous requests can't fork the chain
            cur.execute("SELECT pg_advisory_xact_lock(727001)")
            cur.execute("SELECT log_hash FROM access_logs ORDER BY log_id DESC LIMIT 1")
            last = cur.fetchone()
            prev_hash = last[0] if last else GENESIS

            cur.execute("SELECT nextval(pg_get_serial_sequence('access_logs', 'log_id'))")
            log_id = cur.fetchone()[0]

            log_hash = compute_hash(prev_hash, log_id, staff_id, patient_id,
                                    action, stamp, ip_address, is_emergency)
            cur.execute(
                """
                INSERT INTO access_logs
                    (log_id, staff_id, patient_id, action, accessed_at,
                     ip_address, is_emergency, prev_hash, log_hash)
                VALUES (%s, %s, %s, %s, %s::timestamp AT TIME ZONE 'UTC',
                        %s, %s, %s, %s)
                """,
                (log_id, staff_id, patient_id, action, stamp,
                 ip_address, is_emergency, prev_hash, log_hash),
            )
        return {"log_id": log_id, "log_hash": log_hash}
    finally:
        conn.close()