# Tempest Progress Tracker — Deployment & Manual Setup Checklist

This document details the exact configuration steps required on third-party provider dashboards (Neon, Resend/Brevo/Gmail, Render, and Vercel).

---

## 1. Neon PostgreSQL Setup
- [ ] Create an account at [neon.tech](https://neon.tech).
- [ ] Create a project: `tempest-progress-tracker`.
- [ ] In the Neon Dashboard, locate your **Connection Details**:
  - Select **Pooled connection** checkbox.
  - Copy the connection string. It will look like:
    `postgresql://[user]:[password]@[endpoint]-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require`
- [ ] Format for Python asyncpg:
  - Change the prefix from `postgresql://` to `postgresql+asyncpg://`.
  - Ensure `?ssl=require` is present at the end.
- [ ] Save this string for the backend `DATABASE_URL` environment variable.

---

## 2. Email Provider Setup (Choose One or Configure Fallback)

### Option A: Resend (Recommended Primary Provider)
- [ ] Create an account at [resend.com](https://resend.com).
- [ ] Go to **API Keys** -> Create an API Key -> Copy key (starts with `re_...`).
- [ ] Go to **Domains**:
  - Add and verify your custom sending domain (e.g., `tempest.app` or `mail.tempest.app`).
  - Or, for immediate testing, use the default sandbox sender: `onboarding@resend.dev`.
- [ ] Variables needed:
  - `EMAIL_PROVIDER=resend`
  - `RESEND_API_KEY=re_...`
  - `RESEND_FROM_EMAIL=Tempest Progress Tracker <onboarding@resend.dev>` (or your verified domain).

### Option B: Brevo (Optional Secondary Provider)
- [ ] Create an account at [brevo.com](https://brevo.com).
- [ ] Go to **SMTP & API** -> Generate a new API Key (`v3`).
- [ ] Variables needed:
  - `BREVO_API_KEY=xkeysib-...`
  - `BREVO_FROM_EMAIL=Tempest Progress Tracker <noreply@yourdomain.com>`

### Option C: Gmail SMTP (Optional Alternative)
- [ ] Enable 2-Step Verification on your Google Account.
- [ ] Go to Google Account Settings -> **Security** -> **App Passwords**.
- [ ] Create an App Password for "Mail" / "Tempest Tracker" -> copy the 16-character password.
- [ ] Variables needed:
  - `MAIL_HOST=smtp.gmail.com`
  - `MAIL_PORT=587`
  - `MAIL_USERNAME=your-email@gmail.com`
  - `MAIL_PASSWORD=your-16-char-app-password`
  - `MAIL_FROM=Tempest Progress Tracker <your-email@gmail.com>`
  - `MAIL_USE_TLS=true`

---

## 3. Render Backend Deployment Setup
- [ ] Sign in to [render.com](https://render.com).
- [ ] Click **New +** -> **Web Service**.
- [ ] Connect repository: `https://github.com/venuprasaddmk08/Tempest-Progress-Tracker`.
- [ ] Configure service settings:
  - **Name**: `tempest-progress-tracker-backend`
  - **Region**: Choose region closest to your Neon DB (e.g. `Ohio (US East)` / `Frankfurt`).
  - **Branch**: `main`
  - **Root Directory**: `backend`
  - **Runtime**: `Python 3`
  - **Build Command**: `pip install -r requirements.txt && alembic upgrade head`
  - **Start Command**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- [ ] In the **Environment Variables** section, add:
  ```
  APP_ENV=production
  SECRET_KEY=<32-byte-hex-secret>
  DATABASE_URL=postgresql+asyncpg://<neon-user>:<password>@<neon-pooler-host>/neondb?ssl=require
  CORS_ORIGINS=https://tempest-progress-tracker.vercel.app
  EMAIL_PROVIDER=resend
  RESEND_API_KEY=re_...
  RESEND_FROM_EMAIL=Tempest Progress Tracker <onboarding@resend.dev>
  REQUIRE_EMAIL_VERIFICATION=false
  OTP_EXPIRY_MINUTES=10
  OTP_RESEND_COOLDOWN_SECONDS=30
  OTP_MAX_ATTEMPTS=5
  ```
- [ ] Under **Health Check Path**, enter: `/health`.
- [ ] Click **Create Web Service** and wait for deployment to succeed.
- [ ] Copy the generated service URL (e.g. `https://tempest-progress-tracker.onrender.com`).

---

## 4. Vercel Frontend Deployment Setup
- [ ] Sign in to [vercel.com](https://vercel.com).
- [ ] Click **Add New...** -> **Project**.
- [ ] Import the `Tempest-Progress-Tracker` repository.
- [ ] Configure project settings:
  - **Framework Preset**: `Vite`
  - **Root Directory**: `frontend`
  - **Build Command**: `npm run build`
  - **Output Directory**: `dist`
- [ ] In **Environment Variables**, add:
  ```
  VITE_API_BASE_URL=https://tempest-progress-tracker.onrender.com/api/v1
  ```
  *(Replace with your actual Render URL from Step 3)*
- [ ] Click **Deploy**.
- [ ] Once deployed, copy your Vercel production domain (e.g., `https://tempest-progress-tracker.vercel.app`).
- [ ] Return to Render Dashboard -> Update `CORS_ORIGINS` to include your exact Vercel domain!

---

## 5. Verification Checklist
- [ ] Open the Vercel URL in your browser.
- [ ] Check desktop open-book layout and 3D leaf turning animations.
- [ ] Check mobile view (resize browser under 780px) to confirm single-card stack.
- [ ] Switch between Light and Dark mode using the toggle in the bottom left corner.
- [ ] Switch between Student and Teacher roles on the Sign In page.
- [ ] Test Registration -> Confirm transition to 6-box OTP page.
- [ ] Test 6-box OTP:
  - Type 6 digits -> Check auto-advance focus.
  - Backspace -> Check backward clearing.
  - Arrow keys -> Check navigation.
  - Paste 6-digit code -> Check instant filling and automatic verification trigger.
  - Check green checkmark feedback on success or red cross feedback on incorrect code.
- [ ] Test Forgot Password -> OTP Verification -> New Password flow.
- [ ] Verify database persistence in Neon console.

