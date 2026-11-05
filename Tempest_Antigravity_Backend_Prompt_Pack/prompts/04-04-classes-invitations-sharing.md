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

Phase 04 — Invitations, class groups, membership, and sharing
Execution order: 4 of 12. This phase assumes the same repository and branch are used across the prompt pack.

PHASE REQUIREMENTS — Implement teacher-created class groups with a required subject or subject label.
PHASE REQUIREMENTS — Allow one teacher to manage multiple class groups for different sections of the same subject.
PHASE REQUIREMENTS — Allow a teacher to invite a student using the student's public ID or registered email.
PHASE REQUIREMENTS — Create invitation records with inviter, invitee, target class, created time, expiry, and status.
PHASE REQUIREMENTS — Use explicit invitation states such as pending, accepted, declined, cancelled, and expired.
PHASE REQUIREMENTS — Prevent duplicate pending invitations for the same student and class.
PHASE REQUIREMENTS — Ensure only an authorised teacher or shared teacher can invite students into a class.
PHASE REQUIREMENTS — Notify the student when a new class invitation is created.
PHASE REQUIREMENTS — Allow students to list, accept, and decline their own invitations.
PHASE REQUIREMENTS — Ensure students cannot accept an invitation addressed to another account.
PHASE REQUIREMENTS — On acceptance, create a class membership transactionally and mark the invitation accepted.
PHASE REQUIREMENTS — Assign a roll number when a student first joins a class.
PHASE REQUIREMENTS — Assign later additions the next available roll number; do not renumber existing students.
PHASE REQUIREMENTS — Handle concurrent invitation acceptance safely so roll numbers cannot collide.
PHASE REQUIREMENTS — Allow teachers to view roster details for classes they own or are authorised to share.
PHASE REQUIREMENTS — Allow teachers to remove a student from a class with a clear membership status and audit event.
PHASE REQUIREMENTS — Allow students to leave a class, subject to documented rules for historical attendance preservation.
PHASE REQUIREMENTS — Preserve historical attendance and marks after a student leaves a class.
PHASE REQUIREMENTS — Show the student's connected teachers and classes through a dedicated relationship endpoint.
PHASE REQUIREMENTS — Show class name, subject, teacher, membership status, and roll number in student class listings.
PHASE REQUIREMENTS — Allow a teacher to rename a class label or section without changing historical attendance references.
PHASE REQUIREMENTS — Implement class sharing between teachers using an explicit share invitation/permission record.
PHASE REQUIREMENTS — Allow a class owner to invite another teacher to share a class.
PHASE REQUIREMENTS — Require the invited teacher to accept before shared access becomes active.
PHASE REQUIREMENTS — Support permissions such as view, manage roster, mark attendance, and manage schedule.
PHASE REQUIREMENTS — Do not give shared teachers owner-level rights unless explicitly granted.
PHASE REQUIREMENTS — Allow a shared teacher to attach a distinct subject offering to the shared class when authorised.
PHASE REQUIREMENTS — Prevent duplicate active sharing relationships for the same teacher and class.
PHASE REQUIREMENTS — Allow the owner to revoke a teacher's shared access and record the revocation.
PHASE REQUIREMENTS — Ensure revocation takes effect immediately for subsequent API requests.
PHASE REQUIREMENTS — Ensure a student sees the teacher-defined class/section label after being grouped.
PHASE REQUIREMENTS — Add search and pagination for class rosters by student name and public ID.
PHASE REQUIREMENTS — Return stable ordering by roll number, then student name.
PHASE REQUIREMENTS — Add transactional tests for invite acceptance and concurrent roll assignment.
PHASE REQUIREMENTS — Add access-control tests for unrelated teachers, students, and revoked shared teachers.
PHASE REQUIREMENTS — Add tests for removing/leaving students while preserving historic records.
PHASE REQUIREMENTS — Add notification tests for invitations and membership changes.
PHASE REQUIREMENTS — Document the class membership lifecycle and sharing permission matrix.
PHASE REQUIREMENTS — Acceptance: invite, accept, roster, leave, remove, and teacher-sharing workflows work end-to-end.
PHASE REQUIREMENTS — Acceptance: students cannot discover or modify unrelated classes.
PHASE REQUIREMENTS — Acceptance: newly added students receive the last roll number without changing prior roll numbers.
PHASE REQUIREMENTS — Acceptance: multiple teachers can collaborate only after the sharing workflow is accepted.
PHASE REQUIREMENTS — Acceptance: historical academic records remain available according to retention rules.
PHASE REQUIREMENTS — Do not build class management screens; expose the APIs only.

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
