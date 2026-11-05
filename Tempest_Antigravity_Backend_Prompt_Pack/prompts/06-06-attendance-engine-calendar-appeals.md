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

Phase 06 — Attendance marking, history, calendar, and appeals
Execution order: 6 of 12. This phase assumes the same repository and branch are used across the prompt pack.

PHASE REQUIREMENTS — Implement attendance sessions linked to a scheduled class occurrence and class membership snapshot.
PHASE REQUIREMENTS — Allow authorised teachers to select a class and view its current eligible roster.
PHASE REQUIREMENTS — Implement bulk attendance marking with a default-present option and explicit absent overrides.
PHASE REQUIREMENTS — Support present and absent states at minimum; allow future extension for institution-approved states.
PHASE REQUIREMENTS — Do not let students mark or edit their own attendance.
PHASE REQUIREMENTS — Record the marking teacher, timestamp, class, date, period, and any correction reason.
PHASE REQUIREMENTS — Prevent duplicate attendance rows for the same student and session.
PHASE REQUIREMENTS — Make bulk attendance atomic so partial writes do not leave a mixed unreported state.
PHASE REQUIREMENTS — Allow teachers to search roster by student public ID or name.
PHASE REQUIREMENTS — Allow authorised teachers to correct attendance with an audit trail.
PHASE REQUIREMENTS — Do not overwrite prior attendance silently; retain previous value, new value, actor, and reason.
PHASE REQUIREMENTS — Calculate subject attendance from persisted attendance sessions and records.
PHASE REQUIREMENTS — Define conducted classes as eligible attendance sessions that actually took place.
PHASE REQUIREMENTS — Exclude cancelled sessions and sessions not yet held from the attendance denominator.
PHASE REQUIREMENTS — Define approved leave handling explicitly; do not silently count it as present.
PHASE REQUIREMENTS — Keep raw counts available: attended, absent, approved leave, and conducted sessions.
PHASE REQUIREMENTS — Compute percentage from the applicable attended/conducted rule and document the chosen leave policy.
PHASE REQUIREMENTS — Implement overall attendance as a weighted aggregate across applicable subjects, not a simple mean of percentages.
PHASE REQUIREMENTS — Return subject-wise percentages and overall percentage in a dashboard-friendly response.
PHASE REQUIREMENTS — Generate a persistent warning when a subject falls below 80 percent.
PHASE REQUIREMENTS — Return the affected subject names and current counts with the warning.
PHASE REQUIREMENTS — Implement attendance streak using consecutive eligible class days or sessions; document the definition.
PHASE REQUIREMENTS — Implement a monthly attendance calendar grouped by date.
PHASE REQUIREMENTS — Calendar statuses: present green, absent red, approved leave blue; return semantic status codes for frontend colouring.
PHASE REQUIREMENTS — Include upcoming classes on the calendar response where relevant.
PHASE REQUIREMENTS — On date detail, return subject, attendance status, teacher, period, and session reference.
PHASE REQUIREMENTS — Create a student absence notice when an attendance record is marked absent.
PHASE REQUIREMENTS — Keep the notice visible to the end of the local day using an explicit expiry timestamp.
PHASE REQUIREMENTS — Allow a student to appeal an absence record with a reason and optional supporting note.
PHASE REQUIREMENTS — Link each appeal to one exact attendance record and prevent duplicate active appeals.
PHASE REQUIREMENTS — Allow the responsible teacher to review, approve, or reject an appeal.
PHASE REQUIREMENTS — On appeal approval, correct the attendance through the audited correction service.
PHASE REQUIREMENTS — On appeal rejection, preserve the original attendance and store the teacher's reason.
PHASE REQUIREMENTS — Notify student and teacher about appeal submission and decision.
PHASE REQUIREMENTS — Restrict students to viewing and appealing their own attendance.
PHASE REQUIREMENTS — Restrict teachers to attendance for owned/shared classes and authorised sessions.
PHASE REQUIREMENTS — Add tests for bulk marking, duplicate prevention, denominator rules, weighted aggregation, and 80% threshold.
PHASE REQUIREMENTS — Add tests for calendar status mapping, streak boundaries, notice expiry, and appeal decisions.
PHASE REQUIREMENTS — Add tests that attendance edits always create audit history.
PHASE REQUIREMENTS — Acceptance: teachers can bulk mark present and override absentees safely.
PHASE REQUIREMENTS — Acceptance: student attendance summaries and calendar details match stored records.
PHASE REQUIREMENTS — Acceptance: below-80 warnings identify each affected subject.
PHASE REQUIREMENTS — Acceptance: appeals are traceable and only authorised teachers can decide them.
PHASE REQUIREMENTS — Do not implement charts or calendar UI; return structured backend data only.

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
