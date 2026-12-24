# Laboratory Management System (LMS) — Transaction Issues & Solutions Reference

**Target Engine:** PostgreSQL 16 (AWS RDS)  
**Architecture Scope:** 10-Table Relational Schema (ERD v15 / DFD v13)  
**Focus:** Concurrency Control, Trigger Atomicity, Isolation Anomalies, and Connection Pooling Safety

---

## 1. Concurrent Inventory Deduction Race Condition (Lost Update / Negative Stock)

### The Issue
Multiple users (e.g., students or lab technicians) submit fault reports via Google Forms simultaneously for the same equipment batch (`equipment.id`). Under default `READ COMMITTED` isolation:
* Transaction A and Transaction B both read `working_quantity = 2` at the exact same millisecond.
* Both attempt to deduct `faulty_quantity = 2`, risking either a lost update or a negative `working_quantity` if unguarded.
* Additionally, if `tr_fault_deduct` updates `equipment` and subsequently updates `laboratories.current_status` while another transaction updates them in reverse order, a **deadlock (`SQLSTATE 40P01`)** can occur.

### Potential Solutions
1. **Atomic Single-Statement Update + `CHECK` Constraint:**
   Perform the deduction directly inside the `UPDATE` statement rather than reading into a variable first, backed by a hard table constraint:
   ```sql
   ALTER TABLE equipment
   ADD CONSTRAINT chk_working_qty_bounds
   CHECK (working_quantity >= 0 AND working_quantity <= total_quantity);

   -- Inside tr_fault_deduct trigger function:
   UPDATE equipment
   SET working_quantity = working_quantity - NEW.faulty_quantity,
       updated_at = NOW()
   WHERE id = NEW.equipment_id;
   ```
   PostgreSQL automatically acquires a row-level `FOR NO KEY UPDATE` lock on the target `equipment` row, serializing concurrent deductions and rolling back the entire transaction if `working_quantity` drops below `0`.
2. **Consistent Lock Ordering (Deadlock Prevention):**
   Enforce a strict lock acquisition hierarchy across all triggers and stored procedures:
   `laboratories` $\rightarrow$ `equipment` $\rightarrow$ `maintenance_tickets` $\rightarrow$ `audit_log`.

---

## 2. Duplicate Stock Restoration (Non-Idempotent Closeout Trigger)

### The Issue
A technician or automated Google Form closeout script submits an update marking `maintenance_tickets.ticket_status = 'Completed'` twice in rapid succession (e.g., network retry or double-click). If the `tr_repair_restore` trigger fires unconditionally on every `UPDATE`, `equipment.working_quantity` is incremented twice, causing `working_quantity` to exceed `total_quantity` or artificially inflate available stock.

### Potential Solutions
1. **Transition-Guarded Trigger Definition:**
   Restrict the trigger firing condition using `WHEN` so it executes **only** on the exact state transition into `'Completed'`:
   ```sql
   CREATE TRIGGER tr_repair_restore
   AFTER UPDATE OF ticket_status ON maintenance_tickets
   FOR EACH ROW
   WHEN (OLD.ticket_status IS DISTINCT FROM 'Completed' AND NEW.ticket_status = 'Completed')
   EXECUTE FUNCTION fn_restore_equipment_stock();
   ```
2. **Mandatory SLA Downtime Guard:**
   Combine the closeout transition with a table-level `CHECK` constraint so incomplete closeout transactions abort automatically:
   ```sql
   ALTER TABLE maintenance_tickets
   ADD CONSTRAINT chk_completed_requires_downtime
   CHECK (ticket_status <> 'Completed' OR (downtime_hours IS NOT NULL AND downtime_hours > 0));
   ```

---

## 3. Double-Booking Race Condition in Timetable Scheduling (Phantom / Write Skew)

### The Issue
Two faculty members submit overlapping lab schedule requests for the same room (`laboratory_id`), day (`day_of_week`), and semester (`semester_type`) simultaneously. If conflict detection relies on an application-level `SELECT COUNT(*)` before `INSERT`, both transactions see zero conflicts before either commits, resulting in double-booked lab sessions.

### Potential Solutions
1. **Storage-Engine GiST Exclusion Constraint:**
   Enforce non-overlapping time windows directly inside the PostgreSQL index layer (`btree_gist` extension):
   ```sql
   CREATE EXTENSION IF NOT EXISTS btree_gist;

   ALTER TABLE lab_schedule
   ADD CONSTRAINT excl_lab_schedule_no_overlap
   EXCLUDE USING gist (
       laboratory_id WITH =,
       semester_type WITH =,
       day_of_week WITH =,
       tsrange(
           ('2000-01-01 ' || start_time)::timestamp,
           ('2000-01-01 ' || end_time)::timestamp
       ) WITH &&
   );
   ```
   PostgreSQL locks the index range during `INSERT`/`UPDATE`, immediately rejecting any concurrent overlapping transaction with `SQLSTATE 23P01` (`exclusion_violation`).

---

## 4. Connection Pool Session Variable Leakage in `audit_log`

### The Issue
When capturing `changed_by_user_id` inside automated `audit_log` triggers, scripts often pass the acting user's ID via a custom session parameter (`SET app.current_user_id = '42'`). Under connection pooling (AWS RDS Proxy or PgBouncer in transaction pooling mode), a `SET` command persists on the underlying connection across subsequent transactions—causing future unrelated mutations to be misattributed to user `42`.

### Potential Solutions
1. **Transaction-Scoped `SET LOCAL` Pattern:**
   Always use `SET LOCAL` inside an explicit `BEGIN ... COMMIT` block so PostgreSQL automatically resets the variable when the transaction commits or rolls back:
   ```sql
   BEGIN;
   SET LOCAL app.current_user_id = '42';

   INSERT INTO maintenance_tickets (equipment_id, reported_by_user_id, faulty_quantity, ticket_status)
   VALUES (402, 42, 1, 'Open');

   COMMIT;
   ```
2. **Safe Trigger Fallback Lookup:**
   Read the setting safely inside the audit trigger using `current_setting('app.current_user_id', true)` (which returns `NULL` instead of throwing an error if unset) and fall back to `NEW.reported_by_user_id` or `NEW.instructor_user_id` when available:
   ```sql
   v_actor_id := COALESCE(
       NULLIF(current_setting('app.current_user_id', true), '')::INT,
       NEW.reported_by_user_id
   );
   ```

---

## 5. Partial Failure During Nightly Central Database (CDB) Sync

### The Issue
During `DFD 1.0` synchronization from the university Central Database (CDB) into `schools`, `departments`, and `users`, a mid-batch network interruption or malformed row can leave `departments` updated while `users` remains stale, or trigger Foreign Key violations when `faculty_assignments` references newly added staff.

### Potential Solutions
1. **Single-Transaction Atomic `UPSERT` Batch:**
   Execute the entire CDB ingestion pipeline in dependency order (`schools` $\rightarrow$ `departments` $\rightarrow$ `users`) within a single transaction block using `ON CONFLICT`:
   ```sql
   BEGIN;

   INSERT INTO users (identifier_code, full_name, email, role, is_active, last_synced_at, updated_at)
   SELECT identifier_code, full_name, email, role::user_role_enum, is_active, NOW(), NOW()
   FROM staging_cdb_users
   ON CONFLICT (identifier_code) DO UPDATE
   SET full_name      = EXCLUDED.full_name,
       email          = EXCLUDED.email,
       role           = EXCLUDED.role,
       is_active      = EXCLUDED.is_active,
       last_synced_at = NOW(),
       updated_at     = NOW()
   WHERE users.full_name IS DISTINCT FROM EXCLUDED.full_name
      OR users.email     IS DISTINCT FROM EXCLUDED.email
      OR users.role      IS DISTINCT FROM EXCLUDED.role
      OR users.is_active IS DISTINCT FROM EXCLUDED.is_active;

   COMMIT;
   ```
   *(Note: The `WHERE ... IS DISTINCT FROM` clause prevents unnecessary row rewrites and avoids flooding `audit_log` with no-op updates for unchanged users.)*

---

## 6. Stale State Machine Transitions on `laboratories.current_status`

### The Issue
`laboratories.current_status` (`Available`, `Class_In_Session`, `Maintenance`) is updated by two independent workflows: `lab_sessions` (`DFD 2.0`) and `maintenance_tickets` (`DFD 3.0`). If a class session ends (`session_status` changes from `'Held'` to `'Completed'`) while an active maintenance ticket still has the lab flagged as `'Maintenance'`, a naive trigger might reset `current_status` back to `'Available'`, masking an unsafe or broken lab.

### Potential Solutions
1. **Priority-Aware State Evaluation Function:**
   Centralize status recalculation in a deterministic helper function (`fn_recompute_lab_status(p_lab_id INT)`) called by triggers on both `lab_sessions` and `maintenance_tickets`, enforcing strict precedence (`Maintenance` > `Class_In_Session` > `Available`):
   ```sql
   CREATE OR REPLACE FUNCTION fn_recompute_lab_status(p_lab_id INT) RETURNS VOID AS $$
   DECLARE
       v_has_critical_fault BOOLEAN;
       v_has_active_session BOOLEAN;
       v_new_status lab_status_enum;
   BEGIN
       SELECT EXISTS (
           SELECT 1 FROM equipment
           WHERE laboratory_id = p_lab_id
             AND (working_quantity::NUMERIC / NULLIF(total_quantity, 0)) < 0.70
       ) INTO v_has_critical_fault;

       SELECT EXISTS (
           SELECT 1 FROM lab_sessions ls
           JOIN lab_schedule lsc ON lsc.id = ls.lab_schedule_id
           WHERE lsc.laboratory_id = p_lab_id
             AND ls.session_date = CURRENT_DATE
             AND ls.session_status = 'Held'
       ) INTO v_has_active_session;

       IF v_has_critical_fault THEN
           v_new_status := 'Maintenance';
       ELSIF v_has_active_session THEN
           v_new_status := 'Class_In_Session';
       ELSE
           v_new_status := 'Available';
       END IF;

       UPDATE laboratories
       SET current_status = v_new_status,
           updated_at = NOW()
       WHERE id = p_lab_id
         AND current_status IS DISTINCT FROM v_new_status;
   END;
   $$ LANGUAGE plpgsql;
   ```

---

## 7. Quick Evaluation Checklist

| Issue Category | Mechanism / Constraint | SQLSTATE / Error on Violation |
| :--- | :--- | :--- |
| Negative Equipment Stock | `CHECK (working_quantity >= 0)` + Row Lock | `23514` (`check_violation`) |
| Double Repair Restoration | `WHEN (OLD.ticket_status <> 'Completed' AND NEW.ticket_status = 'Completed')` | Prevented (Idempotent) |
| Timetable Overlap | `EXCLUDE USING gist` on `(laboratory_id, day_of_week, time_range)` | `23P01` (`exclusion_violation`) |
| Missing SLA Downtime | `CHECK (ticket_status <> 'Completed' OR downtime_hours > 0)` | `23514` (`check_violation`) |
| Connection Pool Actor Leak | `SET LOCAL app.current_user_id` inside `BEGIN ... COMMIT` | Prevented (Transaction-scoped) |
| Audit Log Tampering | `REVOKE UPDATE, DELETE ON audit_log FROM lms_app` | `42501` (`insufficient_privilege`) |