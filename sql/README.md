# PostgreSQL SELECT Queries Repository · Lab Management System

This folder contains production-ready, verified SQL SELECT queries for the **`Lab_management`** PostgreSQL database.

---

## 📁 Repository Structure

```
sql/
├── most_used_select_queries.sql    # 22+ Production-grade, categorized SELECT queries
└── README.md                       # Execution guide, parameter examples & index optimization
```

---

##  How to Execute Queries

### 1. Execute the entire SQL script via `psql`
```bash
psql -d Lab_management -f sql/most_used_select_queries.sql
```

### 2. Run interactively in the PostgreSQL terminal
```bash
psql -d Lab_management
```
Inside the interactive `psql` prompt, run any query directly, or execute with formatted paging:
```sql
\x auto
\i sql/most_used_select_queries.sql
```

---

## 📑 Query Categories Overview

| Section | Focus Area | Key Tables Involved | Key Techniques |
| :--- | :--- | :--- | :--- |
| **01. Operational Status** | Real-time laboratory matrix, availability, capacity | `laboratories`, `departments`, `schools` | Multi-table INNER JOINs, CASE expressions |
| **02. Hardware Fleet** | Fleet health index, broken assets, inventory ledger | `equipment`, `laboratories` | Aggregations (`SUM`, `NULLIF`), Percentage rounding |
| **03. Maintenance & SLA** | Active tickets queue, technician SLA, fault rates | `maintenance_tickets`, `equipment`, `users` | Multi-user JOINs, date arithmetic (`NOW() - created_at`) |
| **04. Master Timetable** | Weekly schedule, GiST collision detection, instructor hours | `lab_schedule`, `laboratories`, `users` | Interval arithmetic, Self-JOIN anti-collision checks |
| **05. Daily Sessions** | Execution tracking, Held vs Cancelled completion rates | `lab_sessions`, `lab_schedule` | ACID Trigger behavior mapping, ratio calculations |
| **06. Faculty Stewardship** | Active in-charge appointments, tenure histories | `faculty_assignments`, `laboratories`, `users` | Date window tracking, governance auditing |
| **07. User Directory & RBAC** | Identity pool, partial unique index verification | `users`, `lab_schedule`, `faculty_assignments` | RBAC grouping, active account verification |
| **08. Forensic Audit Trail** | Tamper-evident mutation stream, JSONB diff parsing | `audit_log`, `users` | JSONB operator extraction (`->>`), delta mapping |
| **09. Window Functions** | Cumulative running downtime, health ranking | `laboratories`, `equipment`, `maintenance_tickets` | `SUM(...) OVER (PARTITION BY ... ORDER BY ...)`, `DENSE_RANK()` |

---

##  Parameterized Examples

### Find all slots for a specific course (e.g. `CSL0315`):
```sql
SELECT 
    ls.id, l.name AS lab_name, ls.day_of_week, 
    ls.start_time, ls.end_time, u.full_name AS instructor
FROM lab_schedule ls
JOIN laboratories l ON ls.laboratory_id = l.id
JOIN users u ON ls.instructor_user_id = u.id
WHERE ls.course_code = 'CSL0315';
```

### Inspect JSONB mutations on a specific record (e.g. Equipment `#401`):
```sql
SELECT 
    id, action, created_at,
    old_value->>'working_quantity' AS old_working,
    new_value->>'working_quantity' AS new_working
FROM audit_log
WHERE table_name = 'equipment' AND record_id = 401
ORDER BY created_at DESC;
```

---

##  Performance Profiling

To inspect PostgreSQL's query execution plan, index usage, and buffer cache hits:
```sql
EXPLAIN (ANALYZE, BUFFERS, TIMING)
SELECT l.id, l.name, COUNT(e.id)
FROM laboratories l
LEFT JOIN equipment e ON l.id = e.laboratory_id
GROUP BY l.id, l.name;
```
