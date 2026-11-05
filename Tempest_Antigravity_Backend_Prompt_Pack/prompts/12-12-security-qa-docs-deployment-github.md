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

Phase 12 — Security review, end-to-end QA, documentation, and GitHub delivery
Execution order: 12 of 12. This phase assumes the same repository and branch are used across the prompt pack.

PHASE REQUIREMENTS — Perform a complete backend security and quality review across all prior phases.
PHASE REQUIREMENTS — Review authentication, authorisation, role separation, class sharing, and account deletion.
PHASE REQUIREMENTS — Check every route for object-level authorisation and insecure direct object reference risks.
PHASE REQUIREMENTS — Check password hashing, token storage, token expiry, refresh rotation, OTP expiry, and replay protection.
PHASE REQUIREMENTS — Check rate limits on authentication, invitation, appeal, leave, and other abuse-prone endpoints.
PHASE REQUIREMENTS — Check input validation, output filtering, SQL injection protection, and unsafe file metadata handling.
PHASE REQUIREMENTS — Check CORS, security headers, debug mode, error messages, and production configuration.
PHASE REQUIREMENTS — Check logs for passwords, tokens, OTPs, sensitive student data, and connection strings.
PHASE REQUIREMENTS — Review all database migrations from an empty database and from the prior migration state.
PHASE REQUIREMENTS — Verify account deletion cascades/anonymisation against every account-linked table.
PHASE REQUIREMENTS — Verify all background jobs are durable, idempotent, observable, and safe after downtime.
PHASE REQUIREMENTS — Verify notification outbox processing and retry/dead-letter behaviour.
PHASE REQUIREMENTS — Verify leave workflow timing: 10-hour response, two-hour review, and 24-hour maximum interpretation.
PHASE REQUIREMENTS — Verify attendance calculations, 80 percent warnings, streaks, calendars, and shortage calculator.
PHASE REQUIREMENTS — Verify timetable defaults, overlap rules, exam conflicts, and teacher transfer acceptance.
PHASE REQUIREMENTS — Verify class invitations, roll number ordering, class sharing, and permission revocation.
PHASE REQUIREMENTS — Verify published/unpublished marks and class-scoped announcement visibility.
PHASE REQUIREMENTS — Create end-to-end tests for student registration through invitation acceptance and dashboard retrieval.
PHASE REQUIREMENTS — Create end-to-end tests for teacher registration through class creation, scheduling, and bulk attendance.
PHASE REQUIREMENTS — Create end-to-end tests for leave request submission, review deadline, final decision, and notifications.
PHASE REQUIREMENTS — Create end-to-end tests for exam publication, marks visibility, and academic analytics.
PHASE REQUIREMENTS — Create end-to-end tests for account deletion and inability to authenticate afterward.
PHASE REQUIREMENTS — Run unit tests, integration tests, migration tests, and any configured static checks.
PHASE REQUIREMENTS — Add CI workflow for dependency installation, lint/type checks if configured, migrations, and tests.
PHASE REQUIREMENTS — Pin or constrain dependencies and document dependency update practice.
PHASE REQUIREMENTS — Add Dockerfile and compose configuration only if compatible with the existing repository and useful for reproducible local startup.
PHASE REQUIREMENTS — Provide production deployment notes for database, worker, scheduler, secrets, migrations, and health checks.
PHASE REQUIREMENTS — Provide a complete .env.example with safe placeholders and descriptions.
PHASE REQUIREMENTS — Document API authentication, role rules, pagination, errors, and key endpoint groups.
PHASE REQUIREMENTS — Document the data model and Mermaid ER diagram.
PHASE REQUIREMENTS — Document all business assumptions, especially attendance denominator and leave deadline interpretation.
PHASE REQUIREMENTS — Document how to create the first teacher/admin account safely without shipping a default password.
PHASE REQUIREMENTS — Document backup and restore considerations for PostgreSQL.
PHASE REQUIREMENTS — Document operational monitoring and how to inspect failed background jobs.
PHASE REQUIREMENTS — Check repository status and inspect all changed files before committing.
PHASE REQUIREMENTS — Ensure generated files, virtual environments, local databases, logs, and secrets are excluded.
PHASE REQUIREMENTS — Ensure the supplied logo and HTML are not modified by backend-only work.
PHASE REQUIREMENTS — Confirm the repository remote is exactly the supplied GitHub URL or a valid SSH equivalent.
PHASE REQUIREMENTS — Fetch remote changes and integrate safely; do not force-push or overwrite another contributor's work.
PHASE REQUIREMENTS — Commit coherent final changes with a descriptive message after all checks pass.
PHASE REQUIREMENTS — Push to the intended branch and verify the remote commit hash when network/auth permits.
PHASE REQUIREMENTS — Acceptance: a fresh clone can configure, migrate, start API and worker, and run tests using README instructions.
PHASE REQUIREMENTS — Acceptance: OpenAPI docs expose the complete backend contract and no secrets.
PHASE REQUIREMENTS — Acceptance: all critical workflows have automated tests and pass.
PHASE REQUIREMENTS — Acceptance: no unresolved critical/high security issue remains; list any lower-priority known limitations.
PHASE REQUIREMENTS — Acceptance: final GitHub push is verified, or the exact access/network blocker is documented.
PHASE REQUIREMENTS — Provide a final delivery report with commit hash, pushed branch, test counts, migrations, and known limitations.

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
