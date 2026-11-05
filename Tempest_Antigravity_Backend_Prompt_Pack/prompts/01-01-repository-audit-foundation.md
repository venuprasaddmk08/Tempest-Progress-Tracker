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

Phase 01 — Repository audit and backend foundation
Execution order: 1 of 12. This phase assumes the same repository and branch are used across the prompt pack.

PHASE REQUIREMENTS — Audit the complete repository and identify whether a backend already exists.
PHASE REQUIREMENTS — Record the language, framework, package manager, database, migration tool, test framework, and deployment assumptions.
PHASE REQUIREMENTS — Inspect existing README files, environment templates, CI workflows, Docker files, and git history.
PHASE REQUIREMENTS — Check whether the supplied login HTML is present in the repository; do not edit it.
PHASE REQUIREMENTS — Create a backend architecture note that maps the functional requirements to backend modules.
PHASE REQUIREMENTS — Define a consistent API prefix, preferably /api/v1, unless the repository already has a stable convention.
PHASE REQUIREMENTS — Define a consistent JSON error envelope and validation-error format.
PHASE REQUIREMENTS — Define request ID or correlation ID handling for tracing backend failures.
PHASE REQUIREMENTS — Define structured logging with timestamps, severity, request ID, and safe redaction.
PHASE REQUIREMENTS — Define health endpoints for liveness and readiness without exposing secrets.
PHASE REQUIREMENTS — Define environment configuration for app mode, database URL, signing keys, token lifetimes, CORS, mail, and job scheduling.
PHASE REQUIREMENTS — Validate required environment variables at startup and fail with actionable messages.
PHASE REQUIREMENTS — Create a dependency-injection pattern for database sessions and authenticated users.
PHASE REQUIREMENTS — Create a base model convention for primary keys, created_at, updated_at, and optional soft-delete metadata.
PHASE REQUIREMENTS — Use UUIDs internally unless an existing schema requires another stable primary-key type.
PHASE REQUIREMENTS — Keep public student and teacher IDs separate from internal database primary keys.
PHASE REQUIREMENTS — Create a consistent service-layer pattern so business logic is not embedded in route handlers.
PHASE REQUIREMENTS — Create a repository/data-access pattern only where it improves clarity; avoid unnecessary abstraction.
PHASE REQUIREMENTS — Add initial migration configuration and verify migration discovery works.
PHASE REQUIREMENTS — Add pytest configuration, test fixtures, and isolated test database setup.
PHASE REQUIREMENTS — Add baseline tests for app startup, health endpoints, configuration validation, and database connectivity.
PHASE REQUIREMENTS — Add CORS configuration driven by environment variables and default to restrictive settings.
PHASE REQUIREMENTS — Add request-size limits and safe handling for malformed JSON.
PHASE REQUIREMENTS — Add API versioning and deprecation conventions to the architecture note.
PHASE REQUIREMENTS — Document the chosen stack and why it fits this project if a new stack was required.
PHASE REQUIREMENTS — Document the folder structure and the responsibilities of each backend module.
PHASE REQUIREMENTS — Create a backend-only .gitignore that excludes virtual environments, caches, local databases, and secrets.
PHASE REQUIREMENTS — Add a minimal development command and a production startup command to the README.
PHASE REQUIREMENTS — Do not add business features in this phase beyond the foundation needed to support later phases.
PHASE REQUIREMENTS — Ensure no frontend files are modified and no credentials are committed.
PHASE REQUIREMENTS — Acceptance: a clean checkout can install dependencies and start the backend using documented instructions.
PHASE REQUIREMENTS — Acceptance: health and readiness checks return the documented response shape.
PHASE REQUIREMENTS — Acceptance: tests run without requiring production services or real email credentials.
PHASE REQUIREMENTS — Acceptance: migration tooling can create and apply the initial migration.
PHASE REQUIREMENTS — Acceptance: configuration errors identify missing variable names without printing secret values.
PHASE REQUIREMENTS — Acceptance: architecture note maps every major requirement to a planned backend module.
PHASE REQUIREMENTS — Acceptance: existing repository functionality remains intact.
PHASE REQUIREMENTS — Run the test suite and report exact command and result.
PHASE REQUIREMENTS — Review git diff and ensure generated caches and local secrets are absent.
PHASE REQUIREMENTS — Commit the foundation only after the checks pass.
PHASE REQUIREMENTS — Push the commit to the supplied GitHub repository if remote access permits.
PHASE REQUIREMENTS — Do not begin implementing authentication until the foundation is stable.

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
