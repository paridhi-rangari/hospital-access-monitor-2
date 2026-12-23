from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.security import OAuth2PasswordRequestForm

from backend.app.audit import write_access_log
from backend.app.database import query
from backend.app.hashing import GENESIS, compute_hash
from backend.app.security import (
    create_token,
    get_current_user,
    require_roles,
    verify_password,
)

app = FastAPI(title="Hospital Access Monitor API", version="0.3.0")

RECORD_ROLES = ("doctor", "nurse", "receptionist", "admin")
AUDIT_ROLES = ("security_officer",)


@app.get("/health")
def health():
    row = query("SELECT now() AS server_time", one=True)
    return {"status": "ok", "database_time": row["server_time"]}


@app.post("/login")
def login(form: OAuth2PasswordRequestForm = Depends()):
    user = query(
        "SELECT staff_id, role, password_hash FROM staff WHERE username = %s",
        (form.username,),
        one=True,
    )
    if not user or not user["password_hash"] or not verify_password(form.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Incorrect username or password")
    return {
        "access_token": create_token(user["staff_id"], user["role"]),
        "token_type": "bearer",
        "role": user["role"],
    }


@app.get("/me")
def me(user=Depends(get_current_user)):
    return user


@app.get("/stats")
def stats(user=Depends(require_roles(*AUDIT_ROLES))):
    return query(
        """
        SELECT (SELECT COUNT(*) FROM staff)       AS staff,
               (SELECT COUNT(*) FROM patients)    AS patients,
               (SELECT COUNT(*) FROM access_logs) AS access_logs,
               (SELECT COUNT(*) FROM alerts)      AS alerts
        """,
        one=True,
    )


@app.get("/logs")
def list_logs(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    user=Depends(require_roles(*AUDIT_ROLES)),
):
    return query(
        """
        SELECT l.log_id, s.full_name AS staff, s.role, p.full_name AS patient,
               l.action, l.accessed_at, l.is_emergency
        FROM access_logs l
        JOIN staff s    ON s.staff_id = l.staff_id
        JOIN patients p ON p.patient_id = l.patient_id
        ORDER BY l.log_id DESC
        LIMIT %s OFFSET %s
        """,
        (limit, offset),
    )


@app.get("/patients/{patient_id}")
def get_patient(
    patient_id: int,
    request: Request,
    emergency: bool = False,
    user=Depends(require_roles(*RECORD_ROLES)),
):
    row = query(
        "SELECT patient_id, full_name, department, is_vip FROM patients WHERE patient_id = %s",
        (patient_id,),
        one=True,
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Patient not found")

    # Log first, then show the record: nothing is read without leaving a trace
    ip = request.client.host if request.client else "unknown"
    audit = write_access_log(user["staff_id"], patient_id, "view", ip, emergency)
    return {**row, "audit_log_id": audit["log_id"]}


@app.get("/integrity/verify")
def verify_chain(user=Depends(require_roles(*AUDIT_ROLES))):
    """Recompute every fingerprint and report the first row that doesn't match."""
    rows = query(
        """
        SELECT log_id, staff_id, patient_id, action,
               accessed_at AT TIME ZONE 'UTC' AS accessed_utc,
               ip_address, is_emergency, prev_hash, log_hash
        FROM access_logs
        ORDER BY log_id
        """
    )
    prev = GENESIS
    for checked, r in enumerate(rows):
        stamp = r["accessed_utc"].strftime("%Y-%m-%d %H:%M:%S")
        expected = compute_hash(prev, r["log_id"], r["staff_id"], r["patient_id"],
                                r["action"], stamp, r["ip_address"], r["is_emergency"])
        if r["prev_hash"] != prev or r["log_hash"] != expected:
            return {"valid": False, "checked": checked,
                    "first_broken_log_id": r["log_id"]}
        prev = r["log_hash"]
    return {"valid": True, "checked": len(rows), "first_broken_log_id": None}