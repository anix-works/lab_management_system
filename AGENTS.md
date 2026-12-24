# AGENTS.md — AI Agent Onboarding & Deployment Guide

This file gives AI coding agents and LLMs everything needed to understand, set up, run, test, and deploy the **Laboratory Management System (LMS)** repository without guesswork.

---

## 1. Project Summary

- **Purpose:** Relational PostgreSQL database architecture, REST API bridge, and single-page operational dashboard for university computing laboratory management.
- **Reference Model:** Modeled on a multi-school university Central Database (CDB) hierarchy (`schools` → `departments` → `laboratories`) with 10 BCNF-compliant tables.
- **Stack:**
  - **Database:** PostgreSQL 16+ (database name: `Lab_management`, requires `btree_gist` extension for temporal exclusion constraints).
  - **Backend:** FastAPI + Uvicorn + `psycopg` v3 (`api.py`).
  - **Frontend:** Single-file dashboard (`index.html`, Tailwind CSS + Alpine.js via CDN) and presentation deck (`slides.html`).
  - **CI:** GitHub Actions (`.github/workflows/ci.yml`) runs `python -m py_compile api.py` on Python 3.11.

---

## 2. Repository Map

| Path | Role |
| :--- | :--- |
| `api.py` | FastAPI backend gateway, auth/RBAC middleware, and PostgreSQL queries. Also serves `index.html` at `/`. |
| `index.html` | Self-contained operational console (login portal, schedules, sessions, equipment, tickets, audit log). |
| `slides.html` | Standalone HTML presentation deck. |
| `requirements.txt` | Python runtime dependencies (`fastapi`, `uvicorn[standard]`, `psycopg[binary]`, `pydantic`, `python-multipart`). |
| `sql/most_used_select_queries.sql` | 22 categorized analytical `SELECT` queries (**no DDL** — read Section 4). |
| `sql/README.md` | Query execution and `EXPLAIN (ANALYZE, BUFFERS, TIMING)` guide. |
| `docs/DBMS_Schema_README.md` | Authoritative table-by-table and column-by-column data dictionary for all 10 tables. |
| `docs/lms_transaction_issues_solutions_reference.md` | Concurrency, locking, and transaction anomalies reference. |
| `docs/LMS-FACULTY-SUBMISSION-SYNOPSIS.md` | System synopsis and scope notes. |
| `docs/LMS-PROPOSAL-SEMINAR-FORMAT.md` | Proposal seminar overview. |
| `docs/lms-architecture-proposal-report.md` | Architecture proposal report. |
| `diagrams/erd-diagram-v15.png` | Final high-resolution Entity-Relationship Diagram. |
| `diagrams/dfd-diagram-v13.png` | Final high-resolution Data Flow Diagram. |
| `diagrams/attributes_erd/` | 8 entity-level attribute ERD blueprints. |
| `reports/` | Compiled academic/evaluation reports (PDF and Markdown). |
| `.github/workflows/ci.yml` | CI compile check for `api.py`. |

---

## 3. Core Domain & Database Architecture (10 BCNF Relations)

1. `schools` — top-level academic divisions (`id`, `name`).
2. `departments` — academic departments linked via `school_id` (`id`, `school_id`, `name`, `code`, `updated_at`).
3. `laboratories` — physical lab rooms (`id`, `department_id`, `name`, `location`, `capacity`, `current_status`, `updated_at`).
   - `current_status` values: `'Available'`, `'Class_In_Session'`, `'Maintenance'`.
4. `equipment` — aggregated hardware inventory per lab (`id`, `laboratory_id`, `name`, `model`, `total_quantity`, `working_quantity`, `updated_at`).
   - Invariant: `0 <= working_quantity <= total_quantity`.
5. `users` — local user mirror with soft deletion (`id`, `identifier_code`, `full_name`, `email`, `role`, `is_active`, `last_synced_at`, `updated_at`).
   - Partial unique index on `email` for active users.
6. `faculty_assignments` — active/historical lab stewardship (`id`, `laboratory_id`, `user_id`, `effective_from`, `effective_to`, `assignment_status`, `updated_at`).
7. `lab_schedule` — recurring weekly timetable (`id`, `laboratory_id`, `instructor_user_id`, `course_code`, `course_name`, `day_of_week`, `start_time`, `end_time`, `semester_type`, `updated_at`).
   - Protected by a **GiST exclusion constraint** (`btree_gist`) to prevent overlapping slots.
8. `lab_sessions` — actual dated class occurrences (`id`, `lab_schedule_id`, `session_date`, `actual_start`, `actual_end`, `session_status`).
9. `maintenance_tickets` — fault & repair lifecycle (`id`, `equipment_id`, `reported_by_user_id`, `assigned_to_user_id`, `faulty_quantity`, `ticket_status`, `downtime_hours`, `created_at`, `updated_at`).
10. `audit_log` — immutable JSONB change ledger (`id`, `table_name`, `record_id`, `action`, `old_value`, `new_value`, `changed_by_user_id`, `created_at`).

### Expected Database Triggers
- `tr_fault_deduct`: decrements `equipment.working_quantity` when a maintenance ticket is created.
- `tr_repair_restore`: restores `equipment.working_quantity` when a ticket is resolved/completed.
- `tr_session_status`: updates `laboratories.current_status` between `'Available'` and `'Class_In_Session'`.
- Audit triggers: insert JSONB `old_value` / `new_value` snapshots into `audit_log` on `INSERT`/`UPDATE`/`DELETE`.

---

## 4. Important Gotchas for Agents

1. **No standalone DDL script is checked in:** `sql/most_used_select_queries.sql` contains **22 `SELECT` queries only** (`0` `CREATE TABLE` statements). When bootstrapping a brand-new PostgreSQL database, generate the DDL and triggers from `docs/DBMS_Schema_README.md` (and `reports/ITM_LMS_DBMS_Project_Report.md` for reference trigger/constraint SQL) and enable `CREATE EXTENSION IF NOT EXISTS btree_gist;`.
2. **Environment variable for DB connection:** `api.py` reads `DATABASE_URL`. If unset, it defaults to:
   ```
   postgresql://<current_os_user>@localhost:5432/Lab_management
   ```
   and falls back to `dbname=Lab_management` over a local socket if the primary connection fails.
3. **Demo auth is in-memory & hardcoded:** `STAFF_FACULTY_VAULT` in `api.py` and `STAFF_FACULTY_ACCOUNTS` in `index.html` mirror demo credentials (`admin`, `maintenance`, `users`). **For any real/public deployment, replace this demo vault with database-backed salted password hashing (e.g., Argon2/bcrypt), signed JWT/session tokens, restricted CORS (`allow_origins`), and remove the default admin fallback when auth headers are absent.**
4. **Private local file:** `user_details.md` is intentionally listed in `.gitignore` and must never be committed.
5. **Check syntax before committing:** Run `python -m py_compile api.py` (matches `.github/workflows/ci.yml`).

---

## 5. 3-Tier Role-Based Access Control (RBAC)

| Tier | `access_level` | Capabilities |
| :--- | :--- | :--- |
| Level 1 | `admin` | Full read/write across all 10 tables, schedule creation/deletion, equipment management, and `audit_log` access. |
| Level 2 | `maintenance` | View equipment, create and resolve maintenance tickets; read-only schedules; no `audit_log` access. |
| Level 3 | `users` | Read-only schedules and assigned sessions; no `audit_log` access; cannot alter equipment catalog or delete slots. |

Student accounts are blocked from the operational portal by design.

---

## 6. API Endpoints (`api.py`)

| Method | Path | Notes |
| :--- | :--- | :--- |
| `GET`, `HEAD` | `/` | Serves `index.html` dashboard. |
| `GET` | `/api/health` | Service & PostgreSQL connectivity check. |
| `POST` | `/api/auth/login` | Authenticates against the staff vault and returns a bearer token. |
| `GET` | `/api/auth/staff-directory` | Lists non-sensitive staff records (passwords stripped). |
| `GET` | `/api/state` | Returns role-filtered snapshot of tables (`audit_log` is `admin`-only). |
| `POST` | `/api/schedule` | Creates a weekly slot (`admin` only; guarded by GiST overlap check). |
| `GET` | `/api/schedule/predefined-slots` | Lists predefined timetable slots. |
| `POST` / `DELETE` | `/api/schedule/{slot_id}/delete` or `/api/schedule/{slot_id}` | Deletes a slot (`admin` only, requires password confirmation). |
| `POST` | `/api/sessions` | Creates a lab session record. |
| `PATCH` | `/api/sessions/{session_id}` | Updates session status (role-restricted). |
| `POST` | `/api/tickets` | Reports a hardware fault ticket (`tr_fault_deduct`). |
| `PATCH` | `/api/tickets/{ticket_id}/resolve` | Resolves a ticket with downtime (`admin` or `maintenance`). |
| `POST` | `/api/equipment` | Registers an equipment batch. |
| `DELETE` | `/api/equipment/{equipment_id}` | Deletes an equipment batch. |

Interactive OpenAPI docs are automatically available at `/docs`.

---

## 7. Local Setup & Verification Steps

```bash
# 1. Create virtual environment & install dependencies
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 2. Ensure PostgreSQL 16+ is running and create the database
createdb Lab_management
psql -d Lab_management -c "CREATE EXTENSION IF NOT EXISTS btree_gist;"

# 3. Apply your DDL schema (derived from docs/DBMS_Schema_README.md)
#    and optionally verify analytical queries:
psql -d Lab_management -f sql/most_used_select_queries.sql

# 4. Run syntax check (same check as CI)
python -m py_compile api.py

# 5. Start the API + dashboard
export DATABASE_URL="postgresql://<user>:<password>@localhost:5432/Lab_management"
python -m uvicorn api:app --host 0.0.0.0 --port 8000 --reload
```

Verify:
- Dashboard: `http://127.0.0.1:8000/`
- Swagger UI: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/api/health`

---

## 8. Production Deployment Checklist

- Provision a managed PostgreSQL 16+ instance with `btree_gist` enabled and apply the 10-table schema, constraints, and triggers.
- Set `DATABASE_URL` via environment secrets (never commit `.env`).
- Run FastAPI behind a reverse proxy (HTTPS) using `uvicorn api:app --host 0.0.0.0 --port ${PORT:-8000}` (or Gunicorn with Uvicorn workers).
- Restrict `CORSMiddleware` `allow_origins` in `api.py` to your deployed frontend origin.
- Replace the in-memory `STAFF_FACULTY_VAULT` / `STAFF_FACULTY_ACCOUNTS` demo auth with hashed database credentials and signed tokens before exposing the service publicly.
