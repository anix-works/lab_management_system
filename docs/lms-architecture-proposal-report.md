# Design and Architectural Proposal for an Automated University Laboratory Management System (LMS)

**Authors:** System Architecture & Database Engineering Team  
**Affiliation:** University Laboratory Information Systems Group  
**Document Type:** Formal System Architecture Proposal & Technical Report  
**Target Architecture Version:** LMS v12  

---

## Abstract
Modern higher education institutions require dynamic, scalable, and audit-compliant Laboratory Management Systems (LMS) to oversee physical infrastructure, hardware inventory, and complex academic practical schedules. Traditional monolithic systems often suffer from data duplication, lack of synchronization with university-wide Central Databases (CDB), and unmonitored hardware downtime. This proposal presents the design, formal data flow, and relational database architecture for a lightweight, highly automated 9-entity Laboratory Management System. The architecture establishes a strict system boundary separating institutional identity managed by the CDB from local physical operations. By leveraging database triggers, background event clocks, and strict status precedence state machines, the proposed LMS automates inventory stock adjustments, downtime logging, real-time room occupancy tracking, and immutable audit logging without manual administrative overhead.

---

## 1. Introduction & Problem Statement
Laboratory infrastructure across academic departments represents a high-capital institutional investment. Efficient management requires maintaining operational readiness across computing arrays, analytical instruments, and physical room capacity while adhering to rigorous university class timetables.

Traditional management approaches suffer from three primary architectural flaws:
1. **Redundant Identity Management**: Duplicating student roll numbers, faculty credentials, and departmental hierarchies across disparate software platforms, leading to data drift and security vulnerabilities.
2. **Unmonitored Hardware Maintenance**: Relying on manual inventory adjustments when instruments break, masking cumulative downtime and service level agreement (SLA) breaches.
3. **Absence of Real-Time State Synchronization**: Disconnects between scheduled practical classes, room availability, and repair schedules, resulting in double-booking or compromised learning environments.

To address these challenges, this proposal introduces an enhanced, event-driven LMS database architecture (v12) designed to integrate seamlessly with the university's existing Central Database (CDB).

---

## 2. System Boundary & Institutional Integration
A foundational principle of this architecture is a strict system boundary dividing data ownership between the university's Central Database (CDB) and the local Lab DBMS.

### 2.1 System Ownership Matrix
| System Domain | Owned Entities & Attributes | Primary Responsibility & Source of Truth |
| :--- | :--- | :--- |
| **Central Database (CDB)** | `schools`, master employee/student accounts, roles | Institutional identity, enrollment status, payroll, and top-level organizational hierarchy. |
| **Local Lab DBMS** | `departments`, `laboratories`, `equipment`, `lab_schedule`, `lab_sessions`, `maintenance_tickets`, `audit_log`, `faculty_assignments`, `users` (cached) | Physical lab facilities, hardware inventory counts, practical timetables, repair tickets, and local operational audit trails. |

### 2.2 Synchronized User Master (`0.0 Sync User Master`)
To maintain strict Data Flow Diagram (DFD) compliance and prevent orphan foreign key references, user data is never entered locally. Instead, a dedicated background process (`0.0 Sync User Master`) ingests student Roll Numbers and faculty Employee IDs from the CDB:
* **Caching Strategy**: Local cached records in the `users` table include cache-integrity metadata (`is_active` boolean, `last_synced_at` timestamp).
* **Soft Deletion**: When an individual leaves the university, the record is marked `is_active = FALSE`. Hard deletes are strictly prohibited to preserve historical integrity across maintenance and audit logs.
* **Partial Unique Indexing**: To permit email reuse across academic years while maintaining strict active uniqueness, `users.email` is constrained via a partial unique index (`uk_email_active` on `email, is_active`).

---

## 3. Relational Database Architecture & 9-Entity Schema
The local Lab DBMS is structured around **9 core relational tables**, normalized to 3NF standard with intentional JSON diff denormalization for audit logs.

```
+-------------------+       +-------------------+       +-------------------+
|    departments    | 1---* |   laboratories    | 1---* |     equipment     |
| (school_id = CDB) |       | (capacity, loc)   |       | (total, working)  |
+-------------------+       +-------------------+       +-------------------+
                                      |                           |
                                1     |                     1     |
                                      *                           *
                        +-------------------+       +-------------------+
                        |   lab_schedule    |       |maintenance_tickets|
                        | (instructor_id)   |       | (faulty_quantity) |
                        +-------------------+       +-------------------+
                                  |                               
                            1     |                               
                                  *                               
                        +-------------------+                     
                        |   lab_sessions    |                     
                        |  (occurrence log) |                     
                        +-------------------+                     
```

### 3.1 Core Entity Specifications

1. **`departments`**: Maps local academic divisions to `CDB.schools` using `school_id`.
2. **`laboratories`**: Represents physical rooms. Contains `location` (`NOT NULL`) and room `capacity` (`INT`, default 30).
3. **`users`**: Read-only local mirror caching Student Roll Numbers and Faculty Employee IDs (`identifier_code`).
4. **`faculty_assignments`**: Tracks supervisory history and tenure handoffs (`effective_from`, `effective_to`, `assignment_status`).
5. **`equipment`**: Aggregate inventory model tracking total stock (`total_quantity`) versus operational stock (`working_quantity`).
6. **`lab_schedule`**: Weekly recurring timetable slots for practical classes and exams.
7. **`lab_sessions`**: Occurrence log tracking executed, cancelled, or rescheduled class sessions.
8. **`maintenance_tickets`**: Tracks repair workflows, broken unit counts (`faulty_quantity`), technician assignments, and cumulative `downtime_hours`.
9. **`audit_log`**: Automated immutable security ledger capturing `old_value` and `new_value` JSON diffs.

---

## 4. Database Automation: Triggers & State Machines
To eliminate human error and reduce administrative burden, the schema embeds automated triggers and background event engines.

### 4.1 Symmetric Inventory Stock Triggers
Instead of taking entire equipment line items offline during partial breakdowns, inventory adjustments are managed symmetrically:
* **Fault Deduction (`trg_deduct_working_qty`)**: When a technician opens a ticket with `faulty_quantity = N`, an `AFTER INSERT` trigger automatically executes:
  $$	ext{working\_quantity} = \max(0, 	ext{working\_quantity} - N)$$
* **Repair Restoration (`trg_restore_working_qty`)**: When `ticket_status` transitions to `'Completed'`, an `AFTER UPDATE` trigger automatically executes:
  $$	ext{working\_quantity} = \min(	ext{total\_quantity}, 	ext{working\_quantity} + N)$$

### 4.2 State Machine Precedence for Lab Status
Room operational status (`laboratories.current_status`) is evaluated using a strict state machine hierarchy:
$$	ext{Maintenance (Active Repair Ticket)} > 	ext{Class\_In\_Session (Active Held Session)} > 	ext{Available (Default)}$$

Triggers (`trg_session_insert_lab_status` & `trg_session_update_lab_status`) dynamically toggle `current_status` to `'Class_In_Session'` whenever a session is marked `'Held'`, and revert to `'Available'` upon completion or cancellation.

---

## 5. Empirical Data Quality Controls & Schema Cleanups (v11/v12)
Recent architectural reviews identified critical data quality risks, which have been formally resolved in schema version 12:

1. **Mandatory Downtime Entry**: `maintenance_tickets.downtime_hours` was updated from `DEFAULT 0.00` to `NULL` default with a `CHECK` constraint (`chk_completed_needs_downtime`), preventing technicians from closing tickets without logging actual out-of-service hours.
2. **Auditability Timestamps**: Added `updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP` across all core operational tables (`departments`, `laboratories`, `users`, `faculty_assignments`, `equipment`, `lab_schedule`).
3. **Inventory Model Alignment**: Dropped redundant `serial_number` column from `equipment`, aligning with the system's aggregate stock design (`total_quantity` vs. `working_quantity`).
4. **Standardized Naming**: Renamed `audit_log.action_timestamp` to `created_at` to enforce system-wide temporal consistency.

---

## 6. Compliance, Auditability, and Security
Data governance and security are maintained through role-based access control (RBAC) and immutable audit logging:
* **Role-Based Operational Access**: System permissions distinguish between System Administrators, Department Lab Managers, Field Technicians, and Faculty Instructors.
* **Universal Audit Trigger (`6.0 [AUTOMATED] Audit Logger`)**: Intercepts `INSERT`, `UPDATE`, and `DELETE` operations across local tables, recording JSON snapshots, timestamps (`created_at`), and user IDs (`changed_by_user_id`).
* **PII & Data Protection**: User emails and credentials cached from the CDB are restricted via least-privilege database views.

---

## 7. Conclusion & Implementation Roadmap
The proposed University Laboratory Management System (v12) provides a resilient, highly automated platform that solves traditional inventory and scheduling challenges. By enforcing strict system boundaries with the Central Database, deploying symmetric stock triggers, and embedding strict state machines, the LMS minimizes administrative overhead while ensuring operational transparency.

### Recommended Implementation Phases
* **Phase 1 (Database DDL & Triggers)**: Execute schema DDL, create indexes, and deploy database triggers.
* **Phase 2 (CDB Synchronization Integration)**: Configure the `0.0 Sync User Master` webhook/cron process.
* **Phase 3 (Role-Based Interface Deployment)**: Launch web dashboards for technicians, faculty, and department heads.
* **Phase 4 (Audit & Analytics Review)**: Enable automated downtime reporting and SLA monitoring.

---

## References
1. F. Syahputra, A. Dalimunthe, and Z. Matondang, "Data Flow Diagram Design For Multimedia Laboratory Management Information Systems At Universitas Negeri Medan," *EUDL*, 2022.
2. "Laboratory Management System Database Structure and Schema," *Database Sample Documentation*, 2026.
3. "Lab Management DBMS — Design Standards & System Architecture Reference," *University LMS Documentation*, v11/v12, 2026.
