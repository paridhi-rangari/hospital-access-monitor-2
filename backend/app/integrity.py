from backend.app.database import query
from backend.app.hashing import GENESIS, compute_hash


def verify_chain():
    """Recompute every fingerprint and report the first row that doesn't match."""
    rows = query("""
        SELECT log_id, staff_id, patient_id, action,
               accessed_at AT TIME ZONE 'UTC' AS accessed_utc,
               ip_address, is_emergency, prev_hash, log_hash
        FROM access_logs ORDER BY log_id""")
    prev, last_id = GENESIS, None
    for checked, r in enumerate(rows):
        stamp = r["accessed_utc"].strftime("%Y-%m-%d %H:%M:%S")
        expected = compute_hash(prev, r["log_id"], r["staff_id"], r["patient_id"],
                                r["action"], stamp, r["ip_address"], r["is_emergency"])
        if r["prev_hash"] != prev or r["log_hash"] != expected:
            return {"valid": False, "checked": checked, "first_broken_log_id": r["log_id"],
                    "head_log_id": None, "head_hash": None}
        prev, last_id = r["log_hash"], r["log_id"]
    return {"valid": True, "checked": len(rows), "first_broken_log_id": None,
            "head_log_id": last_id, "head_hash": prev if rows else None}
