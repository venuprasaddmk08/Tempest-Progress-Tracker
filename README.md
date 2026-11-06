# Tempest Progress Tracker — Digital Attendance & Productivity System

An integrated, enterprise-grade attendance, academic monitoring, and productivity tracking platform with an open-book interactive frontend and asynchronous FastAPI backend.

---

## 1. System Architecture

```
┌────────────────────────────────────────────────────────┐
│                   Vercel (Frontend)                    │
│    Vite + Open-Book 3D Interactive Web Interface       │
│    Palette: Navy (#0F172A), Blue (#1E6091), Cream       │
│    Mandatory 6-Box OTP Auto-Verification Interface     │
└───────────────────────────┬────────────────────────────┘
                            │ HTTPS (CORS configured)
                            ▼
┌────────────────────────────────────────────────────────┐
│                    Render (Backend)                    │
│      FastAPI + SQLAlchemy 2.0 Async + Alembic          │
│      JWT / Opaque Refresh Tokens + Argon2id / bcrypt   │
│      Cryptographically Secure 6-Digit Atomic OTPs      │
└───────────────┬─────────────────────────┬──────────────┘
                │                         │
                ▼                         ▼
┌───────────────────────────────┐ ┌──────────────────────┐
│     Neon PostgreSQL (DB)      │ │   Email Providers    │
│  Permanent Cloud Database     │ │  • Resend (Primary)  │
│  Connection Pooling (asyncpg) │ │  • Brevo (Optional)  │
│  Schema Migrations (Alembic)  │ │  • Gmail SMTP (Alt)  │
└───────────────────────────────┘ └──────────────────────┘
```

---

## 2. Key Features

- **Book-Themed Interactive Frontend**:
  - Open-book 3D page turning on desktop, stacked card interface on mobile screens.
  - Student and Teacher dual-role authentication switches.
  - Light and Dark modes with system color-scheme detection and localStorage persistence.
  - Zero demo code: fully connected to backend APIs.
- **Six-Box Mandatory OTP Interface**:
  - Exactly six numeric digit boxes (`0`–`9`) with auto-advance focus.
  - Backspace support clears current and navigates to previous digit box.
  - Left / Right keyboard arrow navigation.
  - Full 6-digit clipboard paste into any box with instant distribution.
  - Mobile / browser autofill support (`autocomplete="one-time-code"`).
  - **Auto-verification on 6th digit**: automatically verifies without requiring a button click.
  - Visual feedback: green checkmark on success, red border with subtle shake on error.
  - Accessible screen-reader announcements (`role="status" aria-live="polite"`).
  - Resend cooldown timer (30s) preventing duplicate code requests.
- **Backend Email Delivery Service Abstraction**:
  - **Resend** as primary transactional provider.
  - **Brevo** as optional secondary provider.
  - **Gmail SMTP** (App Passwords) as optional alternative.
  - Automated fallback if primary provider fails.
  - In-memory mailbox sink for local development and unit tests.
  - Branded responsive HTML & plain-text templates for account verification, password resets, and resends.
- **Server-Side OTP Security**:
  - Stored only as salted cryptographic hashes (no plaintext OTP in database).
  - Stored with purpose isolation (`email_verification` vs `password_reset`), preventing cross-usage.
  - Expiry enforcement (10 minutes) and max verification attempts (5 attempts).
  - Atomic verification and consumption preventing race conditions.
  - Safe generic responses preventing account enumeration.

---

## 3. API Contract (Authentication Endpoints)

| Method | Endpoint | Description | Request Body | Response (200/201) |
|---|---|---|---|---|
| `POST` | `/api/v1/auth/register/student` | Register student account | `{ full_name, email, password, password_confirmation, department?, year_of_study? }` | `{ message, public_id, email, role, full_name }` |
| `POST` | `/api/v1/auth/register/teacher` | Register teacher account | `{ full_name, email, password, password_confirmation, department?, subject_specialisation? }` | `{ message, public_id, email, role, full_name }` |
| `POST` | `/api/v1/auth/login` | Authenticate by Email or Public ID | `{ identifier, password, role }` | `{ access_token, refresh_token, token_type, expires_in, public_id, role, email, full_name }` |
| `POST` | `/api/v1/auth/logout` | Revoke session tokens | `{ refresh_token? }` | `{ message: "Logged out successfully." }` |
| `GET` | `/api/v1/auth/me` | Fetch authenticated user profile | Header: `Authorization: Bearer <token>` | `StudentProfileResponse` or `TeacherProfileResponse` |
| `POST` | `/api/v1/auth/password/forgot` | Initiate password recovery OTP | `{ email }` | `{ message: "If an account with this email exists, a verification code has been sent." }` |
| `POST` | `/api/v1/auth/password/reset/verify` | Verify 6-digit password OTP | `{ email, otp }` | `{ message: "Code verified successfully.", reset_grant: "<jwt>" }` |
| `POST` | `/api/v1/auth/password/reset/complete` | Set new password with grant | `{ reset_grant, new_password, new_password_confirmation }` | `{ message: "Password has been reset successfully." }` |
| `POST` | `/api/v1/auth/verify-email/request` | Request email verification code | `{ email }` | `{ message: "If this account is unverified, a verification code has been sent." }` |
| `POST` | `/api/v1/auth/verify-email/confirm` | Confirm email with 6-digit OTP | `{ email, otp }` | `{ message: "Email successfully verified.", email, is_verified: true }` |
| `POST` | `/api/v1/auth/otp/resend` | Resend OTP with 30s cooldown | `{ email, purpose }` | `{ message, cooldown_seconds: 30 }` |
| `GET` | `/health` / `/api/v1/health/live` | Health check & probe | None | `{ status: "ok", app: "Tempest Progress Tracker", env: "production" }` |

---

## 4. Environment Variables Reference

### Frontend (Vercel)
| Variable | Description | Example Value |
|---|---|---|
| `VITE_API_BASE_URL` | Base URL of deployed backend on Render | `https://tempest-progress-tracker.onrender.com/api/v1` |

### Backend (Render)
| Variable | Description | Example Value |
|---|---|---|
| `APP_ENV` | Application environment | `production` |
| `SECRET_KEY` | 32-byte hex secret for JWT signing | Generate: `python -c "import secrets; print(secrets.token_hex(32))"` |
| `DATABASE_URL` | Permanent Neon PostgreSQL connection string (asyncpg) | `postgresql+asyncpg://<user>:<password>@<neon-pooler-host>/tempest?ssl=require` |
| `CORS_ORIGINS` | Allowed frontend domains (comma-separated) | `https://tempest-progress-tracker.vercel.app` |
| `EMAIL_PROVIDER` | Active transactional email provider | `resend` (or `brevo` / `smtp`) |
| `RESEND_API_KEY` | Resend API key | `re_123456789_abcdefg` |
| `RESEND_FROM_EMAIL` | Sender address verified on Resend | `Tempest Progress Tracker <onboarding@resend.dev>` |
| `BREVO_API_KEY` | Optional Brevo API key (if using Brevo) | `xkeysib-...` |
| `BREVO_FROM_EMAIL` | Optional Brevo sender address | `noreply@tempest.app` |
| `MAIL_HOST` | SMTP server host (if using SMTP) | `smtp.gmail.com` |
| `MAIL_PORT` | SMTP port | `587` |
| `MAIL_USERNAME` | SMTP account username | `user@example.com` |
| `MAIL_PASSWORD` | SMTP password or Google App Password | `16-char-app-password` |
| `MAIL_USE_TLS` | Enable TLS for SMTP | `true` |
| `REQUIRE_EMAIL_VERIFICATION` | Enforce email verification before login | `false` (default) or `true` |
| `OTP_EXPIRY_MINUTES` | OTP code lifetime in minutes | `10` |
| `OTP_RESEND_COOLDOWN_SECONDS` | Rate limit cooldown for resending codes | `30` |

---

## 5. Local Development

### Prerequisites
- Python 3.12+ (or 3.14)
- Node.js 18+ and npm

### 1. Run Backend
```bash
# In repository root
source .venv/bin/activate
cd backend
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
API Documentation will be live at `http://localhost:8000/api/v1/docs`.

### 2. Run Frontend
```bash
# In repository root
cd frontend
npm install
npm run dev
```
Frontend will be accessible at `http://localhost:3000`.

---

## 6. Deployment Guide

### Deploy Permanent Database (Neon)
1. Sign in to [Neon Console](https://console.neon.tech).
2. Create a new project named `tempest-progress-tracker`.
3. Copy the **Pooled connection string** (uses `postgres://...` or `postgresql://...`).
4. Prefix the protocol with `postgresql+asyncpg://` for `DATABASE_URL`.
5. Run migrations against Neon:
   ```bash
   cd backend
   DATABASE_URL="postgresql+asyncpg://..." alembic upgrade head
   ```

### Deploy Backend (Render)
1. Connect your GitHub repository to [Render](https://render.com).
2. Create a new **Web Service**:
   - **Name**: `tempest-progress-tracker-backend`
   - **Environment**: `Python 3`
   - **Root Directory**: `backend`
   - **Build Command**: `pip install -r requirements.txt && alembic upgrade head`
   - **Start Command**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
3. Add the Backend Environment Variables in Render Dashboard (see Section 4).
4. Set Health Check path to `/health` or `/api/v1/health/live`.

### Deploy Frontend (Vercel)
1. Import your GitHub repository into [Vercel](https://vercel.com).
2. Configuration:
   - **Framework Preset**: `Vite`
   - **Root Directory**: `frontend`
   - **Build Command**: `npm run build`
   - **Output Directory**: `dist`
3. Add Environment Variable:
   - `VITE_API_BASE_URL` = `https://<your-render-backend>.onrender.com/api/v1`
4. Deploy!

