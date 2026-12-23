"""Turn raw access logs into numbers the AI model can learn from."""
import numpy as np
import pandas as pd

SHIFT_HOURS = {"day": range(8, 16), "evening": range(16, 24), "night": range(0, 8)}

FEATURES = [
    "hour", "off_shift", "cross_department", "is_vip", "same_surname",
    "is_emergency", "is_clinical", "is_edit", "is_print_export",
    "accesses_last_hour", "prior_accesses_to_patient",
]


def build_features(logs, staff, patients):
    s = staff[["staff_id", "surname", "role", "department", "shift"]].rename(
        columns={"surname": "staff_surname", "department": "staff_dept"})
    p = patients[["patient_id", "surname", "department", "is_vip"]].rename(
        columns={"surname": "patient_surname", "department": "patient_dept"})
    df = logs.merge(s, on="staff_id", how="left").merge(p, on="patient_id", how="left")

    df["accessed_at"] = pd.to_datetime(df["accessed_at"], utc=True).dt.tz_localize(None)
    df = df.sort_values(["accessed_at", "log_id"]).reset_index(drop=True)

    df["hour"] = df["accessed_at"].dt.hour
    df["off_shift"] = [int(h not in SHIFT_HOURS[sh]) for h, sh in zip(df["hour"], df["shift"])]
    clinical = df["role"].isin(["doctor", "nurse"])
    df["is_clinical"] = clinical.astype(int)
    df["cross_department"] = (clinical & (df["staff_dept"] != df["patient_dept"])).astype(int)
    df["is_vip"] = df["is_vip"].astype(int)
    df["same_surname"] = (df["staff_surname"] == df["patient_surname"]).astype(int)
    df["is_emergency"] = df["is_emergency"].astype(int)
    df["is_edit"] = (df["action"] == "edit").astype(int)
    df["is_print_export"] = df["action"].isin(["print", "export"]).astype(int)

    # How many records did this person open in the 60 minutes up to this one?
    last_hour = np.zeros(len(df), dtype=int)
    times = df["accessed_at"].to_numpy()
    for _, idx in df.groupby("staff_id").indices.items():
        t = times[idx].astype("datetime64[s]").astype("int64")
        start = np.searchsorted(t, t - 3600, side="left")
        last_hour[idx] = np.arange(len(t)) - start + 1
    df["accesses_last_hour"] = last_hour

    # How many times did this person open this same patient before?
    df["prior_accesses_to_patient"] = df.groupby(["staff_id", "patient_id"]).cumcount()
    return df


def explain(r):
    """Plain-English reasons for one scored row (a dictionary)."""
    reasons = []
    if r["off_shift"]:
        reasons.append(f"Opened at {int(r['hour']):02d}:00, outside the assigned {r['shift']} shift")
    if r["is_vip"]:
        reasons.append("Patient is flagged as VIP")
    if r["cross_department"]:
        reasons.append(f"Patient belongs to {r['patient_dept']}, staff member works in {r['staff_dept']}")
    if r["same_surname"]:
        reasons.append(f"Patient shares the surname {r['patient_surname']} with the staff member")
    if r["accesses_last_hour"] >= 8:
        reasons.append(f"{int(r['accesses_last_hour'])} records opened within one hour")
    if r["is_emergency"]:
        reasons.append("Marked as emergency (break-the-glass) access")
    return "; ".join(reasons) or "Unusual combination of signals"