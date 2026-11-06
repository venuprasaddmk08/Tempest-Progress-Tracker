# Tempest Progress Tracker — Backend

> Digital Attendance and Productivity Tracker for Students.
> Backend-only. Built with **Python · FastAPI · SQLAlchemy 2 · Alembic · PostgreSQL / SQLite · pytest**.

---

## 1. System Architecture & Tech Stack Rationale

| Concern | Choice | Architectural Rationale |
|---|---|---|
| **Framework** | FastAPI 0.115+ | High-throughput asynchronous ASGI web framework with native Pydantic v2 validation, dependency injection, and automatic OpenAPI documentation. |
| **ORM** | SQLAlchemy 2.0 (Async) | Strict 2.0-style queries (`select`, `update`), async engine, typed mapped columns, support for both PostgreSQL and SQLite. |
| **Migrations** | Alembic 1.13+ | Forward and reversible migration paths with transactional DDL and async migration runners. |
| **Data Validation** | Pydantic v2 | High-performance request/response schemas; strict input filtering, email validation, and security sanitization. |
| **Authentication** | Argon2id + JWT + Secure Opaque Tokens | Argon2id for password hashing, short-lived JWT access tokens (15m), and SHA-256 hashed cryptographically secure opaque refresh tokens (7d). |
| **Database (Prod)** | PostgreSQL 16+ (asyncpg) | Full ACID compliance, foreign key cascade constraints, row-level concurrency, and native UUID indexing. |
| **Database (Local/CI)** | SQLite (aiosqlite) | In-memory and file-based zero-configuration database enabling isolated, fast automated testing without external daemon dependencies. |
| **Testing** | pytest + pytest-asyncio + httpx | Async test runner with function-scoped in-memory database isolation and full ASGI transport execution. |

---

## 2. Directory Structure

```
backend/
├── app/
│   ├── main.py                  — Application factory, lifespan, security headers & middleware
│   ├── core/
│   │   ├── config.py            — Pydantic Settings with fail-fast production validation
│   │   ├── database.py          — Async engine, async_sessionmaker, Base model with soft deletes
│   │   ├── errors.py            — Unified JSON error envelope ({error: {code, message, request_id, details}})
│   │   ├── logging.py           — Structured JSON logger with contextual X-Request-ID
│   │   └── security.py          — Argon2id hashing, JWT encoding/decoding, secure OTP & token generation
│   ├── dependencies/
│   │   ├── auth.py              — get_current_user, require_teacher, require_student, require_admin
│   │   └── db.py                — get_db per-request async session dependency
│   ├── models/                  — 21 SQLAlchemy declarative models across academic & domain domains
│   ├── schemas/                 — Pydantic request/response schemas preventing secret exposure
│   ├── routers/                 — 16 API routers mounted under /api/v1
│   ├── services/                — Domain services implementing transaction boundaries & business logic
│   ├── background_jobs/         — Durable, idempotent workers (leave expiry, outbox, reminder scheduler)
│   └── scripts/                 — Administrative bootstrap utilities (create_initial_user)
├── migrations/                  — Alembic async runner and 10 progressive migration scripts
├── tests/                       — 97 unit, integration, model, and end-to-end acceptance tests
├── Dockerfile                   — Multi-stage lean production container
├── requirements.txt             — Constrained Python dependencies
├── pyproject.toml               — Pytest configuration and Ruff linter rules
└── .env.example                 — Exhaustive environment configuration template
```

---

## 3. Entity-Relationship Model (Mermaid ERD)

```mermaid
erDiagram
    User ||--o| StudentProfile : "has profile"
    User ||--o| TeacherProfile : "has profile"
    User ||--o{ RefreshToken : "owns"
    User ||--o{ Notification : "receives"
    User ||--o{ OutboxMessage : "targets"
    User ||--o| NotificationPreference : "configures"
    User ||--o{ TodoItem : "maintains"

    TeacherProfile ||--o{ ClassGroup : "owns"
    TeacherProfile ||--o{ ClassShare : "shares access"
    TeacherProfile ||--o{ Announcement : "authors"

    ClassGroup ||--o{ ClassMembership : "enrolls"
    ClassGroup ||--o{ Invitation : "issues"
    ClassGroup ||--o{ TimetableSlot : "schedules"
    ClassGroup ||--o{ AttendanceSession : "conducts"
    ClassGroup ||--o{ LeaveRequest : "receives"
    ClassGroup ||--o{ Exam : "schedules"
    ClassGroup ||--o{ Assignment : "assigns"

    StudentProfile ||--o{ ClassMembership : "participates"
    StudentProfile ||--o{ AttendanceRecord : "recorded in"
    StudentProfile ||--o{ LeaveRequest : "submits"
    StudentProfile ||--o{ AttendanceAppeal : "appeals"
    StudentProfile ||--o{ ExamMark : "receives"
    StudentProfile ||--o{ AssignmentSubmission : "submits"
    StudentProfile ||--o{ DailyGoal : "commits to"
    StudentProfile ||--o{ StudySession : "logs"

    TimetableSlot ||--o{ AttendanceSession : "generates"
    AttendanceSession ||--o{ AttendanceRecord : "contains"
    AttendanceRecord ||--o{ AttendanceCorrectionAudit : "tracks audits"
    AttendanceRecord ||--o{ AttendanceAppeal : "triggers"

    LeaveRequest ||--o{ LeaveAuditEntry : "logs lifecycle"
    Exam ||--o{ ExamMark : "grades"
    ExamMark ||--o{ ExamMarkAuditEntry : "tracks corrections"
    Assignment ||--o{ AssignmentSubmission : "receives"
    Announcement ||--o{ AnnouncementAuditEntry : "tracks retractions"
```

---

## 4. Quick Start & Setup

### Local Python Virtual Environment

```bash
# 1. Clone repository
git clone https://github.com/venuprasaddmk08/Tempest-Progress-Tracker.git
cd Tempest-Progress-Tracker

# 2. Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 3. Install constrained dependencies
pip install -r backend/requirements.txt

# 4. Configure environment
cp backend/.env.example backend/.env
# Update backend/.env with a valid SECRET_KEY:
# python -c "import secrets; print(secrets.token_hex(32))"

# 5. Run database migrations
cd backend
alembic upgrade head

# 6. Bootstrap the initial teacher account safely
python -m app.scripts.create_initial_user \
  --email prof.lovelace@university.example.com \
  --name "Prof. Ada Lovelace" \
  --department "Computer Science"

# 7. Start the FastAPI development server
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Interactive API documentation will be available at:
- Swagger UI: `http://localhost:8000/api/v1/docs`
- ReDoc: `http://localhost:8000/api/v1/redoc`
- OpenAPI JSON: `http://localhost:8000/api/v1/openapi.json`

---

## 5. Docker & Containerized Startup

A reproducible multi-stage Dockerfile and Docker Compose environment with PostgreSQL 16 are included:

```bash
# 1. Configure environment
cp backend/.env.example backend/.env

# 2. Build and start PostgreSQL + FastAPI Backend
docker compose up --build -d

# 3. Inspect health checks
docker compose ps
curl http://localhost:8000/api/v1/health/live
curl http://localhost:8000/api/v1/health/ready
```

---

## 6. Security Architecture & Defensive Controls

### Authentication & Token Flow
- **Argon2id**: Memory-hard password hashing with salt and collision resistance.
- **Short-Lived Access Tokens**: Signed JWTs with 15-minute expiration carrying user ID, role, and public ID.
- **Opaque Refresh Tokens**: Cryptographically secure 256-bit random tokens stored as SHA-256 digests. Rotated upon every refresh call; old tokens are revoked immediately.
- **Password Recovery & OTP**: 6-digit numeric OTPs generated via `secrets` module, hashed with SHA-256 before database insertion, valid for exactly 10 minutes with single-use replay protection.
- **Account Deletion**: Verified deletion endpoint (`DELETE /api/v1/auth/me`) requiring explicit password confirmation and a confirmation challenge. All refresh tokens, profiles, and associated records are deleted or anonymized according to cascade definitions.

### Defensive HTTP Headers
Configured via `SecurityHeadersMiddleware`:
- `X-Content-Type-Options: nosniff` — Prevents MIME-type sniffing.
- `X-Frame-Options: DENY` — Defends against clickjacking.
- `Referrer-Policy: strict-origin-when-cross-origin` — Protects referer leakage.
- `Permissions-Policy: geolocation=(), microphone=(), camera=()` — Restricts browser capability access.
- `Strict-Transport-Security: max-age=63072000; includeSubDomains; preload` — Enforced automatically when `APP_ENV=production`.

### Rate Limiting
In-memory progressive sliding-window limiter on sensitive endpoints:
- Registration: 10 attempts per minute per IP.
- Login: 10 attempts per minute per IP.
- Password Recovery / OTP dispatch: 5 attempts per 5 minutes per target email.
- OTP Verification: 5 attempts per 5 minutes per target email.

### Error Envelope & Observability
Every error response returns a structured contract containing a unique request UUID:
```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "One or more fields failed validation.",
    "request_id": "c1f72a4e-1b8e-4a6c-9419-48c2b7f798e0",
    "details": [
      {
        "field": "end_time",
        "message": "end_time must be later than start_time."
      }
    ]
  }
}
```

---

## 7. Business Logic & Domain Invariants

### Attendance Engine
- **Conducted Classes Denominator**: Attendance is calculated over all conducted classroom sessions for which attendance records have been registered (`conducted_classes = present + absent + late + excused`).
- **Weighted Aggregation**: Present marks receive full weight (1.0), late marks receive fractional weight (0.5), while absent marks receive zero weight (0.0). Excused absences are accounted according to academic policy.
- **80% Attendance Threshold Warning**: When a student's percentage drops below 80.0%, `has_warning` is raised with the count of consecutive classes the student must attend without absence to restore compliance.
- **Shortage Calculator**: Computes exact deficit classes required to reach target percentages (e.g., 75%, 80%, 85%).
- **Attendance Streak**: Number of consecutive sessions marked present up to the current date.

### Leave Request Lifecycle
- **10-Hour / 2-Hour Review Policy**:
  - Teachers have an initial 10-hour window following request submission to review.
  - If a teacher responds with clarification or partial approval, a 2-hour student response window opens.
  - Overall hard maximum decision deadline is 24 hours from submission. Requests exceeding the maximum window without decision automatically expire and reject to prevent indefinite limbo.
- **Durable Lifecycle Sweep**: `run_leave_lifecycle_sweep` background job scans overdue pending leaves, updates them to `expired`, appends an immutable audit log entry, and emits idempotent notifications.
- **Post-Leave Attendance Check**: Validates whether a student was marked present during dates for which an approved leave was on file, generating alerts if discrepancies exist.

### Timetable & Scheduling
- **Default Periods**: Standard 8 academic periods (45-50 min each) plus lunch interval.
- **Overlap & Conflict Validation**: Database-level and service-level checks reject:
  - Overlapping timetable slots in the same class group.
  - Overlapping timetable slots for the same teacher across different classes.
  - Overlapping exam schedules conflicting with scheduled teaching periods.
- **Teacher Transfers**: Class timetable slots can be transferred to another teacher; requiring explicit target-teacher acceptance before ownership and marking authority shift.

### Examinations & Marks Grading
- **Custom Exam Names**: Supports teacher-specified assessment names (`Unit Test 1`, `Midterm Examination`, `Lab Evaluation 2`).
- **Draft vs. Published Visibility**: Entered marks remain draft until explicitly published by the teacher (`POST /api/v1/exams/{id}/marks/publish`). Draft marks are strictly invisible to students.
- **Mandatory Reason on Correction**: Any modification to a published mark strictly requires an explanatory reason and appends to `exam_mark_audits`.
- **Subject-Wise Analytics**: Assessment marks with differing max scales (e.g., 25 marks vs 100 marks) are normalized to percentage scales to render meaningful performance progression trends over time.

### Focus / Study Timer & Productivity
- **Zero Write Amplification**: Focus sessions avoid continuous per-second database writes. Client maintains active clock ticking; server stores immutable timestamps (`started_at`, `paused_at`, `last_resumed_at`, `completed_at`) and calculates accumulated elapsed seconds dynamically.
- **Break Rules**: Supports 5-minute and 10-minute breaks. Break time freezes remaining study duration. Timer never auto-resumes from break without explicit user action.
- **Personal Todos & Daily Goals**: Strictly scoped to the authenticated owner. Daily goals track daily completion percentages and trigger reminders.

### Notification Centre & Outbox Pattern
- **Transactional Outbox (`notification_outbox`)**: All business notifications first commit to an outbox table with status `queued`.
- **Stable Idempotent `event_key`**: Deduplication strings (e.g. `reminder:exam:{id}:student:{id}`) prevent duplicate in-app alerts on job retries or concurrent worker execution.
- **Nested Transactions (Savepoints)**: Outbox insertion uses `async with db.begin_nested()` to isolate potential uniqueness collisions from outer session rollbacks.
- **Critical Event Protection**: Optional notification preferences (`remind_exams`, `remind_assignments`, `remind_goals`, `remind_classes`) allow muting reminders, but critical workflow events (leave decisions, security alerts, attendance warnings) are non-mutable.
- **Retry & Dead-Letter**: Maximum 3 delivery retries; failing messages are routed to `dead_letter` for operator inspection.

### Phase 11 — Analytics, Shortage Calculator & Role-Specific Dashboards
- **Attendance Shortage & Scenario Calculator** (`POST /api/v1/analytics/attendance/calculator` and `/api/v1/attendance/calculator`):
  - **Projected Attendance Percentage**: `(P + A) / (C + F) * 100`, where $P$ is current attended, $A$ is planned future attended, $C$ is current conducted, and $F$ is planned future classes.
  - **Constraint Validation**: Enforces $0 \le A \le F$ and $P \le C$.
  - **Minimum Consecutive Classes to Reach 80%**:
    $$\frac{P + x}{C + x} \ge 0.80 \iff 5(P + x) \ge 4(C + x) \iff x \ge 4C - 5P$$
    If $C = 0$ or $4C - 5P \le 0$, minimum consecutive needed is $0$ (already compliant).
    Otherwise, minimum consecutive classes is $\max(0, 4C - 5P)$.
  - **Feasibility Under Scenario Limit**: Flags `is_achievable_within_future_limit = (x <= F)`. If $x > F$, mathematically impossible to reach 80% within the specified future class count.
  - **Explainability**: Full calculation assumptions and inputs are echoed in the response contract.
- **Student Dashboard** (`GET /api/v1/dashboard/student`):
  - Current date context and explicit `no-class-membership` state (`has_class_membership: False`, `membership_status: "no_classes"`).
  - Consolidated overall and subject-wise attendance percentages, raw counts, and persistent below-80% warnings.
  - Attendance streak, monthly calendar activity summary, next-7-days agenda, upcoming exams, pending assignments, announcements, unread notifications count, and daily goal completion.
- **Teacher Dashboard** (`GET /api/v1/dashboard/teacher`):
  - Next-7-days agenda, pending leave requests count, assignments pending grading, and pending todos.
  - Class-by-class performance cards including class attendance averages, lists of students below 80% threshold (with public ID, name, roll number, and shortage), and recent attendance trends.
- **Class Performance Analytics** (`GET /api/v1/analytics/classes/{class_id}`):
  - Accessible only to authorized teachers (class owner or co-teacher with accepted share).
  - Optional `start_date` and `end_date` filters on session dates.
  - Aggregated attendance metrics, below-threshold student roster, and chronological trend series.
- **Individual Student Overview** (`GET /api/v1/analytics/students/{student_id}`):
  - Restricted to teachers who actively teach the student in at least one owned or shared class.
  - Aggregates enrolled classes, attendance breakdown, warnings, streak, full exam marks history, and assignment submission statistics.

---

## 8. Background Jobs & Operational Runbook

All background workers are designed to be safe after system downtime, catching up on overdue items idempotently:

```bash
# 1. Leave expiry sweep (run every 15 minutes)
POST /api/v1/leaves/jobs/sweep-expiry

# 2. Outbox sweep — deliver queued notifications (run every 1-5 minutes)
POST /api/v1/jobs/notifications/process

# 3. Reminder scheduler — schedule upcoming event reminders (run hourly)
POST /api/v1/jobs/notifications/reminders
```

### Inspecting Dead Letters & Outbox Health
Teachers and administrators can inspect the transactional outbox:
```bash
GET /api/v1/notifications/outbox?status=dead_letter
GET /api/v1/notifications/outbox?status=failed
```

---

## 9. PostgreSQL Production Operations & Backup

### Backup
```bash
# Logical SQL dump with compression
pg_dump -U tempest -h localhost -d tempest -F c -b -v -f "tempest_backup_$(date +%Y%m%d_%H%M%S).dump"
```

### Restore
```bash
# Restore to fresh database
pg_restore -U tempest -h localhost -d tempest -v -c "tempest_backup_YYYYMMDD_HHMMSS.dump"

# Run forward migrations to verify schema parity
alembic upgrade head
```

---

## 10. Automated Test Suite & CI

The test suite contains **103 automated tests** covering unit behavior, database constraints, business rules, and end-to-end integration flows.

```bash
# Run full test suite with verbose output
PYTHONPATH=backend APP_ENV=test DATABASE_URL="sqlite+aiosqlite:///:memory:" SECRET_KEY="test-secret-key-not-for-production-use" .venv/bin/pytest backend/tests/ -v

# Run only E2E workflow acceptance tests
PYTHONPATH=backend APP_ENV=test DATABASE_URL="sqlite+aiosqlite:///:memory:" SECRET_KEY="test-secret-key-not-for-production-use" .venv/bin/pytest backend/tests/test_e2e.py -v
```

GitHub Actions CI is configured in [`.github/workflows/ci.yml`](file:///mnt/venu/Micro%20Projects/Venture%20Iddeation%20and%20Enterprenureship/MAIN/Tempest-Progress-Tracker/.github/workflows/ci.yml) to run on Python 3.11 and 3.12, performing dependency checks, Ruff linting, forward and backward Alembic migration smoke tests, and the complete 97-test suite.
