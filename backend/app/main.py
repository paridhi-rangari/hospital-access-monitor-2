from fastapi import FastAPI, HTTPException, Query
from psycopg2.extras import RealDictCursor

from backend.db.db_connection import get_conn

app = FastAPI(title="Hospital Access Monitor API", version="0.1.0")


def query(sql, params=None, one=False):
    """Run a SELECT and return the rows as dictionaries."""
    conn = get_conn()
    try:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, params)
            return cur.fetchone() if one else cur.fetchall()
    finally:
        conn.close()


@app.get("/health")
def health():
    row = query("SELECT now() AS server_time", one=True)
    return {"status": "ok", "database_time": row["server_time"]}


@app.get("/stats")
def stats():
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
def list_logs(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0)):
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
def get_patient(patient_id: int):
    row = query(
        "SELECT patient_id, full_name, department, is_vip FROM patients WHERE patient_id = %s",
        (patient_id,),
        one=True,
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Patient not found")
    return row