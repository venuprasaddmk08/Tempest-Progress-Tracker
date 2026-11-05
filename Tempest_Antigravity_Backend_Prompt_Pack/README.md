# Tempest Progress Tracker — Antigravity Backend Prompt Pack

This pack contains 12 sequential backend-only implementation prompts.

## How to use

1. Open the `Tempest-Progress-Tracker` repository in Antigravity.
2. Start with `prompts/01-repository-audit-foundation.md`.
3. Run one prompt at a time, allowing Antigravity to inspect, implement, test, and commit its work before moving on.
4. Keep using the same repository and branch for all 12 prompts so later phases can build on the earlier schema and services.
5. If Antigravity cannot push because GitHub authentication or network access is unavailable, let it commit locally and resolve the push separately.
6. Do not run later prompts against a different or empty repository unless you intentionally want a separate implementation.

## What is included

- 12 implementation prompts, each designed to stay within 100–110 physical lines.
- A source-of-truth note describing the uploaded requirements and frontend reference.
- A phase order that covers backend foundation, data model, authentication, classes, timetable, attendance, leave, academics, productivity, notifications, analytics, and delivery.

## Important source decisions captured in the prompts

- Student IDs use `S` plus six digits; teacher IDs use `T` plus six digits.
- The supplied timetable lists eight teaching periods and a lunch interval, despite also referring to a board divided into ten hours. The prompts preserve the explicitly listed times and ask Antigravity not to invent missing periods.
- The leave workflow contains both a 24-hour expiry and a 10-hour response plus two-hour review rule. The prompts ask for a documented interpretation: 10 hours to respond, then a two-hour review window, with a 24-hour maximum lifecycle.
- Attendance shortage calculation follows the formula in the source document.
- The open-book interface and right-page bookmark tabs are frontend direction only. The prompts require backend APIs that support the app sections, but explicitly prohibit frontend implementation.

## GitHub target

`https://github.com/venuprasaddmk08/Tempest-Progress-Tracker`

Antigravity must inspect the existing remote and branch before pushing. It must never force-push or overwrite remote work.
