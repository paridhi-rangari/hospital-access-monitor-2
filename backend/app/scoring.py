"""Score one new access log with the trained model and raise an alert if it is risky."""
from datetime import timedelta, timezone
from pathlib import Path

import joblib
import pandas as pd

from backend.app.database import execute, query
from ml.features import FEATURES, SHIFT_HOURS, explain

MODEL_PATH = Path(__file__).resolve().parents[2] / "ml" / "models" / "risk_model.joblib"
HOSPITAL_TZ = timezone(timedelta(hours=5, minutes=30))  # the demo hospital runs on India time

MODEL = None
THRESHOLD = 0.5
if MODEL_PATH.exists():
    _bundle = joblib.load(MODEL_PATH)
    MODEL, THRESHOLD = _bundle["model"], _bundle["threshold"]
    MODEL.set_params(n_jobs=1)  # one row at a time: parallel workers would only slow it down
else:
    print("WARNING: risk model not found. Run ml/train_model.py. Live scoring is off.")

LOG_SQL = """
SELECT l.log_id, l.staff_id, l.patient_id, l.action, l.accessed_at, l.is_emergency,
       s.surname AS staff_surname, s.role, s.department AS staff_dept, s.shift,
       p.surname AS patient_surname, p.department AS patient_dept, p.is_vip,
       (SELECT COUNT(*) FROM access_logs x
         WHERE x.staff_id = l.staff_id
           AND x.accessed_at >= l.accessed_at - interval '1 hour'
           AND x.accessed_at <= l.accessed_at) AS accesses_last_hour,
       (SELECT COUNT(*) FROM access_logs x
         WHERE x.staff_id = l.staff_id AND x.patient_id = l.patient_id
           AND x.log_id < l.log_id) AS prior_accesses_to_patient
FROM access_logs l
JOIN staff s    ON s.staff_id = l.staff_id
JOIN patients p ON p.patient_id = l.patient_id
WHERE l.log_id = %s
"""


def score_access(log_id):
    """Return the risk score (0-100) of one log, and save an alert if it is high."""
    if MODEL is None:
        return None
    r = query(LOG_SQL, (log_id,), one=True)
    if r is None:
        return None

    hour = r["accessed_at"].astimezone(HOSPITAL_TZ).hour
    clinical = r["role"] in ("doctor", "nurse")
    row = {
        "hour": hour,
        "off_shift": int(hour not in SHIFT_HOURS[r["shift"]]),
        "cross_department": int(clinical and r["staff_dept"] != r["patient_dept"]),
        "is_vip": int(r["is_vip"]),
        "same_surname": int(r["staff_surname"] == r["patient_surname"]),
        "is_emergency": int(r["is_emergency"]),
        "is_clinical": int(clinical),
        "is_edit": int(r["action"] == "edit"),
        "is_print_export": int(r["action"] in ("print", "export")),
        "accesses_last_hour": int(r["accesses_last_hour"]),
        "prior_accesses_to_patient": int(r["prior_accesses_to_patient"]),
    }
    score = int(round(MODEL.predict_proba(pd.DataFrame([row])[FEATURES])[0, 1] * 100))

    if score >= THRESHOLD * 100:
        details = {**row, "shift": r["shift"], "staff_dept": r["staff_dept"],
                   "patient_dept": r["patient_dept"], "patient_surname": r["patient_surname"]}
        execute(
            "INSERT INTO alerts (log_id, risk_score, reason) VALUES (%s, %s, %s)",
            (log_id, score, explain(details)),
        )
    return score
    