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

Phase 11 — Analytics, attendance calculator, and dashboard APIs
Execution order: 11 of 12. This phase assumes the same repository and branch are used across the prompt pack.

PHASE REQUIREMENTS — Create read-optimised dashboard API endpoints for student and teacher roles.
PHASE REQUIREMENTS — Keep student and teacher dashboard responses role-specific while reusing shared domain services.
PHASE REQUIREMENTS — Student dashboard should return current date context and a next-seven-days agenda.
PHASE REQUIREMENTS — Student dashboard should return overall attendance and subject-wise attendance summaries.
PHASE REQUIREMENTS — Return an explicit no-class-membership state so the frontend can show 'Not in any class'.
PHASE REQUIREMENTS — Return below-80 attendance warnings with affected subject names and raw counts.
PHASE REQUIREMENTS — Return upcoming exams, pending assignments, announcements, unread notification count, and daily goal status.
PHASE REQUIREMENTS — Return attendance streak and a monthly calendar summary.
PHASE REQUIREMENTS — Teacher dashboard should return a next-seven-days agenda and pending leave request counts.
PHASE REQUIREMENTS — Teacher dashboard should return class performance summaries for classes the teacher can access.
PHASE REQUIREMENTS — Include class attendance average and subject-wise attendance.
PHASE REQUIREMENTS — Include students below the attendance threshold with public ID, name, roll number, and percentage.
PHASE REQUIREMENTS — Include pending assignment counts and attendance trends over time.
PHASE REQUIREMENTS — Provide a class performance endpoint with date range and class filters.
PHASE REQUIREMENTS — Provide an individual student overview endpoint for authorised teachers.
PHASE REQUIREMENTS — Individual overview should include attendance, marks, assignments, and performance history.
PHASE REQUIREMENTS — Restrict individual overview to teachers with active class ownership or sharing permissions.
PHASE REQUIREMENTS — Implement attendance shortage calculator for a selected subject.
PHASE REQUIREMENTS — Input values must be derived from or checked against persisted present and conducted counts.
PHASE REQUIREMENTS — Allow the student to specify planned future classes and planned attended count for scenario calculation.
PHASE REQUIREMENTS — Validate future attended count is between zero and future class count.
PHASE REQUIREMENTS — Calculate projected percentage as (present + future attended) divided by (conducted + future classes), multiplied by 100.
PHASE REQUIREMENTS — Return the projected percentage and whether it reaches the 80 percent threshold.
PHASE REQUIREMENTS — Implement the minimum consecutive fully-attended classes needed to reach 80 percent.
PHASE REQUIREMENTS — Handle impossible cases explicitly, including no future class limit or invalid denominator.
PHASE REQUIREMENTS — Do not claim a student can reach 80 percent if the mathematical result cannot reach it under the requested assumptions.
PHASE REQUIREMENTS — Use integer-safe or Decimal arithmetic and round only for display.
PHASE REQUIREMENTS — Expose calculation inputs and assumptions in the response so results are explainable.
PHASE REQUIREMENTS — Implement academic trend summaries by subject and exam timeline.
PHASE REQUIREMENTS — Return average, highest, lowest, and trend points with sample counts and maximum-mark context.
PHASE REQUIREMENTS — Use consistent date range semantics across dashboard and analytics endpoints.
PHASE REQUIREMENTS — Paginate large student lists and trend series where necessary.
PHASE REQUIREMENTS — Use efficient queries and avoid N+1 relationship loading.
PHASE REQUIREMENTS — Add caching only for safe derived aggregates and invalidate it on relevant mutations.
PHASE REQUIREMENTS — Ensure analytics are computed from canonical attendance, marks, assignment, and timetable records.
PHASE REQUIREMENTS — Add tests for no-class state, weighted overall attendance, below-threshold lists, and trend calculations.
PHASE REQUIREMENTS — Add exhaustive tests for shortage calculator edge cases and 80 percent boundary values.
PHASE REQUIREMENTS — Add tests proving teachers cannot retrieve analytics for unrelated classes.
PHASE REQUIREMENTS — Document every dashboard response field and calculation formula.
PHASE REQUIREMENTS — Acceptance: student and teacher dashboard APIs return the data required by the source requirements.
PHASE REQUIREMENTS — Acceptance: attendance calculator matches the supplied formula and handles edge cases.
PHASE REQUIREMENTS — Acceptance: teacher class and individual analytics respect sharing permissions.
PHASE REQUIREMENTS — Acceptance: no dashboard aggregate is writable directly by clients.
PHASE REQUIREMENTS — Do not build any dashboard widgets or charts; backend responses only.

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
