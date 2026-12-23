"""Score every access log in the database and create alerts for risky ones."""
import sys
from pathlib import Path

import joblib
import pandas as pd
from psycopg2.extras import execute_values

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "db"))

from db_connection import get_conn  # noqa: E402
from features import FEATURES, build_features, explain  # noqa: E402

MODEL_PATH = ROOT / "ml" / "models" / "risk_model.joblib"


def read_table(cur, sql):
    cur.execute(sql)
    cols = [c[0] for c in cur.description]
    return pd.DataFrame(cur.fetchall(), columns=cols)


def main():
    bundle = joblib.load(MODEL_PATH)
    model, threshold = bundle["model"], bundle["threshold"]

    with get_conn() as conn, conn.cursor() as cur:
        logs = read_table(cur, "SELECT log_id, staff_id, patient_id, action, "
                               "accessed_at, is_emergency FROM access_logs")
        staff = read_table(cur, "SELECT staff_id, surname, role, department, shift FROM staff")
        patients = read_table(cur, "SELECT patient_id, surname, department, is_vip FROM patients")

        df = build_features(logs, staff, patients)
        df["risk_score"] = (model.predict_proba(df[FEATURES])[:, 1] * 100).round().astype(int)
        flagged = df[df["risk_score"] >= threshold * 100]
        rows = [(int(r["log_id"]), int(r["risk_score"]), explain(r))
                for r in flagged.to_dict("records")]

        cur.execute("TRUNCATE alerts RESTART IDENTITY")
        if rows:
            execute_values(cur, "INSERT INTO alerts (log_id, risk_score, reason) VALUES %s", rows)

    print(f"Scored {len(df)} logs and created {len(rows)} alerts.")
    print("Highest risk:")
    for r in flagged.sort_values("risk_score", ascending=False).head(5).to_dict("records"):
        print(f"  log {r['log_id']}: score {r['risk_score']} | {explain(r)}")


if __name__ == "__main__":
    main()