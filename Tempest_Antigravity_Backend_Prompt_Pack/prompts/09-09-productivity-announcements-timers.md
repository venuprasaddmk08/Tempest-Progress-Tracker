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

Phase 09 — Productivity tasks, study timer, announcements, and goals
Execution order: 9 of 12. This phase assumes the same repository and branch are used across the prompt pack.

PHASE REQUIREMENTS — Implement personal to-do items for both students and teachers.
PHASE REQUIREMENTS — Allow users to create, edit, complete, reopen, and delete their own to-do items.
PHASE REQUIREMENTS — Support title, optional description, due date, priority, status, and completion timestamp.
PHASE REQUIREMENTS — Keep personal tasks private unless a later explicit sharing feature is added.
PHASE REQUIREMENTS — Allow students to maintain daily goals and mark them complete.
PHASE REQUIREMENTS — Track incomplete daily goals for notification generation.
PHASE REQUIREMENTS — Implement a study/focus timer session API suitable for the dashboard timer.
PHASE REQUIREMENTS — Support configurable duration, start, pause, resume, reset, and completion actions.
PHASE REQUIREMENTS — Store timer state as session events and timestamps rather than writing every second.
PHASE REQUIREMENTS — Calculate elapsed and remaining time on the server from start/pause timestamps.
PHASE REQUIREMENTS — Make pause and resume idempotent where possible and reject invalid state transitions.
PHASE REQUIREMENTS — Support a 5-minute break and a 10-minute break as pause reasons or linked break intervals.
PHASE REQUIREMENTS — During a break, preserve remaining focus time and resume only when the user explicitly resumes.
PHASE REQUIREMENTS — Do not auto-resume the study timer without an explicit user action.
PHASE REQUIREMENTS — Allow timer preferences such as default duration to be saved per user.
PHASE REQUIREMENTS — Keep timer sessions scoped to the authenticated user.
PHASE REQUIREMENTS — Implement announcements authored by teachers.
PHASE REQUIREMENTS — Allow announcements to target all authorised connected students or one/more specific classes.
PHASE REQUIREMENTS — Ensure class-targeted announcements are visible only to current eligible class members according to the publication policy.
PHASE REQUIREMENTS — Store title, body, author, target scope, publication time, expiry time, and status.
PHASE REQUIREMENTS — Support draft, published, and archived announcement states.
PHASE REQUIREMENTS — Allow teachers to edit or retract announcements they own, with audit history.
PHASE REQUIREMENTS — Allow students and teachers to list announcements visible to them with pagination.
PHASE REQUIREMENTS — Create notifications when an announcement becomes visible to a recipient.
PHASE REQUIREMENTS — Prevent announcement authors from targeting classes they do not own or share with required permission.
PHASE REQUIREMENTS — Implement teacher and student dashboard task summaries as read-only aggregate endpoints.
PHASE REQUIREMENTS — Provide next-seven-day agenda data for teacher dashboard where schedules exist.
PHASE REQUIREMENTS — Provide student agenda data across enrolled classes.
PHASE REQUIREMENTS — Ensure dashboard summaries are derived from canonical records, not separately mutable counters.
PHASE REQUIREMENTS — Add tests for private task ownership, daily goal completion, and due-date boundaries.
PHASE REQUIREMENTS — Add tests for timer transitions, break duration metadata, pause/resume calculations, and reset behaviour.
PHASE REQUIREMENTS — Add tests for class-scoped announcements and visibility after membership changes.
PHASE REQUIREMENTS — Add tests proving a user cannot modify another user's tasks or timer sessions.
PHASE REQUIREMENTS — Document timer time arithmetic and announcement targeting rules.
PHASE REQUIREMENTS — Acceptance: users can manage personal tasks and daily goals securely.
PHASE REQUIREMENTS — Acceptance: timer sessions support configure/start/pause/resume/reset and 5/10-minute break tracking.
PHASE REQUIREMENTS — Acceptance: announcements can target all connected students or selected classes.
PHASE REQUIREMENTS — Acceptance: dashboards can retrieve agenda and task summaries through backend APIs.
PHASE REQUIREMENTS — Do not implement timer visuals, task widgets, or announcement boards in the frontend.

PHASE CHECK: verify this phase against the original Idea.docx requirements and the existing repository before declaring completion.
PHASE CHECK: verify this phase against the original Idea.docx requirements and the existing repository before declaring completion.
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
