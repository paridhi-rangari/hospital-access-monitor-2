from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel

from backend.app.audit import write_access_log
from backend.app.database import execute, query
from backend.app.integrity_routes import router as integrity_router
from backend.app.scoring import score_access
from backend.app.security import create_token, get_current_user, require_roles, verify_password

app = FastAPI(title="Hospital Access Monitor API", version="1.0.0")
app.include_router(integrity_router)
record_user = require_roles("doctor", "nurse", "receptionist", "admin")
officer = require_roles("security_officer")
DASHBOARD = Path(__file__).resolve().parents[2] / "frontend" / "index.html"
JOINS = """JOIN access_logs l ON l.log_id = a.log_id
    JOIN staff s ON s.staff_id = l.staff_id
    JOIN patients p ON p.patient_id = l.patient_id"""


class AlertReview(BaseModel):
    status: Literal["confirmed", "false_alarm"]


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(DASHBOARD)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/login")
def login(form: OAuth2PasswordRequestForm = Depends()):
    user = query("SELECT staff_id, role, password_hash FROM staff WHERE username = %s",
                 (form.username,), one=True)
    if not user or not user["password_hash"] or not verify_password(form.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Incorrect username or password")
    return {"access_token": create_token(user["staff_id"], user["role"]),
            "token_type": "bearer", "role": user["role"]}


@app.get("/me")
def me(user=Depends(get_current_user)):
    return user


@app.get("/stats")
def stats(user=Depends(officer)):
    return query("""SELECT (SELECT COUNT(*) FROM staff) AS staff,
        (SELECT COUNT(*) FROM patients) AS patients,
        (SELECT COUNT(*) FROM access_logs) AS access_logs,
        (SELECT COUNT(*) FROM alerts) AS alerts,
        (SELECT COUNT(*) FROM alerts WHERE status = 'open') AS open_alerts""", one=True)


@app.get("/overview")
def overview(user=Depends(officer)):
    return {
        "departments": query(f"""SELECT s.department AS name, COUNT(*) AS total FROM alerts a {JOINS}
            GROUP BY 1 ORDER BY 2 DESC LIMIT 8"""),
        "staff": query(f"""SELECT s.full_name AS name, COUNT(*) AS total FROM alerts a {JOINS}
            GROUP BY s.staff_id, s.full_name ORDER BY 2 DESC LIMIT 8"""),
    }


@app.get("/logs")
def list_logs(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
              user=Depends(officer)):
    return query("""SELECT l.log_id, s.full_name AS staff, s.role, p.full_name AS patient,
        l.action, l.accessed_at, l.is_emergency
        FROM access_logs l JOIN staff s ON s.staff_id = l.staff_id
        JOIN patients p ON p.patient_id = l.patient_id
        ORDER BY l.log_id DESC LIMIT %s OFFSET %s""", (limit, offset))


@app.get("/patients/{patient_id}")
def get_patient(patient_id: int, request: Request, emergency: bool = False,
                user=Depends(record_user)):
    row = query("SELECT patient_id, full_name, department, is_vip FROM patients WHERE patient_id = %s",
                (patient_id,), one=True)
    if row is None:
        raise HTTPException(status_code=404, detail="Patient not found")
    ip = request.client.host if request.client else "unknown"
    audit = write_access_log(user["staff_id"], patient_id, "view", ip, emergency)
    try:
        score_access(audit["log_id"])
    except Exception as exc:  # scoring must never block patient care
        print(f"Scoring failed for log {audit['log_id']}: {exc}")
    return {**row, "audit_log_id": audit["log_id"]}


@app.get("/alerts")
def list_alerts(status: Literal["open", "confirmed", "false_alarm", "all"] = "open",
                limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
                user=Depends(officer)):
    return query(f"""SELECT a.alert_id, a.risk_score, a.reason, a.status, l.accessed_at,
        s.full_name AS staff, s.role, p.full_name AS patient
        FROM alerts a {JOINS} WHERE (%s = 'all' OR a.status = %s)
        ORDER BY a.risk_score DESC, a.alert_id DESC LIMIT %s OFFSET %s""",
                 (status, status, limit, offset))


@app.get("/alerts/{alert_id}")
def get_alert(alert_id: int, user=Depends(officer)):
    alert = query(f"""SELECT a.*, l.staff_id, l.accessed_at, l.action, l.ip_address, l.is_emergency,
        s.full_name AS staff, s.role, p.full_name AS patient
        FROM alerts a {JOINS} WHERE a.alert_id = %s""", (alert_id,), one=True)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    recent = query("""SELECT l.log_id, l.accessed_at, l.action, p.full_name AS patient
        FROM access_logs l JOIN patients p ON p.patient_id = l.patient_id
        WHERE l.staff_id = %s ORDER BY l.log_id DESC LIMIT 10""", (alert["staff_id"],))
    return {**alert, "recent_activity": recent}


@app.patch("/alerts/{alert_id}")
def review_alert(alert_id: int, review: AlertReview, user=Depends(officer)):
    row = execute("""UPDATE alerts SET status = %s, reviewed_at = now() WHERE alert_id = %s
        RETURNING alert_id, status""", (review.status, alert_id), one=True)
    if row is None:
        raise HTTPException(status_code=404, detail="Alert not found")
    return row
