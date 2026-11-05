# TEMPEST PROGRESS TRACKER — BACKEND IMPLEMENTATION PROMPT
Project: Digital Attendance and Productivity Tracker for Students.
Product name: Tempest Progress Tracker.
Repository: https://github.com/venuprasaddmk08/Tempest-Progress-Tracker
Work only on backend code, data models, migrations, services, APIs, jobs, tests, and backend documentation.
Do not build, redesign, or modify the frontend in this task.
Treat the supplied login HTML as a product-behaviour reference, not as code to copy into the backend.
After login, the intended frontend is an open book; bookmark-like tabs on the upper-right page switch between app sections.
Keep backend routes and response contracts suitable for those page sections, but do not implement the book UI.
Use the supplied Idea.docx as the primary functional requirements source.
Use the supplied logo and palette as brand context only; backend logic must not depend on visual assets.
Brand palette reference: #0F172A, #1E6091, #BFE9FF, #F4E3C1, #FFFAF2.
Logo direction: navy, teal, and warm gold; preserve the product name exactly.
Read the existing repository before changing anything; preserve useful code, conventions, and working features.
If the repository is empty, choose a maintainable backend stack and explain the choice before implementation.
Preferred empty-repository stack: Python, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL, Pydantic, pytest.
Use SQLite only for lightweight local tests if needed; keep production database compatibility with PostgreSQL.
Keep configuration in environment variables and provide a safe .env.example with placeholders only.
Never hardcode secrets, credentials, tokens, SMTP passwords, or production connection strings.
Use clear modular architecture: routers, schemas, models, services, repositories, dependencies, and background jobs.
Use UTC timestamps in storage; convert to local display time only at API boundaries when explicitly requested.
Use database transactions for multi-record operations and enforce integrity with constraints where possible.
Prefer explicit, validated request/response schemas; do not expose password hashes or private security fields.
Add automated tests for every meaningful business rule and regression-prone edge case.
Keep API behaviour documented with OpenAPI descriptions and a concise backend README.
Before finishing, run formatting, linting if configured, migrations, and the full test suite; report actual results.

Phase 05 — Timetable, scheduling, conflicts, and teacher transfers
Execution order: 5 of 12. This phase assumes the same repository and branch are used across the prompt pack.

PHASE REQUIREMENTS — Implement reusable timetable definitions and dated scheduled class occurrences.
PHASE REQUIREMENTS — Use the supplied eight teaching periods and lunch interval as initial default timetable slots.
PHASE REQUIREMENTS — Period 1: 09:00–09:50; period 2: 09:50–10:40; period 3: 10:40–11:30.
PHASE REQUIREMENTS — Period 4: 11:30–12:20; lunch: 12:20–14:00; period 6: 14:00–14:50.
PHASE REQUIREMENTS — Period 7: 14:50–15:40; period 8: 15:40–16:30.
PHASE REQUIREMENTS — Do not invent periods 9 or 10; the source says a board divided into 10 hours but specifies only eight teaching periods plus lunch.
PHASE REQUIREMENTS — Represent periods with stable identifiers and configurable start/end times.
PHASE REQUIREMENTS — Allow authorised teachers to select one or more available periods for their class.
PHASE REQUIREMENTS — Allow recurring weekly schedules with effective start and end dates.
PHASE REQUIREMENTS — Allow exceptions for holidays, cancelled classes, and one-off rescheduled sessions.
PHASE REQUIREMENTS — Expose timetable views for both teachers and students, filtered by their authorised memberships.
PHASE REQUIREMENTS — Provide a next-seven-days schedule query suitable for the teacher dashboard.
PHASE REQUIREMENTS — Provide a student schedule query across all active class memberships.
PHASE REQUIREMENTS — Detect overlapping sessions for the same teacher before saving a schedule.
PHASE REQUIREMENTS — Detect overlapping sessions for the same class group or subject offering.
PHASE REQUIREMENTS — Detect overlapping sessions for a student enrolled in two affected classes.
PHASE REQUIREMENTS — Detect class-versus-exam conflicts for enrolled students.
PHASE REQUIREMENTS — Return conflict details including date, time range, conflicting event, and affected entity.
PHASE REQUIREMENTS — Use half-open time intervals or another documented convention to handle adjacent periods correctly.
PHASE REQUIREMENTS — Handle timezone and daylight-saving boundaries using institution-configured timezone.
PHASE REQUIREMENTS — Make conflict detection transactional to reduce race conditions between simultaneous schedule edits.
PHASE REQUIREMENTS — Add a database-level or locking strategy for schedule writes where practical.
PHASE REQUIREMENTS — Allow a teacher to request transfer of a scheduled period or class responsibility to another teacher.
PHASE REQUIREMENTS — Create a transfer request with source teacher, target teacher, class, period/session, reason, and expiry.
PHASE REQUIREMENTS — Require target teacher acceptance before ownership or responsibility changes.
PHASE REQUIREMENTS — Notify both teachers about transfer requests and decisions.
PHASE REQUIREMENTS — On acceptance, update the assignment atomically and preserve an audit trail.
PHASE REQUIREMENTS — On rejection or expiry, retain the original assignment.
PHASE REQUIREMENTS — Prevent transfer by a teacher who does not own or manage the relevant schedule.
PHASE REQUIREMENTS — Prevent transfer acceptance by anyone other than the target teacher.
PHASE REQUIREMENTS — Support class sharing and timetable transfer as separate concepts with separate permissions.
PHASE REQUIREMENTS — Provide APIs for weekly timetable, daily timetable, upcoming classes, and conflict preview.
PHASE REQUIREMENTS — Add tests for overlapping teacher sessions, student collisions, exam collisions, and adjacent non-overlapping periods.
PHASE REQUIREMENTS — Add tests for accepted, rejected, expired, and unauthorised transfer requests.
PHASE REQUIREMENTS — Add tests for timetable visibility to students and shared teachers.
PHASE REQUIREMENTS — Document the default timetable slots and the ambiguity about the source's '10-hours' wording.
PHASE REQUIREMENTS — Acceptance: conflicting schedules are rejected with actionable conflict details.
PHASE REQUIREMENTS — Acceptance: a valid timetable can be viewed by the right teachers and enrolled students.
PHASE REQUIREMENTS — Acceptance: a transfer does not apply until the target teacher accepts.
PHASE REQUIREMENTS — Acceptance: historical sessions remain attributable after a teacher transfer.
PHASE REQUIREMENTS — Do not create a frontend timetable board; expose schedule data and conflict APIs only.

PHASE CHECK: verify this phase against the original Idea.docx requirements and the existing repository before declaring completion.
PHASE CHECK: verify this phase against the original Idea.docx requirements and the existing repository before declaring completion.
Implementation discipline:
1. First inspect the repository tree, current branch, git status, existing stack, and current tests.
2. Read relevant existing files before editing; do not overwrite unrelated work or discard user changes.
3. Implement this prompt's scope only; do not silently skip a requirement or invent a frontend task.
4. Keep code typed, readable, modular, and consistent with the repository's established conventions.
5. Validate all identifiers, ownership, role permissions, state transitions, and cross-tenant access.
6. Use parameterized ORM/database operations; never build SQL from untrusted input.
7. Add pagination and sensible filtering to collection endpoints; set safe maximum page sizes.
8. Return consistent error responses with useful validation messages and correct HTTP status codes.
9. Add indexes for frequently filtered foreign keys, dates, statuses, and generated public IDs.
10. Enforce uniqueness and concurrency safety in the database, not only in application code.
11. Avoid destructive schema changes; use forward migrations and document any data migration.
12. Make background jobs idempotent so retries cannot duplicate notifications or state changes.
13. Do not trust client-supplied role, owner ID, attendance totals, computed percentages, or status.
14. Derive permissions and computed values from authenticated identity and persisted records.
15. Include negative tests for unauthorised access, invalid state transitions, duplicates, and boundary dates.
16. Add sample seed data only when useful; never seed real personal information or production credentials.
17. Update the README with setup, environment variables, migration commands, test commands, and API docs URL.
18. Ensure the service can start from a clean checkout using the documented steps.
19. Do not claim a command passed unless you actually ran it and observed a successful result.
20. Keep changes scoped and review `git diff` for accidental secrets, generated files, or unrelated edits.
21. Commit coherent work with a descriptive message after tests pass, unless the repository policy says otherwise.
22. Check that `origin` points to the repository URL supplied in this prompt before pushing.
23. Push to the current intended branch; never force-push, rewrite shared history, or overwrite remote work.
24. If authentication, network access, or branch protection prevents pushing, leave a clean commit and explain the exact blocker.
25. Never print access tokens or ask the user to paste secrets into source files or chat.
26. At completion, list implemented capabilities, changed files, migration status, test results, and unresolved issues.
27. State the exact commit hash and push result when a commit or push succeeds.
28. If a requirement depends on a decision not specified in Idea.docx, choose the safest conventional behaviour and document the assumption.
29. Preserve compatibility with earlier phases; inspect existing models and APIs before adding overlapping implementations.
30. Do not report the phase complete until its acceptance criteria and tests are satisfied.
