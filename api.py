"""
Laboratory Management System (LMS) - FastAPI Backend Bridge
Database: PostgreSQL "Lab_management"
Driver: psycopg (v3)
"""

import os
import getpass
import time
from typing import Optional, Dict, Any, List
from contextlib import contextmanager

from fastapi import FastAPI, HTTPException, status, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.encoders import jsonable_encoder
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
import psycopg
from psycopg.rows import dict_row
from psycopg import errors as pg_errors

# Determine PostgreSQL Connection URL
DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    current_user = os.getenv("USER") or getpass.getuser() or "postgres"
    DATABASE_URL = f"postgresql://{current_user}@localhost:5432/Lab_management"

print(f"[LMS Backend] Initializing database connection using: {DATABASE_URL}")

def create_connection():
    """Attempt primary connection URL; fallback to local socket if needed."""
    try:
        return psycopg.connect(DATABASE_URL, row_factory=dict_row)
    except Exception:
        return psycopg.connect("dbname=Lab_management", row_factory=dict_row)

@contextmanager
def get_db_connection():
    """Context manager for acquiring psycopg v3 connection."""
    conn = create_connection()
    try:
        yield conn
    finally:
        if conn and not conn.closed:
            conn.close()

# Alias for get_db_connection
get_db = get_db_connection

app = FastAPI(
    title="Laboratory Management System (LMS) API",
    description="Operational backend bridge for PostgreSQL Lab_management database",
    version="1.0.0"
)

# Enable CORS for frontend single-page dashboard
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

TABLE_NAMES = [
    "schools",
    "departments",
    "laboratories",
    "users",
    "faculty_assignments",
    "equipment",
    "lab_schedule",
    "lab_sessions",
    "maintenance_tickets",
    "audit_log",
]

# --------------------------------------------------------------------------
# Request Schemas
# --------------------------------------------------------------------------

class ScheduleDeleteRequest(BaseModel):
    password: str
    user_id: Optional[int] = None

class ScheduleCreateRequest(BaseModel):
    laboratory_id: int
    instructor_user_id: int
    course_code: str = Field(..., min_length=1, max_length=20)
    course_name: str = Field(..., min_length=1, max_length=100)
    day_of_week: str
    start_time: str
    end_time: str
    semester_type: str = "Fall"

class SessionStatusUpdateRequest(BaseModel):
    session_status: str

class SessionCreateRequest(BaseModel):
    lab_schedule_id: int
    session_date: str
    actual_start: Optional[str] = None
    actual_end: Optional[str] = None
    session_status: str = "Scheduled"

class TicketCreateRequest(BaseModel):
    equipment_id: int
    reported_by_user_id: int
    assigned_to_user_id: Optional[int] = None
    faulty_quantity: int = Field(..., gt=0)
    ticket_status: str = "Open"

class TicketResolveRequest(BaseModel):
    downtime_hours: float

class EquipmentCreateRequest(BaseModel):
    laboratory_id: int
    name: str = Field(..., min_length=1, max_length=100)
    model: str = Field(..., min_length=1, max_length=100)
    total_quantity: int = Field(..., gt=0)
    working_quantity: Optional[int] = None

class LoginRequest(BaseModel):
    username_or_email: str = Field(..., min_length=1)
    password: str = Field(..., min_length=1)

# Authorized Staff & Faculty Directory (Strictly No Students)
# Three Access Levels:
# Level 1: 'admin'       - Unrestricted access across all modules, schedules, audit logs, equipment defaults
# Level 2: 'maintenance' - Hardware diagnostics, tickets resolve/create, stock inspection; read-only schedules, NO audit logs, NO equipment defaults
# Level 3: 'users'       - Faculty & Academic Staff; read-only schedules, NO audit logs, NO equipment defaults, segregated sessions
STAFF_FACULTY_VAULT = [
    {
        "id": 1,
        "identifier_code": "EMP-1001",
        "full_name": "Dr. Arjun Mehta",
        "email": "admin.dbms@lms.example.edu",
        "role": "Admin",
        "access_level": "admin",
        "level_label": "Level 1: Admin",
        "department": "Computer Science & Engineering",
        "lab_assignment": "Enterprise Database Systems Lab (Lab 104) · Lead Admin",
        "assigned_lab_id": 1,
        "password": "Admin@DBMS#2026"
    },
    {
        "id": 2,
        "identifier_code": "EMP-1004",
        "full_name": "Dr. Manoj Sharma",
        "email": "manoj.sharma@itm.edu",
        "role": "Faculty",
        "access_level": "users",
        "level_label": "Level 3: Users (Faculty)",
        "department": "Computer Science & Engineering",
        "lab_assignment": "Systems Architecture & Microprocessors Lab (Lab 102)",
        "assigned_lab_id": 2,
        "password": "Manoj@CSO#2026"
    },
    {
        "id": 7,
        "identifier_code": "EMP-1019",
        "full_name": "Dr. Akash Singhal",
        "email": "akash.singhal@itm.edu",
        "role": "Faculty",
        "access_level": "users",
        "level_label": "Level 3: Users (Faculty)",
        "department": "AI & Data Science",
        "lab_assignment": "AI & Deep Learning Computing Lab (Lab 101)",
        "assigned_lab_id": 1,
        "password": "Akash@AI#2026"
    },
    {
        "id": 3,
        "identifier_code": "EMP-1025",
        "full_name": "Prof. Priya Nair",
        "email": "priya.nair@itm.edu",
        "role": "Faculty",
        "access_level": "users",
        "level_label": "Level 3: Users (Faculty)",
        "department": "Information Technology",
        "lab_assignment": "Advanced Cloud & Networking Lab (Lab 103)",
        "assigned_lab_id": 3,
        "password": "Priya@Cloud#2026"
    },
    {
        "id": 4,
        "identifier_code": "EMP-1031",
        "full_name": "Dr. Rajesh Kumar",
        "email": "rajesh.kumar@itm.edu",
        "role": "Faculty",
        "access_level": "users",
        "level_label": "Level 3: Users (Faculty)",
        "department": "Computer Science & Engineering",
        "lab_assignment": "Enterprise Database Lab (Lab 104)",
        "assigned_lab_id": 1,
        "password": "Rajesh@DBMS#2026"
    },
    {
        "id": 8,
        "identifier_code": "TECH-208",
        "full_name": "Ramesh Kulkarni",
        "email": "ramesh.k@itm.edu",
        "role": "Staff",
        "access_level": "maintenance",
        "level_label": "Level 2: Maintenance",
        "department": "Technical Services",
        "lab_assignment": "Hardware Diagnostics & Oscilloscopes",
        "assigned_lab_id": None,
        "password": "Ramesh@Tech#2026"
    },
    {
        "id": 9,
        "identifier_code": "TECH-214",
        "full_name": "Suresh Verma",
        "email": "suresh.v@itm.edu",
        "role": "Staff",
        "access_level": "maintenance",
        "level_label": "Level 2: Maintenance",
        "department": "Technical Services",
        "lab_assignment": "Workstation Maintenance & Network Racks",
        "assigned_lab_id": None,
        "password": "Suresh@Hardware#2026"
    },
    {
        "id": 10,
        "identifier_code": "STAFF-305",
        "full_name": "Anita Desai",
        "email": "anita.d@itm.edu",
        "role": "Staff",
        "access_level": "users",
        "level_label": "Level 3: Users (Staff Coordinator)",
        "department": "Academic Operations",
        "lab_assignment": "Master Timetable & Slot Coordination",
        "assigned_lab_id": None,
        "password": "Anita@Coord#2026"
    },
    {
        "id": 1,
        "identifier_code": "ADMIN-001",
        "full_name": "Vikramaditya Rao",
        "email": "admin.lms@itm.edu",
        "role": "Admin",
        "access_level": "admin",
        "level_label": "Level 1: Admin",
        "department": "IT Infrastructure",
        "lab_assignment": "Database Administrator & Superuser",
        "assigned_lab_id": None,
        "password": "Admin@LMS#9926"
    }
]

def get_current_user(request: Request) -> Dict[str, Any]:
    """
    Extracts authenticated user from request headers:
    - Authorization: Bearer lms_token_{identifier_code}_... or lms_bearer_...
    - X-User-Code: EMP-1001, TECH-208, etc.
    - X-User-Level: admin, maintenance, users
    Enforces 3-tier access hierarchy:
      Level 1: 'admin' - Unrestricted access
      Level 2: 'maintenance' - Hardware/tickets, read-only schedules, no audit logs
      Level 3: 'users' - Faculty/Lab Incharge, read-only schedules, no audit logs, no equipment defaults, segregated sessions
    """
    auth_header = request.headers.get("Authorization", "").strip()
    user_code = request.headers.get("X-User-Code", "").strip()
    user_level = request.headers.get("X-User-Level", "").strip().lower()

    if auth_header.startswith("Bearer "):
        token_str = auth_header[7:].strip()
        parts = token_str.split("_")
        # Handles lms_token_EMP-1001_timestamp or lms_bearer_EMP-1001_timestamp
        if len(parts) >= 3 and parts[0] == "lms":
            user_code = parts[2]

    if user_code:
        for u in STAFF_FACULTY_VAULT:
            if u["identifier_code"].lower() == user_code.lower():
                return u

    if user_level in ["admin", "maintenance", "users"]:
        for u in STAFF_FACULTY_VAULT:
            if u["access_level"] == user_level:
                return u

    # Default fallback to Admin (EMP-1001) if no explicit header
    return STAFF_FACULTY_VAULT[0]

# --------------------------------------------------------------------------
# Endpoints
# --------------------------------------------------------------------------

@app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
def serve_dashboard():
    """Serves the LMS Operational Dashboard UI."""
    dir_path = os.path.dirname(os.path.abspath(__file__))
    candidate = os.path.join(dir_path, "index.html")
    if os.path.exists(candidate):
        return FileResponse(candidate)
    if os.path.exists("index.html"):
        return FileResponse("index.html")
    raise HTTPException(status_code=404, detail="Dashboard index.html not found.")

@app.get("/api/health")
def health_check():
    """Verify backend and database connectivity."""
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT current_database(), current_user, version();")
                info = cur.fetchone()
                return {
                    "status": "online",
                    "database": info["current_database"],
                    "user": info["current_user"],
                    "version": info["version"]
                }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database unreachable: {str(e)}"
        )


@app.post("/api/auth/login")
def login(payload: LoginRequest):
    """
    Authenticate Staff and Faculty.
    Strictly prohibits student accounts from accessing the LMS.
    """
    query_id = payload.username_or_email.strip().lower()
    pw = payload.password.strip()

    # Immediate rejection of student accounts
    if (query_id.startswith("betn1") or query_id.startswith("stu-") or 
        "@student." in query_id or "student" in query_id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access Denied: Student accounts do not have access to the Laboratory Management System. Only authorized Staff and Faculty may enter."
        )

    # Search in authorized vault
    for user in STAFF_FACULTY_VAULT:
        if (user["email"].lower() == query_id or user["identifier_code"].lower() == query_id):
            if user["password"] == pw:
                safe_user = {k: v for k, v in user.items() if k != "password"}
                token = f"lms_token_{user['identifier_code']}_{int(time.time())}"
                return {
                    "access_token": token,
                    "token_type": "bearer",
                    "user": safe_user
                }
            else:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid password. Please check your credentials."
                )

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Account not found or unauthorized. Only registered university staff and faculty have LMS access."
    )

@app.get("/api/auth/staff-directory")
def get_staff_directory():
    """Returns the list of authorized staff and faculty (passwords omitted)."""
    return [{k: v for k, v in u.items() if k != "password"} for u in STAFF_FACULTY_VAULT]

@app.get("/api/state")
def get_system_state(request: Request):
    """
    Executes SELECT * FROM <table> ORDER BY id across all 10 tables
    and returns a single JSON object keyed by table name.
    STRICT ACCESS RESTRICTION:
    - Level 1: 'admin' sees the complete forensic audit_log.
    - Level 2: 'maintenance' and Level 3: 'users' (Faculty/Staff) CANNOT access audit logs;
      the audit_log table is masked (returned as empty array []).
    """
    user = get_current_user(request)
    state: Dict[str, List[Dict[str, Any]]] = {}
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                for table in TABLE_NAMES:
                    # Enforce audit log restriction for non-admins
                    if table == "audit_log" and user.get("access_level") != "admin":
                        state[table] = []
                        continue

                    # Enforce session restriction & invisibility according to access level
                    if table == "lab_sessions":
                        lvl = user.get("access_level")
                        if lvl == "users":
                            assigned_lab = user.get("assigned_lab_id")
                            user_id = user.get("id")
                            cur.execute("""
                                SELECT s.*
                                FROM lab_sessions s
                                JOIN lab_schedule sch ON s.lab_schedule_id = sch.id
                                WHERE (%s IS NOT NULL AND sch.laboratory_id = %s)
                                   OR (%s IS NOT NULL AND sch.instructor_user_id = %s)
                                ORDER BY s.id;
                            """, (assigned_lab, assigned_lab, user_id, user_id))
                            rows = cur.fetchall()
                            state[table] = jsonable_encoder(rows)
                            continue
                        elif lvl == "maintenance":
                            cur.execute("""
                                SELECT DISTINCT s.*
                                FROM lab_sessions s
                                JOIN lab_schedule sch ON s.lab_schedule_id = sch.id
                                JOIN equipment eq ON sch.laboratory_id = eq.laboratory_id
                                JOIN maintenance_tickets mt ON mt.equipment_id = eq.id
                                WHERE mt.ticket_status != 'Completed'::ticket_status_enum
                                ORDER BY s.id;
                            """)
                            rows = cur.fetchall()
                            state[table] = jsonable_encoder(rows)
                            continue
                    cur.execute(f'SELECT * FROM "{table}" ORDER BY id;')
                    rows = cur.fetchall()
                    state[table] = jsonable_encoder(rows)
        return state
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error reading database state: {str(e)}"
        )


@app.post("/api/schedule", status_code=status.HTTP_201_CREATED)
def create_schedule_slot(slot: ScheduleCreateRequest, request: Request):
    """
    Inserts a new row into lab_schedule.
    STRICT ACCESS RESTRICTION:
    - Only Level 1: 'admin' has write permission to add or modify lab schedules.
    - Level 2: 'maintenance' and Level 3: 'users' (Faculty/Lab In-Charge) have STRICT READ-ONLY access.
    """
    user = get_current_user(request)
    if user.get("access_level") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access Restricted: Only Level 1: Administrators have write permission to modify the laboratory timetable. Faculty and Maintenance have read-only schedule access."
        )

    query = """
        INSERT INTO lab_schedule (
            laboratory_id, instructor_user_id, course_code, course_name,
            day_of_week, start_time, end_time, semester_type
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING *;
    """
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    query,
                    (
                        slot.laboratory_id,
                        slot.instructor_user_id,
                        slot.course_code.strip().upper(),
                        slot.course_name.strip(),
                        slot.day_of_week,
                        slot.start_time,
                        slot.end_time,
                        slot.semester_type,
                    ),
                )
                row = cur.fetchone()
                conn.commit()
                return jsonable_encoder(row)
    except pg_errors.ExclusionViolation as e:
        msg = e.diag.message_primary or str(e)
        if e.diag and e.diag.message_detail:
            msg += f" — Detail: {e.diag.message_detail}"
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    except pg_errors.CheckViolation as e:
        msg = e.diag.message_primary or str(e)
        if e.diag and e.diag.message_detail:
            msg += f" — Detail: {e.diag.message_detail}"
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    except pg_errors.Error as e:
        msg = e.diag.message_primary if (e.diag and e.diag.message_primary) else str(e)
        if e.diag and e.diag.message_detail:
            msg += f" — Detail: {e.diag.message_detail}"
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

PREDEFINED_1HR_SLOTS = [
    {"label": "08:00 – 09:00 (Period 1)", "start_time": "08:00", "end_time": "09:00", "period": "P1"},
    {"label": "09:00 – 10:00 (Period 2)", "start_time": "09:00", "end_time": "10:00", "period": "P2"},
    {"label": "10:00 – 11:00 (Period 3)", "start_time": "10:00", "end_time": "11:00", "period": "P3"},
    {"label": "11:00 – 12:00 (Period 4)", "start_time": "11:00", "end_time": "12:00", "period": "P4"},
    {"label": "12:00 – 13:00 (Period 5)", "start_time": "12:00", "end_time": "13:00", "period": "P5"},
    {"label": "13:00 – 14:00 (Period 6)", "start_time": "13:00", "end_time": "14:00", "period": "P6"},
    {"label": "14:00 – 15:00 (Period 7)", "start_time": "14:00", "end_time": "15:00", "period": "P7"},
    {"label": "15:00 – 16:00 (Period 8)", "start_time": "15:00", "end_time": "16:00", "period": "P8"},
    {"label": "16:00 – 17:00 (Period 9)", "start_time": "16:00", "end_time": "17:00", "period": "P9"},
    {"label": "17:00 – 18:00 (Period 10)", "start_time": "17:00", "end_time": "18:00", "period": "P10"},
    {"label": "18:00 – 19:00 (Period 11)", "start_time": "18:00", "end_time": "19:00", "period": "P11"}
]

@app.get("/api/schedule/predefined-slots")
def get_predefined_slots(
    laboratory_id: Optional[int] = None,
    day_of_week: Optional[str] = None,
    semester_type: Optional[str] = None,
):
    """
    Returns standard 1-hour predefined time slots throughout the academic day.
    If laboratory_id and day_of_week are provided, checks against PostgreSQL
    lab_schedule to flag occupied slots and include conflicting course info.
    """
    slots = [dict(s) for s in PREDEFINED_1HR_SLOTS]
    if not laboratory_id or not day_of_week:
        for s in slots:
            s["is_occupied"] = False
            s["occupant"] = None
        return slots

    def time_to_minutes(val: Any) -> int:
        s = str(val).strip()
        parts = s.split(":")
        return int(parts[0]) * 60 + int(parts[1])

    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                params: List[Any] = [laboratory_id, day_of_week.strip()]
                query = """
                    SELECT id, laboratory_id, course_code, course_name, day_of_week,
                           start_time, end_time, semester_type
                    FROM lab_schedule
                    WHERE laboratory_id = %s
                      AND LOWER(day_of_week::text) = LOWER(%s)
                """
                if semester_type and semester_type.strip():
                    query += " AND LOWER(semester_type::text) = LOWER(%s)"
                    params.append(semester_type.strip())
                query += " ORDER BY start_time;"
                cur.execute(query, tuple(params))
                existing_bookings = cur.fetchall()

                for s in slots:
                    s_start = time_to_minutes(s["start_time"])
                    s_end = time_to_minutes(s["end_time"])
                    occupant = None
                    for b in existing_bookings:
                        b_start = time_to_minutes(b["start_time"])
                        b_end = time_to_minutes(b["end_time"])
                        # Interval overlap: [s_start, s_end) && [b_start, b_end)
                        if s_start < b_end and s_end > b_start:
                            occupant = {
                                "id": b["id"],
                                "course_code": b["course_code"],
                                "course_name": b["course_name"],
                                "start_time": str(b["start_time"])[:5],
                                "end_time": str(b["end_time"])[:5],
                                "semester_type": b["semester_type"]
                            }
                            break
                    s["is_occupied"] = occupant is not None
                    s["occupant"] = occupant
        return slots
    except Exception:
        # Fallback to plain list without DB error blocking
        return PREDEFINED_1HR_SLOTS

@app.post("/api/schedule/{slot_id}/delete")
@app.delete("/api/schedule/{slot_id}")
def delete_schedule_slot(
    slot_id: int,
    request: Request,
    payload: Optional[ScheduleDeleteRequest] = None,
    password: Optional[str] = None
):
    """
    Deletes a pre-scheduled practical slot from lab_schedule.
    STRICT SECURITY REQUIREMENT: Only Level 1: Administrators can delete slots.
    Cascades deletion of dependent lab_sessions and writes a forensic audit_log entry.
    """
    caller = get_current_user(request)
    if caller.get("access_level") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access Restricted: Only Level 1: Administrators have authority to delete scheduled practical slots. Faculty and Maintenance have read-only schedule access."
        )

    auth_password = (payload.password if payload else password or "").strip()
    if not auth_password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization Failed: Administrator password is required to delete scheduled slots."
        )

    # Verify password against authorized accounts in STAFF_FACULTY_VAULT
    authorizing_user = None
    for u in STAFF_FACULTY_VAULT:
        if u["password"] == auth_password:
            authorizing_user = u
            break

    if not authorizing_user or authorizing_user.get("access_level") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access Denied: Authorizing account must possess Level 1: Administrator privileges to delete slots."
        )

    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                # 1. Fetch target slot details before deletion
                cur.execute("SELECT * FROM lab_schedule WHERE id = %s", (slot_id,))
                slot_row = cur.fetchone()
                if not slot_row:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Schedule slot #{slot_id} not found."
                    )

                # 2. Delete linked session records first (to satisfy foreign key constraints)
                cur.execute("DELETE FROM lab_sessions WHERE lab_schedule_id = %s", (slot_id,))

                # 3. Delete the schedule slot
                cur.execute("DELETE FROM lab_schedule WHERE id = %s RETURNING id", (slot_id,))
                deleted = cur.fetchone()

                # 4. Write forensic audit entry
                import json
                cur.execute("""
                    INSERT INTO audit_log (table_name, record_id, action, old_value, new_value, changed_by_user_id)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """, (
                    "lab_schedule",
                    slot_id,
                    "DELETE",
                    json.dumps(jsonable_encoder(slot_row)),
                    None,
                    authorizing_user.get("id", 1)
                ))

                conn.commit()
                return {
                    "status": "deleted",
                    "id": slot_id,
                    "deleted_by": authorizing_user["full_name"],
                    "message": f"Successfully deleted schedule slot #{slot_id} ({slot_row.get('course_code')})."
                }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e))



@app.patch("/api/sessions/{session_id}")
def update_session_status(session_id: int, payload: SessionStatusUpdateRequest, request: Request):
    """
    Updates session_status in lab_sessions (firing tr_session_status trigger)
    and returns the updated row.
    SEGREGATION RULE:
    - Level 1: Admin can update any session across all labs.
    - Level 2: Maintenance has read-only access to academic lab sessions.
    - Level 3: Users (Faculty/Lab Incharge) can ONLY update sessions belonging to their assigned lab or courses.
    """
    user = get_current_user(request)
    if user.get("access_level") == "maintenance":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access Restricted: Maintenance personnel have read-only access to academic lab sessions."
        )

    if user.get("access_level") == "users":
        try:
            with get_db_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("""
                        SELECT s.id, sch.laboratory_id, sch.instructor_user_id
                        FROM lab_sessions s
                        JOIN lab_schedule sch ON s.lab_schedule_id = sch.id
                        WHERE s.id = %s;
                    """, (session_id,))
                    sess_info = cur.fetchone()
                    if sess_info:
                        assigned_lab = user.get("assigned_lab_id")
                        user_db_id = user.get("id")
                        if assigned_lab is not None and sess_info["laboratory_id"] != assigned_lab and sess_info["instructor_user_id"] != user_db_id:
                            raise HTTPException(
                                status_code=status.HTTP_403_FORBIDDEN,
                                detail=f"Access Restricted: Segregated Session Policy: You are assigned to Lab #{assigned_lab}. Session #{session_id} belongs to Lab #{sess_info['laboratory_id']}. You cannot alter sessions outside your laboratory assignment."
                            )
        except HTTPException:
            raise
        except Exception:
            pass

    query = """
        UPDATE lab_sessions
        SET session_status = %s
        WHERE id = %s
        RETURNING *;
    """
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, (payload.session_status, session_id))
                row = cur.fetchone()
                if not row:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Lab session #{session_id} not found."
                    )
                conn.commit()
                return jsonable_encoder(row)
    except HTTPException:
        raise
    except pg_errors.Error as e:
        msg = e.diag.message_primary if (e.diag and e.diag.message_primary) else str(e)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@app.post("/api/sessions", status_code=status.HTTP_201_CREATED)
def create_session(session: SessionCreateRequest):
    """
    Optionally logs a new lab session instance for a timetable slot.
    """
    query = """
        INSERT INTO lab_sessions (
            lab_schedule_id, session_date, actual_start, actual_end, session_status
        )
        VALUES (%s, %s, %s, %s, %s)
        RETURNING *;
    """
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    query,
                    (
                        session.lab_schedule_id,
                        session.session_date,
                        session.actual_start,
                        session.actual_end,
                        session.session_status,
                    ),
                )
                row = cur.fetchone()
                conn.commit()
                return jsonable_encoder(row)
    except pg_errors.Error as e:
        msg = e.diag.message_primary if (e.diag and e.diag.message_primary) else str(e)
        if e.diag and e.diag.message_detail:
            msg += f" — Detail: {e.diag.message_detail}"
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@app.post("/api/tickets", status_code=status.HTTP_201_CREATED)
def create_maintenance_ticket(ticket: TicketCreateRequest):
    """
    Inserts a row into maintenance_tickets (firing tr_fault_deduct and audit_log).
    Returns HTTP 400 with PostgreSQL's error message if working_quantity is insufficient.
    """
    query = """
        INSERT INTO maintenance_tickets (
            equipment_id, reported_by_user_id, assigned_to_user_id,
            faulty_quantity, ticket_status
        )
        VALUES (%s, %s, %s, %s, %s)
        RETURNING *;
    """
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    query,
                    (
                        ticket.equipment_id,
                        ticket.reported_by_user_id,
                        ticket.assigned_to_user_id,
                        ticket.faulty_quantity,
                        ticket.ticket_status,
                    ),
                )
                row = cur.fetchone()
                conn.commit()
                return jsonable_encoder(row)
    except pg_errors.RaiseException as e:
        # Fired by fn_tr_fault_deduct
        msg = e.diag.message_primary or str(e)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    except pg_errors.CheckViolation as e:
        msg = e.diag.message_primary or str(e)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    except pg_errors.Error as e:
        msg = e.diag.message_primary if (e.diag and e.diag.message_primary) else str(e)
        if e.diag and e.diag.message_detail:
            msg += f" — Detail: {e.diag.message_detail}"
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@app.patch("/api/tickets/{ticket_id}/resolve")
def resolve_maintenance_ticket(ticket_id: int, payload: TicketResolveRequest, request: Request):
    """
    Updates ticket_status = 'Completed' and downtime_hours (firing tr_repair_restore and audit_log).
    Returns HTTP 400 if downtime_hours <= 0.
    STRICT ACCESS RESTRICTION:
    - Level 1: Admin and Level 2: Maintenance have authorization to resolve maintenance tickets.
    - Level 3: Users (Faculty/Staff) cannot resolve tickets (they can only report faults).
    """
    user = get_current_user(request)
    if user.get("access_level") not in ["admin", "maintenance"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access Restricted: Only Level 2: Maintenance and Level 1: Administrators have authorization to resolve maintenance tickets. Faculty may report faults but cannot resolve them."
        )

    if payload.downtime_hours is None or payload.downtime_hours <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Downtime hours must be strictly greater than 0 to resolve a ticket."
        )

    query = """
        UPDATE maintenance_tickets
        SET ticket_status = 'Completed',
            downtime_hours = %s,
            updated_at = NOW()
        WHERE id = %s
        RETURNING *;
    """
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(query, (payload.downtime_hours, ticket_id))
                row = cur.fetchone()
                if not row:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Maintenance ticket #{ticket_id} not found."
                    )
                conn.commit()
                return jsonable_encoder(row)
    except HTTPException:
        raise
    except pg_errors.CheckViolation as e:
        # Fired by chk_completed_requires_downtime
        msg = e.diag.message_primary or str(e)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    except pg_errors.Error as e:
        msg = e.diag.message_primary if (e.diag and e.diag.message_primary) else str(e)
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

@app.post("/api/equipment", status_code=status.HTTP_201_CREATED)
def add_equipment(item: EquipmentCreateRequest, request: Request):
    """
    Adds a new equipment model/stock item.
    STRICT ACCESS RESTRICTION:
    - Only Level 1: Admin has authority to modify equipment defaults / inventory catalog.
    - Level 2: Maintenance and Level 3: Users (Faculty) have read-only equipment catalog access.
    """
    user = get_current_user(request)
    if user.get("access_level") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access Restricted: Modifying equipment defaults (adding equipment) is strictly restricted to Level 1: Administrators. Equipment defaults are hidden from Faculty."
        )
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO equipment (laboratory_id, name, model, total_quantity, working_quantity)
                    VALUES (%s, %s, %s, %s, %s)
                    RETURNING id, laboratory_id, name, model, total_quantity, working_quantity
                """, (item.laboratory_id, item.name, item.model, item.total_quantity, item.working_quantity))
                new_item = cur.fetchone()
                conn.commit()
                return jsonable_encoder(new_item)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/api/equipment/{equipment_id}")
def delete_equipment(equipment_id: int, request: Request):
    """
    Decommissions / deletes equipment.
    STRICT ACCESS RESTRICTION:
    - Only Level 1: Admin has authority to decommission equipment.
    - Level 2: Maintenance and Level 3: Users (Faculty) cannot delete equipment.
    """
    user = get_current_user(request)
    if user.get("access_level") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access Restricted: Modifying equipment defaults (decommissioning equipment) is strictly restricted to Level 1: Administrators."
        )
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM maintenance_tickets WHERE equipment_id = %s", (equipment_id,))
                cur.execute("DELETE FROM equipment WHERE id = %s RETURNING id", (equipment_id,))
                deleted = cur.fetchone()
                if not deleted:
                    raise HTTPException(status_code=404, detail="Equipment record not found")
                conn.commit()
                return {"status": "decommissioned", "id": equipment_id}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

