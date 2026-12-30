from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from psycopg2 import errors
from psycopg2.extras import RealDictCursor
from pydantic import BaseModel, Field

from backend.app.audit import write_access_log
from backend.app.database import execute, query
from backend.app.security import hash_password, require_roles
from backend.db.db_connection import get_conn

router = APIRouter(tags=["people"])

CLINICAL_DEPARTMENTS = ["Cardiology", "Neurology", "Orthopedics", "Pediatrics",
                        "Emergency", "Oncology", "Radiology", "General Medicine"]
FIXED_DEPARTMENT = {"receptionist": "Front Desk", "admin": "Administration",
                    "security_officer": "Security"}


class NewPatient(BaseModel):
    full_name: str = Field(min_length=3, max_length=100)
    department: str
    is_vip: bool = False


class NewStaff(BaseModel):
    full_name: str = Field(min_length=3, max_length=100)
    role: Literal["doctor", "nurse", "receptionist", "admin", "security_officer"]
    shift: Literal["day", "evening", "night"]
    department: str | None = None          # required for doctors and nurses only
    username: str | None = Field(default=None, min_length=3, max_length=40)
    password: str = Field(min_length=10, max_length=100)


def clean_name(name: str) -> str:
    cleaned = " ".join(name.split())
    if len(cleaned.split()) < 2:
        raise HTTPException(status_code=422, detail="Please enter first name and surname")
    return cleaned


def check_department(department: str | None):
    if department not in CLINICAL_DEPARTMENTS:
        raise HTTPException(
            status_code=422,
            detail=f"Department must be one of: {', '.join(CLINICAL_DEPARTMENTS)}")
    return department


@router.post("/patients", status_code=201)
def add_patient(
    body: NewPatient,
    request: Request,
    user=Depends(require_roles("receptionist", "admin")),
):
    name = clean_name(body.full_name)
    department = check_department(body.department)
    if body.is_vip and user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Only an admin can mark a patient as VIP")

    row = execute(
        """
        INSERT INTO patients (full_name, surname, department, is_vip)
        VALUES (%s, %s, %s, %s)
        RETURNING patient_id, full_name, department, is_vip
        """,
        (name, name.split()[-1], department, body.is_vip),
        one=True,
    )
    # Creating a record is a write, so it goes into the audit trail like any other access
    ip = request.client.host if request.client else "unknown"
    audit = write_access_log(user["staff_id"], row["patient_id"], "edit", ip, False)
    return {**row, "audit_log_id": audit["log_id"]}


@router.get("/patients")
def search_patients(
    search: str = Query(min_length=2, max_length=50),
    user=Depends(require_roles("doctor", "nurse", "receptionist", "admin")),
):
    return query(
        """
        SELECT patient_id, full_name, department
        FROM patients
        WHERE full_name ILIKE %s
        ORDER BY full_name
        LIMIT 20
        """,
        (f"%{search}%",),
    )


@router.post("/staff", status_code=201)
def add_staff(body: NewStaff, user=Depends(require_roles("admin"))):
    name = clean_name(body.full_name)
    if body.role in ("doctor", "nurse"):
        department = check_department(body.department)
    else:
        department = FIXED_DEPARTMENT[body.role]

    username = body.username
    if username and not username.replace("_", "").isalnum():
        raise HTTPException(status_code=422,
                            detail="Username may only contain letters, numbers and underscores")

    conn = get_conn()
    try:
        with conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT nextval(pg_get_serial_sequence('staff', 'staff_id')) AS id")
            staff_id = cur.fetchone()["id"]
            username = username or f"{body.role}{staff_id}"
            cur.execute(
                """
                INSERT INTO staff (staff_id, full_name, surname, role, department, shift,
                                   username, password_hash)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING staff_id, full_name, role, department, shift, username
                """,
                (staff_id, name, name.split()[-1], body.role, department, body.shift,
                 username, hash_password(body.password)),
            )
            row = cur.fetchone()
    except errors.UniqueViolation:
        raise HTTPException(status_code=409, detail="That username is already taken")
    finally:
        conn.close()
    return row


@router.get("/staff")
def list_staff(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    user=Depends(require_roles("admin")),
):
    return query(
        """
        SELECT staff_id, full_name, role, department, shift, username
        FROM staff
        ORDER BY staff_id DESC
        LIMIT %s OFFSET %s
        """,
        (limit, offset),
    )