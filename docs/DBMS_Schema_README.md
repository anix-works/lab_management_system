# Laboratory Management System (LMS) - Database Schema Detailed Explanation
This document provides a comprehensive, written explanation of every table in the LMS v12 architecture, detailing the purpose of the table itself and a descriptive breakdown of what every single column does.

---

## 1. schools (CDB)
**Table Description:** This table represents the highest level of the organizational hierarchy in the university. It exists within the Central Database (CDB) and acts as the master record for all academic schools (e.g., School of Computer Science, School of Engineering).
**Column Explanations:**
- **`id` (INT):** Primary Key of the table. Serves as a unique, auto-incrementing numerical identifier for every school registered in the university system.
- **`name` (VARCHAR):** Stores the full, official name of the school. Used for display purposes across all connected systems.

## 2. departments
**Table Description:** The departments table maps local academic divisions (like the Department of Computer Science) to their parent schools in the Central Database. This table bridges the gap between the university-wide CDB and the local lab management system.
**Column Explanations:**
- **`id` (INT):** Primary Key of the table, providing a unique numerical identifier for each department.
- **`school_id` (INT):** A Foreign Key that points directly to the `id` column in the `schools` table. Links the department to its parent school, ensuring departments are properly categorized.
- **`name` (VARCHAR):** Stores the full name of the department (e.g., "Department of Software Engineering").
- **`code` (VARCHAR):** A short, easily recognizable abbreviation for the department (e.g., "SWE", "CS"). Often used in schedule codes or reports.
- **`updated_at` (TIMESTAMP):** System column that automatically updates with the current date and time whenever a department's details are changed to track when information was last modified.

## 3. laboratories
**Table Description:** Represents the physical laboratory rooms on campus. Defines the spaces where classes are held and equipment is stored, tracking their capacity and real-time operational status.
**Column Explanations:**
- **`id` (INT):** Primary Key, providing a unique identifier for each physical laboratory room.
- **`department_id` (INT):** Foreign Key pointing to the `departments` table. Designates which academic department owns or manages the laboratory.
- **`name` (VARCHAR):** The common name of the lab (e.g., "Advanced Networking Lab", "Chemistry Lab A").
- **`location` (VARCHAR):** The physical location or room number of the lab. This column is strictly required (NOT NULL) so staff and students can actually find the room.
- **`capacity` (INT):** The maximum number of students or personnel the lab can safely accommodate at one time.
- **`current_status` (ENUM):** Dynamic column indicating what is currently happening in the lab. Uses a state machine to evaluate if the lab is 'Available', has a 'Class_In_Session', or is under 'Maintenance'. Updated automatically by database triggers.
- **`updated_at` (TIMESTAMP):** Automatically records the exact time any detail about the laboratory was last altered.

## 4. equipment
**Table Description:** Acts as the master inventory list. Uses an aggregate model to track physical hardware assets in bulk per laboratory, while closely monitoring how many units are actually working.
**Column Explanations:**
- **`id` (INT):** Primary Key, uniquely identifying a specific batch or type of equipment within a lab.
- **`laboratory_id` (INT):** Foreign Key linking the equipment to a specific room in the `laboratories` table. Tells the system exactly where the hardware is physically located.
- **`name` (VARCHAR):** The general name of the item (e.g., "Dell Optiplex Desktop", "Oscilloscope").
- **`model` (VARCHAR):** The specific model number or manufacturer name of the equipment, useful for reordering or checking warranties.
- **`total_quantity` (INT):** The absolute total number of these units the lab owns, regardless of whether they are broken or working.
- **`working_quantity` (INT):** The number of units currently operational and available. Heavily automated; when a maintenance ticket is opened, triggers automatically deduct from this number. When closed, triggers add repaired units back.
- **`updated_at` (TIMESTAMP):** Tracks the exact time the inventory counts or details were last updated.

## 5. users
**Table Description:** Acts as a local mirror, caching persona records for faculty, students, and technicians directly from the Central Database (CDB). By caching this data locally, the lab system can assign people without constantly querying the central server.
**Column Explanations:**
- **`id` (INT):** Primary Key, serving as the local unique identifier for the user in the Lab Management System.
- **`identifier_code` (VARCHAR):** Represents the university's official ID for the person. Student Roll Number or Employee ID.
- **`full_name` (VARCHAR):** The user's complete legal or display name.
- **`email` (VARCHAR):** The user's university email address. Uses a partial unique index, meaning the email must be unique only among active users, allowing emails to be reused if necessary.
- **`role` (ENUM):** Defines what the user is allowed to do in the system (e.g., 'Student', 'Faculty', 'Technician', 'Admin'). Drives what dashboards they can see.
- **`is_active` (BOOLEAN):** True/false flag used for "soft deletion." When someone leaves, their record is marked false rather than being deleted to preserve historical records.
- **`last_synced_at` (TIMESTAMP):** Records the exact time this user's information was last downloaded/updated from the master CDB.
- **`updated_at` (TIMESTAMP):** Records the last time the local record was modified.

## 6. faculty_assignments
**Table Description:** Tracks the administrative history of laboratories. Associates specific faculty members with specific laboratories to grant them management rights, while maintaining a historical log of who managed the lab in previous semesters.
**Column Explanations:**
- **`id` (INT):** Primary Key, uniquely identifying this specific assignment record.
- **`laboratory_id` (INT):** Foreign Key pointing to the `laboratories` table to identify which lab is being assigned.
- **`user_id` (INT):** Foreign Key pointing to the `users` table, identifying the specific faculty member taking charge of the lab.
- **`effective_from` (DATE):** The start date when the faculty member assumes responsibility for the lab.
- **`effective_to` (DATE):** The end date when the faculty member's responsibility concludes.
- **`assignment_status` (ENUM):** Indicates whether this assignment is currently 'Active', or if it is a 'Completed' historical record.
- **`updated_at` (TIMESTAMP):** Tracks the last time this assignment record was altered.

## 7. lab_schedule
**Table Description:** Serves as the master timetable for the semester. Defines the recurring, weekly time slots when specific classes or practical exams are scheduled to take place inside a laboratory.
**Column Explanations:**
- **`id` (INT):** Primary Key, uniquely identifying a specific scheduled time slot.
- **`laboratory_id` (INT):** Foreign Key pointing to the `laboratories` table, defining where the class will occur.
- **`instructor_user_id` (INT):** Foreign Key pointing to the `users` table, identifying which faculty member is teaching the class.
- **`course_code` (VARCHAR):** The official university code for the subject being taught (e.g., "CSL0311").
- **`course_name` (VARCHAR):** The full title of the course.
- **`day_of_week` (ENUM):** The day of the week this class recursively occurs on.
- **`start_time` (TIME):** The exact time of day the class begins.
- **`end_time` (TIME):** The exact time of day the class concludes.
- **`semester_type` (ENUM):** Indicates whether this schedule applies to the 'Fall', 'Spring', or 'Summer' semester.
- **`updated_at` (TIMESTAMP):** Tracks when the schedule slot was last modified.

## 8. lab_sessions
**Table Description:** While `lab_schedule` defines the plan, this table acts as the actual occurrence log. Tracks whether a specific planned class actually happened on a specific date, or if it was cancelled or moved.
**Column Explanations:**
- **`id` (INT):** Primary Key, uniquely identifying a specific instance of a class.
- **`lab_schedule_id` (INT):** Foreign Key pointing to the `lab_schedule` table, linking this instance back to its recurring master plan.
- **`session_date` (DATE):** The exact calendar date this session took place on.
- **`actual_start` (TIME):** The real-world time the class started.
- **`actual_end` (TIME):** The real-world time the class ended.
- **`session_status` (ENUM):** The outcome of the session (e.g., 'Held', 'Cancelled', 'Rescheduled'). When marked 'Held', triggers immediately update `laboratories.current_status` to 'Class_In_Session'.

## 9. maintenance_tickets
**Table Description:** Tracks the entire repair workflow for broken hardware. Logs when faults are reported, assigns technicians, and forces tracking of actual downtime to calculate Service Level Agreements (SLAs).
**Column Explanations:**
- **`id` (INT):** Primary Key, uniquely identifying the maintenance ticket.
- **`equipment_id` (INT):** Foreign Key pointing to the `equipment` table, identifying exactly which batch of hardware is broken.
- **`reported_by_user_id` (INT):** Foreign Key pointing to `users`, identifying the student or staff member who first noticed the fault.
- **`assigned_to_user_id` (INT):** Foreign Key pointing to `users`, identifying the field technician assigned to fix the issue.
- **`faulty_quantity` (INT):** The number of units that broke. Automated triggers instantly subtract this from the equipment's `working_quantity`.
- **`ticket_status` (ENUM):** The current state of the repair process (e.g., 'Open', 'In Progress', 'Completed').
- **`downtime_hours` (DECIMAL):** The total number of hours the equipment was out-of-service. A technician cannot change the status to 'Completed' without filling out this number.
- **`created_at` (TIMESTAMP):** Exact date and time the ticket was opened.
- **`updated_at` (TIMESTAMP):** Exact date and time the ticket was last modified.

## 10. audit_log
**Table Description:** Acts as the system's immutable security ledger. Operates entirely in the background via automation. Any time a user changes data in operational tables, triggers catch the change and write a receipt here.
**Column Explanations:**
- **`id` (INT):** Primary Key, providing a unique identifier for every single log entry.
- **`table_name` (VARCHAR):** Identifies which table in the database was altered.
- **`record_id` (INT):** Identifies the specific row (by its ID) that was changed inside that table.
- **`action` (ENUM):** Describes what type of database event occurred: 'INSERT', 'UPDATE', or 'DELETE'.
- **`old_value` (JSON):** Complete, structured snapshot of what the data looked like *before* the user changed it.
- **`new_value` (JSON):** Complete, structured snapshot of what the data looked like *after* the user changed it.
- **`changed_by_user_id` (INT):** Foreign Key pointing to `users`, identifying the exact person who made the change. 
- **`created_at` (TIMESTAMP):** Exact, system-generated time the change occurred. These records can never be manually updated or deleted.
