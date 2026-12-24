# LABORATORY MANAGEMENT SYSTEM (LMS)
## *A Proposed Database System for Automating University Lab Operations, Equipment Inventory, and Maintenance Workflows*

---

**Presented by:** G. Vamsi — BETN1AI25160

---

## Executive Summary

This proposal outlines a relational database system designed to automate the complete lifecycle of university laboratory management — covering equipment inventory, fault tracking, maintenance workflows, lab scheduling, and user management synchronized with the university's Central Database (CDB).

The proposed **Laboratory Management System (LMS)** will replace the current manual, paper-based processes with a structured, query-driven database that ensures accurate inventory records, real-time lab occupancy status, and a fully auditable change trail suitable for institutional compliance and accreditation reviews.

---

## Problem Statement

University laboratories represent significant institutional capital investment yet are currently managed through fragmented, manual processes. Key challenges that motivate this proposal include:

- **No centralized inventory**: 200+ equipment items tracked via spreadsheets with no downtime history or fault logging.
- **Scheduling conflicts**: No system to track which lab is occupied, available, or under maintenance — leading to double-bookings.
- **Delayed maintenance response**: Fault reports are made verbally or via email, with no structured ticketing or repair timeline.
- **Compliance gaps**: No immutable audit trail exists for accreditation reviews or institutional audits.
- **Data duplication**: Student and employee identities are maintained separately from lab records, creating inconsistency.

---

## Key Objectives

1. Design a centralized, normalized relational database for all lab facilities and equipment inventory across university departments.
2. Implement automated inventory stock management using database triggers that fire on fault reporting and repair completion.
3. Enable real-time lab occupancy status (Available / Class in Session / Maintenance) through a computed database view.
4. Integrate user records with the university's Central Database (CDB) to eliminate duplicate identity data.
5. Build a 100% auditable change trail that logs every INSERT/UPDATE with user ID, timestamp, and before/after values for institutional compliance.

---

## ER Diagram

### Laboratory Management System — Proposed Data Model

```
┌─────────────────────────────────────────────────────────────────────┐
│                   CENTRAL DATABASE (CDB) — Existing                  │
│  schools: id, name                                                    │
└──────────────────────────────┬──────────────────────────────────────┘
                               │ syncs into ↓
┌──────────────────────────────▼──────────────────────────────────────┐
│                       PROPOSED LOCAL LAB DBMS                        │
│                                                                      │
│  DEPARTMENTS          LABORATORIES          EQUIPMENT                │
│  id (PK)         ───► id (PK)          ───► id (PK)                 │
│  school_id (FK)       department_id (FK)    laboratory_id (FK)       │
│  name                 name                  name                     │
│  code                 location              model                    │
│                        capacity              total_quantity           │
│                        current_status        working_quantity         │
│                        created_at            updated_at              │
│                                                                      │
│  LAB_SCHEDULE         LAB_SESSIONS          MAINTENANCE_TICKETS      │
│  id (PK)              id (PK)               id (PK)                 │
│  laboratory_id (FK)───► lab_schedule_id (FK) equipment_id (FK)       │
│  instructor_user_id   session_date          reported_by_user_id (FK)│
│  course_code          actual_start          assigned_to_user_id (FK)│
│  day_of_week          actual_end            faulty_quantity          │
│  start_time           session_status        ticket_status            │
│  end_time             created_at            downtime_hours           │
│  schedule_type                              created_at / updated_at  │
│                                                                      │
│  FACULTY_ASSIGNMENTS  AUDIT_LOG             USERS                   │
│  id (PK)              id (PK)               id (PK)                 │
│  laboratory_id (FK)   table_name            identifier_code          │
│  user_id (FK)         record_id             full_name                │
│  effective_from       action                email                    │
│  effective_to         old_value (JSON)      role                     │
│  assignment_status    new_value (JSON)      is_active                │
│                        changed_by_user_id    last_synced_at           │
└─────────────────────────────────────────────────────────────────────┘
```

**Entity Relationships:**

| Relationship | Cardinality | Description |
| :--- | :--- | :--- |
| `schools` → `departments` | 1 : N | One school contains many departments |
| `departments` → `laboratories` | 1 : N | One department manages many labs |
| `laboratories` → `equipment` | 1 : N | One lab will house many equipment items |
| `laboratories` → `lab_schedule` | 1 : N | One lab will have many scheduled time slots |
| `lab_schedule` → `lab_sessions` | 1 : N | One recurring schedule generates many session records |
| `equipment` → `maintenance_tickets` | 1 : N | One equipment item can have many fault tickets over time |
| `users` → `faculty_assignments` | 1 : N | One user can be assigned to manage multiple labs |
| All tables → `audit_log` | N : 1 | Every table's changes will flow into a single audit log |

---

## Data Flow Diagram

### Proposed Data Processing & Operations Pipeline

```
[Lab Technician / Faculty / Admin]
        │
        ▼
[Web Interface — Proposed Phase 2]
        │
        ├── Submit Fault Report ──► [maintenance_tickets INSERT]
        │                                       │
        │                                       ▼
        │                          [TRIGGER: tr_fault_deduct]
        │                                       │
        │                                       ▼
        │                          [equipment.working_quantity decreases]
        │                                       │
        │                                       ▼
        │                          [audit_log INSERT — JSON snapshot]
        │
        ├── Mark Repair Complete ──► [maintenance_tickets UPDATE]
        │                                       │
        │                                       ▼
        │                          [TRIGGER: tr_repair_restore]
        │                                       │
        │                                       ▼
        │                          [equipment.working_quantity restored]
        │
        ├── Schedule a Class ──────► [lab_schedule INSERT]
        │                                       │
        │                                       ▼
        │                          [lab_sessions logged when session occurs]
        │                                       │
        │                                       ▼
        │                          [VIEW: lab_status_view refreshes]
        │                             (Available / Class_In_Session / Maintenance)
        │
        └── CDB Sync ───────────────► [users UPSERT from Central DB]
                                               │
                                               ▼
                                    [Single source of identity — no duplicates]
```

**Proposed Pipeline Stages:**

1. **Input Layer** — Fault reports, session logs, and schedule entries submitted via web interface
2. **Validation Layer** — NOT NULL, CHECK, and FK constraints enforce data integrity at the DB level
3. **Automation Layer** — Triggers handle stock adjustments automatically, removing the need for manual updates
4. **Storage Layer** — MySQL 8.0+ normalized schema (3NF) with performance indexes on frequent query columns
5. **View Layer** — `lab_status_view` will compute occupancy in real time using state-machine precedence logic
6. **Audit Layer** — Immutable `audit_log` will capture every change with a full JSON diff
7. **Reporting Layer** — Schema will support SLA dashboards, maintenance reports, and utilization analytics in a later phase

---

## Tech Stack & Implementation

### Proposed Technology Stack

| Component | Technology | Purpose |
| :--- | :--- | :--- |
| **Primary Database** | MySQL 8.0+ | Relational storage, triggers, views, and indexing |
| **Identity Source** | Central Database (CDB) — existing | Sync employee/student records; single source of truth |
| **Hosting** | On-premise university server / Cloud (AWS RDS or GCP) | Flexible deployment depending on IT infrastructure |
| **Backup Strategy** | Full daily backup + 30-day transaction logs | Point-in-time restore and disaster recovery |
| **Monitoring** | Scheduled health-check queries | Verify stock accuracy, trigger execution, audit log growth |
| **Reporting** | SQL Views (Phase 1) + Dashboard UI (Phase 2) | Lab occupancy status and maintenance SLA tracking |

### Database Option Comparison

| Option | Pros | Cons |
| :--- | :--- | :--- |
| **CSV / Spreadsheets** | Zero setup, portable | No triggers, no integrity constraints, audit impossible |
| **SQLite** | Lightweight, no server needed | No concurrent access, no production-grade triggers |
| **MySQL 8.0 (Proposed ✓)** | Triggers, views, FK constraints, multi-user support | Requires server setup and a DBA for maintenance |
| **PostgreSQL** | Feature-rich, native JSON support | Higher configuration overhead for this scope |

### Proposed Schema at a Glance

| Metric | Planned Value |
| :--- | :--- |
| Total Tables | 9 (normalized to 3NF) |
| Automated Triggers | 2 (stock deduct on fault / stock restore on repair) |
| Database Views | 1 (`lab_status_view` — real-time occupancy) |
| Performance Indexes | 13 (on high-frequency query columns) |
| Audit Coverage | 100% — all tables logged |
| Target Equipment Count | 200+ items across university labs |
| Target Labs | 15 across multiple departments |

---

## Implementation Workflow

### 6-Step Proposed Development Plan

**Step 1: Requirements Gathering & Schema Design**
Collect operational requirements from lab technicians, department heads, and faculty coordinators. Define clear system boundaries: the CDB will remain the authority for identity (employees, students) while the proposed LMS will own physical operations (labs, equipment, maintenance). Design a 9-table normalized schema (3NF) to eliminate redundancy and prevent update anomalies.

**Step 2: DDL Implementation & Constraint Engineering**
Write all CREATE TABLE statements with primary keys, foreign keys, NOT NULL constraints, ENUM state fields, and CHECK constraints. Create 13 indexes on high-frequency query columns such as `laboratory_id`, `equipment_id`, `ticket_status`, and `created_at`. Use soft-delete patterns (is_active flags) rather than hard deletes to preserve audit history.

**Step 3: Trigger Development & Automation**
Implement two database triggers:
- `tr_fault_deduct` — fires AFTER INSERT on `maintenance_tickets`; automatically decrements `equipment.working_quantity`
- `tr_repair_restore` — fires AFTER UPDATE on `maintenance_tickets` when status changes to Completed; restores `equipment.working_quantity`

Both triggers will write to `audit_log` with a full JSON snapshot of old and new values.

**Step 4: View & Real-Time Occupancy Layer**
Create `lab_status_view` to compute lab occupancy using a state-machine precedence rule:
```
Maintenance (open ticket exists) > Class_In_Session (active session) > Available
```
This view will refresh on every query, providing always-accurate occupancy without manual updates.

**Step 5: CDB Integration & User Synchronization**
Implement UPSERT logic on the `users` table to sync records from the existing Central Database. Soft-deactivate users who leave rather than deleting them, preserving referential integrity in historical assignment records. Scope email uniqueness to active users only, allowing email reuse across academic years.

**Step 6: Testing, Validation & Deployment**
Test trigger logic through simulated fault/repair cycles. Validate audit log completeness across all 9 tables. Deploy with zero downtime (all changes will be additive to avoid disrupting existing data). Establish weekly health-check queries to verify stock accuracy and trigger reliability.

---

## Expected Outcomes

- **Accurate inventory at all times** — `working_quantity` will always reflect actual working units through automated triggers, removing the need for manual spreadsheet updates across 200+ equipment items.
- **No scheduling conflicts** — `lab_status_view` will make lab occupancy visible to all coordinators in real time, preventing double-bookings at the database layer.
- **Full audit compliance** — every data change will be immutably logged, making the system ready for accreditation reviews and institutional data protection audits.
- **Reduced technician workload** — automating fault logging and stock deduction is estimated to save 2–3 hours/week per technician.
- **Foundation for analytics** — the schema will support utilization dashboards and SLA reports in a later phase without requiring restructuring.
- **Extensible design** — the architecture is built to accommodate future enhancements (equipment lifecycle tracking, booking system, role-based access control) without schema refactoring.

### Proposed Implementation Phases

| Phase | Description | Timeline |
| :--- | :--- | :--- |
| Phase 1 | Database schema design, DDL, triggers, views | Months 1–2 |
| Phase 2 | Web interface for technicians and coordinators | Months 3–4 |
| Phase 3 | Analytics dashboards and SLA reporting | Months 5–6 |
| Phase 4 | Equipment lifecycle tracking, alerts, booking system | Months 7–9 |

---

## Conclusion

The proposed Laboratory Management System addresses critical gaps in how university laboratory infrastructure is currently managed. By replacing manual, error-prone processes with a structured relational database and automated workflows, the system will deliver accurate inventory tracking, transparent lab scheduling, and complete compliance-ready audit history.

The use of MySQL triggers, computed views, and CDB synchronization ensures that the operational burden on technicians and coordinators is significantly reduced while giving administrators and faculty full visibility into lab operations. The phased implementation approach ensures each stage delivers immediate value without requiring a high-risk, all-at-once deployment.

We propose this system as a practical, scalable, and maintainable solution that can grow with the institution's needs.

---

**Presented by:**

G. Vamsi — BETN1AI25160
