# Tempest Progress Tracker — Backend

> Digital Attendance and Productivity Tracker for Students.
> Backend-only. Built with **Python · FastAPI · SQLAlchemy 2 · Alembic · PostgreSQL / SQLite · pytest**.

---

## Stack choice rationale

| Concern | Choice | Reason |
|---|---|---|
| Framework | FastAPI | Async-native, automatic OpenAPI, Pydantic validation, excellent DI |
| ORM | SQLAlchemy 2 (async) | Mature, type-safe, supports PostgreSQL and SQLite |
| Migrations | Alembic | First-class SQLAlchemy integration, forward-only approach |
| Validation | Pydantic v2 | Fast, Python-typed schemas; shared between API and internal layers |
| Auth | python-jose + passlib | Industry-standard JWT + bcrypt; no external auth service dependency |
| Tests | pytest + pytest-asyncio + httpx | Async-first, full ASGI integration testing without a live server |
| DB (prod) | PostgreSQL (asyncpg driver) | Reliable, constraint-enforcing, concurrent-write-safe |
| DB (dev/test) | SQLite (aiosqlite driver) | Zero-setup, runs in CI without additional services |

---

## Folder structure

```
backend/
├── app/
│   ├── main.py                  — FastAPI app factory, middleware, lifespan
│   ├── core/
│   │   ├── config.py            — Env-var settings (pydantic-settings)
│   │   ├── database.py          — Async engine, session factory, Base model
│   │   ├── errors.py            — Unified JSON error envelope + handlers
│   │   └── logging.py           — Structured JSON logging + request_id context
│   ├── dependencies/
│   │   └── db.py                — get_db() FastAPI dependency
│   ├── models/                  — SQLAlchemy ORM models (added per phase)
│   ├── schemas/                 — Pydantic request/response schemas
│   ├── routers/
│   │   └── health.py            — /health/live and /health/ready endpoints
│   ├── services/                — Business logic (stateless service functions)
│   ├── repositories/            — Data-access helpers (where abstraction helps)
│   └── background_jobs/         — Idempotent background tasks (leave expiry etc.)
├── migrations/
│   ├── env.py                   — Alembic async driver (reads DATABASE_URL)
│   ├── script.py.mako           — Migration script template
│   └── versions/                — Generated migration files
├── tests/
│   ├── conftest.py              — Shared fixtures: engine, session, async client
│   └── test_foundation.py       — Phase 01 acceptance tests
├── alembic.ini                  — Alembic config (URL set via env.py, not here)
├── pyproject.toml               — pytest + ruff config
├── requirements.txt             — Python dependencies
└── .env.example                 — Environment variable template (copy to .env)
```

---

## Module → requirement mapping

| Backend module | Functional requirement |
|---|---|
| `auth` (phase 03) | Student/teacher registration, login, OTP forgot-password, JWT |
| `models/user` | Student (S######) and teacher (T######) accounts |
| `models/class_` | Class creation, invitations, student enrolment |
| `models/timetable` | 8 teaching periods + lunch, weekly scheduling |
| `models/attendance` | Per-period attendance records, shortage formula |
| `models/leave` | Leave request workflow (10 h respond → 2 h review → 24 h max) |
| `models/exam` | Exam records, marks, assignment submissions |
| `services/analytics` | Attendance %, shortage calculator, dashboard aggregates |
| `background_jobs/leave_expiry` | Idempotent 24-hour leave lifecycle sweep |
| `routers/notifications` | In-app notifications and reminder delivery |

---

## API conventions

- **Prefix**: `/api/v1`
- **Auth**: Bearer JWT (`Authorization: Bearer <token>`)
- **Pagination**: `?page=1&page_size=20` (max 100)
- **Timestamps**: ISO 8601 UTC in storage; `+05:30` offset on display if requested
- **IDs**: Public student IDs `S######`, teacher IDs `T######`; internal UUIDs never exposed directly
- **Versioning**: Breaking changes get a new prefix (`/api/v2`); `/api/v1` is deprecated with a `Deprecation` response header

**Error envelope:**
```json
{
  "error": {
    "code": "SNAKE_CASE_CODE",
    "message": "Human-readable description.",
    "request_id": "uuid",
    "details": [{"field": "email", "message": "value is not a valid email address"}]
  }
}
```

---

## Setup — development

```bash
# 1. Clone
git clone https://github.com/venuprasaddmk08/Tempest-Progress-Tracker.git
cd Tempest-Progress-Tracker

# 2. Create virtual environment
python3 -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# 3. Install dependencies
pip install -r backend/requirements.txt

# 4. Configure environment
cp backend/.env.example backend/.env
# Edit backend/.env — set SECRET_KEY and any other values

# 5. Apply migrations (or let the dev server auto-create tables)
cd backend
alembic upgrade head

# 6. Start development server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

---

## Setup — production

```bash
# Set environment variables (do NOT use .env in production containers)
export APP_ENV=production
export DATABASE_URL=postgresql+asyncpg://user:password@host:5432/tempest
export SECRET_KEY=<32-byte hex secret>
export CORS_ORIGINS=https://yourdomain.com
# ... other mail / job variables

cd backend
alembic upgrade head
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

---

## Running tests

```bash
cd backend
pytest -v
```

Tests use an isolated SQLite database (`tempest_test.db`) and require no live external services or real credentials.

---

## API documentation

Once the server is running:

- **Swagger UI**: http://localhost:8000/api/v1/docs
- **ReDoc**: http://localhost:8000/api/v1/redoc
- **OpenAPI JSON**: http://localhost:8000/api/v1/openapi.json

### Authentication & Account Endpoints (`/api/v1/auth`)

| Method | Endpoint | Description | Auth Required |
|---|---|---|---|
| `POST` | `/api/v1/auth/register/student` | Register student account, auto-generate `S######` ID | No |
| `POST` | `/api/v1/auth/register/teacher` | Register teacher account, auto-generate `T######` ID | No |
| `POST` | `/api/v1/auth/login` | Login with email or public ID + role check | No |
| `POST` | `/api/v1/auth/refresh` | Rotate opaque refresh token, issue new token pair | No |
| `POST` | `/api/v1/auth/logout` | Revoke active refresh session | Yes (Bearer) |
| `POST` | `/api/v1/auth/forgot-password` | Issue cryptographically secure 6-digit OTP | No |
| `POST` | `/api/v1/auth/verify-otp` | Verify 6-digit OTP, issue single-use reset grant | No |
| `POST` | `/api/v1/auth/reset-password` | Reset password using verified grant, revoke sessions | No |
| `POST` | `/api/v1/auth/change-password` | Change password with current password verification | Yes (Bearer) |
| `GET` | `/api/v1/auth/me` | Fetch active user profile (Student or Teacher) | Yes (Bearer) |
| `PATCH` | `/api/v1/auth/me/student` | Update student profile fields | Student |
| `PATCH` | `/api/v1/auth/me/teacher` | Update teacher profile fields | Teacher |
| `DELETE` | `/api/v1/auth/me` | Permanently delete account and linked profile data | Yes (Bearer) |

### Classes, Rosters & Sharing Endpoints (`/api/v1/classes`)

| Method | Endpoint | Description | Auth Required |
|---|---|---|---|
| `POST` | `/api/v1/classes` | Create a new class group with section & subject | Teacher |
| `GET` | `/api/v1/classes` | List teacher's owned & shared classes | Teacher |
| `PATCH` | `/api/v1/classes/{id}` | Update class metadata (label, section, subject) | Owner/Full Access Teacher |
| `POST` | `/api/v1/classes/{id}/invitations` | Invite student by Public ID (`S######`) or Email | Teacher |
| `GET` | `/api/v1/classes/invitations/me` | List student's pending class invitations | Student |
| `POST` | `/api/v1/classes/invitations/{id}/accept` | Accept invitation & assign next roll number | Student |
| `POST` | `/api/v1/classes/invitations/{id}/decline` | Decline class invitation | Student |
| `GET` | `/api/v1/classes/{id}/roster` | Paginated search of class roster (sorted by roll) | Teacher |
| `DELETE` | `/api/v1/classes/{id}/roster/{student_id}` | Remove student from class (soft remove) | Teacher |
| `POST` | `/api/v1/classes/{id}/leave` | Voluntarily leave class (history preserved) | Student |
| `GET` | `/api/v1/classes/student/my-classes` | List student's enrolled classes & teachers | Student |
| `POST` | `/api/v1/classes/{id}/shares` | Invite another teacher to collaborate | Owner |
| `GET` | `/api/v1/classes/shares/pending` | List pending class share invitations | Teacher |
| `POST` | `/api/v1/classes/shares/{id}/accept` | Accept class share invitation | Teacher |
| `POST` | `/api/v1/classes/shares/{id}/decline` | Decline class share invitation | Teacher |
| `DELETE` | `/api/v1/classes/{id}/shares/{id}` | Revoke shared teacher collaborator access | Owner |

### Timetable & Scheduling Endpoints (`/api/v1/timetable`)

| Method | Endpoint | Description | Auth Required |
|---|---|---|---|
| `GET` | `/api/v1/timetable/defaults` | List standard 8 teaching periods + lunch interval | No |
| `GET` | `/api/v1/timetable/conflicts` | Preview schedule conflicts (teacher, student, class) | Teacher |
| `POST` | `/api/v1/timetable/classes/{id}/slots` | Create recurring weekly slot with conflict checks | Teacher |
| `GET` | `/api/v1/timetable/classes/{id}/slots` | List weekly slots configured for a class | Any User |
| `DELETE` | `/api/v1/timetable/classes/{id}/slots/{id}` | Delete a recurring timetable slot | Teacher |
| `GET` | `/api/v1/timetable/teacher/upcoming` | Dated schedule occurrences for next N days | Teacher |
| `GET` | `/api/v1/timetable/student/upcoming` | Dated schedule occurrences for enrolled classes | Student |
| `POST` | `/api/v1/timetable/classes/{id}/exceptions` | Add holiday/cancellation/rescheduled exception | Teacher |
| `POST` | `/api/v1/timetable/classes/{id}/transfers` | Request timetable/class ownership transfer | Teacher |
| `GET` | `/api/v1/timetable/transfers/pending` | List pending transfer requests received | Teacher |
| `POST` | `/api/v1/timetable/transfers/{id}/accept` | Accept transfer (atomically updates class owner) | Teacher |
| `POST` | `/api/v1/timetable/transfers/{id}/reject` | Reject transfer request | Teacher |

---

## Migration commands

```bash
cd backend

# Create a new migration (after adding/changing models)
alembic revision --autogenerate -m "describe the change"

# Apply all pending migrations
alembic upgrade head

# Roll back one step
alembic downgrade -1

# Show current revision
alembic current
```

---

## Leave workflow — documented interpretation

The source document specifies both a 24-hour expiry and a "10 hours to respond, then 2-hour review" rule. The implemented interpretation:

1. Teacher has **10 hours** to approve or reject after the leave is submitted.
2. If approved, a **2-hour review window** follows during which the decision can be revised.
3. The entire leave lifecycle expires at **24 hours** from submission regardless of state.
4. The background job sweeps every 15 minutes (configurable via `LEAVE_EXPIRY_CRON`).

---

## Entity Relationship Diagram (ERD)

```mermaid
erDiagram
    users ||--o| student_profiles : "has profile"
    users ||--o| teacher_profiles : "has profile"
    users ||--o{ refresh_tokens : "owns"
    users ||--o{ notifications : "receives"
    users ||--o{ leave_audit_entries : "acts as"

    teacher_profiles ||--o{ class_groups : "owns"
    teacher_profiles ||--o{ class_shares : "granted share"
    teacher_profiles ||--o{ invitations : "sent"
    teacher_profiles ||--o{ announcements : "authored"
    teacher_profiles ||--o{ leave_requests : "decides"

    student_profiles ||--o{ class_memberships : "enrolled in"
    student_profiles ||--o{ leave_requests : "submits"
    student_profiles ||--o{ attendance_records : "has attendance"
    student_profiles ||--o{ attendance_appeals : "appeals"
    student_profiles ||--o{ exam_marks : "scored"
    student_profiles ||--o{ assignment_submissions : "submits"
    student_profiles ||--o{ study_sessions : "records"

    class_groups ||--o{ class_memberships : "contains students"
    class_groups ||--o{ class_shares : "shared with teachers"
    class_groups ||--o{ invitations : "pending joins"
    class_groups ||--o{ timetable_slots : "weekly schedule"
    class_groups ||--o{ timetable_transfers : "transfer requests"
    class_groups ||--o{ attendance_sessions : "has periods"
    class_groups ||--o{ leave_requests : "receives leave"
    class_groups ||--o{ exams : "scheduled assessments"
    class_groups ||--o{ assignments : "tasks"
    class_groups ||--o{ announcements : "broadcasts"

    timetable_slots ||--o{ attendance_sessions : "slot instance"

    attendance_sessions ||--o{ attendance_records : "student entries"
    attendance_records ||--o{ attendance_appeals : "contested by"

    leave_requests ||--o{ leave_audit_entries : "audit trail"

    exams ||--o{ exam_marks : "results"
    assignments ||--o{ assignment_submissions : "student submissions"
```

---

## Domain Assumptions and Design Decisions

1. **Account Identity Separation vs Sharing**: A single `users` table holds authentication attributes (`email`, `hashed_password`, `role`, `is_active`, `is_verified`) avoiding duplicated password hashing and token logic. Specialized profiles (`student_profiles` and `teacher_profiles`) maintain role-exclusive attributes and public IDs.
2. **Public Identifier Formats**: Student public IDs are `S` followed by 6 digits (e.g., `S123456`), and teacher public IDs are `T` followed by 6 digits (e.g., `T123456`). Unique database constraints and application-level retry generation guarantee collision-safety.
3. **Class Roll Numbers**: A student has a designated `roll_number` unique per class (`uq_membership_class_roll`). When new students join, their assigned roll number does not alter existing roll assignments.
4. **Calculated Percentages & Exact Marks**: Marks are stored using exact numeric types (`Numeric(6, 2)`). Percentages and attendance shortage figures are dynamically calculated at API query time to prevent stale denormalized data.
5. **Study Timer Persistence**: Study timers are tracked locally on the frontend while active; only completed sessions with start time, end time, and total duration are persisted in `study_sessions` to prevent excessive write traffic.
6. **Audit Trail Retention**: Leave audit records (`leave_audit_entries`) use `ON DELETE SET NULL` on the foreign key to preserve compliance history even if a leave request is removed.

---

## Timetable — documented interpretation

The source document lists 8 teaching periods and a lunch interval. Even though a "board divided into 10 hours" is also mentioned, the prompts preserve only the **explicitly listed** period times. No additional periods are invented.

---

## Attendance Engine & Analytics — documented interpretation

1. **Eligible Conducted Denominator**: Only sessions that actually took place form the attendance denominator. Cancelled occurrences and future periods are excluded.
2. **Leave Policy**: Approved leave (`excused`) is preserved in raw counts and not silently counted as present. The denominator is based on conducted sessions.
3. **Weighted Aggregate Percentage**: Overall attendance percentage is calculated as a weighted aggregate across all subjects (`total_attended / total_conducted * 100`), rather than a simple arithmetic mean of subject percentages.
4. **80% Threshold Warnings**: Any subject falling below 80% triggers an alert returning the shortage of classes required to regain compliance (`ceil(0.80 * conducted) - attended`).
5. **Consecutive Streak**: Streak days represent consecutive calendar class dates with zero unexcused absences, counting backward from the most recent class date.
6. **Absence Notices**: Marking a student absent creates an end-of-day notice expiring at `23:59:59Z`, alongside an in-app notification.
7. **Traceable Appeals & Audited Corrections**: Students can appeal unexcused absences. Upon teacher approval (upheld), attendance is corrected to present via `attendance_correction_audits`, and active notices are deactivated.

---

## Leave Request Workflow & Lifecycle — documented interpretation

1. **Submission & Date Validation**: Students can submit leave requests only for classes in which they hold an active membership. Requests must satisfy `end_date >= start_date` and cannot overlap with any pending, approved, or under-review leave requests.
2. **Authoritative Expiry Timestamps**:
   - **Teacher Response Deadline (10 hours)**: Teacher must decide within 10 hours of submission.
   - **Review Window (2 hours)**: If the 10-hour deadline passes without decision, the status transitions to `auto_rejected_review`. During this 2-hour grace period, the teacher retains the ability to approve the request.
   - **Permanent Auto-Rejection (12 hours)**: Once the review window lapses, the request permanently transitions to `rejected` and can no longer be approved.
   - **Maximum Request Expiry (24 hours)**: Active undecided requests expire after 24 hours.
3. **Cancellation**: Students may cancel their own pending requests prior to the teacher deadline or review finalization.
4. **Teacher Decisions & Mandatory Justifications**: Teachers can approve or reject requests for classes they own or have shared management access to. Any rejection strictly requires a non-empty `decision_reason`.
5. **Teacher Board View**: Cross-class leave board allowing filtering by status (`pending`, `awaiting_review`, `approved`, `rejected`, `all`) and date bounds.
6. **Idempotent Sweep Background Worker**: A dedicated sweep worker reconciles request states according to persisted ISO UTC deadlines and appends immutable audit records.
7. **Post-Leave Attendance Inspection**: Inspects attendance records following approved leaves; flags an alert and dispatches in-app notifications if a student is marked unexcused absent on sessions conducted after their leave ended.

---

## Examinations, Marks & Academic Records — documented interpretation

1. **Custom Exam Names**: Exam titles are free-form strings provided by teachers without hardcoding assessment types (e.g., "Internal Assessment 1", "Midterm Theory Exam", "Semester Final").
2. **Schedule Conflict Detection**: When scheduling or publishing an examination, the engine verifies that enrolled students do not have overlapping exams or recurring timetable class slots during the proposed time window. Conflicts return HTTP 409 with detailed conflict items unless explicitly overridden with `ignore_conflicts=True`.
3. **Draft vs Published Marks**: Marks entered by teachers can be saved as drafts (`is_published=False`). Students cannot view draft marks until the teacher publishes them (`POST /api/v1/exams/{id}/marks/publish`).
4. **Audit History & Mandatory Reason for Correction**: Corrections to published marks strictly require an explicit non-empty `reason`. All mark changes are immutably logged in `exam_mark_audits` capturing the author, previous mark, new mark, and timestamp.
5. **Score Normalisation & Performance Trends**:
   - Assessments with unequal maximum marks are normalized to a percentage scale: `(marks_obtained / max_marks) * 100` rounded to two decimal places.
   - History and improvement trends are computed chronologically per subject, reporting sample count, average percentage, highest and lowest scores, change from previous assessment, and overall improvement delta (`latest_score - earliest_score`).
6. **Assignments & Dual-Action Completion**:
   - Assignments track status: `draft`, `published`, `closed`. Publishing creates pending submission rows for all enrolled students and dispatches in-app notifications.
   - **Personal Task Completion**: Students can toggle personal task completion (`is_completed: bool`) independently of formal submissions.
   - **Formal Submission**: Students submit content/URL attachments, recording submission timestamp and flagging `late_submitted` if received past the due date and time.
   - Closed assignments automatically mark remaining unsubmitted entries as `missed` / `overdue`.
7. **Record Retention Policy**: When a student leaves or is removed from a class group, their historical examination marks and assignment submissions are preserved.

---

## Productivity, Focus Timer, Announcements & Dashboard — documented interpretation

1. **Personal To-Dos & Privacy Scoping**:
   - Both students and teachers can manage personal tasks with title, description, due date, priority (`low`, `medium`, `high`, `urgent`), and status (`pending`, `completed`).
   - Tasks are strictly private to the authenticated `user_id` and cannot be accessed or altered by any other user.
2. **Student Daily Goals**:
   - Students maintain date-stamped daily goals (`goal_date`, `title`, `description`, `is_completed`).
   - Incomplete daily goals are tracked for aggregate dashboard counts and reminder alerts.
   - Teachers cannot create or alter daily goals.
3. **Focus / Study Timer & Timestamp Arithmetic**:
   - **No per-second writes**: The server avoids heavy database write traffic by storing timer events and timestamps (`started_at`, `last_resumed_at`, `paused_at`, `completed_at`, `break_started_at`) and accumulated seconds.
   - **Elapsed & Remaining Calculations**:
     - When running: `elapsed = accumulated_elapsed + (now - last_resumed_at)`.
     - Remaining focus time: `max(0, target_duration_seconds - elapsed)`.
     - When completed: `elapsed = target_duration_seconds`, `remaining = 0`.
   - **5-Minute & 10-Minute Break Tracking**:
     - Pausing supports break types (`short_5min`, `long_10min`).
     - While in a break, remaining focus time is frozen and break elapsed time accumulates: `accumulated_break + (now - break_started_at)`.
     - **No Auto-Resume**: The study timer will never auto-resume when break time elapses; resuming requires an explicit POST to `/api/v1/timer/resume`.
   - **Idempotent State Transitions**:
     - Calling `/pause` on an already paused timer returns current paused state.
     - Calling `/resume` or `/start` on an already running timer returns current running state.
     - Invalid transitions (e.g. attempting to pause a completed timer) are rejected with HTTP 400.
   - **Timer Preferences**: Users can save preferences (`default_duration_minutes`, `short_break_minutes`, `long_break_minutes`, `sound_enabled`), applied when initializing new sessions.
4. **Announcements & Publication Rules**:
   - **Targeting Scopes**: `all_students` (broadcast to all enrolled students across school/app) or `class_specific` (one or more classes specified via `class_group_ids`).
   - **Teacher Class Access Enforcement**: Teachers can only target classes they own or have shared co-teaching access to; unauthorized targets are rejected with HTTP 403.
   - **Draft, Published, and Archived States**:
     - Drafts are invisible to students.
     - Publishing (`POST /api/v1/announcements/{id}/publish`) sets `published_at` and creates in-app notifications for all eligible students.
     - **Dynamic Membership Visibility**: A student only sees class-specific announcements for classes where they currently hold an `active` membership. If a student leaves or is removed from a class, access to that class's announcements is immediately revoked on subsequent queries.
   - **Retraction & Audited Changes**:
     - Teachers can retract announcements they authored (`POST /api/v1/announcements/{id}/retract`).
     - A non-empty retraction `reason` is strictly required. Retraction transitions the announcement to `archived` and creates an immutable entry in `announcement_audit_entries`.
     - Retracted announcements are excluded from normal list views unless `include_archived=true` is requested.
5. **Dashboard Aggregate Summaries & 7-Day Agendas**:
   - **Canonical Derivation**: Dashboard summaries (`/api/v1/dashboard/summary`) and agendas (`/api/v1/dashboard/agenda`) are calculated directly from canonical relational records (`todo_items`, `daily_goals`, `assignments`, `assignment_submissions`, `class_groups`, `timetable_slots`, `exams`), ensuring zero drift from separately mutable counters.
   - **Student Dashboard Metrics**: Pending/completed to-dos, incomplete/completed daily goals for today, pending assignments awaiting submission, and upcoming exams.
   - **Teacher Dashboard Metrics**: Pending/completed to-dos, number of owned/managed classes, assignments pending grading, and upcoming scheduled exams.
   - **Next-7-Day Agenda**:
     - Generates a chronological schedule spanning `[today, today + 6 days]`.
     - Maps weekly recurring `timetable_slots` to the corresponding calendar days.
     - Integrates published examinations and assignment due dates falling within the 7-day window.




---

## Phase 10 — Notification Centre, Outbox, and Background Processing

### Overview
Phase 10 adds a fully persistent in-app notification system with a transactional outbox pattern for reliability, per-user notification preferences, and background job endpoints for outbox processing and reminder scheduling.

### Models Added (`app/models/communication.py`)
| Model | Table | Purpose |
|---|---|---|
| `Notification` (extended) | `notifications` | In-app inbox with `event_key` dedup, `read_at`, `expires_at` |
| `OutboxMessage` | `notification_outbox` | Transactional outbox for reliable delivery |
| `NotificationPreference` | `notification_preferences` | Per-user mutable reminder toggles |

### Idempotency via `event_key`
Every notification carries a **stable, deterministic `event_key`** (e.g. `"reminder:exam:uuid:student:uuid"`). The `notification_outbox` table has a `UNIQUE` constraint on `event_key`, and `notifications` has a composite unique constraint on `(recipient_id, event_key)`. All INSERT paths use **savepoints** (`BEGIN NESTED`) rather than full rollbacks so a duplicate-key collision on one event never discards unrelated session state.

### Outbox Pattern
1. Business events enqueue an `OutboxMessage` row (`status=queued`).
2. The outbox sweep (`run_outbox_sweep`) processes eligible rows and creates `Notification` rows idempotently, then marks outbox entries `delivered`.
3. Failed deliveries are retried up to `max_retries` (default 3); beyond that the row becomes `dead_letter`.
4. After downtime, running the sweep processes all overdue entries (`scheduled_for <= now`).

### Notification Preference Rules
| Category | User-mutable? |
|---|---|
| `leave`, `attendance`, `invitation`, `appeal`, `system` | **NO** — always delivered |
| `reminder` (classes, exams, assignments, goals) | YES — controlled by `NotificationPreference` booleans |

### API Endpoints
| Method | Path | Description |
|---|---|---|
| `GET` | `/api/v1/notifications` | List inbox (filterable by `is_read`, `category`, pagination) |
| `GET` | `/api/v1/notifications/unread-count` | Count of unread |
| `POST` | `/api/v1/notifications/{id}/read` | Mark one as read |
| `POST` | `/api/v1/notifications/read-all` | Mark all as read |
| `GET` | `/api/v1/notifications/preferences` | Get user preferences |
| `PUT` | `/api/v1/notifications/preferences` | Update user preferences |
| `GET` | `/api/v1/notifications/outbox` | Inspect outbox (teacher/admin) |
| `POST` | `/api/v1/jobs/notifications/process` | Trigger outbox sweep |
| `POST` | `/api/v1/jobs/notifications/reminders` | Trigger reminder scheduling |

### Background Jobs
```bash
# In production, run these on a schedule (e.g. cron, APScheduler)
# Outbox sweep — deliver queued notifications
POST /api/v1/jobs/notifications/process

# Reminder scheduler — enqueue upcoming event reminders
POST /api/v1/jobs/notifications/reminders
```

### Reminder Windows
| Event Type | Window | Preference Flag |
|---|---|---|
| Exams | Next 48 h (from today) | `remind_exams` |
| Assignments | Today → next 24 h | `remind_assignments` |
| Incomplete daily goals | Today | `remind_goals` |

### Test Coverage (Phase 10)
5 acceptance tests in `backend/tests/test_notifications.py`:
1. `test_notification_inbox_and_read_state` — list, unread count, mark read, recipient isolation
2. `test_notification_category_filters_and_pagination` — category filter, limit/offset pagination
3. `test_outbox_idempotency_and_deduplication` — double-sweep, verify no duplicate notifications
4. `test_notification_preferences_protect_critical_events` — muting reminders preserves critical events
5. `test_reminder_scheduling_for_upcoming_events` — scheduler enqueues ≥ 2 reminders, idempotent on re-run
