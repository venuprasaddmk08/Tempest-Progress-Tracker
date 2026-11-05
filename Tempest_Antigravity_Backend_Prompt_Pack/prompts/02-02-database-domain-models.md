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

Phase 02 — Database schema and domain models
Execution order: 2 of 12. This phase assumes the same repository and branch are used across the prompt pack.

PHASE REQUIREMENTS — Translate Idea.docx into a relational domain model before writing migrations.
PHASE REQUIREMENTS — Model separate Student and Teacher account records as requested, while sharing safe common account fields where appropriate.
PHASE REQUIREMENTS — Use separate student and teacher tables if that best preserves the requested separation; document the final choice.
PHASE REQUIREMENTS — Create an account identity model or shared authentication abstraction without duplicating password-handling logic.
PHASE REQUIREMENTS — Generate student public IDs in the S plus six-digit format, such as S123456.
PHASE REQUIREMENTS — Generate teacher public IDs in the T plus six-digit format, such as T123456.
PHASE REQUIREMENTS — Guarantee public ID uniqueness with database unique constraints and collision-safe retry logic.
PHASE REQUIREMENTS — Do not assume random generation alone guarantees uniqueness.
PHASE REQUIREMENTS — Model class groups, class memberships, subject offerings, teacher ownership, and shared-teacher access.
PHASE REQUIREMENTS — Model invitations separately from accepted class memberships.
PHASE REQUIREMENTS — Model class roll numbers and preserve existing roll numbers when new students join.
PHASE REQUIREMENTS — Model timetable slots and scheduled class sessions independently from reusable class groups.
PHASE REQUIREMENTS — Model attendance sessions and per-student attendance records with clear uniqueness rules.
PHASE REQUIREMENTS — Model leave requests, decisions, expiry timestamps, and audit history.
PHASE REQUIREMENTS — Model attendance appeals linked to the exact attendance record being disputed.
PHASE REQUIREMENTS — Model exams, exam schedules, subject marks, and assessment names supplied by teachers.
PHASE REQUIREMENTS — Model assignments, student task status, due dates, and completion timestamps.
PHASE REQUIREMENTS — Model announcements with teacher ownership and optional class targeting.
PHASE REQUIREMENTS — Model notifications with category, read state, recipient, creation time, and optional action reference.
PHASE REQUIREMENTS — Model study timer sessions or focus sessions only if persistence/history is needed; do not store ticking seconds as repeated writes.
PHASE REQUIREMENTS — Model teacher-to-teacher class sharing and timetable transfer requests.
PHASE REQUIREMENTS — Model exam/class timetable conflict references where useful for explainable warnings.
PHASE REQUIREMENTS — Use explicit enum values for roles, statuses, attendance states, and notification categories.
PHASE REQUIREMENTS — Add created_at and updated_at to mutable business entities and decided_at to workflow decisions.
PHASE REQUIREMENTS — Add foreign keys with intentional on-delete behaviour for each relationship.
PHASE REQUIREMENTS — Plan account deletion and retention rules so dependent records are removed or anonymised consistently with the requirement.
PHASE REQUIREMENTS — Use database cascades only where safe; preserve audit records where required by the domain.
PHASE REQUIREMENTS — Add indexes for public IDs, email lookup, membership lookups, dates, statuses, and notification inbox queries.
PHASE REQUIREMENTS — Use decimal or integer-safe representation for marks and percentages; avoid floating-point storage for exact marks.
PHASE REQUIREMENTS — Represent percentages as derived values from counts unless a historical snapshot is specifically required.
PHASE REQUIREMENTS — Use database constraints to prevent duplicate membership, duplicate attendance for a session, and duplicate roll numbers within a class.
PHASE REQUIREMENTS — Write Alembic migrations for all new tables, constraints, and indexes.
PHASE REQUIREMENTS — Create an entity relationship diagram in Mermaid in backend documentation.
PHASE REQUIREMENTS — Create model-level tests for unique IDs, foreign keys, enum values, and delete behaviour.
PHASE REQUIREMENTS — Test migration up and down where reversible; document irreversible data changes.
PHASE REQUIREMENTS — Use realistic test factories with clearly fake names and addresses.
PHASE REQUIREMENTS — Do not store unnecessary sensitive student data; collect only fields required by the application.
PHASE REQUIREMENTS — Document assumptions for institution, academic term, timezone, and class identity.
PHASE REQUIREMENTS — Acceptance: all core entities can be created and related through valid foreign keys.
PHASE REQUIREMENTS — Acceptance: duplicate IDs, duplicate membership, duplicate attendance, and duplicate roll numbers are rejected.
PHASE REQUIREMENTS — Acceptance: deletion rules are tested and do not leave orphaned records.
PHASE REQUIREMENTS — Acceptance: a fresh database can be created entirely from migrations.
PHASE REQUIREMENTS — Review schema naming and consistency before continuing.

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
