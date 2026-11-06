/**
 * frontend/src/dashboard.js
 * ─────────────────────────
 * Controller for Tempest Open-Book Student Dashboard.
 * Retrieves live student metrics, attendance, timetable, assignments,
 * daily goals, and notifications from the backend API.
 */
import { api } from './api.js';

let activeToken = null;
let currentUser = null;
let dashboardData = null;
let currentTimetable = [];
let dailyGoals = [];
let myClasses = [];
let pomodoroTimer = null;
let timerSecondsRemaining = 25 * 60;
let timerIsRunning = false;

export async function initDashboard(token, user) {
  activeToken = token;
  currentUser = user;

  const dashStage = document.getElementById('app-dashboard');
  const loginStage = document.getElementById('stage');
  if (loginStage) loginStage.hidden = true;
  if (dashStage) dashStage.hidden = false;

  renderInitialShell();
  setupGlobalActions();
  await refreshDashboardData();
}

function renderInitialShell() {
  const dashStage = document.getElementById('app-dashboard');
  if (!dashStage) return;

  const now = new Date();
  const dateStr = now.toLocaleDateString('en-GB', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  });

  dashStage.innerHTML = `
    <div class="dash-book-wrap">
      <!-- Side Navigation Book Tabs -->
      <nav class="dash-tabs-bar" aria-label="Book Navigation">
        <div class="dash-brand-tab" title="Tempest Progress Tracker" style="display:flex; align-items:center; justify-content:center; padding:4px 6px; margin-bottom:6px;">
          <img src="/favicon.png" alt="Tempest" style="width:28px; height:28px; object-fit:contain; border-radius:6px;" />
        </div>
        <button type="button" class="dash-tab-btn is-active" data-tab="overview" title="Student Overview">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/></svg>
          <span class="dash-tab-label">Overview</span>
        </button>
        <button type="button" class="dash-tab-btn" data-tab="attendance" title="Attendance Records">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>
          <span class="dash-tab-label">Attendance</span>
        </button>
        <button type="button" class="dash-tab-btn" data-tab="timetable" title="Today's Timetable">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>
          <span class="dash-tab-label">Timetable</span>
        </button>
        <button type="button" class="dash-tab-btn" data-tab="assignments" title="Assignments & Tasks">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>
          <span class="dash-tab-label">Assignments</span>
        </button>
        <button type="button" class="dash-tab-btn" data-tab="productivity" title="Daily Goals & Focus">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/></svg>
          <span class="dash-tab-label">Goals</span>
        </button>
      </nav>

      <!-- The Open Book Spread -->
      <div class="dash-book">
        <div class="dash-spine" aria-hidden="true"></div>

        <!-- Left Page: Student Overview -->
        <div class="dash-page dash-page-left" id="dash-left-page">
          <div class="dash-header-left">
            <img src="/logo.png" alt="Tempest Progress Tracker Logo" class="dash-header-logo" style="width:52px; height:52px; object-fit:contain; border-radius:12px; background:#FFFFFF; padding:4px; box-shadow:0 3px 10px rgba(0,0,0,0.12); border:1.5px solid var(--paper-edge); flex-shrink:0;" />
            <div class="dash-avatar" id="dash-avatar">--</div>
            <div class="dash-greeting-wrap">
              <h1 class="dash-greeting" id="dash-greeting">Loading student…</h1>
              <p class="dash-subtext">
                <span class="dash-id-badge" id="dash-public-id">ID: ---</span>
                <span id="dash-meta-info">Academic Journal</span>
              </p>
            </div>
          </div>

          <div id="dash-left-content">
            <p style="color:var(--ink-soft); font-size:14px;">Retrieving your academic records from Tempest…</p>
          </div>
        </div>

        <!-- Right Page: Daily Planner -->
        <div class="dash-page dash-page-right" id="dash-right-page">
          <div class="dash-header-right">
            <div class="dash-date-badge">
              <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>
              <span>${dateStr}</span>
            </div>
            <div class="dash-actions-top">
              <button type="button" class="dash-icon-btn" id="dash-btn-theme" title="Toggle Theme" aria-label="Toggle Theme">
                <svg class="dash-i-theme" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/></svg>
              </button>
              <button type="button" class="dash-icon-btn" id="dash-btn-notifs" title="Notifications" aria-label="Notifications">
                <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/></svg>
                <span class="dash-badge-count" id="dash-notif-count" style="display:none;">0</span>
              </button>
              <button type="button" class="dash-icon-btn" id="dash-btn-refresh" title="Refresh Dashboard" aria-label="Refresh Dashboard">
                <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 4 23 10 17 10"/><polyline points="1 20 1 14 7 14"/><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"/></svg>
              </button>
              <button type="button" class="dash-btn-logout" id="dash-btn-signout">
                <span>Sign out</span>
                <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/></svg>
              </button>
            </div>
          </div>

          <div id="dash-right-content">
            <p style="color:var(--ink-soft); font-size:14px;">Loading daily planner and timetable…</p>
          </div>
        </div>
      </div>
    </div>

    <!-- Modals -->
    <div id="dash-leave-modal" class="dash-modal-backdrop" hidden>
      <div class="dash-modal-box">
        <button type="button" class="dash-modal-close" id="dash-leave-close">&times;</button>
        <h3 class="dash-modal-title">Submit Leave Request</h3>
        <p class="dash-modal-desc">Request academic absence for an enrolled class. Teachers have a 10-hour review window.</p>
        <form id="dash-leave-form">
          <div style="margin-bottom:12px;">
            <label style="display:block; font-size:12px; font-weight:600; margin-bottom:4px;">Enrolled Class</label>
            <select id="leave-class-select" required style="width:100%; padding:8px 10px; border-radius:6px; border:1px solid var(--field-line); background:var(--paper); color:var(--ink);">
              <option value="">Select a class…</option>
            </select>
          </div>
          <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px; margin-bottom:12px;">
            <div>
              <label style="display:block; font-size:12px; font-weight:600; margin-bottom:4px;">Start Date</label>
              <input type="date" id="leave-start-date" required style="width:100%; padding:8px 10px; border-radius:6px; border:1px solid var(--field-line); background:var(--paper); color:var(--ink);" />
            </div>
            <div>
              <label style="display:block; font-size:12px; font-weight:600; margin-bottom:4px;">End Date</label>
              <input type="date" id="leave-end-date" required style="width:100%; padding:8px 10px; border-radius:6px; border:1px solid var(--field-line); background:var(--paper); color:var(--ink);" />
            </div>
          </div>
          <div style="margin-bottom:16px;">
            <label style="display:block; font-size:12px; font-weight:600; margin-bottom:4px;">Reason for Absence</label>
            <textarea id="leave-reason" rows="3" required placeholder="State your medical, personal, or academic reason…" style="width:100%; padding:8px 10px; border-radius:6px; border:1px solid var(--field-line); background:var(--paper); color:var(--ink); font-family:var(--body); font-size:13px;"></textarea>
          </div>
          <div style="display:flex; justify-content:flex-end; gap:8px;">
            <button type="button" class="dash-action-btn" id="dash-leave-cancel" style="background:var(--tint); color:var(--ink);">Cancel</button>
            <button type="submit" class="dash-action-btn is-gold" id="dash-leave-submit">Submit Request</button>
          </div>
          <p id="dash-leave-status" style="font-size:12px; margin-top:8px;"></p>
        </form>
      </div>
    </div>

    <!-- Pomodoro Focus Timer Modal -->
    <div id="dash-timer-modal" class="dash-modal-backdrop" hidden>
      <div class="dash-modal-box" style="text-align:center;">
        <button type="button" class="dash-modal-close" id="dash-timer-close">&times;</button>
        <h3 class="dash-modal-title">Deep Focus Session</h3>
        <p class="dash-modal-desc">Stay focused for 25 minutes. No notifications, just pure study flow.</p>
        <div class="dash-timer-display" id="dash-timer-clock">25:00</div>
        <div class="dash-timer-controls">
          <button type="button" class="dash-action-btn is-gold" id="dash-timer-start-btn">Start Session</button>
          <button type="button" class="dash-action-btn" id="dash-timer-reset-btn" style="background:var(--tint); color:var(--ink);">Reset</button>
        </div>
      </div>
    </div>
  `;
}

export async function refreshDashboardData() {
  if (!activeToken) return;

  const todayStr = new Date().toISOString().split('T')[0];

  try {
    const [dashboardRes, timetableRes, goalsRes, assignmentsRes, notifsRes, myClassesRes] =
      await Promise.allSettled([
        api.getStudentDashboard(activeToken),
        api.getStudentTimetable(activeToken, todayStr, 7),
        api.getGoals(activeToken, todayStr),
        api.getUpcomingAssignments(activeToken),
        api.getNotifications(activeToken, 10),
        api.getMyClasses(activeToken),
      ]);

    if (dashboardRes.status === 'fulfilled') {
      dashboardData = dashboardRes.value;
    }
    if (timetableRes.status === 'fulfilled') {
      currentTimetable = timetableRes.value || [];
    }
    if (goalsRes.status === 'fulfilled') {
      dailyGoals = goalsRes.value || [];
    }
    const assignments = assignmentsRes.status === 'fulfilled' ? assignmentsRes.value || [] : [];
    const notifications = notifsRes.status === 'fulfilled' ? notifsRes.value || [] : [];
    if (myClassesRes.status === 'fulfilled') {
      myClasses = myClassesRes.value || [];
    }

    renderHeader();
    renderLeftPage(dashboardData, dailyGoals, assignments);
    renderRightPage(currentTimetable, dashboardData, notifications);
    populateClassesDropdown();
  } catch (err) {
    console.error('Failed to load dashboard data:', err);
    const leftEl = document.getElementById('dash-left-content');
    if (leftEl) {
      leftEl.innerHTML = `<p style="color:var(--danger); font-size:14px;">Error connecting to Tempest: ${escapeHtml(err.message)}</p>`;
    }
  }
}

function renderHeader() {
  const greetingEl = document.getElementById('dash-greeting');
  const avatarEl = document.getElementById('dash-avatar');
  const publicIdEl = document.getElementById('dash-public-id');
  const metaInfoEl = document.getElementById('dash-meta-info');

  const fullName = currentUser?.full_name || 'Student';
  const nameParts = fullName.trim().split(/\s+/);
  const firstName = nameParts[0] || 'Student';
  const initials =
    nameParts.length > 1
      ? (nameParts[0][0] + nameParts[nameParts.length - 1][0]).toUpperCase()
      : (fullName[0] || 'S').toUpperCase();

  const hour = new Date().getHours();
  let timeGreeting = 'Good Morning';
  if (hour >= 12 && hour < 17) timeGreeting = 'Good Afternoon';
  else if (hour >= 17) timeGreeting = 'Good Evening';

  if (greetingEl) greetingEl.textContent = `${timeGreeting}, ${firstName}.`;
  if (avatarEl) avatarEl.textContent = initials;
  if (publicIdEl) publicIdEl.textContent = `ID: ${currentUser?.public_id || 'S------'}`;

  if (metaInfoEl) {
    const dept = currentUser?.department || 'Academics';
    const year = currentUser?.year_of_study ? `Year ${currentUser.year_of_study}` : 'Undergraduate';
    metaInfoEl.textContent = `${dept} · ${year}`;
  }

  // Unread notifications count
  const unreadCount = dashboardData?.unread_notifications_count || 0;
  const notifBadge = document.getElementById('dash-notif-count');
  if (notifBadge) {
    if (unreadCount > 0) {
      notifBadge.textContent = unreadCount > 99 ? '99+' : String(unreadCount);
      notifBadge.style.display = 'flex';
    } else {
      notifBadge.style.display = 'none';
    }
  }
}

function renderLeftPage(data, goals, assignments) {
  const container = document.getElementById('dash-left-content');
  if (!container) return;

  const pct = data ? Math.round(data.overall_attendance_percentage * 10) / 10 : 0;
  const conducted = data?.total_conducted_classes || 0;
  const attended = data?.total_attended_classes || 0;
  const missed = Math.max(0, conducted - attended);
  const streak = data?.attendance_streak || 0;

  // Gauge calculation (circumference for r=38 is 2 * PI * 38 ≈ 238.76)
  const radius = 38;
  const circ = 2 * Math.PI * radius;
  const strokeDash = Math.min(circ, Math.max(0, (pct / 100) * circ));

  const isBelow80 = pct < 80 && conducted > 0;
  const warnings = data?.below_80_warnings || [];

  // Subject breakdown HTML
  let subjectsHtml = '';
  if (data?.subject_attendance && data.subject_attendance.length > 0) {
    subjectsHtml = `
      <div class="dash-subject-list">
        ${data.subject_attendance
          .map((sub) => {
            const sPct = Math.round(sub.percentage * 10) / 10;
            const isWarn = sub.is_below_80;
            return `
            <div class="dash-subject-item">
              <div class="dash-subject-header">
                <span>${escapeHtml(sub.subject)}</span>
                <span style="font-weight:600; color:${isWarn ? 'var(--gold-deep)' : 'var(--ink)'};">${sPct}% (${sub.attended_classes}/${sub.conducted_classes})</span>
              </div>
              <div class="dash-subject-bar-bg">
                <div class="dash-subject-bar-fill ${isWarn ? 'is-warning' : ''}" style="width: ${Math.min(100, sPct)}%;"></div>
              </div>
            </div>
          `;
          })
          .join('')}
      </div>
    `;
  } else {
    subjectsHtml = `<p style="font-size:12px; color:var(--ink-soft); margin-top:8px;">No class attendance records logged yet.</p>`;
  }

  // Daily goals HTML
  const completedGoalsCount = goals.filter((g) => g.is_completed).length;
  let goalsHtml = '';
  if (goals.length > 0) {
    goalsHtml = goals
      .map(
        (g) => `
      <div class="dash-goal-item ${g.is_completed ? 'is-done' : ''}" data-goal-id="${g.id}">
        <input type="checkbox" class="dash-goal-cb" ${g.is_completed ? 'checked' : ''} aria-label="${escapeHtml(g.title)}" />
        <span class="dash-goal-text">${escapeHtml(g.title)}</span>
      </div>
    `
      )
      .join('');
  } else {
    goalsHtml = `<p style="font-size:12px; color:var(--ink-soft); margin:6px 0;">No daily goals set yet. Add one below!</p>`;
  }

  // Assignments HTML
  let assignHtml = '';
  if (assignments && assignments.length > 0) {
    assignHtml = `
      <div class="dash-assign-list">
        ${assignments
          .slice(0, 3)
          .map((a) => {
            const isSubmitted = a.status === 'submitted' || a.is_completed;
            const badgeClass = isSubmitted
              ? 'dash-badge-submitted'
              : a.status === 'overdue'
              ? 'dash-badge-overdue'
              : 'dash-badge-pending';
            const badgeText = isSubmitted
              ? 'Completed'
              : a.status === 'overdue'
              ? 'Overdue'
              : 'Pending';
            return `
            <div class="dash-assign-item">
              <div class="dash-assign-main">
                <span class="dash-assign-title">${escapeHtml(a.title)}</span>
                <span class="dash-assign-meta">${escapeHtml(a.subject || 'Academics')} · Due: ${formatDateShort(a.due_date)}</span>
              </div>
              <span class="dash-badge ${badgeClass}">${badgeText}</span>
            </div>
          `;
          })
          .join('')}
      </div>
    `;
  } else {
    assignHtml = `<p style="font-size:12px; color:var(--ink-soft); margin:6px 0;">All caught up! No pending assignments.</p>`;
  }

  // Recent Announcements HTML
  let annHtml = '';
  if (data?.recent_announcements && data.recent_announcements.length > 0) {
    annHtml = `
      <div class="dash-card">
        <div class="dash-card-header">
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>
            Recent Notices
          </h2>
        </div>
        <div style="display:flex; flex-direction:column; gap:8px;">
          ${data.recent_announcements
            .slice(0, 2)
            .map(
              (ann) => `
            <div style="font-size:12px; padding:6px 8px; border-radius:6px; background:var(--tint);">
              <strong style="color:var(--ink);">${escapeHtml(ann.title || 'Announcement')}</strong>
              <p style="margin:2px 0 0 0; color:var(--ink-soft); font-size:11px;">${escapeHtml(ann.content || '')}</p>
            </div>
          `
            )
            .join('')}
        </div>
      </div>
    `;
  }

  container.innerHTML = `
    <!-- Card 1: Attendance Overview -->
    <div class="dash-card" id="sec-attendance">
      <div class="dash-card-header">
        <div>
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>
            Attendance Overview
          </h2>
          <p class="dash-card-subtitle">Calculated from verified period-by-period class records</p>
        </div>
        <span style="font-size:12px; font-weight:600; color:var(--gold-deep);">${streak > 0 ? `🔥 ${streak}-day streak` : ''}</span>
      </div>

      <div class="dash-attendance-body">
        <div class="dash-gauge-wrap">
          <svg class="dash-gauge-svg" viewBox="0 0 100 100">
            <circle class="dash-gauge-bg" cx="50" cy="50" r="${radius}" />
            <circle class="dash-gauge-val" cx="50" cy="50" r="${radius}" style="stroke-dasharray: ${strokeDash} ${circ}; stroke: ${isBelow80 ? 'var(--gold-deep)' : 'var(--gold)'};" />
          </svg>
          <div class="dash-gauge-center">
            <div class="dash-gauge-pct">${pct}%</div>
            <div class="dash-gauge-lbl">Overall</div>
          </div>
        </div>

        <div class="dash-attendance-details">
          <div class="dash-stats-row">
            <div class="dash-stat-pill">
              <div class="dash-stat-pill-num">${attended}</div>
              <div class="dash-stat-pill-lbl">Attended</div>
            </div>
            <div class="dash-stat-pill">
              <div class="dash-stat-pill-num">${conducted}</div>
              <div class="dash-stat-pill-lbl">Conducted</div>
            </div>
            <div class="dash-stat-pill">
              <div class="dash-stat-pill-num">${missed}</div>
              <div class="dash-stat-pill-lbl">Missed</div>
            </div>
          </div>

          <div class="dash-threshold-alert ${isBelow80 ? 'is-warning' : 'is-safe'}">
            <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              ${
                isBelow80
                  ? '<path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>'
                  : '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/>'
              }
            </svg>
            <span>${
              isBelow80
                ? `Below 80% minimum threshold · ${warnings[0]?.message || 'Action required'}`
                : 'Good Standing · Above 80% statutory threshold'
            }</span>
          </div>
        </div>
      </div>

      ${subjectsHtml}
    </div>

    <!-- Card 2: Productivity & Daily Goals -->
    <div class="dash-card" id="sec-productivity">
      <div class="dash-card-header">
        <div>
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/></svg>
            Daily Study Goals
          </h2>
          <p class="dash-card-subtitle">${completedGoalsCount} of ${goals.length} goals completed today</p>
        </div>
        <button type="button" class="dash-action-btn is-gold" id="btn-quick-timer" style="padding:6px 10px; font-size:11px;">
          ⏱ Focus 25m
        </button>
      </div>

      <div class="dash-goal-input-wrap">
        <input type="text" id="new-goal-title" class="dash-goal-input" placeholder="+ Add a study goal for today…" aria-label="New Goal" />
        <button type="button" id="btn-add-goal" class="dash-goal-add-btn">Add Goal</button>
      </div>

      <div class="dash-goal-list" id="dash-goals-container">
        ${goalsHtml}
      </div>
    </div>

    <!-- Card 3: Upcoming Assignments -->
    <div class="dash-card" id="sec-assignments">
      <div class="dash-card-header">
        <div>
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>
            Assignments & Tasks
          </h2>
          <p class="dash-card-subtitle">Due dates and coursework submission status</p>
        </div>
      </div>
      ${assignHtml}
    </div>

    ${annHtml}
  `;

  setupGoalsInteractions();
}

function renderRightPage(timetable, data, notifs) {
  const container = document.getElementById('dash-right-content');
  if (!container) return;

  const daysOfWeek = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
  const today = new Date();
  const currentDayIdx = today.getDay();

  // Weekly Ribbon
  const ribbonHtml = `
    <div class="dash-week-ribbon">
      ${daysOfWeek
        .map((dayName, idx) => {
          const diff = idx - currentDayIdx;
          const d = new Date(today);
          d.setDate(today.getDate() + diff);
          const isToday = idx === currentDayIdx;
          return `
          <div class="dash-week-day ${isToday ? 'is-today' : ''}" title="${dayName}, ${d.getDate()}">
            <div class="dash-week-name">${dayName}</div>
            <div class="dash-week-num">${d.getDate()}</div>
          </div>
        `;
        })
        .join('')}
    </div>
  `;

  // Timetable periods
  let periodsHtml = '';
  const nowMinutes = today.getHours() * 60 + today.getMinutes();

  if (timetable && timetable.length > 0) {
    periodsHtml = `
      <div class="dash-periods-timeline">
        ${timetable
          .map((period) => {
            const [sH, sM] = (period.start_time || '09:00').split(':').map(Number);
            const [eH, eM] = (period.end_time || '10:00').split(':').map(Number);
            const startMin = sH * 60 + sM;
            const endMin = eH * 60 + eM;

            let cardState = 'is-upcoming';
            if (nowMinutes >= endMin) cardState = 'is-past';
            else if (nowMinutes >= startMin && nowMinutes < endMin) cardState = 'is-current';

            return `
            <div class="dash-period-card ${cardState}">
              <div class="dash-period-time">
                <span>${period.start_time}</span>
                <span class="dash-period-time-end">${period.end_time}</span>
              </div>
              <div class="dash-period-bar"></div>
              <div class="dash-period-info">
                <div class="dash-period-title">${escapeHtml(period.subject || period.class_name)}</div>
                <div class="dash-period-meta">
                  <span>${period.room ? `📍 ${escapeHtml(period.room)}` : '📍 Main Hall'}</span>
                  <span>${period.teacher_name ? `👨‍🏫 ${escapeHtml(period.teacher_name)}` : ''}</span>
                </div>
              </div>
              <div>
                <span class="dash-badge ${cardState === 'is-current' ? 'dash-badge-pending' : 'dash-badge-submitted'}">
                  ${cardState === 'is-current' ? 'Live Now' : cardState === 'is-past' ? 'Finished' : 'Upcoming'}
                </span>
              </div>
            </div>
          `;
          })
          .join('')}
      </div>
    `;
  } else {
    periodsHtml = `
      <div style="text-align:center; padding:32px 16px; background:var(--tint); border-radius:8px; border:1px solid var(--rule);">
        <svg viewBox="0 0 24 24" width="32" height="32" fill="none" stroke="var(--ink-soft)" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" style="margin-bottom:8px;"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>
        <p style="font-size:13px; font-weight:600; margin:0 0 4px 0; color:var(--ink);">No Scheduled Classes Today</p>
        <p style="font-size:12px; color:var(--ink-soft); margin:0;">Use this time for revision, daily goals, and assignment preparation.</p>
      </div>
    `;
  }

  // Next 7 days agenda / events
  let agendaHtml = '';
  const agendaList = data?.next_7_days_agenda || [];
  if (agendaList.length > 0) {
    agendaHtml = `
      <div class="dash-events-list">
        ${agendaList
          .slice(0, 3)
          .map((item) => {
            const d = new Date(item.date || Date.now());
            const monthName = d.toLocaleString('en-US', { month: 'short' });
            return `
            <div class="dash-event-item">
              <div class="dash-event-date-box">
                <div class="dash-event-date-month">${monthName}</div>
                <div class="dash-event-date-day">${d.getDate()}</div>
              </div>
              <div class="dash-event-body">
                <div class="dash-event-title">${escapeHtml(item.title || item.subject || 'Academic Event')}</div>
                <div class="dash-event-desc">${escapeHtml(item.type || 'Event')} · ${escapeHtml(item.time || 'All day')}</div>
              </div>
            </div>
          `;
          })
          .join('')}
      </div>
    `;
  } else {
    agendaHtml = `<p style="font-size:12px; color:var(--ink-soft); margin:6px 0;">No upcoming deadlines or exams this week.</p>`;
  }

  // Notifications feed
  let notifsHtml = '';
  if (notifs.length > 0) {
    notifsHtml = `
      <div style="display:flex; flex-direction:column; gap:6px; max-height:120px; overflow-y:auto;">
        ${notifs
          .slice(0, 3)
          .map(
            (n) => `
          <div style="font-size:12px; padding:6px 10px; border-radius:6px; background:var(--tint); display:flex; align-items:center; justify-content:space-between;">
            <div>
              <span style="font-weight:600; color:var(--ink);">${escapeHtml(n.title)}</span>
              <p style="margin:2px 0 0 0; color:var(--ink-soft); font-size:11px;">${escapeHtml(n.message || n.body || '')}</p>
            </div>
            ${!n.is_read ? '<span style="width:8px; height:8px; border-radius:50%; background:var(--gold); flex-shrink:0;"></span>' : ''}
          </div>
        `
          )
          .join('')}
      </div>
    `;
  } else {
    notifsHtml = `<p style="font-size:12px; color:var(--ink-soft); margin:4px 0;">You're up to date! No unread notifications.</p>`;
  }

  container.innerHTML = `
    <!-- Timetable Planner Card -->
    <div class="dash-card" id="sec-timetable">
      <div class="dash-planner-header">
        <div>
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>
            Today's Activities & Timetable
          </h2>
          <p class="dash-card-subtitle">Scheduled academic periods and lecture halls</p>
        </div>
      </div>

      ${ribbonHtml}
      ${periodsHtml}
    </div>

    <!-- Upcoming Events Card -->
    <div class="dash-card">
      <div class="dash-card-header">
        <h2 class="dash-card-title">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>
          Main Events & Deadlines
        </h2>
      </div>
      ${agendaHtml}
    </div>

    <!-- Notifications Center Card -->
    <div class="dash-card" id="sec-notifications">
      <div class="dash-card-header">
        <h2 class="dash-card-title">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/></svg>
          Notification Center
        </h2>
        <button type="button" id="dash-btn-mark-all" style="background:none; border:none; font-size:11px; color:var(--btn); cursor:pointer; font-weight:600;">Mark all read</button>
      </div>
      ${notifsHtml}
    </div>

    <!-- Quick Actions Bar -->
    <div class="dash-quick-actions">
      <button type="button" class="dash-action-btn is-gold" id="btn-quick-leave">
        <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="12" y1="18" x2="12" y2="12"/><line x1="9" y1="15" x2="15" y2="15"/></svg>
        <span>Apply Leave</span>
      </button>
      <button type="button" class="dash-action-btn" id="btn-quick-timer-right">
        <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>
        <span>Focus Timer</span>
      </button>
      <button type="button" class="dash-action-btn" id="btn-quick-refresh" style="background:var(--tint); color:var(--ink);">
        <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 4 23 10 17 10"/><polyline points="1 20 1 14 7 14"/><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"/></svg>
        <span>Sync</span>
      </button>
    </div>
  `;

  setupRightInteractions();
}

function setupGoalsInteractions() {
  const addBtn = document.getElementById('btn-add-goal');
  const input = document.getElementById('new-goal-title');
  const container = document.getElementById('dash-goals-container');

  if (addBtn && input) {
    addBtn.addEventListener('click', async () => {
      const title = input.value.trim();
      if (!title) return;
      addBtn.disabled = true;
      try {
        const newGoal = await api.createGoal(activeToken, { title });
        dailyGoals.push(newGoal);
        input.value = '';
        renderLeftPage(dashboardData, dailyGoals, dashboardData?.pending_assignments || []);
      } catch (err) {
        alert(err.message || 'Failed to add goal');
      } finally {
        addBtn.disabled = false;
      }
    });

    input.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        addBtn.click();
      }
    });
  }

  if (container) {
    container.addEventListener('change', async (e) => {
      if (e.target && e.target.classList.contains('dash-goal-cb')) {
        const item = e.target.closest('.dash-goal-item');
        const goalId = item?.dataset?.goalId;
        if (!goalId) return;

        const isChecked = e.target.checked;
        item.classList.toggle('is-done', isChecked);

        try {
          if (isChecked) {
            await api.completeGoal(activeToken, goalId);
          } else {
            await api.reopenGoal(activeToken, goalId);
          }
          const g = dailyGoals.find((x) => x.id === goalId);
          if (g) g.is_completed = isChecked;
        } catch (err) {
          e.target.checked = !isChecked;
          item.classList.toggle('is-done', !isChecked);
          alert(err.message || 'Failed to update goal');
        }
      }
    });
  }

  // Quick timer button
  const timerBtn = document.getElementById('btn-quick-timer');
  if (timerBtn) {
    timerBtn.addEventListener('click', () => {
      openTimerModal();
    });
  }
}

function setupRightInteractions() {
  const btnLeave = document.getElementById('btn-quick-leave');
  if (btnLeave) {
    btnLeave.addEventListener('click', () => {
      openLeaveModal();
    });
  }

  const btnTimerRight = document.getElementById('btn-quick-timer-right');
  if (btnTimerRight) {
    btnTimerRight.addEventListener('click', () => {
      openTimerModal();
    });
  }

  const btnSync = document.getElementById('btn-quick-refresh');
  if (btnSync) {
    btnSync.addEventListener('click', () => {
      refreshDashboardData();
    });
  }

  const btnMarkAll = document.getElementById('dash-btn-mark-all');
  if (btnMarkAll) {
    btnMarkAll.addEventListener('click', async () => {
      try {
        await api.markAllNotificationsRead(activeToken);
        const notifBadge = document.getElementById('dash-notif-count');
        if (notifBadge) notifBadge.style.display = 'none';
        btnMarkAll.textContent = 'All marked read';
        btnMarkAll.disabled = true;
      } catch (err) {
        console.error('Failed to mark all read:', err);
      }
    });
  }
}

function setupGlobalActions() {
  // Theme toggle
  const themeBtn = document.getElementById('dash-btn-theme');
  if (themeBtn) {
    themeBtn.addEventListener('click', () => {
      const root = document.documentElement;
      const current = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
      root.setAttribute('data-theme', current);
      try { localStorage.setItem('tempest-theme', current); } catch (e) {}
    });
  }

  // Sign out
  const signoutBtn = document.getElementById('dash-btn-signout');
  if (signoutBtn) {
    signoutBtn.addEventListener('click', () => {
      try {
        localStorage.removeItem('tempest_access_token');
        localStorage.removeItem('tempest_user');
        sessionStorage.removeItem('tempest_token');
        sessionStorage.removeItem('tempest_user');
      } catch (e) {}

      const dashStage = document.getElementById('app-dashboard');
      const loginStage = document.getElementById('stage');
      if (dashStage) dashStage.hidden = true;
      if (loginStage) loginStage.hidden = false;

      window.location.reload();
    });
  }

  // Refresh top button
  const refreshTop = document.getElementById('dash-btn-refresh');
  if (refreshTop) {
    refreshTop.addEventListener('click', () => {
      refreshDashboardData();
    });
  }

  // Tabs scroll & filter
  const tabBtns = document.querySelectorAll('.dash-tab-btn');
  tabBtns.forEach((btn) => {
    btn.addEventListener('click', () => {
      tabBtns.forEach((b) => b.classList.remove('is-active'));
      btn.classList.add('is-active');

      const target = btn.dataset.tab;
      const sec = document.getElementById(`sec-${target}`);
      if (sec) {
        sec.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    });
  });

  // Leave modal handlers
  const leaveModal = document.getElementById('dash-leave-modal');
  const leaveClose = document.getElementById('dash-leave-close');
  const leaveCancel = document.getElementById('dash-leave-cancel');
  const leaveForm = document.getElementById('dash-leave-form');

  if (leaveClose) leaveClose.addEventListener('click', () => (leaveModal.hidden = true));
  if (leaveCancel) leaveCancel.addEventListener('click', () => (leaveModal.hidden = true));

  if (leaveForm) {
    leaveForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      const statusEl = document.getElementById('dash-leave-status');
      const submitBtn = document.getElementById('dash-leave-submit');

      const classId = document.getElementById('leave-class-select').value;
      const startDate = document.getElementById('leave-start-date').value;
      const endDate = document.getElementById('leave-end-date').value;
      const reason = document.getElementById('leave-reason').value.trim();

      if (!classId || !startDate || !endDate || !reason) {
        if (statusEl) {
          statusEl.style.color = 'var(--danger)';
          statusEl.textContent = 'Please fill out all required fields.';
        }
        return;
      }

      submitBtn.disabled = true;
      submitBtn.textContent = 'Submitting…';
      if (statusEl) statusEl.textContent = '';

      try {
        await api.submitLeaveRequest(activeToken, {
          class_group_id: classId,
          start_date: startDate,
          end_date: endDate,
          reason,
        });

        if (statusEl) {
          statusEl.style.color = '#2E7D32';
          statusEl.textContent = 'Leave request submitted successfully!';
        }

        setTimeout(() => {
          leaveModal.hidden = true;
          leaveForm.reset();
          refreshDashboardData();
        }, 1200);
      } catch (err) {
        if (statusEl) {
          statusEl.style.color = 'var(--danger)';
          statusEl.textContent = err.message || 'Failed to submit leave request';
        }
      } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = 'Submit Request';
      }
    });
  }

  // Timer modal handlers
  const timerModal = document.getElementById('dash-timer-modal');
  const timerClose = document.getElementById('dash-timer-close');
  const timerStartBtn = document.getElementById('dash-timer-start-btn');
  const timerResetBtn = document.getElementById('dash-timer-reset-btn');

  if (timerClose) timerClose.addEventListener('click', () => (timerModal.hidden = true));

  if (timerStartBtn) {
    timerStartBtn.addEventListener('click', () => {
      if (timerIsRunning) {
        // Pause
        clearInterval(pomodoroTimer);
        timerIsRunning = false;
        timerStartBtn.textContent = 'Resume Session';
      } else {
        // Start
        timerIsRunning = true;
        timerStartBtn.textContent = 'Pause Session';
        pomodoroTimer = setInterval(() => {
          if (timerSecondsRemaining > 0) {
            timerSecondsRemaining--;
            updateTimerDisplay();
          } else {
            clearInterval(pomodoroTimer);
            timerIsRunning = false;
            timerStartBtn.textContent = 'Session Complete! 🎉';
            timerStartBtn.disabled = true;
          }
        }, 1000);
      }
    });
  }

  if (timerResetBtn) {
    timerResetBtn.addEventListener('click', () => {
      clearInterval(pomodoroTimer);
      timerIsRunning = false;
      timerSecondsRemaining = 25 * 60;
      updateTimerDisplay();
      if (timerStartBtn) {
        timerStartBtn.textContent = 'Start Session';
        timerStartBtn.disabled = false;
      }
    });
  }
}

function openLeaveModal() {
  const modal = document.getElementById('dash-leave-modal');
  if (!modal) return;
  modal.hidden = false;

  const today = new Date().toISOString().split('T')[0];
  const startInp = document.getElementById('leave-start-date');
  const endInp = document.getElementById('leave-end-date');
  if (startInp) startInp.value = today;
  if (endInp) endInp.value = today;
}

function openTimerModal() {
  const modal = document.getElementById('dash-timer-modal');
  if (modal) modal.hidden = false;
}

function updateTimerDisplay() {
  const clock = document.getElementById('dash-timer-clock');
  if (!clock) return;
  const mins = Math.floor(timerSecondsRemaining / 60);
  const secs = timerSecondsRemaining % 60;
  clock.textContent = `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

function populateClassesDropdown() {
  const select = document.getElementById('leave-class-select');
  if (!select) return;

  if (myClasses.length === 0) {
    select.innerHTML = '<option value="">No enrolled classes found</option>';
    return;
  }

  select.innerHTML =
    '<option value="">Select an enrolled class…</option>' +
    myClasses
      .map(
        (c) => `
      <option value="${c.class_id || c.id}">${escapeHtml(c.class_name || c.name)} (${escapeHtml(c.subject || 'Course')})</option>
    `
      )
      .join('');
}

function formatDateShort(dateStr) {
  if (!dateStr) return 'TBA';
  try {
    const d = new Date(dateStr);
    return d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short' });
  } catch (e) {
    return dateStr;
  }
}

function escapeHtml(str) {
  if (!str) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

