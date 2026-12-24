-- ============================================================================
-- POSTGRESQL PRODUCTION SELECT QUERIES REPOSITORY
-- Database: Lab_management
-- PostgreSQL Version: 18.6+
-- Schema: 10 Operational Tables (BCNF Compliant with ACID Triggers & GiST Guards)
-- Author: Laboratory Management System Engineering Team
-- ============================================================================
-- How to run this file:
--   psql -d Lab_management -f sem2/DBMS/sql/most_used_select_queries.sql
-- Or connect interactively:
--   psql -d Lab_management
-- ============================================================================

\echo '========================================================================'
\echo 'EXECUTING MOST USED SELECT COMMANDS ON "Lab_management"'
\echo '========================================================================'

-- ============================================================================
-- SECTION 01: OPERATIONAL MONITORING & LIVE LABORATORY STATUS
-- ============================================================================

-- Query 01: Live Laboratory Matrix with Academic Hierarchy (Schools & Departments)
-- Purpose: Primary dashboard query providing real-time operational status, location, and capacity.
SELECT 
    l.id AS lab_id,
    l.name AS lab_name,
    d.name AS department_name,
    d.code AS department_code,
    s.name AS school_name,
    l.location,
    l.capacity AS student_workstation_capacity,
    l.current_status,
    l.updated_at AS last_state_sync
FROM laboratories l
JOIN departments d ON l.department_id = d.id
JOIN schools s ON d.school_id = s.id
ORDER BY l.id ASC;

-- Query 02: Non-Available Facilities Filter (In Session or Under Maintenance)
-- Purpose: Identifies labs currently occupied by classes or cordoned off for repairs.
SELECT 
    l.id AS lab_id,
    l.name AS lab_name,
    l.location,
    l.current_status,
    CASE 
        WHEN l.current_status = 'Class_In_Session' THEN 'Engaged with Active Practical Class'
        WHEN l.current_status = 'Maintenance' THEN 'Offline for Physical Hardware Servicing'
        ELSE 'Ready for Immediate Booking'
    END AS operational_notes
FROM laboratories l
WHERE l.current_status <> 'Available'
ORDER BY l.current_status, l.name;

-- Query 03: Laboratory Capacity & Station Density by Department
-- Purpose: Capacity planning to measure available student seating per department.
SELECT 
    d.code AS dept_code,
    d.name AS dept_name,
    COUNT(l.id) AS total_laboratories,
    SUM(l.capacity) AS cumulative_workstation_capacity,
    ROUND(AVG(l.capacity), 1) AS avg_capacity_per_lab
FROM departments d
JOIN laboratories l ON d.id = l.department_id
GROUP BY d.id, d.code, d.name
ORDER BY cumulative_workstation_capacity DESC;


-- ============================================================================
-- SECTION 02: HARDWARE FLEET & INVENTORY HEALTH ANALYTICS
-- ============================================================================

-- Query 04: Comprehensive Hardware Health Index by Laboratory
-- Purpose: Calculates total units, operational units, faulty units, and operational percentage.
SELECT 
    l.id AS lab_id,
    l.name AS lab_name,
    l.location,
    COUNT(e.id) AS distinct_equipment_models,
    COALESCE(SUM(e.total_quantity), 0) AS total_inventory_units,
    COALESCE(SUM(e.working_quantity), 0) AS operational_units,
    COALESCE(SUM(e.total_quantity - e.working_quantity), 0) AS units_under_repair,
    ROUND(
        COALESCE(SUM(e.working_quantity)::numeric / NULLIF(SUM(e.total_quantity), 0), 1) * 100, 
        2
    ) AS operational_health_percentage
FROM laboratories l
LEFT JOIN equipment e ON l.id = e.laboratory_id
GROUP BY l.id, l.name, l.location
ORDER BY operational_health_percentage ASC, total_inventory_units DESC;

-- Query 05: Critical Hardware Assets Requiring Immediate Remediation
-- Purpose: Filters assets where working_quantity is strictly less than total_quantity.
SELECT 
    e.id AS equipment_id,
    e.name AS hardware_asset_name,
    COALESCE(e.model, 'Standard OEM') AS model_specification,
    l.name AS installed_laboratory,
    l.location,
    e.total_quantity,
    e.working_quantity,
    (e.total_quantity - e.working_quantity) AS faulty_units_count,
    ROUND(
        ((e.total_quantity - e.working_quantity)::numeric / NULLIF(e.total_quantity, 0)) * 100, 
        1
    ) AS fault_rate_percentage
FROM equipment e
JOIN laboratories l ON e.laboratory_id = l.id
WHERE e.working_quantity < e.total_quantity
ORDER BY faulty_units_count DESC, fault_rate_percentage DESC;

-- Query 06: Consolidated Equipment Inventory Grouped by Category & Facility
-- Purpose: Full master inventory ledger showing model breakdown across all rooms.
SELECT 
    e.id AS equipment_id,
    l.name AS laboratory_name,
    e.name AS equipment_name,
    e.model,
    e.total_quantity,
    e.working_quantity,
    CASE 
        WHEN e.working_quantity = e.total_quantity THEN '100% Operational'
        WHEN e.working_quantity = 0 THEN 'Complete System Outage'
        ELSE CONCAT(e.total_quantity - e.working_quantity, ' Units Defective')
    END AS fleet_status,
    e.updated_at AS last_inventory_audit
FROM equipment e
JOIN laboratories l ON e.laboratory_id = l.id
ORDER BY l.name, e.name;


-- ============================================================================
-- SECTION 03: MAINTENANCE TICKETS, FAULT REMEDIATION & TECHNICIAN SLA
-- ============================================================================

-- Query 07: Active Unresolved Maintenance Tickets Queue
-- Purpose: Real-time ticket dispatch queue for technicians showing reporting faculty and downtime.
SELECT 
    mt.id AS ticket_id,
    e.name AS equipment_name,
    e.model,
    l.name AS laboratory_name,
    l.location,
    mt.faulty_quantity,
    mt.ticket_status,
    u_rep.full_name AS reported_by_faculty,
    u_rep.email AS reporter_email,
    u_tech.full_name AS assigned_technician,
    u_tech.identifier_code AS tech_employee_code,
    mt.downtime_hours,
    mt.created_at AS logged_at,
    NOW() - mt.created_at AS ticket_age
FROM maintenance_tickets mt
JOIN equipment e ON mt.equipment_id = e.id
JOIN laboratories l ON e.laboratory_id = l.id
JOIN users u_rep ON mt.reported_by_user_id = u_rep.id
JOIN users u_tech ON mt.assigned_to_user_id = u_tech.id
WHERE mt.ticket_status IN ('Open', 'In Progress')
ORDER BY mt.created_at ASC;

-- Query 08: Technician Performance & SLA Resolution Analytics
-- Purpose: Evaluates workload balance, resolution efficiency, and cumulative downtime per technician.
SELECT 
    u.id AS technician_id,
    u.identifier_code,
    u.full_name AS technician_name,
    COUNT(mt.id) AS total_assigned_tickets,
    COUNT(CASE WHEN mt.ticket_status = 'Completed' THEN 1 END) AS resolved_tickets_count,
    COUNT(CASE WHEN mt.ticket_status IN ('Open', 'In Progress') THEN 1 END) AS active_pending_tickets,
    ROUND(
        (COUNT(CASE WHEN mt.ticket_status = 'Completed' THEN 1 END)::numeric / NULLIF(COUNT(mt.id), 0)) * 100, 
        1
    ) AS resolution_rate_pct,
    ROUND(COALESCE(AVG(mt.downtime_hours), 0), 2) AS avg_downtime_hours_per_ticket,
    COALESCE(SUM(mt.downtime_hours), 0) AS total_cumulative_downtime_hours
FROM users u
JOIN maintenance_tickets mt ON u.id = mt.assigned_to_user_id
WHERE u.role = 'Technician'
GROUP BY u.id, u.identifier_code, u.full_name
ORDER BY total_assigned_tickets DESC;

-- Query 09: Equipment Failure Frequency & Problematic Hardware Ranking
-- Purpose: Identifies high-failure models to inform warranty claims and hardware replacements.
SELECT 
    e.name AS equipment_name,
    e.model,
    COUNT(mt.id) AS total_failure_incidents,
    SUM(mt.faulty_quantity) AS total_units_reported_broken,
    COALESCE(SUM(mt.downtime_hours), 0) AS total_accumulated_downtime_hours,
    ROUND(AVG(mt.downtime_hours), 2) AS avg_repair_duration_hours
FROM equipment e
JOIN maintenance_tickets mt ON e.id = mt.equipment_id
GROUP BY e.name, e.model
ORDER BY total_failure_incidents DESC, total_units_reported_broken DESC;


-- ============================================================================
-- SECTION 04: MASTER TIMETABLE, CALENDAR SCHEDULE & CONFLICT DETECTION
-- ============================================================================

-- Query 10: Weekly Practical Lab Master Timetable Ledger
-- Purpose: Complete curriculum schedule sorted chronologically across the academic week.
SELECT 
    ls.id AS slot_id,
    l.name AS laboratory_name,
    l.location,
    ls.course_code,
    ls.course_name,
    ls.day_of_week,
    ls.start_time,
    ls.end_time,
    (ls.end_time - ls.start_time) AS practical_duration,
    u.full_name AS instructor_name,
    u.email AS instructor_email,
    ls.semester_type
FROM lab_schedule ls
JOIN laboratories l ON ls.laboratory_id = l.id
JOIN users u ON ls.instructor_user_id = u.id
ORDER BY 
    CASE ls.day_of_week::text
        WHEN 'Monday' THEN 1
        WHEN 'Tuesday' THEN 2
        WHEN 'Wednesday' THEN 3
        WHEN 'Thursday' THEN 4
        WHEN 'Friday' THEN 5
        WHEN 'Saturday' THEN 6
    END,
    ls.start_time ASC;

-- Query 11: Timetable Anti-Collision Verification (Overlap Guard Check)
-- Purpose: Mathematically verifies zero time collisions exist within any laboratory room.
SELECT 
    a.laboratory_id,
    l.name AS laboratory_name,
    a.day_of_week,
    a.course_code AS course_slot_a,
    a.start_time AS start_a,
    a.end_time AS end_a,
    b.course_code AS course_slot_b,
    b.start_time AS start_b,
    b.end_time AS end_b,
    'GiST Anti-Collision Conflict' AS alert_type
FROM lab_schedule a
JOIN lab_schedule b ON a.laboratory_id = b.laboratory_id
                   AND a.day_of_week = b.day_of_week
                   AND a.id < b.id
                   AND a.start_time < b.end_time
                   AND a.end_time > b.start_time
JOIN laboratories l ON a.laboratory_id = l.id;

-- Query 12: Weekly Teaching Contact Hours per Faculty Instructor
-- Purpose: Audits workload distribution across faculty teaching practical lab courses.
SELECT 
    u.id AS instructor_id,
    u.identifier_code,
    u.full_name AS instructor_name,
    COUNT(ls.id) AS weekly_practical_classes,
    ROUND(SUM(EXTRACT(EPOCH FROM (ls.end_time - ls.start_time)) / 3600.0)::numeric, 2) AS total_weekly_hours,
    STRING_AGG(DISTINCT ls.course_code, ', ' ORDER BY ls.course_code) AS courses_taught
FROM users u
JOIN lab_schedule ls ON u.id = ls.instructor_user_id
GROUP BY u.id, u.identifier_code, u.full_name
ORDER BY total_weekly_hours DESC;


-- ============================================================================
-- SECTION 05: DAILY SESSION EXECUTION & ACID TRIGGER LOGS
-- ============================================================================

-- Query 13: Daily Sessions Execution Log with Status Shifts
-- Purpose: Tracks scheduled vs held practical classes and trigger-driven status shifts.
SELECT 
    sess.id AS session_id,
    sess.session_date,
    l.name AS laboratory_name,
    ls.course_code,
    ls.course_name,
    sess.actual_start,
    sess.actual_end,
    sess.session_status,
    u.full_name AS instructor_name,
    CASE 
        WHEN sess.session_status = 'Held' THEN 'tr_session_status -> Lab marked Class_In_Session'
        WHEN sess.session_status = 'Cancelled' THEN 'tr_session_status -> Lab restored Available'
        ELSE 'Scheduled -> Awaiting attendance'
    END AS trigger_behavior
FROM lab_sessions sess
JOIN lab_schedule ls ON sess.lab_schedule_id = ls.id
JOIN laboratories l ON ls.laboratory_id = l.id
JOIN users u ON ls.instructor_user_id = u.id
ORDER BY sess.session_date DESC, sess.actual_start ASC;

-- Query 14: Daily Completion Summary Rate by Course
-- Purpose: Aggregates practical session execution reliability.
SELECT 
    ls.course_code,
    ls.course_name,
    COUNT(sess.id) AS total_scheduled_sessions,
    COUNT(CASE WHEN sess.session_status = 'Held' THEN 1 END) AS held_sessions,
    COUNT(CASE WHEN sess.session_status = 'Cancelled' THEN 1 END) AS cancelled_sessions,
    ROUND(
        (COUNT(CASE WHEN sess.session_status = 'Held' THEN 1 END)::numeric / NULLIF(COUNT(sess.id), 0)) * 100, 
        1
    ) AS completion_rate_percentage
FROM lab_schedule ls
JOIN lab_sessions sess ON ls.id = sess.lab_schedule_id
GROUP BY ls.course_code, ls.course_name
ORDER BY total_scheduled_sessions DESC;


-- ============================================================================
-- SECTION 06: FACULTY STEWARDSHIP & ADMINISTRATIVE GOVERNANCE
-- ============================================================================

-- Query 15: Active Laboratory Lead Faculty In-Charge
-- Purpose: Maps active administrative stewardship and department oversight.
SELECT 
    fa.id AS stewardship_id,
    l.id AS lab_id,
    l.name AS laboratory_name,
    l.location,
    u.id AS faculty_user_id,
    u.full_name AS lead_faculty_in_charge,
    u.email AS official_email,
    fa.effective_from,
    COALESCE(fa.effective_to::text, 'Present (Indefinite)') AS tenure_window,
    fa.assignment_status,
    d.name AS department_name
FROM faculty_assignments fa
JOIN laboratories l ON fa.laboratory_id = l.id
JOIN users u ON fa.user_id = u.id
JOIN departments d ON l.department_id = d.id
WHERE fa.assignment_status = 'Active'
ORDER BY l.id ASC;

-- Query 16: Historical Laboratory Stewardship Audit
-- Purpose: Full chronological record of previous faculty in-charge appointments.
SELECT 
    l.name AS laboratory_name,
    u.full_name AS appointed_faculty,
    fa.effective_from,
    fa.effective_to,
    fa.assignment_status,
    CASE 
        WHEN fa.assignment_status = 'Completed' THEN 'Tenure Concluded'
        ELSE 'Active Governance'
    END AS tenure_status
FROM faculty_assignments fa
JOIN laboratories l ON fa.laboratory_id = l.id
JOIN users u ON fa.user_id = u.id
ORDER BY l.name, fa.effective_from DESC;


-- ============================================================================
-- SECTION 07: CENTRAL USER DIRECTORY & RBAC SECURITY AUDITS
-- ============================================================================

-- Query 17: User Directory with Partial Unique Index Verification
-- Purpose: Lists authorized users and verifies RBAC roles (Student, Faculty, Technician, Admin).
SELECT 
    u.id AS user_id,
    u.identifier_code,
    u.full_name,
    u.email,
    u.role,
    u.is_active,
    u.last_synced_at,
    u.updated_at
FROM users u
WHERE u.is_active = TRUE
ORDER BY u.role, u.full_name;

-- Query 18: Role Count Distribution
-- Purpose: High-level identity breakdown for access governance.
SELECT 
    u.role,
    COUNT(u.id) AS total_users_count,
    COUNT(CASE WHEN u.is_active = TRUE THEN 1 END) AS active_accounts,
    COUNT(CASE WHEN u.is_active = FALSE THEN 1 END) AS deactivated_accounts
FROM users u
GROUP BY u.role
ORDER BY total_users_count DESC;


-- ============================================================================
-- SECTION 08: IMMUTABLE FORENSIC AUDIT TRAIL & JSONB DIFF INSPECTION
-- ============================================================================

-- Query 19: Recent Forensic Mutations Stream with Parsed JSONB Delta
-- Purpose: Displays chronological before/after state diffs generated by ACID triggers.
SELECT 
    al.id AS audit_id,
    al.created_at AS mutated_at,
    al.table_name,
    al.record_id,
    al.action,
    COALESCE(u.full_name, 'System ACID Trigger') AS executed_by,
    CASE 
        WHEN al.action = 'UPDATE' AND al.table_name = 'equipment' 
            THEN CONCAT('Working Qty: ', al.old_value->>'working_quantity', ' -> ', al.new_value->>'working_quantity')
        WHEN al.action = 'UPDATE' AND al.table_name = 'laboratories' 
            THEN CONCAT('Status: ', al.old_value->>'current_status', ' -> ', al.new_value->>'current_status')
        WHEN al.action = 'UPDATE' AND al.table_name = 'maintenance_tickets' 
            THEN CONCAT('Ticket: ', al.old_value->>'ticket_status', ' -> ', al.new_value->>'ticket_status')
        WHEN al.action = 'INSERT' 
            THEN CONCAT('Inserted record id=', al.record_id)
        WHEN al.action = 'DELETE' 
            THEN CONCAT('Deleted record id=', al.record_id)
        ELSE al.action::text
    END AS mutation_summary,
    al.old_value,
    al.new_value
FROM audit_log al
LEFT JOIN users u ON al.changed_by_user_id = u.id
ORDER BY al.created_at DESC
LIMIT 25;

-- Query 20: Audit Log Activity Volume by Target Table & Action
-- Purpose: Compliance analytics assessing frequency of database modifications.
SELECT 
    al.table_name,
    al.action,
    COUNT(al.id) AS total_mutations_count,
    MIN(al.created_at) AS earliest_mutation,
    MAX(al.created_at) AS latest_mutation
FROM audit_log al
GROUP BY al.table_name, al.action
ORDER BY al.table_name, total_mutations_count DESC;


-- ============================================================================
-- SECTION 09: ADVANCED ANALYTICAL WINDOW FUNCTIONS & FACILITY RANKINGS
-- ============================================================================

-- Query 21: Cumulative Running Downtime per Laboratory (Window Function)
-- Purpose: Measures cumulative maintenance hours over time per facility.
SELECT 
    l.name AS laboratory_name,
    e.name AS hardware_asset,
    mt.id AS ticket_id,
    mt.faulty_quantity,
    mt.downtime_hours,
    mt.created_at,
    SUM(COALESCE(mt.downtime_hours, 0)) OVER (
        PARTITION BY l.id 
        ORDER BY mt.created_at ASC
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_cumulative_downtime_hours
FROM maintenance_tickets mt
JOIN equipment e ON mt.equipment_id = e.id
JOIN laboratories l ON e.laboratory_id = l.id
ORDER BY l.name, mt.created_at ASC;

-- Query 22: Dense Ranking of Laboratories by Operational Health Score
-- Purpose: Benchmarks all facilities and assigns dense rank based on hardware health.
SELECT 
    l.id AS lab_id,
    l.name AS laboratory_name,
    d.code AS department_code,
    COALESCE(SUM(e.working_quantity), 0) AS operational_units,
    COALESCE(SUM(e.total_quantity), 0) AS total_units,
    ROUND(
        COALESCE(SUM(e.working_quantity)::numeric / NULLIF(SUM(e.total_quantity), 0), 1) * 100, 
        2
    ) AS health_percentage,
    DENSE_RANK() OVER (
        ORDER BY COALESCE(SUM(e.working_quantity)::numeric / NULLIF(SUM(e.total_quantity), 0), 1) DESC
    ) AS operational_health_rank
FROM laboratories l
JOIN departments d ON l.department_id = d.id
LEFT JOIN equipment e ON l.id = e.laboratory_id
GROUP BY l.id, l.name, d.code
ORDER BY operational_health_rank ASC;

\echo '========================================================================'
\echo 'ALL SELECT QUERIES COMPLETED SUCCESSFULLY'
\echo '========================================================================'
