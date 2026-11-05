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

Phase 07 — Leave requests, decision deadlines, and post-leave checks
Execution order: 7 of 12. This phase assumes the same repository and branch are used across the prompt pack.

PHASE REQUIREMENTS — Implement student leave requests with start date, end date, reason, and relevant class/subject scope.
PHASE REQUIREMENTS — Validate that the end date is not earlier than the start date.
PHASE REQUIREMENTS — Allow a student to request leave only for classes or dates relevant to their active memberships.
PHASE REQUIREMENTS — Create explicit states: pending, approved, rejected, auto-rejected-review, expired, and cancelled where appropriate.
PHASE REQUIREMENTS — Store request creation time, decision deadline, finalisation deadline, decision actor, and decision reason.
PHASE REQUIREMENTS — Apply the source requirement that requests remain pending until teacher action or the 24-hour expiry rule.
PHASE REQUIREMENTS — Reconcile the 24-hour expiry requirement with the separate teacher-response rule described later in the source.
PHASE REQUIREMENTS — Use this deterministic policy unless an existing project decision supersedes it: teacher has 10 hours to respond.
PHASE REQUIREMENTS — If no teacher response occurs within 10 hours, change the request to auto-rejected-review rather than immediately final rejection.
PHASE REQUIREMENTS — Notify both student and teacher that approval was not received and show a two-hour review window.
PHASE REQUIREMENTS — During the next two hours, allow the teacher to approve the request before it becomes permanently rejected.
PHASE REQUIREMENTS — After the two-hour review window, finalise the request as rejected.
PHASE REQUIREMENTS — Set the overall maximum request lifecycle to 24 hours; if the 10+2 hour process completes earlier, finalise earlier.
PHASE REQUIREMENTS — Document this interpretation because the source contains both 24-hour expiry and 10-hour plus 2-hour rules.
PHASE REQUIREMENTS — Use persisted timestamps and scheduled jobs; never rely on an in-memory timer.
PHASE REQUIREMENTS — Make expiry jobs idempotent and safe to run repeatedly.
PHASE REQUIREMENTS — Handle delayed job execution by comparing current UTC time to persisted deadlines.
PHASE REQUIREMENTS — Ensure a teacher cannot approve a request after the finalisation deadline.
PHASE REQUIREMENTS — Ensure only teachers responsible for the affected class or authorised shared teachers can decide.
PHASE REQUIREMENTS — Allow a student to view pending, approved, rejected, and historical leave records.
PHASE REQUIREMENTS — Allow teachers to view a leave request board for their authorised classes.
PHASE REQUIREMENTS — Store approved leaves in a separate queryable history view without deleting the original request.
PHASE REQUIREMENTS — Notify both parties on submission, approval, rejection, auto-rejection review, and finalisation.
PHASE REQUIREMENTS — Include countdown deadline timestamps in API responses; the frontend calculates the visible countdown.
PHASE REQUIREMENTS — Do not send a countdown value that becomes stale; return authoritative deadline timestamps.
PHASE REQUIREMENTS — Check attendance after the leave end date for missed classes in the requested period.
PHASE REQUIREMENTS — If the student is absent after the leave end date, notify the student and responsible teacher as specified.
PHASE REQUIREMENTS — Do not automatically change attendance to present merely because leave was approved.
PHASE REQUIREMENTS — Define and test the interaction between approved leave and attendance denominator policy.
PHASE REQUIREMENTS — Prevent duplicate leave requests that overlap the same student and class dates unless explicitly allowed.
PHASE REQUIREMENTS — Allow cancellation only while the request is still pending and before its decision deadline.
PHASE REQUIREMENTS — Preserve an immutable decision history including actor, timestamp, and reason.
PHASE REQUIREMENTS — Support teacher filtering by pending, awaiting-review, approved, rejected, and date range.
PHASE REQUIREMENTS — Add tests for 10-hour deadline, two-hour review window, 24-hour maximum, delayed jobs, and idempotency.
PHASE REQUIREMENTS — Add tests for authorised decisions, overlapping requests, cancellation, and post-leave absence alerts.
PHASE REQUIREMENTS — Add tests proving a request cannot be approved after permanent finalisation.
PHASE REQUIREMENTS — Document the chosen deadline interpretation and how administrators could configure it later.
PHASE REQUIREMENTS — Acceptance: pending requests and decisions are visible to the correct student and teachers.
PHASE REQUIREMENTS — Acceptance: automatic review and finalisation occur even if the worker runs late.
PHASE REQUIREMENTS — Acceptance: teacher can approve within the two-hour review window only.
PHASE REQUIREMENTS — Acceptance: approved leave history is retained and post-leave absence checks generate notices.
PHASE REQUIREMENTS — Do not build leave forms or dashboards; implement the backend workflow only.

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
