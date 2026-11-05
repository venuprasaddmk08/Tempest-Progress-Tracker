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

Phase 08 — Examinations, marks, assignments, and academic records
Execution order: 8 of 12. This phase assumes the same repository and branch are used across the prompt pack.

PHASE REQUIREMENTS — Implement teacher-managed examination records with teacher-defined exam names.
PHASE REQUIREMENTS — Support labels such as internal, semester, midterm, or any custom exam name without hardcoding those labels.
PHASE REQUIREMENTS — Associate exams with subject offerings, class groups, academic terms, and scheduled date/time.
PHASE REQUIREMENTS — Allow authorised teachers to create, update, publish, and cancel exam timetable entries.
PHASE REQUIREMENTS — Expose upcoming examinations for student dashboard and reminder queries.
PHASE REQUIREMENTS — Detect exam conflicts with other exams and scheduled classes for each enrolled student.
PHASE REQUIREMENTS — Return detailed conflict records rather than silently accepting overlaps.
PHASE REQUIREMENTS — Implement marks records linked to student, exam, subject offering, and teacher.
PHASE REQUIREMENTS — Store marks obtained and maximum marks using validated numeric precision.
PHASE REQUIREMENTS — Reject negative marks and marks greater than the maximum.
PHASE REQUIREMENTS — Allow teachers to save draft marks before publishing them to students.
PHASE REQUIREMENTS — Prevent students from viewing unpublished marks.
PHASE REQUIREMENTS — Record who entered or changed marks and retain an audit history.
PHASE REQUIREMENTS — Allow correction of published marks only with an explicit reason and audit event.
PHASE REQUIREMENTS — Provide student exam history grouped by subject and exam name.
PHASE REQUIREMENTS — Calculate subject-wise improvement over time using comparable assessments only.
PHASE REQUIREMENTS — Return average marks, highest score, lowest score, and trend points with clear sample counts.
PHASE REQUIREMENTS — Do not compare assessments with incompatible maximum marks without normalising or documenting the method.
PHASE REQUIREMENTS — Implement assignments with title, description, class target, subject, due date, and optional attachment metadata.
PHASE REQUIREMENTS — Allow teachers to create, edit, publish, and close assignments for a specific class.
PHASE REQUIREMENTS — Allow students to view assignments for classes they belong to.
PHASE REQUIREMENTS — Track assignment status such as pending, submitted, completed, and overdue.
PHASE REQUIREMENTS — Allow a student to mark a task complete if the assignment model is intended as a personal task; distinguish this from formal submission.
PHASE REQUIREMENTS — Do not invent file upload storage; define an attachment interface only if the repository already supports uploads.
PHASE REQUIREMENTS — Notify students about newly published assignments and approaching due dates.
PHASE REQUIREMENTS — Provide teacher class-level counts for pending assignments.
PHASE REQUIREMENTS — Provide student dashboard lists for pending and upcoming assignments.
PHASE REQUIREMENTS — Enforce class membership and teacher permissions for all academic records.
PHASE REQUIREMENTS — Preserve records when a student leaves a class according to the retention policy.
PHASE REQUIREMENTS — Add pagination and filters for exam records, marks, and assignments.
PHASE REQUIREMENTS — Add tests for custom exam names, marks validation, draft/published visibility, and audit history.
PHASE REQUIREMENTS — Add tests for exam timetable conflict detection and assignment access controls.
PHASE REQUIREMENTS — Add tests for trend calculations with missing or unequal assessment scales.
PHASE REQUIREMENTS — Document the academic record lifecycle and calculation definitions.
PHASE REQUIREMENTS — Acceptance: teachers can publish named exams and marks to the correct class.
PHASE REQUIREMENTS — Acceptance: students can view only published marks for their own classes.
PHASE REQUIREMENTS — Acceptance: student performance summaries are reproducible from stored marks.
PHASE REQUIREMENTS — Acceptance: assignments and pending counts respect class membership and due dates.
PHASE REQUIREMENTS — Acceptance: all marks corrections remain auditable.
PHASE REQUIREMENTS — Do not build marks tables, charts, or assignment UI; expose backend APIs only.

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
