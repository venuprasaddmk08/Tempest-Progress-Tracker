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

Phase 03 — Registration, login, recovery, and account lifecycle
Execution order: 3 of 12. This phase assumes the same repository and branch are used across the prompt pack.

PHASE REQUIREMENTS — Implement separate student and teacher registration endpoints matching the supplied login HTML behaviour.
PHASE REQUIREMENTS — Accept full name, email, password, and password confirmation at registration; never persist the confirmation field.
PHASE REQUIREMENTS — Validate email syntax and normalise email casing and whitespace consistently.
PHASE REQUIREMENTS — Enforce unique email addresses across the identity system unless the domain explicitly permits otherwise.
PHASE REQUIREMENTS — Hash passwords with Argon2id or a well-maintained password hashing library using secure defaults.
PHASE REQUIREMENTS — Never encrypt or store plaintext passwords.
PHASE REQUIREMENTS — Generate the public student or teacher ID automatically after successful registration.
PHASE REQUIREMENTS — Return the generated public ID once in the registration response and persist it permanently.
PHASE REQUIREMENTS — Do not let clients choose their role or public ID after registration.
PHASE REQUIREMENTS — Implement role-specific login routes or a role-aware login route that validates the selected role.
PHASE REQUIREMENTS — Allow login by public ID or email as indicated by the supplied HTML.
PHASE REQUIREMENTS — Reject attempts to log in as a teacher using a student account and vice versa.
PHASE REQUIREMENTS — Return short-lived access tokens and refresh tokens using secure, documented lifetimes.
PHASE REQUIREMENTS — Store refresh-token hashes or use revocable server-side sessions; never store raw refresh tokens.
PHASE REQUIREMENTS — Implement refresh-token rotation and revoke the prior token after successful refresh.
PHASE REQUIREMENTS — Implement logout and revoke the active refresh session.
PHASE REQUIREMENTS — Add rate limiting and progressive throttling for login, registration, OTP sending, and OTP verification.
PHASE REQUIREMENTS — Use generic authentication errors that do not reveal whether an email or account exists.
PHASE REQUIREMENTS — Implement forgot-password initiation using the registered email address.
PHASE REQUIREMENTS — Generate cryptographically secure six-digit OTPs; do not use Math.random-style generation.
PHASE REQUIREMENTS — Store only a hash of each OTP and bind it to account, purpose, and expiry.
PHASE REQUIREMENTS — Set a short OTP expiry and one-time-use behaviour; document the chosen duration.
PHASE REQUIREMENTS — Implement resend cooldown and attempt limits to prevent abuse.
PHASE REQUIREMENTS — Invalidate older OTPs when a newer OTP is issued.
PHASE REQUIREMENTS — Send OTP through an email service abstraction with a development mail sink for local testing.
PHASE REQUIREMENTS — Never return the OTP in production API responses or logs.
PHASE REQUIREMENTS — Implement OTP verification and issue a short-lived password-reset grant only after successful verification.
PHASE REQUIREMENTS — Implement password reset using the grant, enforce password policy, and revoke existing sessions.
PHASE REQUIREMENTS — Make OTP verification and password reset safe against replay and concurrent requests.
PHASE REQUIREMENTS — Support password change for an authenticated user after verifying the current password.
PHASE REQUIREMENTS — Implement account profile read/update endpoints with strict field allowlists.
PHASE REQUIREMENTS — Implement account deletion requiring recent authentication or an equivalent confirmation challenge.
PHASE REQUIREMENTS — Delete or anonymise all account-linked data according to the database lifecycle policy and Idea.docx.
PHASE REQUIREMENTS — Ensure account deletion removes invitations, memberships, notifications, tokens, and personal profile data appropriately.
PHASE REQUIREMENTS — Prevent a deleted account from authenticating or appearing in class rosters.
PHASE REQUIREMENTS — Add audit events for registration, login failures, password reset, logout, and account deletion without logging secrets.
PHASE REQUIREMENTS — Add tests for role separation, duplicate email, public ID uniqueness, token expiry, refresh rotation, and OTP replay.
PHASE REQUIREMENTS — Add tests proving password hashes and OTP values never appear in API responses.
PHASE REQUIREMENTS — Add tests proving one user cannot access another user's profile or sessions.
PHASE REQUIREMENTS — Document all authentication endpoints and token usage in OpenAPI and README.
PHASE REQUIREMENTS — Acceptance: student and teacher registration produce correctly prefixed unique IDs.
PHASE REQUIREMENTS — Acceptance: login works by email and public ID with role enforcement.
PHASE REQUIREMENTS — Acceptance: forgot-password, OTP verification, and reset work end-to-end in tests.
PHASE REQUIREMENTS — Acceptance: logout and password reset revoke sessions as designed.
PHASE REQUIREMENTS — Acceptance: account deletion removes or anonymises all linked personal records.
PHASE REQUIREMENTS — Do not implement frontend forms or email templates beyond minimal backend mail content.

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
