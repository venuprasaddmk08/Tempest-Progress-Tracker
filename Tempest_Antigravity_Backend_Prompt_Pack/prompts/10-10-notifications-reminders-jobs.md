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

Phase 10 — Notification centre, reminders, and background processing
Execution order: 10 of 12. This phase assumes the same repository and branch are used across the prompt pack.

PHASE REQUIREMENTS — Implement a persistent notification centre for both students and teachers.
PHASE REQUIREMENTS — Store recipient, category, title, message, created_at, read_at, optional expiry, and related resource reference.
PHASE REQUIREMENTS — Support read/unread filtering, pagination, and mark-one-as-read.
PHASE REQUIREMENTS — Support mark-all-as-read only for the authenticated recipient.
PHASE REQUIREMENTS — Never allow one user to read or modify another user's notifications.
PHASE REQUIREMENTS — Use stable notification categories for attendance, leave, timetable, exam, assignment, announcement, appeal, invitation, and goals.
PHASE REQUIREMENTS — Generate notifications for class invitations and invitation decisions.
PHASE REQUIREMENTS — Generate notifications for leave submission, decisions, review window, and finalisation.
PHASE REQUIREMENTS — Generate notifications for absence notices and attendance appeal decisions.
PHASE REQUIREMENTS — Generate notifications when attendance drops below 80 percent for a subject.
PHASE REQUIREMENTS — Generate reminders for upcoming classes and examinations.
PHASE REQUIREMENTS — Generate reminders for pending assignments and approaching due dates.
PHASE REQUIREMENTS — Generate reminders for uncompleted daily goals.
PHASE REQUIREMENTS — Generate notifications when a teacher publishes an announcement to a user's visible scope.
PHASE REQUIREMENTS — Generate notifications for teacher-to-teacher sharing and timetable transfer requests.
PHASE REQUIREMENTS — Use a transactional outbox pattern or equivalent to avoid losing notifications after business transactions commit.
PHASE REQUIREMENTS — Make notification generation idempotent using stable event keys.
PHASE REQUIREMENTS — Implement background job infrastructure compatible with the selected stack.
PHASE REQUIREMENTS — Use a durable scheduler/worker in production; do not rely on a single process timer.
PHASE REQUIREMENTS — Provide a development mode for running scheduled jobs locally and in tests.
PHASE REQUIREMENTS — Schedule reminders using persisted due timestamps and recipient timezone preferences.
PHASE REQUIREMENTS — Avoid duplicate reminders when jobs retry or multiple workers run concurrently.
PHASE REQUIREMENTS — Handle missed schedules after downtime by applying a documented catch-up policy.
PHASE REQUIREMENTS — Support notification expiry and cleanup without deleting records that must remain in history.
PHASE REQUIREMENTS — Provide unread count endpoint for dashboard bookmark/tab badges.
PHASE REQUIREMENTS — Provide notification inbox endpoint with category and date filters.
PHASE REQUIREMENTS — Provide notification preferences only if the core notification rules remain enforced; users may mute optional reminders, not critical workflow events.
PHASE REQUIREMENTS — Do not allow users to disable security, leave-decision, or critical attendance workflow notifications.
PHASE REQUIREMENTS — Keep email delivery optional and separate from in-app notification persistence.
PHASE REQUIREMENTS — Use a mail provider abstraction and retry transient failures with bounded backoff.
PHASE REQUIREMENTS — Redact personal details and OTPs from notification logs.
PHASE REQUIREMENTS — Add observability for queued, delivered, retried, failed, and dead-lettered jobs.
PHASE REQUIREMENTS — Add a dead-letter or failed-job inspection mechanism that does not expose secrets.
PHASE REQUIREMENTS — Test outbox atomicity, retry behaviour, duplicate suppression, and recipient isolation.
PHASE REQUIREMENTS — Test read/unread state, unread counts, category filters, and expiry behaviour.
PHASE REQUIREMENTS — Test reminder scheduling for timezone and daylight-saving boundaries.
PHASE REQUIREMENTS — Test all required event-to-notification mappings from the specification.
PHASE REQUIREMENTS — Document worker startup, scheduler configuration, retry policy, and local testing.
PHASE REQUIREMENTS — Acceptance: notification centre persists all required categories with read/unread status and timestamps.
PHASE REQUIREMENTS — Acceptance: all listed business events create the correct recipient notifications.
PHASE REQUIREMENTS — Acceptance: retries do not create duplicate notifications.
PHASE REQUIREMENTS — Acceptance: scheduled reminders recover safely after service downtime.
PHASE REQUIREMENTS — Do not create browser push notifications or frontend notification UI in this phase.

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
