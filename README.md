# Laboratory Management System (LMS)

An enterprise-grade PostgreSQL relational database and operational management suite engineered for university computing facilities.

---

## About the Project

Managing university laboratories across multiple schools and departments often relies on disconnected spreadsheets and paper registers, leading to **scheduling collisions**, **inaccurate working-vs-total equipment counts**, **untracked maintenance downtime**, and **no audit trail** for changes.

The **Laboratory Management System (LMS)** solves these issues at the database layer using a normalized **10-table BCNF PostgreSQL schema**, paired with a lightweight FastAPI REST gateway (`api.py`) and a browser-based operational console (`index.html`). Rather than trusting application code alone to preserve integrity, critical business rules — inventory deduction/restoration, lab status transitions, schedule overlap prevention, and forensic change logging — are enforced directly inside PostgreSQL via triggers, constraints, and GiST exclusion indexes.

### Core Database Modules (10 BCNF Relations)

| Table | Purpose |
| :--- | :--- |
| `schools` | Top-level academic schools in the university hierarchy (CDB reference). |
| `departments` | Academic departments linked to their parent schools. |
| `laboratories` | Physical lab rooms, capacity, and trigger-managed status (`Available`, `Class_In_Session`, `Maintenance`). |
| `equipment` | Bulk hardware inventory per lab tracking `total_quantity` and trigger-synced `working_quantity`. |
| `users` | Cached staff, faculty, and technician directory with role-based access and soft deletion. |
| `faculty_assignments` | Historical and active assignments of faculty members responsible for each lab. |
| `lab_schedule` | Recurring weekly timetable guarded by GiST exclusion constraints against time overlaps. |
| `lab_sessions` | Actual date-level session records (`Held`, `Cancelled`, `Rescheduled`) linked to the master schedule. |
| `maintenance_tickets` | Fault reporting, technician assignment, repair lifecycle, and SLA `downtime_hours` tracking. |
| `audit_log` | Immutable JSONB ledger capturing `old_value` and `new_value` snapshots for `INSERT`/`UPDATE`/`DELETE` events. |

See [docs/DBMS_Schema_README.md](docs/DBMS_Schema_README.md) for the full column-level data dictionary.

---

## Overview
- **Database Engine**: PostgreSQL 16+ (`Lab_management`)
- **Schema Design**: 10 BCNF-compliant relations
- **Backend Service**: Asynchronous FastAPI service
- **Web Interface**: Real-time operational console (Tailwind CSS + Alpine.js)
- **Project Type**: Open-source database architecture proposal & reference implementation
- **Reference Architecture**: Modeled on a university Central Database (CDB) hierarchy (ITM University, Gwalior)

---

## Project Structure

```
├── .github/workflows/ci.yml                        # GitHub Actions CI pipeline
├── .gitignore                                      # Ignored local/env/cache files
├── AGENTS.md                                       # Setup & deployment guide for AI coding agents
├── README.md                                       # Repository overview and setup guide
├── api.py                                          # FastAPI REST gateway with PostgreSQL pooling
├── index.html                                      # Live operational management dashboard
├── slides.html                                     # Interactive project presentation deck
├── requirements.txt                                # Python package dependencies
├── sql/
│   ├── most_used_select_queries.sql                # 22+ categorized analytical SELECT queries
│   └── README.md                                   # SQL execution and profiling guide
├── diagrams/
│   ├── erd-diagram-v15.png                         # Entity-Relationship Diagram (final v15)
│   ├── dfd-diagram-v13.png                         # Data Flow Diagram (final v13)
│   └── attributes_erd/                             # Entity-level attribute ER blueprints (8 PNGs)
├── docs/
│   ├── DBMS_Schema_README.md                       # Data dictionary and column descriptions
│   ├── LMS-FACULTY-SUBMISSION-SYNOPSIS.md          # Faculty submission synopsis
│   ├── LMS-PROPOSAL-SEMINAR-FORMAT.md              # Proposal seminar documentation
│   ├── lms-architecture-proposal-report.md         # Architecture proposal report
│   └── lms_transaction_issues_solutions_reference.md # Transaction concurrency reference
└── reports/
    ├── ITM_LMS_DBMS_Project_Report.pdf             # Formal academic project report (PDF)
    ├── ITM_LMS_DBMS_Project_Report.md              # Formal academic project report (Markdown)
    ├── DBMS_Schema_README.pdf                      # Schema documentation (PDF)
    ├── Laboratory Management System — Database Schema Simulation & Evaluation Report.pdf
    ├── LMS-Proposal-Seminar.pdf                    # Proposal seminar deck/report (PDF)
    └── proposal_seminar_final.pdf                  # Final proposal seminar report (PDF)
```

---

## Key Features

1. **Autonomous Business Logic Triggers**:
   - `tr_fault_deduct`: Automatically decrements working equipment inventory upon ticket creation.
   - `tr_repair_restore`: Restores working counts upon maintenance resolution.
   - `tr_session_status`: Dynamically transitions laboratory state between `Available` and `Class_In_Session`.

2. **GiST Temporal Anti-Collision**:
   - Uses PostgreSQL `btree_gist` exclusion constraints to mathematically prevent room and instructor scheduling overlaps.

3. **Forensic JSONB Audit Logging**:
   - Captures immutable historical snapshots of before-and-after data states for compliance and accreditation reviews.

4. **Role-Based Access Control**:
   - Clear privilege boundaries between System Administrators, Lead Faculty, and Technical Staff.

---

## Quickstart

> **Using an AI coding agent?** Point it to [AGENTS.md](AGENTS.md) for the full architecture map, gotchas, API endpoints, and deployment checklist.

### 1. Database Setup
```bash
# Ensure PostgreSQL is running, then create database:
createdb Lab_management

# Execute queries and seed schema:
psql -d Lab_management -f sql/most_used_select_queries.sql
```

### 2. Run the Backend API
```bash
pip install -r requirements.txt
python -m uvicorn api:app --reload --port 8000
```

- API Docs (Swagger): `http://127.0.0.1:8000/docs`
- Health Endpoint: `http://127.0.0.1:8000/api/health`

### 3. Launch Operational Console
Open `index.html` in any browser or visit `http://127.0.0.1:8000/`.

---

## Author
- **Gonaboyina Vamsi** (`anix-works`)
