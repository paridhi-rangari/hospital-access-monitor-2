import hashlib
from io import StringIO
from pathlib import Path

import pandas as pd

from db_connection import get_conn

DATA = Path(__file__).resolve().parents[2] / "ml" / "data"
GENESIS = "0" * 64


def add_hash_chain(logs):
    prev = GENESIS
    prev_hashes, hashes = [], []
    for r in logs.itertuples(index=False):
        payload = "|".join(str(x) for x in [prev, r.log_id, r.staff_id, r.patient_id,
                                            r.action, r.accessed_at, r.ip_address,
                                            r.is_emergency])
        h = hashlib.sha256(payload.encode()).hexdigest()
        prev_hashes.append(prev)
        hashes.append(h)
        prev = h
    logs["prev_hash"] = prev_hashes
    logs["log_hash"] = hashes
    return logs


def copy_df(cur, df, table, cols):
    buf = StringIO()
    df[cols].to_csv(buf, index=False, header=False)
    buf.seek(0)
    cur.copy_expert(f"COPY {table} ({', '.join(cols)}) FROM STDIN WITH CSV", buf)


def main():
    staff = pd.read_csv(DATA / "staff.csv")
    patients = pd.read_csv(DATA / "patients.csv")
    logs = add_hash_chain(pd.read_csv(DATA / "access_logs.csv"))

    with get_conn() as conn, conn.cursor() as cur:
        cur.execute("TRUNCATE alerts, access_logs, patients, staff RESTART IDENTITY CASCADE;")
        copy_df(cur, staff, "staff",
                ["staff_id", "full_name", "surname", "role", "department", "shift"])
        copy_df(cur, patients, "patients",
                ["patient_id", "full_name", "surname", "department", "is_vip"])
        copy_df(cur, logs, "access_logs",
                ["log_id", "staff_id", "patient_id", "action", "accessed_at", "ip_address",
                 "is_emergency", "snooping_label", "snooping_type", "prev_hash", "log_hash"])
        for table, col in [("staff", "staff_id"), ("patients", "patient_id"),
                           ("access_logs", "log_id")]:
            cur.execute(f"SELECT setval(pg_get_serial_sequence('{table}', '{col}'), "
                        f"(SELECT MAX({col}) FROM {table}))")
        for table in ["staff", "patients", "access_logs"]:
            cur.execute(f"SELECT COUNT(*) FROM {table}")
            print(f"{table}: {cur.fetchone()[0]} rows")


if __name__ == "__main__":
    main()