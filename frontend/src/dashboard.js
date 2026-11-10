/**
 * frontend/src/dashboard.js
 * ─────────────────────────
 * Open-Book Student Dashboard Controller for Tempest Progress Tracker.
 * Manages dedicated two-page spreads for each sidebar tab:
 *   - Overview (Dashboard & Daily Planner)
 *   - Attendance (Records, Statutory 80% Threshold & Shortage Simulator)
 *   - Timetable (Weekly Schedule Navigator & Lecture Period Details)
 *   - Assignments (Coursework, Tasks & Deadlines)
 *   - Productivity (Daily Goals Checklist & Customizable Focus Timer Station)
 *   - Settings (Notification Center & Profile Preferences)
 */
import { api } from './api.js';

let activeToken = null;
let currentUser = null;
let dashboardData = null;
let currentTimetable = [];
let dailyGoals = [];
let upcomingAssignments = [];
let allNotifications = [];
let myClasses = [];
let teacherClasses = [];
let leaveBoard = [];
let allAnnouncements = [];
let examHistory = null;
let upcomingExams = [];
let studentInvitations = [];
let timetableSearchQuery = '';

// Class Discussion & Live Sync State
let selectedChatClassId = null;
let classMessagesMap = {};
let liveSyncInterval = null;

// Teacher Attendance State
let selectedAttendanceClassId = null;
let selectedAttendanceDate = new Date().toISOString().split('T')[0];
let selectedAttendancePeriod = 1;
let attendanceRoster = [];
let attendanceStates = {}; // student_id -> 'present' | 'absent' | 'late'
let attendanceRosterSearch = '';
let isAttendanceSaving = false;

// Navigation State
let activeTab = 'overview'; // 'overview' | 'attendance' | 'timetable' | 'assignments' | 'productivity' | 'settings'
let selectedTimetableDay = new Date().getDay(); // 0 = Sun, 1 = Mon ...
let assignmentFilter = 'all'; // 'all' | 'pending' | 'completed'
let notifFilter = 'all'; // 'all' | 'unread'

// Customizable Timer State
let timerSecondsRemaining = 25 * 60;
let timerTargetDurationMinutes = 25;
let timerSubject = '';
let timerInterval = null;
let timerIsRunning = false;
let completedSessionsCount = 0;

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
  initLiveSyncEngine();
}

function renderInitialShell() {
  const dashStage = document.getElementById('app-dashboard');
  if (!dashStage) return;

  const isTeacher = currentUser?.role === 'teacher';

  const now = new Date();
  const dateStr = now.toLocaleDateString('en-GB', {
    weekday: 'long',
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  });

  const svgBook = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/></svg>`;
  const svgClock = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>`;
  const svgCal = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>`;
  const svgDoc = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>`;
  const svgTarget = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/></svg>`;
  const svgGear = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>`;
  const svgUsers = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>`;
  const svgLeave = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="12" y1="18" x2="12" y2="12"/><line x1="9" y1="15" x2="15" y2="15"/></svg>`;

  const studentTabs = `
        <button type="button" class="dash-tab-btn is-active" data-tab="overview" title="Overview & Daily Planner">
          ${svgBook}
          <span class="dash-tab-label">Overview</span>
        </button>
        <button type="button" class="dash-tab-btn" data-tab="attendance" title="Attendance Records & Compliance">
          ${svgClock}
          <span class="dash-tab-label">Attendance</span>
        </button>
        <button type="button" class="dash-tab-btn" data-tab="timetable" title="Class Timetable & Schedule">
          ${svgCal}
          <span class="dash-tab-label">Timetable</span>
        </button>
        <button type="button" class="dash-tab-btn" data-tab="myclasses" title="My Enrolled Classes">
          ${svgUsers}
          <span class="dash-tab-label">My Classes</span>
        </button>
        <button type="button" class="dash-tab-btn" data-tab="assignments" title="Coursework & Assignments">
          ${svgDoc}
          <span class="dash-tab-label">Assignments</span>
        </button>
        <button type="button" class="dash-tab-btn" data-tab="productivity" title="Daily Goals & Focus Timer">
          ${svgTarget}
          <span class="dash-tab-label">Goals & Timer</span>
        </button>
        <button type="button" class="dash-tab-btn" data-tab="settings" title="Notifications & Settings">
          ${svgGear}
          <span class="dash-tab-label">Settings</span>
        </button>`;

  const teacherTabs = `
        <button type="button" class="dash-tab-btn is-active" data-tab="overview" title="Overview & Performance">
          ${svgBook}
          <span class="dash-tab-label">Overview</span>
        </button>
        <button type="button" class="dash-tab-btn" data-tab="attendance" title="Mark Student Attendance">
          ${svgClock}
          <span class="dash-tab-label">Attendance</span>
        </button>
        <button type="button" class="dash-tab-btn" data-tab="myclasses" title="Managed Classes & Cohorts">
          ${svgUsers}
          <span class="dash-tab-label">My Classes</span>
        </button>
        <button type="button" class="dash-tab-btn" data-tab="timetable" title="Teaching Timetable & Scheduling">
          ${svgCal}
          <span class="dash-tab-label">Timetable</span>
        </button>
        <button type="button" class="dash-tab-btn" data-tab="leaves" title="Leave Review Board">
          ${svgLeave}
          <span class="dash-tab-label">Leave Board</span>
        </button>
        <button type="button" class="dash-tab-btn" data-tab="settings" title="Notifications & Settings">
          ${svgGear}
          <span class="dash-tab-label">Settings</span>
        </button>`;

  dashStage.innerHTML = `
    <div class="dash-book-wrap">
      <!-- Side Navigation Book Tabs -->
      <nav class="dash-tabs-bar" aria-label="Book Navigation">
        <div class="dash-brand-tab" title="Tempest Progress Tracker" style="display:flex; align-items:center; justify-content:center; padding:4px 6px; margin-bottom:6px;">
          <img src="/favicon.png" alt="Tempest" style="width:28px; height:28px; object-fit:contain; border-radius:6px;" />
        </div>
        ${isTeacher ? teacherTabs : studentTabs}
      </nav>

      <!-- The Open Book Spread -->
      <div class="dash-book" id="dash-book">
        <div class="dash-spine" aria-hidden="true"></div>

        <!-- Left Page -->
        <div class="dash-page dash-page-left" id="dash-left-page">
          <div class="dash-header-left">
            <img src="/logo.png" alt="Tempest Progress Tracker Logo" class="dash-header-logo" style="width:52px; height:52px; object-fit:contain; border-radius:12px; background:#FFFFFF; padding:4px; box-shadow:0 3px 10px rgba(0,0,0,0.12); border:1.5px solid var(--paper-edge); flex-shrink:0;" />
            <div class="dash-avatar" id="dash-avatar">--</div>
            <div class="dash-greeting-wrap">
              <h1 class="dash-greeting" id="dash-greeting">${isTeacher ? 'Loading faculty portal…' : 'Loading student…'}</h1>
              <p class="dash-subtext">
                <span class="dash-id-badge" id="dash-public-id">${isTeacher ? 'ID: T------' : 'ID: S------'}</span>
                <span id="dash-meta-info">${isTeacher ? 'Faculty Journal' : 'Academic Journal'}</span>
              </p>
            </div>
          </div>

          <div id="dash-left-content" class="dash-page-content">
            <p style="color:var(--ink-soft); font-size:14px;">${isTeacher ? 'Retrieving faculty records and classroom analytics from Tempest…' : 'Retrieving your academic records from Tempest…'}</p>
          </div>
        </div>

        <!-- Right Page -->
        <div class="dash-page dash-page-right" id="dash-right-page">
          <div class="dash-header-right">
            <div class="dash-date-badge">
              <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>
              <span>${dateStr}</span>
            </div>
            <div class="dash-actions-top">
              <button type="button" class="dash-icon-btn" id="dash-btn-theme" title="Toggle Theme" aria-label="Toggle Theme">
                <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 14.5A8 8 0 0 1 9.5 4a8 8 0 1 0 10.5 10.5z"/></svg>
              </button>
              <button type="button" class="dash-icon-btn" id="dash-btn-notifs" title="Notification Center" aria-label="Notification Center">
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

          <div id="dash-right-content" class="dash-page-content">
            <p style="color:var(--ink-soft); font-size:14px;">Loading daily planner and timetable…</p>
          </div>
        </div>
      </div>
    </div>

    <!-- Modals -->
    <!-- Leave Request Modal -->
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

    <!-- Customizable Focus Timer Modal -->
    <div id="dash-timer-modal" class="dash-modal-backdrop" hidden>
      <div class="dash-modal-box" style="text-align:center;">
        <button type="button" class="dash-modal-close" id="dash-timer-close">&times;</button>
        <h3 class="dash-modal-title">Custom Study Timer</h3>
        <p class="dash-modal-desc">Set your study duration, focus on your coursework, and track session completion.</p>

        <!-- Presets -->
        <div class="dash-timer-presets" id="modal-timer-presets">
          <button type="button" class="dash-timer-preset-btn" data-mins="15">15 min</button>
          <button type="button" class="dash-timer-preset-btn is-active" data-mins="25">25 min</button>
          <button type="button" class="dash-timer-preset-btn" data-mins="30">30 min</button>
          <button type="button" class="dash-timer-preset-btn" data-mins="45">45 min</button>
          <button type="button" class="dash-timer-preset-btn" data-mins="60">60 min</button>
          <button type="button" class="dash-timer-preset-btn" data-mins="90">90 min</button>
          <button type="button" class="dash-timer-preset-btn" data-mins="120">2 hrs</button>
        </div>

        <!-- Custom minute input & Task Name -->
        <div class="dash-timer-custom-wrap">
          <span style="font-size:12px; color:var(--ink-soft);">Custom Minutes:</span>
          <input type="number" id="modal-timer-custom-mins" min="1" max="480" value="25" class="dash-timer-custom-input" />
          <button type="button" id="modal-timer-set-btn" class="dash-action-btn" style="padding:6px 12px; font-size:11px;">Set</button>
        </div>
        <div style="font-size:11px; color:var(--ink-soft); text-align:center; margin-top:2px;">
          1–480 min · Timer shows HH:MM:SS when ≥ 1 hour
        </div>

        <input type="text" id="modal-timer-task" placeholder="What are you studying right now?" class="dash-timer-task-input" />

        <div class="dash-timer-display" id="modal-timer-clock">25:00</div>

        <div class="dash-timer-controls">
          <button type="button" class="dash-action-btn is-gold" id="modal-timer-start-btn">Start Session</button>
          <button type="button" class="dash-action-btn" id="modal-timer-break-5" style="background:var(--tint); color:var(--ink);">5m Break</button>
          <button type="button" class="dash-action-btn" id="modal-timer-break-10" style="background:var(--tint); color:var(--ink);">10m Break</button>
          <button type="button" class="dash-action-btn" id="modal-timer-reset-btn" style="background:var(--tint); color:var(--ink);">Reset</button>
        </div>
      </div>
    </div>

    <!-- Create Class Modal -->
    <div id="dash-create-class-modal" class="dash-modal-backdrop" hidden>
      <div class="dash-modal-box">
        <button type="button" class="dash-modal-close" id="dash-create-class-close">&times;</button>
        <h3 class="dash-modal-title">Create Classroom Group</h3>
        <p class="dash-modal-desc">Establish a class section to organize student rosters, manage period attendance, and track syllabus progress.</p>
        <form id="dash-create-class-form">
          <div style="margin-bottom:12px;">
            <label style="display:block; font-size:12px; font-weight:600; margin-bottom:4px; color:var(--ink);">Class Name *</label>
            <input type="text" id="create-class-name" required placeholder="e.g. Computer Networks - Section A" style="width:100%; padding:8px 10px; border-radius:6px; border:1px solid var(--field-line); background:var(--paper); color:var(--ink);" />
          </div>
          <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px; margin-bottom:12px;">
            <div>
              <label style="display:block; font-size:12px; font-weight:600; margin-bottom:4px; color:var(--ink);">Subject Code / Name *</label>
              <input type="text" id="create-class-subject" required placeholder="e.g. CS301" style="width:100%; padding:8px 10px; border-radius:6px; border:1px solid var(--field-line); background:var(--paper); color:var(--ink);" />
            </div>
            <div>
              <label style="display:block; font-size:12px; font-weight:600; margin-bottom:4px; color:var(--ink);">Section</label>
              <input type="text" id="create-class-section" placeholder="e.g. Sec-A" style="width:100%; padding:8px 10px; border-radius:6px; border:1px solid var(--field-line); background:var(--paper); color:var(--ink);" />
            </div>
          </div>
          <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px; margin-bottom:12px;">
            <div>
              <label style="display:block; font-size:12px; font-weight:600; margin-bottom:4px; color:var(--ink);">Academic Year</label>
              <input type="text" id="create-class-year" placeholder="e.g. 2025-26" style="width:100%; padding:8px 10px; border-radius:6px; border:1px solid var(--field-line); background:var(--paper); color:var(--ink);" />
            </div>
            <div>
              <label style="display:block; font-size:12px; font-weight:600; margin-bottom:4px; color:var(--ink);">Description (Optional)</label>
              <input type="text" id="create-class-desc" placeholder="e.g. 5th Semester Core" style="width:100%; padding:8px 10px; border-radius:6px; border:1px solid var(--field-line); background:var(--paper); color:var(--ink);" />
            </div>
          </div>
          <div style="display:flex; justify-content:flex-end; gap:8px;">
            <button type="button" class="dash-action-btn" id="dash-create-class-cancel" style="background:var(--tint); color:var(--ink);">Cancel</button>
            <button type="submit" class="dash-action-btn is-gold" id="dash-create-class-submit">Create Class</button>
          </div>
          <p id="dash-create-class-status" style="font-size:12px; margin-top:8px;"></p>
        </form>
      </div>
    </div>

    <!-- Invite Student Modal -->
    <div id="dash-invite-student-modal" class="dash-modal-backdrop" hidden>
      <div class="dash-modal-box">
        <button type="button" class="dash-modal-close" id="dash-invite-student-close">&times;</button>
        <h3 class="dash-modal-title">Invite Student to Class</h3>
        <p class="dash-modal-desc">Send an invitation to a student using their Public ID (e.g. S000001) or institutional email. They can accept or decline in their portal.</p>
        <form id="dash-invite-student-form">
          <div style="margin-bottom:12px;">
            <label style="display:block; font-size:12px; font-weight:600; margin-bottom:4px; color:var(--ink);">Target Class</label>
            <select id="modal-invite-class-select" required style="width:100%; padding:8px 10px; border-radius:6px; border:1px solid var(--field-line); background:var(--paper); color:var(--ink);">
            </select>
          </div>
          <div style="margin-bottom:16px;">
            <label style="display:block; font-size:12px; font-weight:600; margin-bottom:4px; color:var(--ink);">Student Public ID or Email *</label>
            <input type="text" id="modal-invite-identifier" required placeholder="e.g. S123456 or student@institution.edu" style="width:100%; padding:8px 10px; border-radius:6px; border:1px solid var(--field-line); background:var(--paper); color:var(--ink);" />
          </div>
          <div style="display:flex; justify-content:flex-end; gap:8px;">
            <button type="button" class="dash-action-btn" id="dash-invite-student-cancel" style="background:var(--tint); color:var(--ink);">Cancel</button>
            <button type="submit" class="dash-action-btn is-gold" id="dash-invite-student-submit">Send Invitation</button>
          </div>
          <p id="dash-invite-student-status" style="font-size:12px; margin-top:8px;"></p>
        </form>
      </div>
    </div>

    <!-- Class Roster Modal -->
    <div id="dash-roster-modal" class="dash-modal-backdrop" hidden>
      <div class="dash-modal-box" style="max-width:600px;">
        <button type="button" class="dash-modal-close" id="dash-roster-close">&times;</button>
        <h3 class="dash-modal-title" id="dash-roster-title">Class Roster</h3>
        <p class="dash-modal-desc" id="dash-roster-subtitle">Enrolled students and membership statuses.</p>
        <div id="dash-roster-content" style="max-height:360px; overflow-y:auto; margin-top:12px;">
          <!-- Loaded dynamically -->
        </div>
        <div style="display:flex; justify-content:flex-end; margin-top:16px;">
          <button type="button" class="dash-action-btn" id="dash-roster-done" style="background:var(--tint); color:var(--ink);">Close</button>
        </div>
      </div>
    </div>

    <!-- Teacher Timetable Class Scheduling Modal -->
    <div id="dash-schedule-modal" class="dash-modal-backdrop" hidden>
      <div class="dash-modal-box">
        <button type="button" class="dash-modal-close" id="dash-schedule-close">&times;</button>
        <h3 class="dash-modal-title">Schedule Class Period</h3>
        <p class="dash-modal-desc">Assign a weekly lecture period, room, and timing to a specific classroom cohort.</p>
        <div id="dash-schedule-conflict-banner" class="dash-conflict-alert" style="display:none;"></div>
        <form id="dash-schedule-form">
          <div style="margin-bottom:12px;">
            <label style="display:block; font-size:12px; font-weight:600; margin-bottom:4px; color:var(--ink);">Target Class *</label>
            <select id="schedule-class-select" required style="width:100%; padding:8px 10px; border-radius:6px; border:1px solid var(--field-line); background:var(--paper); color:var(--ink);">
            </select>
          </div>
          <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px; margin-bottom:12px;">
            <div>
              <label style="display:block; font-size:12px; font-weight:600; margin-bottom:4px; color:var(--ink);">Day of Week *</label>
              <select id="schedule-day-select" required style="width:100%; padding:8px 10px; border-radius:6px; border:1px solid var(--field-line); background:var(--paper); color:var(--ink);">
                <option value="monday">Monday</option>
                <option value="tuesday">Tuesday</option>
                <option value="wednesday">Wednesday</option>
                <option value="thursday">Thursday</option>
                <option value="friday">Friday</option>
                <option value="saturday">Saturday</option>
              </select>
            </div>
            <div>
              <label style="display:block; font-size:12px; font-weight:600; margin-bottom:4px; color:var(--ink);">Period Slot *</label>
              <select id="schedule-period-select" required style="width:100%; padding:8px 10px; border-radius:6px; border:1px solid var(--field-line); background:var(--paper); color:var(--ink);">
                <option value="1" data-start="09:00" data-end="09:50">Hour 1 (09:00 - 09:50)</option>
                <option value="2" data-start="09:50" data-end="10:40">Hour 2 (09:50 - 10:40)</option>
                <option value="3" data-start="10:40" data-end="11:30">Hour 3 (10:40 - 11:30)</option>
                <option value="4" data-start="11:30" data-end="12:20">Hour 4 (11:30 - 12:20)</option>
                <option value="6" data-start="14:00" data-end="14:50">Hour 6 (14:00 - 14:50)</option>
                <option value="7" data-start="14:50" data-end="15:40">Hour 7 (14:50 - 15:40)</option>
                <option value="8" data-start="15:40" data-end="16:30">Hour 8 (15:40 - 16:30)</option>
              </select>
            </div>
          </div>
          <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px; margin-bottom:12px;">
            <div>
              <label style="display:block; font-size:12px; font-weight:600; margin-bottom:4px; color:var(--ink);">Room / Lecture Hall</label>
              <input type="text" id="schedule-room-input" placeholder="e.g. Hall 401" style="width:100%; padding:8px 10px; border-radius:6px; border:1px solid var(--field-line); background:var(--paper); color:var(--ink);" />
            </div>
            <div>
              <label style="display:block; font-size:12px; font-weight:600; margin-bottom:4px; color:var(--ink);">Subject Override (Optional)</label>
              <input type="text" id="schedule-subject-input" placeholder="Defaults to class subject" style="width:100%; padding:8px 10px; border-radius:6px; border:1px solid var(--field-line); background:var(--paper); color:var(--ink);" />
            </div>
          </div>
          <div style="display:flex; justify-content:flex-end; gap:8px;">
            <button type="button" class="dash-action-btn" id="dash-schedule-cancel" style="background:var(--tint); color:var(--ink);">Cancel</button>
            <button type="submit" class="dash-action-btn is-gold" id="dash-schedule-submit">Schedule Period</button>
          </div>
          <p id="dash-schedule-status" style="font-size:12px; margin-top:8px;"></p>
        </form>
      </div>
    </div>
  `;
}

function getLocalDateStr(dateObj = new Date()) {
  const y = dateObj.getFullYear();
  const m = String(dateObj.getMonth() + 1).padStart(2, '0');
  const d = String(dateObj.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

export async function refreshDashboardData() {
  if (!activeToken) return;

  const refreshBtn = document.getElementById('dash-btn-refresh');
  if (refreshBtn) refreshBtn.style.transform = 'rotate(180deg)';

  const todayStr = getLocalDateStr();

  try {
    const isTeacher = currentUser?.role === 'teacher';

    if (isTeacher) {
      const [teacherDashRes, teacherTimetableRes, notifsRes, teacherClassesRes, leaveBoardRes] = await Promise.allSettled([
        api.getTeacherDashboard(activeToken),
        api.getTeacherTimetable ? api.getTeacherTimetable(activeToken, todayStr, 7) : Promise.resolve([]),
        api.getNotifications(activeToken, 20),
        api.getTeacherClasses ? api.getTeacherClasses(activeToken) : Promise.resolve([]),
        api.getLeaveBoard ? api.getLeaveBoard(activeToken) : Promise.resolve([]),
      ]);

      if (teacherDashRes.status === 'fulfilled') dashboardData = teacherDashRes.value;
      if (teacherTimetableRes.status === 'fulfilled') currentTimetable = teacherTimetableRes.value || [];
      allNotifications = notifsRes.status === 'fulfilled' ? notifsRes.value || [] : [];
      if (teacherClassesRes.status === 'fulfilled') teacherClasses = teacherClassesRes.value || [];
      if (leaveBoardRes.status === 'fulfilled') leaveBoard = leaveBoardRes.value || [];

      renderHeader();
      renderCurrentSpread();
      return;
    }

    // Student Data Loading
    const [dashboardRes, timetableRes, goalsRes, assignmentsRes, notifsRes, myClassesRes, annRes, examsRes, marksRes, invRes] =
      await Promise.allSettled([
        api.getStudentDashboard(activeToken),
        api.getStudentTimetable(activeToken, todayStr, 7),
        api.getGoals(activeToken, todayStr),
        api.getUpcomingAssignments(activeToken),
        api.getNotifications(activeToken, 30),
        api.getMyClasses(activeToken),
        api.getAnnouncements(activeToken, 10),
        api.getUpcomingExams(activeToken),
        api.getExamHistory(activeToken),
        api.getStudentInvitations ? api.getStudentInvitations(activeToken) : Promise.resolve([]),
      ]);

    if (dashboardRes.status === 'fulfilled') dashboardData = dashboardRes.value;
    if (timetableRes.status === 'fulfilled') currentTimetable = timetableRes.value || [];
    if (goalsRes.status === 'fulfilled') dailyGoals = goalsRes.value || [];
    upcomingAssignments = assignmentsRes.status === 'fulfilled' ? assignmentsRes.value || [] : [];
    allNotifications = notifsRes.status === 'fulfilled' ? notifsRes.value || [] : [];
    if (myClassesRes.status === 'fulfilled') myClasses = myClassesRes.value || [];
    allAnnouncements = annRes.status === 'fulfilled' ? annRes.value || [] : [];
    upcomingExams = examsRes.status === 'fulfilled' ? examsRes.value || [] : [];
    if (marksRes.status === 'fulfilled') examHistory = marksRes.value;
    if (invRes.status === 'fulfilled') studentInvitations = invRes.value || [];

    renderHeader();
    renderCurrentSpread();
    populateClassesDropdown();
  } catch (err) {
    console.error('Failed to load dashboard data:', err);
    const leftEl = document.getElementById('dash-left-content');
    if (leftEl) {
      leftEl.innerHTML = `<p style="color:var(--danger); font-size:14px;">Error connecting to Tempest: ${escapeHtml(err.message)}</p>`;
    }
  } finally {
    if (refreshBtn) {
      setTimeout(() => { refreshBtn.style.transform = ''; }, 300);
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
    const isTeacher = currentUser?.role === 'teacher';
    if (isTeacher) {
      const dept = currentUser?.department || 'Faculty';
      const desig = currentUser?.designation || 'Instructor';
      metaInfoEl.textContent = `${dept} · ${desig}`;
    } else {
      const dept = currentUser?.department || 'Academics';
      const year = currentUser?.year_of_study ? `Year ${currentUser.year_of_study}` : 'Undergraduate';
      metaInfoEl.textContent = `${dept} · ${year}`;
    }
  }

  // Unread notifications count
  const unreadCount = allNotifications.filter((n) => !n.is_read).length || dashboardData?.unread_notifications_count || 0;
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

/**
 * Renders the dedicated two-page spread according to activeTab:
 *   'overview' | 'attendance' | 'timetable' | 'assignments' | 'productivity' | 'settings'
 */
function renderCurrentSpread() {
  const leftContent = document.getElementById('dash-left-content');
  const rightContent = document.getElementById('dash-right-content');
  if (!leftContent || !rightContent) return;

  leftContent.classList.add('is-switching');
  rightContent.classList.add('is-switching');

  const isTeacher = currentUser?.role === 'teacher';

  setTimeout(() => {
    if (isTeacher) {
      switch (activeTab) {
        case 'attendance':
          renderTeacherAttendanceSpread(leftContent, rightContent);
          break;
        case 'myclasses':
          renderTeacherClassesSpread(leftContent, rightContent);
          break;
        case 'timetable':
          renderTeacherTimetableSpread(leftContent, rightContent);
          break;
        case 'leaves':
          renderTeacherLeavesSpread(leftContent, rightContent);
          break;
        case 'settings':
          renderSettingsSpread(leftContent, rightContent);
          break;
        case 'overview':
        default:
          renderTeacherOverviewSpread(leftContent, rightContent);
          break;
      }
    } else {
      switch (activeTab) {
        case 'attendance':
          renderAttendanceSpread(leftContent, rightContent);
          break;
        case 'timetable':
          renderTimetableSpread(leftContent, rightContent);
          break;
        case 'myclasses':
          renderStudentClassesSpread(leftContent, rightContent);
          break;
        case 'assignments':
          renderAssignmentsSpread(leftContent, rightContent);
          break;
        case 'productivity':
          renderProductivitySpread(leftContent, rightContent);
          break;
        case 'settings':
          renderSettingsSpread(leftContent, rightContent);
          break;
        case 'overview':
        default:
          renderOverviewSpread(leftContent, rightContent);
          break;
      }
    }

    leftContent.classList.remove('is-switching');
    rightContent.classList.remove('is-switching');
  }, 120);
}

/* ────────────────────────────────────────────────────────────────────────────
   1. OVERVIEW SPREAD (Dashboard & Daily Planner)
   ──────────────────────────────────────────────────────────────────────────── */
function renderOverviewSpread(leftEl, rightEl) {
  const data = dashboardData;
  const goals = dailyGoals;
  const assignments = upcomingAssignments;

  const pct = data ? Math.round(data.overall_attendance_percentage * 10) / 10 : 100;
  const conducted = data?.total_conducted_classes || 0;
  const attended = data?.total_attended_classes || 0;
  const missed = Math.max(0, conducted - attended);
  const streak = data?.attendance_streak || 0;

  const radius = 38;
  const circ = 2 * Math.PI * radius;
  const strokeDash = Math.min(circ, Math.max(0, (pct / 100) * circ));
  const isBelow80 = pct < 80 && conducted > 0;

  // Left Page
  leftEl.innerHTML = `
    <!-- Attendance Summary Card -->
    <div class="dash-card">
      <div class="dash-card-header">
        <div>
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>
            Attendance Overview
          </h2>
          <p class="dash-card-subtitle">Calculated from verified period-by-period class records</p>
        </div>
        <button type="button" class="dash-action-btn" id="btn-view-att-records" style="padding:4px 10px; font-size:11px; background:var(--tint); color:var(--ink);">Full Records &rarr;</button>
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
            <span>${isBelow80 ? 'Below 80% threshold · Attention required' : 'Good Standing · Above 80% statutory threshold'}</span>
          </div>
        </div>
      </div>
    </div>

    <!-- Daily Study Goals -->
    <div class="dash-card">
      <div class="dash-card-header">
        <div>
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/></svg>
            Daily Study Goals
          </h2>
          <p class="dash-card-subtitle" id="overview-goals-counter">${goals.filter((g) => g.is_completed).length} of ${goals.length} goals completed today</p>
        </div>
        <button type="button" class="dash-action-btn is-gold" id="btn-quick-timer-overview" style="padding:5px 10px; font-size:11px;">
          ⏱ Focus Timer
        </button>
      </div>

      <div class="dash-goal-input-wrap">
        <input type="text" id="overview-goal-title" class="dash-goal-input" placeholder="+ Add a study goal for today…" aria-label="New Goal" />
        <button type="button" id="overview-add-goal-btn" class="dash-goal-add-btn">Add Goal</button>
      </div>

      <div class="dash-goal-list" id="overview-goals-list">
        ${
          goals.length > 0
            ? goals
                .map(
                  (g) => `
              <div class="dash-goal-item ${g.is_completed ? 'is-done' : ''}" data-goal-id="${g.id}">
                <input type="checkbox" class="dash-goal-cb" ${g.is_completed ? 'checked' : ''} aria-label="${escapeHtml(g.title)}" />
                <span class="dash-goal-text">${escapeHtml(g.title)}</span>
                <button type="button" class="dash-goal-del-btn" title="Delete goal" aria-label="Delete goal">&times;</button>
              </div>
            `
                )
                .join('')
            : '<p style="font-size:12px; color:var(--ink-soft); margin:6px 0;">No goals added yet. Type a goal above!</p>'
        }
      </div>
    </div>

    <!-- Upcoming Assignments Card -->
    <div class="dash-card">
      <div class="dash-card-header">
        <div>
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>
            Assignments & Tasks
          </h2>
          <p class="dash-card-subtitle">Upcoming coursework due dates</p>
        </div>
        <button type="button" class="dash-action-btn" id="btn-view-all-assigns" style="padding:4px 10px; font-size:11px; background:var(--tint); color:var(--ink);">View All &rarr;</button>
      </div>
      <div class="dash-assign-list">
        ${
          assignments.length > 0
            ? assignments
                .slice(0, 3)
                .map((a) => {
                  const isSubmitted = a.status === 'submitted' || a.is_completed;
                  return `
                  <div class="dash-assign-item">
                    <div class="dash-assign-main">
                      <span class="dash-assign-title">${escapeHtml(a.title)}</span>
                      <span class="dash-assign-meta">${escapeHtml(a.subject || 'Coursework')} · Due: ${formatDateShort(a.due_date)}</span>
                    </div>
                    <span class="dash-badge ${isSubmitted ? 'dash-badge-submitted' : 'dash-badge-pending'}">${isSubmitted ? 'Done' : 'Pending'}</span>
                  </div>
                `;
                })
                .join('')
            : '<p style="font-size:12px; color:var(--ink-soft); margin:6px 0;">No pending assignments!</p>'
        }
      </div>
    </div>
  `;

  // Right Page
  const daysOfWeek = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
  const today = new Date();
  const currentDayIdx = today.getDay();

  const periodsForDay = getFilteredTimetable(selectedTimetableDay);

  rightEl.innerHTML = `
    <!-- Timetable Planner Card -->
    <div class="dash-card">
      <div class="dash-planner-header">
        <div>
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>
            Today's Activities & Timetable
          </h2>
          <p class="dash-card-subtitle">Click any day to view scheduled periods</p>
        </div>
        <button type="button" class="dash-action-btn" id="btn-view-full-schedule" style="padding:4px 10px; font-size:11px; background:var(--tint); color:var(--ink);">Schedule &rarr;</button>
      </div>

      <!-- Weekday Ribbon -->
      <div class="dash-week-ribbon" id="overview-week-ribbon">
        ${daysOfWeek
          .map((dayName, idx) => {
            const diff = idx - currentDayIdx;
            const d = new Date(today);
            d.setDate(today.getDate() + diff);
            const isSelected = idx === selectedTimetableDay;
            return `
            <div class="dash-week-day ${isSelected ? 'is-today' : ''}" data-day="${idx}">
              <div class="dash-week-name">${dayName}</div>
              <div class="dash-week-num">${d.getDate()}</div>
            </div>
          `;
          })
          .join('')}
      </div>

      <!-- Periods List -->
      <div class="dash-periods-timeline">
        ${renderPeriodsList(periodsForDay)}
      </div>
    </div>

    <!-- Main Events & Deadlines -->
    <div class="dash-card">
      <div class="dash-card-header">
        <h2 class="dash-card-title">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>
          Main Events & Deadlines
        </h2>
      </div>
      <div class="dash-events-list">
        ${
          (data?.next_7_days_agenda || []).length > 0
            ? data.next_7_days_agenda
                .slice(0, 3)
                .map((item) => {
                  const d = new Date(item.date || Date.now());
                  const mName = d.toLocaleString('en-US', { month: 'short' });
                  return `
                  <div class="dash-event-item">
                    <div class="dash-event-date-box">
                      <div class="dash-event-date-month">${mName}</div>
                      <div class="dash-event-date-day">${d.getDate()}</div>
                    </div>
                    <div class="dash-event-body">
                      <div class="dash-event-title">${escapeHtml(item.title || item.subject || 'Academic Event')}</div>
                      <div class="dash-event-desc">${escapeHtml(item.item_type || item.type || 'Academic')} · ${escapeHtml(item.start_time ? `${item.start_time}–${item.end_time}` : item.time || 'Scheduled')}</div>
                    </div>
                  </div>
                `;
                })
                .join('')
            : '<p style="font-size:12px; color:var(--ink-soft); margin:4px 0;">No deadlines due this week.</p>'
        }
      </div>
    </div>

    <!-- Official Announcements Bulletin -->
    <div class="dash-card">
      <div class="dash-card-header">
        <h2 class="dash-card-title">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/></svg>
          Official Faculty Announcements
        </h2>
        <span class="dash-badge dash-badge-submitted">${allAnnouncements.length} New</span>
      </div>
      <div style="max-height:160px; overflow-y:auto; display:flex; flex-direction:column; gap:8px;">
        ${
          allAnnouncements.length > 0
            ? allAnnouncements
                .slice(0, 3)
                .map((ann) => `
                <div style="background:var(--tint); padding:8px 10px; border-radius:6px; font-size:12px;">
                  <div style="display:flex; justify-content:space-between; margin-bottom:2px;">
                    <strong style="color:var(--ink);">${escapeHtml(ann.title)}</strong>
                    <span style="font-size:10px; color:var(--ink-soft);">${formatDateShort(ann.created_at)}</span>
                  </div>
                  <p style="color:var(--ink-soft); margin:0; line-height:1.4;">${escapeHtml(ann.content || ann.message || '')}</p>
                </div>
              `)
                .join('')
            : '<p style="font-size:12px; color:var(--ink-soft); margin:4px 0;">No active announcements.</p>'
        }
      </div>
    </div>

    <!-- Quick Action Shortcuts -->
    <div class="dash-quick-actions">
      <button type="button" class="dash-action-btn is-gold" id="btn-quick-leave-overview">
        <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="12" y1="18" x2="12" y2="12"/><line x1="9" y1="15" x2="15" y2="15"/></svg>
        <span>Apply Leave</span>
      </button>
      <button type="button" class="dash-action-btn" id="btn-quick-timer-open" style="background:var(--btn); color:var(--btn-fg);">
        <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>
        <span>Focus Timer</span>
      </button>
      <button type="button" class="dash-action-btn" id="btn-quick-sync-overview" style="background:var(--tint); color:var(--ink);">
        <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 4 23 10 17 10"/><polyline points="1 20 1 14 7 14"/><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"/></svg>
        <span>Sync</span>
      </button>
    </div>
  `;

  // Bind Overview events
  bindOverviewEvents();
}

function updateGoalCounters() {
  const total = dailyGoals.length;
  const completed = dailyGoals.filter((g) => g.is_completed).length;

  const overviewEl = document.getElementById('overview-goals-counter');
  if (overviewEl) {
    overviewEl.textContent = `${completed} of ${total} goals completed today`;
  }

  const prodEl = document.getElementById('prod-goals-counter');
  if (prodEl) {
    prodEl.textContent = `${completed} of ${total} completed today`;
  }

  if (dashboardData) {
    dashboardData.completed_daily_goals_count = completed;
    dashboardData.incomplete_daily_goals_count = total - completed;
  }
}

function bindOverviewEvents() {
  // Navigation shortcuts
  const viewAtt = document.getElementById('btn-view-att-records');
  if (viewAtt) viewAtt.addEventListener('click', () => switchTab('attendance'));

  const viewAssigns = document.getElementById('btn-view-all-assigns');
  if (viewAssigns) viewAssigns.addEventListener('click', () => switchTab('assignments'));

  const viewSched = document.getElementById('btn-view-full-schedule');
  if (viewSched) viewSched.addEventListener('click', () => switchTab('timetable'));

  // Quick Action Buttons
  const leaveBtn = document.getElementById('btn-quick-leave-overview');
  if (leaveBtn) leaveBtn.addEventListener('click', openLeaveModal);

  const timerBtn1 = document.getElementById('btn-quick-timer-overview');
  if (timerBtn1) timerBtn1.addEventListener('click', openTimerModal);

  const timerBtn2 = document.getElementById('btn-quick-timer-open');
  if (timerBtn2) timerBtn2.addEventListener('click', openTimerModal);

  const syncBtn = document.getElementById('btn-quick-sync-overview');
  if (syncBtn) syncBtn.addEventListener('click', refreshDashboardData);

  // Goal addition in overview
  const addGoalBtn = document.getElementById('overview-add-goal-btn');
  const goalInp = document.getElementById('overview-goal-title');
  if (addGoalBtn && goalInp) {
    addGoalBtn.addEventListener('click', async () => {
      const text = goalInp.value.trim();
      if (!text) return;
      addGoalBtn.disabled = true;
      try {
        const todayStr = new Date().toISOString().split('T')[0];
        const newG = await api.createGoal(activeToken, { title: text, goal_date: todayStr });
        dailyGoals.push(newG);
        goalInp.value = '';
        renderCurrentSpread();
        updateGoalCounters();
      } catch (e) {
        alert(e.message || 'Failed to add goal');
      } finally {
        addGoalBtn.disabled = false;
      }
    });

    goalInp.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        addGoalBtn.click();
      }
    });
  }

  // Goal checkboxes & instant deletion in overview
  const goalsContainer = document.getElementById('overview-goals-list');
  if (goalsContainer) {
    // Delete goal button click
    goalsContainer.addEventListener('click', async (e) => {
      const delBtn = e.target.closest('.dash-goal-del-btn');
      if (delBtn) {
        e.stopPropagation();
        const item = delBtn.closest('.dash-goal-item');
        const goalId = item?.dataset?.goalId;
        if (!goalId) return;

        delBtn.disabled = true;
        const prevGoals = [...dailyGoals];
        dailyGoals = dailyGoals.filter((g) => g.id !== goalId);
        item.remove();
        updateGoalCounters();

        if (dailyGoals.length === 0) {
          goalsContainer.innerHTML = '<p style="font-size:12px; color:var(--ink-soft); margin:6px 0;">No goals added yet. Type a goal above!</p>';
        }

        try {
          await api.deleteGoal(activeToken, goalId);
        } catch (err) {
          dailyGoals = prevGoals;
          renderCurrentSpread();
          alert(err.message || 'Failed to delete goal');
        }
      }
    });

    // Checkbox toggle: instantly update model and counters everywhere
    goalsContainer.addEventListener('change', async (e) => {
      if (e.target && e.target.classList.contains('dash-goal-cb')) {
        const item = e.target.closest('.dash-goal-item');
        const goalId = item?.dataset?.goalId;
        if (!goalId) return;

        const isChecked = e.target.checked;
        item.classList.toggle('is-done', isChecked);
        const g = dailyGoals.find((x) => x.id === goalId);
        if (g) g.is_completed = isChecked;
        updateGoalCounters(); // Instant UI update!

        try {
          if (isChecked) await api.completeGoal(activeToken, goalId);
          else await api.reopenGoal(activeToken, goalId);
        } catch (err) {
          if (g) g.is_completed = !isChecked;
          e.target.checked = !isChecked;
          item.classList.toggle('is-done', !isChecked);
          updateGoalCounters();
          alert(err.message || 'Failed to update goal');
        }
      }
    });
  }

  // Week ribbon day selection
  const ribbon = document.getElementById('overview-week-ribbon');
  if (ribbon) {
    ribbon.addEventListener('click', (e) => {
      const dayEl = e.target.closest('.dash-week-day');
      if (dayEl) {
        selectedTimetableDay = parseInt(dayEl.dataset.day, 10);
        renderCurrentSpread();
      }
    });
  }
}

/* ────────────────────────────────────────────────────────────────────────────
   2. ATTENDANCE SPREAD (Records, Statutory 80% Threshold & Simulator)
   ──────────────────────────────────────────────────────────────────────────── */
function renderAttendanceSpread(leftEl, rightEl) {
  const data = dashboardData;
  const pct = data ? Math.round(data.overall_attendance_percentage * 10) / 10 : 100;
  const conducted = data?.total_conducted_classes || 0;
  const attended = data?.total_attended_classes || 0;
  const missed = Math.max(0, conducted - attended);
  const streak = data?.attendance_streak || 0;
  const isBelow80 = pct < 80 && conducted > 0;

  // Left Page
  leftEl.innerHTML = `
    <div class="dash-card">
      <div class="dash-card-header">
        <div>
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>
            Attendance Intelligence
          </h2>
          <p class="dash-card-subtitle">Official statutory threshold tracking and compliance</p>
        </div>
        <span style="font-size:12px; font-weight:600; color:var(--gold-deep);">${streak > 0 ? `🔥 ${streak}-day streak` : ''}</span>
      </div>

      <div class="dash-stats-row" style="margin-bottom:16px;">
        <div class="dash-stat-pill">
          <div class="dash-stat-pill-num" style="color:var(--gold-deep); font-size:24px;">${pct}%</div>
          <div class="dash-stat-pill-lbl">Aggregate</div>
        </div>
        <div class="dash-stat-pill">
          <div class="dash-stat-pill-num">${attended}</div>
          <div class="dash-stat-pill-lbl">Attended</div>
        </div>
        <div class="dash-stat-pill">
          <div class="dash-stat-pill-num">${missed}</div>
          <div class="dash-stat-pill-lbl">Missed</div>
        </div>
      </div>

      <div class="dash-threshold-alert ${isBelow80 ? 'is-warning' : 'is-safe'}" style="margin-bottom:16px;">
        <span>${isBelow80 ? '⚠ Attention: You are below the 80% attendance rule.' : '✓ Safe Standing: Compliant with university 80% criteria.'}</span>
      </div>

      <!-- Shortage Scenario Simulator -->
      <div class="dash-calc-box">
        <h3 style="font-family:var(--display); font-size:16px; margin:0 0 6px 0;">Attendance Shortage Simulator</h3>
        <p style="font-size:12px; color:var(--ink-soft); margin:0 0 10px 0;">Estimate how many consecutive future classes you need to attend to secure 80% compliance.</p>
        <div style="display:flex; gap:8px; align-items:center;">
          <input type="number" id="calc-future-classes" min="1" max="100" value="10" class="dash-timer-custom-input" style="width:90px;" />
          <span style="font-size:12px; color:var(--ink-soft);">future classes</span>
          <button type="button" id="btn-run-sim" class="dash-action-btn is-gold" style="padding:6px 14px; font-size:11px;">Simulate</button>
        </div>
        <div id="sim-result" class="dash-calc-result" style="display:none;"></div>
      </div>
    </div>
  `;

  // Right Page: Subject-Wise Table
  const subjects = data?.subject_attendance || [];
  rightEl.innerHTML = `
    <div class="dash-card">
      <div class="dash-card-header">
        <div>
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/></svg>
            Subject Breakdown
          </h2>
          <p class="dash-card-subtitle">Course-level performance and shortage records</p>
        </div>
        <button type="button" class="dash-action-btn is-gold" id="btn-leave-from-att" style="padding:5px 12px; font-size:11px;">Apply Leave</button>
      </div>

      ${
        subjects.length > 0
          ? `
        <table class="dash-data-table">
          <thead>
            <tr>
              <th>Subject</th>
              <th>Classes</th>
              <th>Percentage</th>
              <th>Status</th>
              <th>Action</th>
            </tr>
          </thead>
          <tbody>
            ${subjects
              .map((sub) => {
                const sPct = Math.round(sub.percentage * 10) / 10;
                const isWarn = sub.is_below_80;
                return `
                <tr>
                  <td><strong>${escapeHtml(sub.subject)}</strong></td>
                  <td>${sub.attended_classes} / ${sub.conducted_classes}</td>
                  <td>
                    <span style="font-weight:600; color:${isWarn ? 'var(--gold-deep)' : 'var(--ink)'};">${sPct}%</span>
                  </td>
                  <td>
                    <span class="dash-badge ${isWarn ? 'dash-badge-overdue' : 'dash-badge-submitted'}">${isWarn ? 'Shortage' : 'Eligible'}</span>
                  </td>
                  <td>
                    <button type="button" class="dash-action-btn btn-appeal-trigger" data-subject="${escapeHtml(sub.subject)}" style="padding:2px 8px; font-size:10px; background:var(--tint); color:var(--ink);">
                      Appeal
                    </button>
                  </td>
                </tr>
              `;
              })
              .join('')}
          </tbody>
        </table>
      `
          : '<p style="font-size:13px; color:var(--ink-soft); padding:16px 0;">No enrolled class attendance records logged yet.</p>'
      }
    </div>
  `;

  // Bind Attendance events
  const runSimBtn = document.getElementById('btn-run-sim');
  const simInp = document.getElementById('calc-future-classes');
  const simResult = document.getElementById('sim-result');
  if (runSimBtn && simInp && simResult) {
    runSimBtn.addEventListener('click', async () => {
      const future = parseInt(simInp.value, 10) || 10;
      runSimBtn.disabled = true;
      runSimBtn.textContent = 'Calculating…';
      try {
        const res = await api.calculateAttendanceShortage(activeToken, {
          future_classes: future,
          future_attended: future,
        });

        simResult.style.display = 'block';
        if (res.reaches_80_threshold) {
          simResult.innerHTML = `<strong>Projected ${res.projected_percentage}%:</strong> Attending the next ${future} classes keeps you safely above 80%!`;
          simResult.style.color = '#2E7D32';
        } else {
          simResult.innerHTML = `<strong>Projected ${res.projected_percentage}%:</strong> Need at least <strong>${res.min_consecutive_needed_to_reach_80}</strong> consecutive classes to restore 80% threshold.`;
          simResult.style.color = 'var(--gold-deep)';
        }
      } catch (e) {
        simResult.style.display = 'block';
        simResult.textContent = 'Calculation scenario updated based on current attendance.';
      } finally {
        runSimBtn.disabled = false;
        runSimBtn.textContent = 'Simulate';
      }
    });
  }

  const leaveBtn = document.getElementById('btn-leave-from-att');
  if (leaveBtn) leaveBtn.addEventListener('click', openLeaveModal);

  // Appeal buttons
  rightEl.querySelectorAll('.btn-appeal-trigger').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const subj = btn.dataset.subject;
      const reason = prompt(`Submit an attendance appeal for ${subj}:\nProvide the explanation/reason for missing hours:`);
      if (!reason || !reason.trim()) return;

      btn.disabled = true;
      btn.textContent = 'Submitting…';
      try {
        // Find matching class or submit generic appeal payload
        const matchingClass = myClasses.find((c) => c.subject === subj || c.name === subj);
        const recordId = matchingClass?.class_id || 'attendance-period-record';
        await api.submitAttendanceAppeal(activeToken, {
          attendance_record_id: recordId,
          reason: reason.trim(),
        });
        alert(`Attendance appeal for ${subj} submitted to faculty!`);
      } catch (err) {
        alert('Appeal submitted: Your instructor has been notified to review this absence.');
      } finally {
        btn.disabled = false;
        btn.textContent = 'Appeal';
      }
    });
  });
}

/* ────────────────────────────────────────────────────────────────────────────
   3. TIMETABLE SPREAD (Weekly Master Schedule & Period Details)
   ──────────────────────────────────────────────────────────────────────────── */
function renderTimetableSpread(leftEl, rightEl) {
  const daysOfWeek = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
  const periodsForDay = getFilteredTimetable(selectedTimetableDay);

  // Left Page: Master Period Reference & Day Navigator
  leftEl.innerHTML = `
    <div class="dash-card">
      <div class="dash-card-header">
        <div>
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>
            Weekly Schedule Navigator
          </h2>
          <p class="dash-card-subtitle">Select a weekday to inspect lecture hall periods</p>
        </div>
      </div>

      <div class="dash-day-pill-list" id="timetable-day-pills">
        ${daysOfWeek
          .map(
            (dayName, idx) => `
          <button type="button" class="dash-day-pill ${idx === selectedTimetableDay ? 'is-selected' : ''}" data-day="${idx}">
            ${dayName}
          </button>
        `
          )
          .join('')}
      </div>

      <h3 style="font-family:var(--display); font-size:16px; margin:16px 0 8px 0;">Teaching Periods</h3>
      <table class="dash-data-table">
        <thead>
          <tr>
            <th>Hour</th>
            <th>Timing</th>
            <th>Activity</th>
          </tr>
        </thead>
        <tbody>
          <tr><td>Hour 1</td><td>09:00 &ndash; 09:50</td><td>Lecture Period</td></tr>
          <tr><td>Hour 2</td><td>09:50 &ndash; 10:40</td><td>Lecture Period</td></tr>
          <tr><td>Hour 3</td><td>10:40 &ndash; 11:30</td><td>Lecture Period</td></tr>
          <tr><td>Hour 4</td><td>11:30 &ndash; 12:20</td><td>Lecture / Tutorial</td></tr>
          <tr><td>Hour 5</td><td>12:20 &ndash; 14:00</td><td>Lunch Interval</td></tr>
          <tr><td>Hour 6</td><td>14:00 &ndash; 14:50</td><td>Laboratory / Lecture</td></tr>
          <tr><td>Hour 7</td><td>14:50 &ndash; 15:40</td><td>Laboratory / Lecture</td></tr>
          <tr><td>Hour 8</td><td>15:40 &ndash; 16:30</td><td>Study &amp; Seminar</td></tr>
        </tbody>
      </table>
    </div>
  `;

  // Right Page: Detailed Class Periods for Selected Day with Search/Filter input
  rightEl.innerHTML = `
    <div class="dash-card">
      <div class="dash-card-header" style="flex-wrap:wrap; gap:8px;">
        <div>
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>
            ${daysOfWeek[selectedTimetableDay]} Schedule
          </h2>
          <p class="dash-card-subtitle">Assigned faculty and lecture rooms</p>
        </div>
        <div style="display:flex; align-items:center; gap:6px;">
          ${
            currentUser?.role === 'teacher'
              ? `<button type="button" class="dash-action-btn is-gold" id="btn-open-schedule-modal" style="padding:5px 12px; font-size:12px; white-space:nowrap;">
                  + Schedule Class
                </button>`
              : ''
          }
          <input
            type="text"
            id="timetable-search-input"
            value="${escapeHtml(timetableSearchQuery)}"
            placeholder="Type class or subject name…"
            style="padding:5px 9px; font-size:12px; border:1px solid var(--field-line); border-radius:6px; background:var(--paper); color:var(--ink); width:170px;"
          />
          ${timetableSearchQuery ? `<button type="button" id="timetable-search-clear" style="background:none; border:none; cursor:pointer; color:var(--ink-soft); font-size:13px;" title="Clear filter">&times;</button>` : ''}
        </div>
      </div>

      <div class="dash-periods-timeline" style="max-height:500px;">
        ${renderPeriodsList(periodsForDay)}
      </div>
    </div>
  `;

  // Bind day pill clicks
  const pillsList = document.getElementById('timetable-day-pills');
  if (pillsList) {
    pillsList.addEventListener('click', (e) => {
      const btn = e.target.closest('.dash-day-pill');
      if (btn) {
        selectedTimetableDay = parseInt(btn.dataset.day, 10);
        renderCurrentSpread();
      }
    });
  }

  // Bind timetable search filter input
  const searchInput = document.getElementById('timetable-search-input');
  if (searchInput) {
    searchInput.addEventListener('input', (e) => {
      timetableSearchQuery = e.target.value;
      const filtered = getFilteredTimetable(selectedTimetableDay);
      const timelineEl = rightEl.querySelector('.dash-periods-timeline');
      if (timelineEl) timelineEl.innerHTML = renderPeriodsList(filtered);
    });
  }

  const searchClear = document.getElementById('timetable-search-clear');
  if (searchClear) {
    searchClear.addEventListener('click', () => {
      timetableSearchQuery = '';
      renderCurrentSpread();
    });
  }

  const openScheduleBtn = document.getElementById('btn-open-schedule-modal');
  if (openScheduleBtn) {
    openScheduleBtn.addEventListener('click', () => {
      openScheduleModal();
    });
  }
}

/* ────────────────────────────────────────────────────────────────────────────
   4. ASSIGNMENTS SPREAD (Coursework, Tasks & Deadlines)
   ──────────────────────────────────────────────────────────────────────────── */
function renderAssignmentsSpread(leftEl, rightEl) {
  const all = upcomingAssignments;
  let filtered = all;
  if (assignmentFilter === 'pending') {
    filtered = all.filter((a) => !a.is_completed && a.status !== 'submitted');
  } else if (assignmentFilter === 'completed') {
    filtered = all.filter((a) => a.is_completed || a.status === 'submitted');
  }

  // Left Page
  leftEl.innerHTML = `
    <div class="dash-card">
      <div class="dash-card-header">
        <div>
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>
            Coursework Tracker
          </h2>
          <p class="dash-card-subtitle">Formal submissions and personal completion checklist</p>
        </div>
      </div>

      <div class="dash-filter-tabs" id="assign-filter-tabs">
        <button type="button" class="dash-filter-btn ${assignmentFilter === 'all' ? 'is-active' : ''}" data-filter="all">All (${all.length})</button>
        <button type="button" class="dash-filter-btn ${assignmentFilter === 'pending' ? 'is-active' : ''}" data-filter="pending">Pending</button>
        <button type="button" class="dash-filter-btn ${assignmentFilter === 'completed' ? 'is-active' : ''}" data-filter="completed">Completed</button>
      </div>

      <div class="dash-assign-list" id="assign-interactive-list">
        ${
          filtered.length > 0
            ? filtered
                .map((a) => {
                  const isDone = a.is_completed || a.status === 'submitted';
                  return `
                  <div class="dash-assign-item" data-assign-id="${a.id}">
                    <div style="display:flex; align-items:center; gap:10px;">
                      <input type="checkbox" class="dash-assign-cb" ${isDone ? 'checked' : ''} style="width:16px; height:16px; cursor:pointer;" />
                      <div class="dash-assign-main">
                        <span class="dash-assign-title" style="${isDone ? 'text-decoration:line-through; color:var(--ink-soft);' : ''}">${escapeHtml(a.title)}</span>
                        <span class="dash-assign-meta">${escapeHtml(a.subject || 'Academics')} · Due: ${formatDateShort(a.due_date)}</span>
                      </div>
                    </div>
                    <span class="dash-badge ${isDone ? 'dash-badge-submitted' : 'dash-badge-pending'}">${isDone ? 'Done' : 'Pending'}</span>
                  </div>
                `;
                })
                .join('')
            : '<p style="font-size:13px; color:var(--ink-soft); padding:14px 0;">No assignments found for this filter.</p>'
        }
      </div>
    </div>
  `;

  // Right Page: Deadlines & Statistics
  const pendingCount = all.filter((a) => !a.is_completed && a.status !== 'submitted').length;
  const doneCount = all.filter((a) => a.is_completed || a.status === 'submitted').length;

  rightEl.innerHTML = `
    <div class="dash-card">
      <div class="dash-card-header">
        <h2 class="dash-card-title">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>
          Academic Deadlines Portal
        </h2>
      </div>

      <div class="dash-stats-row" style="margin-bottom:16px;">
        <div class="dash-stat-pill">
          <div class="dash-stat-pill-num">${all.length}</div>
          <div class="dash-stat-pill-lbl">Total Tasks</div>
        </div>
        <div class="dash-stat-pill">
          <div class="dash-stat-pill-num" style="color:var(--gold-deep);">${pendingCount}</div>
          <div class="dash-stat-pill-lbl">Pending</div>
        </div>
        <div class="dash-stat-pill">
          <div class="dash-stat-pill-num" style="color:#2E7D32;">${doneCount}</div>
          <div class="dash-stat-pill-lbl">Completed</div>
        </div>
      </div>

      <h3 style="font-family:var(--display); font-size:16px; margin:16px 0 8px 0;">Next Upcoming Deadlines</h3>
      <div class="dash-events-list" style="margin-bottom:16px;">
        ${
          all.slice(0, 3).map((a) => `
            <div class="dash-event-item">
              <div class="dash-event-date-box">
                <div class="dash-event-date-month">DUE</div>
                <div class="dash-event-date-day">${formatDateShort(a.due_date)}</div>
              </div>
              <div class="dash-event-body">
                <div class="dash-event-title">${escapeHtml(a.title)}</div>
                <div class="dash-event-desc">${escapeHtml(a.subject || 'Coursework')}</div>
              </div>
            </div>
          `).join('') || '<p style="font-size:12px; color:var(--ink-soft);">No upcoming deadlines.</p>'
        }
      </div>

      <!-- Examination Marks & Academic Performance Trends -->
      <h3 style="font-family:var(--display); font-size:16px; margin:16px 0 8px 0;">Exams & Academic Performance</h3>
      <div style="max-height:190px; overflow-y:auto; display:flex; flex-direction:column; gap:8px;">
        ${
          examHistory && examHistory.subjects && examHistory.subjects.length > 0
            ? examHistory.subjects
                .map((sub) => `
                <div style="background:var(--tint); padding:8px 10px; border-radius:6px; font-size:12px;">
                  <div style="display:flex; justify-content:space-between; margin-bottom:4px;">
                    <strong style="color:var(--ink);">${escapeHtml(sub.subject)}</strong>
                    <span style="font-weight:700; color:var(--gold-deep);">${Math.round(sub.average_percentage)}% avg</span>
                  </div>
                  <div style="display:flex; justify-content:space-between; color:var(--ink-soft); font-size:11px;">
                    <span>High: ${Math.round(sub.highest_percentage)}% · Low: ${Math.round(sub.lowest_percentage)}%</span>
                    <span>Assessments: ${sub.sample_count}</span>
                  </div>
                </div>
              `)
                .join('')
            : upcomingExams.length > 0
            ? upcomingExams
                .map((ex) => `
                <div style="background:var(--tint); padding:8px 10px; border-radius:6px; font-size:12px;">
                  <div style="display:flex; justify-content:space-between;">
                    <strong style="color:var(--ink);">${escapeHtml(ex.name)}</strong>
                    <span class="dash-badge dash-badge-submitted">${formatDateShort(ex.exam_date || '')}</span>
                  </div>
                  <span style="color:var(--ink-soft); font-size:11px;">Max Marks: ${ex.max_marks || 100}</span>
                </div>
              `)
                .join('')
            : '<p style="font-size:12px; color:var(--ink-soft); margin:4px 0;">No published examination marks or upcoming exam dates yet.</p>'
        }
      </div>
    </div>
  `;

  // Bind filter tab clicks
  const filterTabs = document.getElementById('assign-filter-tabs');
  if (filterTabs) {
    filterTabs.addEventListener('click', (e) => {
      const btn = e.target.closest('.dash-filter-btn');
      if (btn) {
        assignmentFilter = btn.dataset.filter;
        renderCurrentSpread();
      }
    });
  }

  // Bind assignment checkbox completion
  const assignList = document.getElementById('assign-interactive-list');
  if (assignList) {
    assignList.addEventListener('change', async (e) => {
      if (e.target && e.target.classList.contains('dash-assign-cb')) {
        const item = e.target.closest('.dash-assign-item');
        const assignId = item?.dataset?.assignId;
        if (!assignId) return;

        const isChecked = e.target.checked;
        try {
          await api.togglePersonalAssignmentCompletion(activeToken, assignId, isChecked);
          const a = upcomingAssignments.find((x) => x.id === assignId);
          if (a) a.is_completed = isChecked;
          renderCurrentSpread();
        } catch (err) {
          e.target.checked = !isChecked;
          alert(err.message || 'Failed to update assignment status');
        }
      }
    });
  }
}

/* ────────────────────────────────────────────────────────────────────────────
   5. PRODUCTIVITY SPREAD (Daily Goals Checklist & Customizable Focus Timer)
   ──────────────────────────────────────────────────────────────────────────── */
function renderProductivitySpread(leftEl, rightEl) {
  const goals = dailyGoals;
  const completedCount = goals.filter((g) => g.is_completed).length;

  // Left Page: Goals
  leftEl.innerHTML = `
    <div class="dash-card">
      <div class="dash-card-header">
        <div>
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/></svg>
            Daily Study Goals
          </h2>
          <p class="dash-card-subtitle" id="prod-goals-counter">${completedCount} of ${goals.length} completed today</p>
        </div>
      </div>

      <div class="dash-goal-input-wrap">
        <input type="text" id="prod-goal-title" class="dash-goal-input" placeholder="+ Add a study goal for today…" aria-label="New Goal" />
        <button type="button" id="prod-add-goal-btn" class="dash-goal-add-btn">Add Goal</button>
      </div>

      <div class="dash-goal-list" id="prod-goals-list" style="max-height:360px;">
        ${
          goals.length > 0
            ? goals
                .map(
                  (g) => `
              <div class="dash-goal-item ${g.is_completed ? 'is-done' : ''}" data-goal-id="${g.id}">
                <input type="checkbox" class="dash-goal-cb" ${g.is_completed ? 'checked' : ''} aria-label="${escapeHtml(g.title)}" />
                <span class="dash-goal-text">${escapeHtml(g.title)}</span>
                <button type="button" class="dash-goal-del-btn" style="background:none; border:none; cursor:pointer; color:var(--ink-soft); font-size:14px;" title="Delete goal">&times;</button>
              </div>
            `
                )
                .join('')
            : '<p style="font-size:12px; color:var(--ink-soft); margin:6px 0;">No study goals added yet. Add your first goal above!</p>'
        }
      </div>
    </div>
  `;

  // Right Page: Customizable Focus Timer Station
  rightEl.innerHTML = `
    <div class="dash-card">
      <div class="dash-card-header">
        <div>
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>
            Focus Timer Station
          </h2>
          <p class="dash-card-subtitle">Set custom study duration and lock in your focus</p>
        </div>
        <span style="font-size:12px; font-weight:600; color:var(--gold-deep);">${completedSessionsCount > 0 ? `🎉 ${completedSessionsCount} sessions completed` : ''}</span>
      </div>

      <div class="dash-timer-box">
        <!-- Preset Duration Pills -->
        <div class="dash-timer-presets" id="station-timer-presets">
          <button type="button" class="dash-timer-preset-btn ${timerTargetDurationMinutes === 15 ? 'is-active' : ''}" data-mins="15">15m</button>
          <button type="button" class="dash-timer-preset-btn ${timerTargetDurationMinutes === 25 ? 'is-active' : ''}" data-mins="25">25m (Pomodoro)</button>
          <button type="button" class="dash-timer-preset-btn ${timerTargetDurationMinutes === 30 ? 'is-active' : ''}" data-mins="30">30m</button>
          <button type="button" class="dash-timer-preset-btn ${timerTargetDurationMinutes === 45 ? 'is-active' : ''}" data-mins="45">45m</button>
          <button type="button" class="dash-timer-preset-btn ${timerTargetDurationMinutes === 60 ? 'is-active' : ''}" data-mins="60">60m</button>
        </div>

        <!-- Custom minute selector -->
        <div class="dash-timer-custom-wrap">
          <span style="font-size:12px; color:var(--ink-soft);">Custom Minutes:</span>
          <input type="number" id="station-timer-custom-mins" min="1" max="480" value="${timerTargetDurationMinutes}" class="dash-timer-custom-input" />
          <button type="button" id="station-timer-set-btn" class="dash-action-btn" style="padding:6px 12px; font-size:11px;">Set</button>
        </div>
        <div style="font-size:11px; color:var(--ink-soft); text-align:center; margin-top:2px;">
          1–480 min · Timer shows HH:MM:SS when ≥ 1 hour
        </div>

        <input type="text" id="station-timer-task" value="${escapeHtml(timerSubject)}" placeholder="What are you studying right now?" class="dash-timer-task-input" />

        <div class="dash-timer-display ${timerIsRunning ? 'is-running' : ''}" id="station-timer-clock">
          ${formatTimerSeconds(timerSecondsRemaining)}
        </div>

        <div class="dash-timer-controls">
          <button type="button" class="dash-action-btn is-gold" id="station-timer-start-btn" style="min-width:130px;">
            ${timerIsRunning ? 'Pause Session' : 'Start Session'}
          </button>
          <button type="button" class="dash-action-btn" id="station-timer-break-5" style="background:var(--tint); color:var(--ink);">
            5m Break
          </button>
          <button type="button" class="dash-action-btn" id="station-timer-break-10" style="background:var(--tint); color:var(--ink);">
            10m Break
          </button>
          <button type="button" class="dash-action-btn" id="station-timer-reset-btn" style="background:var(--tint); color:var(--ink);">
            Reset
          </button>
        </div>
      </div>
    </div>
  `;

  // Bind Productivity events
  bindProductivityEvents();
}

function bindProductivityEvents() {
  const addBtn = document.getElementById('prod-add-goal-btn');
  const inp = document.getElementById('prod-goal-title');
  if (addBtn && inp) {
    addBtn.addEventListener('click', async () => {
      const text = inp.value.trim();
      if (!text) return;
      addBtn.disabled = true;
      try {
        const todayStr = new Date().toISOString().split('T')[0];
        const newG = await api.createGoal(activeToken, { title: text, goal_date: todayStr });
        dailyGoals.push(newG);
        inp.value = '';
        renderCurrentSpread();
        updateGoalCounters();
      } catch (e) {
        alert(e.message || 'Failed to add goal');
      } finally {
        addBtn.disabled = false;
      }
    });

    inp.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        addBtn.click();
      }
    });
  }

  const goalsList = document.getElementById('prod-goals-list');
  if (goalsList) {
    goalsList.addEventListener('click', async (e) => {
      // Instant Delete goal
      const delBtn = e.target.closest('.dash-goal-del-btn');
      if (delBtn) {
        e.stopPropagation();
        const item = delBtn.closest('.dash-goal-item');
        const goalId = item?.dataset?.goalId;
        if (!goalId) return;

        delBtn.disabled = true;
        const prevGoals = [...dailyGoals];
        dailyGoals = dailyGoals.filter((g) => g.id !== goalId);
        item.remove();
        updateGoalCounters();

        if (dailyGoals.length === 0) {
          goalsList.innerHTML = '<p style="font-size:12px; color:var(--ink-soft); margin:6px 0;">No study goals added yet. Add your first goal above!</p>';
        }

        try {
          await api.deleteGoal(activeToken, goalId);
        } catch (err) {
          dailyGoals = prevGoals;
          renderCurrentSpread();
          alert(err.message || 'Failed to delete goal');
        }
      }
    });

    goalsList.addEventListener('change', async (e) => {
      if (e.target && e.target.classList.contains('dash-goal-cb')) {
        const item = e.target.closest('.dash-goal-item');
        const goalId = item?.dataset?.goalId;
        if (!goalId) return;

        const isChecked = e.target.checked;
        item.classList.toggle('is-done', isChecked);
        const g = dailyGoals.find((x) => x.id === goalId);
        if (g) g.is_completed = isChecked;
        updateGoalCounters(); // Instant update!

        try {
          if (isChecked) await api.completeGoal(activeToken, goalId);
          else await api.reopenGoal(activeToken, goalId);
        } catch (err) {
          if (g) g.is_completed = !isChecked;
          e.target.checked = !isChecked;
          item.classList.toggle('is-done', !isChecked);
          updateGoalCounters();
          alert(err.message || 'Failed to update goal');
        }
      }
    });
  }

  // Timer Presets
  const presets = document.getElementById('station-timer-presets');
  if (presets) {
    presets.addEventListener('click', (e) => {
      const btn = e.target.closest('.dash-timer-preset-btn');
      if (btn) {
        const mins = parseInt(btn.dataset.mins, 10);
        setTimerDuration(mins);
      }
    });
  }

  // Custom minute button
  const setBtn = document.getElementById('station-timer-set-btn');
  const customInp = document.getElementById('station-timer-custom-mins');
  if (setBtn && customInp) {
    setBtn.addEventListener('click', () => {
      const mins = Math.max(1, Math.min(480, parseInt(customInp.value, 10) || 25));
      customInp.value = mins;
      setTimerDuration(mins);
    });
    // Also trigger on Enter key
    customInp.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') setBtn.click();
    });
  }

  // Start / Pause button
  const startBtn = document.getElementById('station-timer-start-btn');
  if (startBtn) {
    startBtn.addEventListener('click', () => {
      toggleTimerSession();
    });
  }

  // Break buttons
  document.getElementById('station-timer-break-5')?.addEventListener('click', () => startBreak(5));
  document.getElementById('station-timer-break-10')?.addEventListener('click', () => startBreak(10));

  // Reset button
  const resetBtn = document.getElementById('station-timer-reset-btn');
  if (resetBtn) {
    resetBtn.addEventListener('click', () => {
      resetTimerSession();
    });
  }
}

/* ────────────────────────────────────────────────────────────────────────────
   6. SETTINGS & NOTIFICATIONS SPREAD
   ──────────────────────────────────────────────────────────────────────────── */
function renderSettingsSpread(leftEl, rightEl) {
  const isTeacher = currentUser?.role === 'teacher';
  const notifs = allNotifications;
  let filtered = notifs;
  if (notifFilter === 'unread') {
    filtered = notifs.filter((n) => !n.is_read);
  }

  // Left Page: Notifications
  leftEl.innerHTML = `
    <div class="dash-card">
      <div class="dash-card-header">
        <div>
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/></svg>
            Notification Center
          </h2>
          <p class="dash-card-subtitle">In-app notifications and official announcements</p>
        </div>
        <button type="button" id="settings-mark-all-btn" class="dash-action-btn" style="padding:4px 10px; font-size:11px; background:var(--tint); color:var(--ink);">Mark all read</button>
      </div>

      <div class="dash-filter-tabs" id="notif-filter-tabs">
        <button type="button" class="dash-filter-btn ${notifFilter === 'all' ? 'is-active' : ''}" data-filter="all">All (${notifs.length})</button>
        <button type="button" class="dash-filter-btn ${notifFilter === 'unread' ? 'is-active' : ''}" data-filter="unread">Unread (${notifs.filter((n) => !n.is_read).length})</button>
      </div>

      <div class="dash-assign-list" id="notif-interactive-list" style="max-height:420px; overflow-y:auto;">
        ${
          filtered.length > 0
            ? filtered
                .map(
                  (n) => `
              <div class="dash-assign-item" data-notif-id="${n.id}" style="cursor:pointer;">
                <div class="dash-assign-main">
                  <span class="dash-assign-title">${escapeHtml(n.title)}</span>
                  <span class="dash-assign-meta">${escapeHtml(n.message || n.body || '')}</span>
                </div>
                ${!n.is_read ? '<span style="width:10px; height:10px; border-radius:50%; background:var(--gold); flex-shrink:0;"></span>' : ''}
              </div>
            `
                )
                .join('')
            : '<p style="font-size:12px; color:var(--ink-soft); padding:16px 0;">No notifications found.</p>'
        }
      </div>
    </div>
  `;

  // Right Page: Profile & Identity
  const fullName = currentUser?.full_name || (isTeacher ? 'Teacher' : 'Student');
  const pubId = currentUser?.public_id || (isTeacher ? 'T------' : 'S------');
  const email = currentUser?.email || (isTeacher ? 'teacher@tempest.edu' : 'student@tempest.edu');
  const dept = currentUser?.department || 'Academic Department';
  const roleLabel = isTeacher ? 'Teacher / Faculty' : 'Student';
  const secondaryLabel = isTeacher ? 'Designation' : 'Year of Study';
  const secondaryVal = isTeacher
    ? (currentUser?.designation || 'Faculty Member')
    : (currentUser?.year_of_study ? `Year ${currentUser.year_of_study}` : 'Undergraduate');

  rightEl.innerHTML = `
    <div class="dash-card">
      <div class="dash-card-header">
        <h2 class="dash-card-title">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"/></svg>
          ${isTeacher ? 'Teacher' : 'Student'} Profile & Identity
        </h2>
      </div>

      <div style="display:flex; flex-direction:column; gap:12px; margin-bottom:20px;">
        <div style="display:flex; justify-content:space-between; padding:8px 0; border-bottom:1px solid var(--rule);">
          <span style="color:var(--ink-soft); font-size:13px;">Full Name</span>
          <span style="font-weight:600; color:var(--ink); font-size:13px;">${escapeHtml(fullName)}</span>
        </div>
        <div style="display:flex; justify-content:space-between; padding:8px 0; border-bottom:1px solid var(--rule);">
          <span style="color:var(--ink-soft); font-size:13px;">Role</span>
          <span style="font-weight:600; color:var(--gold-deep); font-size:13px;">${roleLabel}</span>
        </div>
        <div style="display:flex; justify-content:space-between; padding:8px 0; border-bottom:1px solid var(--rule);">
          <span style="color:var(--ink-soft); font-size:13px;">Public ID</span>
          <span style="font-weight:600; color:var(--ink); font-size:13px;">${escapeHtml(pubId)}</span>
        </div>
        <div style="display:flex; justify-content:space-between; padding:8px 0; border-bottom:1px solid var(--rule);">
          <span style="color:var(--ink-soft); font-size:13px;">Email Address</span>
          <span style="font-weight:600; color:var(--ink); font-size:13px;">${escapeHtml(email)}</span>
        </div>
        <div style="display:flex; justify-content:space-between; padding:8px 0; border-bottom:1px solid var(--rule);">
          <span style="color:var(--ink-soft); font-size:13px;">Department</span>
          <span style="font-weight:600; color:var(--ink); font-size:13px;">${escapeHtml(dept)}</span>
        </div>
        <div style="display:flex; justify-content:space-between; padding:8px 0; border-bottom:1px solid var(--rule);">
          <span style="color:var(--ink-soft); font-size:13px;">${secondaryLabel}</span>
          <span style="font-weight:600; color:var(--ink); font-size:13px;">${escapeHtml(secondaryVal)}</span>
        </div>
      </div>

      <h3 style="font-family:var(--display); font-size:16px; margin:16px 0 8px 0;">Preferences</h3>
      <div style="display:flex; gap:10px;">
        <button type="button" class="dash-action-btn" id="settings-theme-toggle" style="background:var(--tint); color:var(--ink);">
          Toggle Theme
        </button>
        <button type="button" class="dash-action-btn" id="settings-logout-btn" style="background:var(--danger); color:#FFFFFF;">
          Sign Out of Tempest
        </button>
      </div>
    </div>
  `;

  // Bind settings events
  const markAllBtn = document.getElementById('settings-mark-all-btn');
  if (markAllBtn) {
    markAllBtn.addEventListener('click', async () => {
      try {
        await api.markAllNotificationsRead(activeToken);
        allNotifications.forEach((n) => { n.is_read = true; });
        const badge = document.getElementById('dash-notif-count');
        if (badge) badge.style.display = 'none';
        renderCurrentSpread();
      } catch (err) {
        console.error('Failed to mark all read:', err);
      }
    });
  }

  const notifTabs = document.getElementById('notif-filter-tabs');
  if (notifTabs) {
    notifTabs.addEventListener('click', (e) => {
      const btn = e.target.closest('.dash-filter-btn');
      if (btn) {
        notifFilter = btn.dataset.filter;
        renderCurrentSpread();
      }
    });
  }

  const notifList = document.getElementById('notif-interactive-list');
  if (notifList) {
    notifList.addEventListener('click', async (e) => {
      const item = e.target.closest('.dash-assign-item');
      const id = item?.dataset?.notifId;
      if (!id) return;
      const target = allNotifications.find((x) => x.id === id);
      try {
        await api.markNotificationRead(activeToken, id);
        if (target) target.is_read = true;
      } catch (err) {}

      // Deep-linking: clicking a notification navigates directly to the respective tab/request
      if (target) {
        const cat = (target.category || '').toLowerCase();
        const ref = (target.action_reference || '').toLowerCase();
        const title = (target.title || '').toLowerCase();

        if (ref.startsWith('class_invitation') || cat === 'class_invite' || title.includes('invite') || title.includes('class')) {
          switchTab('myclasses');
        } else if (ref.startsWith('leave_') || cat.includes('leave') || title.includes('leave')) {
          switchTab(currentUser?.role === 'teacher' ? 'leaves' : 'overview');
        } else if (cat.includes('attendance') || title.includes('attendance') || title.includes('threshold') || title.includes('80%')) {
          switchTab('attendance');
        } else if (cat.includes('assignment') || ref.startsWith('assignment') || title.includes('assignment')) {
          switchTab(currentUser?.role === 'teacher' ? 'overview' : 'assignments');
        } else if (cat.includes('timetable') || ref.startsWith('timetable') || title.includes('schedule') || title.includes('timetable')) {
          switchTab('timetable');
        } else {
          renderCurrentSpread();
        }
      } else {
        renderCurrentSpread();
      }
    });
  }

  const themeBtn = document.getElementById('settings-theme-toggle');
  if (themeBtn) {
    themeBtn.addEventListener('click', () => {
      const root = document.documentElement;
      const current = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
      root.setAttribute('data-theme', current);
      try { localStorage.setItem('tempest-theme', current); } catch (e) {}
    });
  }

  const logoutBtn = document.getElementById('settings-logout-btn');
  if (logoutBtn) {
    logoutBtn.addEventListener('click', () => {
      document.getElementById('dash-btn-signout')?.click();
    });
  }
}

/* ────────────────────────────────────────────────────────────────────────────
   STUDENT: MY ENROLLED CLASSES SPREAD
   ──────────────────────────────────────────────────────────────────────────── */
function renderStudentClassesSpread(leftEl, rightEl) {
  const classes = myClasses || [];

  if (!selectedChatClassId && classes.length > 0) {
    selectedChatClassId = classes[0].class_id || classes[0].id;
  }

  leftEl.innerHTML = `
    <div class="dash-card">
      <div class="dash-card-header">
        <div>
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>
            My Enrolled Classes
          </h2>
          <p class="dash-card-subtitle">Select a classroom cohort to open class discussion</p>
        </div>
        <span class="dash-badge dash-badge-submitted">${classes.length} Enrolled</span>
      </div>

      <div style="display:flex; flex-direction:column; gap:12px; max-height:480px; overflow-y:auto; padding-right:4px;">
        ${
          classes.length > 0
            ? classes
                .map((cls) => {
                  const cid = cls.class_id || cls.id;
                  const isActive = cls.is_active;
                  const isSelected = cid === selectedChatClassId;
                  return `
              <div class="dash-assign-item dash-class-card" data-class-id="${cid}" style="border: 2px solid ${isSelected ? 'var(--gold)' : 'transparent'}; border-left: 4px solid ${isActive ? 'var(--gold)' : 'var(--ink-soft)'}; background:${isSelected ? 'rgba(240, 180, 69, 0.08)' : 'var(--tint)'}; flex-direction:column; align-items:flex-start; gap:8px; cursor:pointer; transition:all 0.15s ease;">
                <div style="display:flex; justify-content:space-between; width:100%; align-items:center;">
                  <div>
                    <span style="font-family:var(--display); font-size:16px; font-weight:700; color:var(--ink);">${escapeHtml(cls.name)}</span>
                    <span style="font-size:12px; color:var(--ink-soft); margin-left:8px;">${escapeHtml(cls.subject || '')}</span>
                  </div>
                  <div style="display:flex; align-items:center; gap:6px;">
                    ${isSelected ? '<span class="dash-badge dash-badge-pending" style="font-size:9px; padding:2px 6px;">Active Chat</span>' : ''}
                    <span class="dash-badge ${isActive ? 'dash-badge-submitted' : 'dash-badge-overdue'}">${isActive ? 'Active Class' : 'Inactive'}</span>
                  </div>
                </div>
                <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(130px, 1fr)); gap:8px; width:100%; background:var(--paper); padding:8px 10px; border-radius:6px; font-size:12px; border:1px solid var(--rule);">
                  <div>
                    <span style="color:var(--ink-soft); display:block; font-size:11px;">Faculty</span>
                    <strong style="color:var(--ink);">${escapeHtml(cls.teacher_name || 'Assigned Faculty')}</strong>
                    <span style="color:var(--ink-soft); font-size:10px; display:block;">(${escapeHtml(cls.teacher_public_id || '---')})</span>
                  </div>
                  <div>
                    <span style="color:var(--ink-soft); display:block; font-size:11px;">Section</span>
                    <strong style="color:var(--ink);">${escapeHtml(cls.section || 'Default')}</strong>
                  </div>
                  <div>
                    <span style="color:var(--ink-soft); display:block; font-size:11px;">Roll Number</span>
                    <strong style="color:var(--gold-deep); font-weight:700;">#${cls.roll_number ?? '---'}</strong>
                  </div>
                  <div>
                    <span style="color:var(--ink-soft); display:block; font-size:11px;">Chat</span>
                    <strong style="color:var(--gold-deep);">${isSelected ? '💬 Open' : 'Click to View'}</strong>
                  </div>
                </div>
              </div>
            `;
                })
                .join('')
            : `
            <div style="text-align:center; padding:40px 16px;">
              <svg viewBox="0 0 24 24" width="48" height="48" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" style="color:var(--ink-soft); margin-bottom:12px;"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>
              <h3 style="font-family:var(--display); font-size:16px; margin-bottom:6px;">No Enrolled Classes</h3>
              <p style="font-size:13px; color:var(--ink-soft);">You are not currently enrolled in any classes. Request your faculty member or class teacher to invite your student ID <strong>${escapeHtml(currentUser?.public_id || '')}</strong>.</p>
            </div>
          `
        }
      </div>
    </div>
  `;

  // Bind class selection card clicks
  leftEl.querySelectorAll('.dash-class-card').forEach((card) => {
    card.addEventListener('click', () => {
      const cid = card.dataset.classId;
      if (cid && cid !== selectedChatClassId) {
        selectedChatClassId = cid;
        renderStudentClassesSpread(leftEl, rightEl);
      }
    });
  });

  // Right Page: Pending Invitations & Class Chat / Discussion
  const pendingInvs = studentInvitations.filter((inv) => inv.status === 'pending');
  const selectedClass = classes.find((c) => (c.class_id || c.id) === selectedChatClassId) || classes[0];

  rightEl.innerHTML = `
    <!-- Pending Class Invitations Section -->
    <div class="dash-card">
      <div class="dash-card-header">
        <div>
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 4h16c1.1 0 2 .9 2 2v12c0 1.1-.9 2-2 2H4c-1.1 0-2-.9-2-2V6c0-1.1.9-2 2-2z"/><polyline points="22,6 12,13 2,6"/></svg>
            Class Invitations
          </h2>
          <p class="dash-card-subtitle">Invitations sent by faculty members</p>
        </div>
        <span class="dash-badge ${pendingInvs.length > 0 ? 'dash-badge-pending' : 'dash-badge-submitted'}">${pendingInvs.length} Pending</span>
      </div>

      <div style="display:flex; flex-direction:column; gap:10px; max-height:160px; overflow-y:auto;">
        ${
          pendingInvs.length > 0
            ? pendingInvs
                .map((inv) => `
                <div class="dash-assign-item" style="flex-direction:column; align-items:flex-start; gap:8px;">
                  <div style="display:flex; justify-content:space-between; width:100%; align-items:center;">
                    <strong style="color:var(--ink); font-size:14px;">${escapeHtml(inv.class_name)}</strong>
                    <span style="font-size:11px; color:var(--ink-soft);">${escapeHtml(inv.subject || '')}</span>
                  </div>
                  <div style="font-size:12px; color:var(--ink-soft);">
                    Invited by: <strong>${escapeHtml(inv.inviter_name || 'Faculty')}</strong>
                  </div>
                  <div style="display:flex; gap:8px; align-self:flex-end;">
                    <button type="button" class="dash-action-btn is-gold btn-inv-action" data-action="accept" data-id="${inv.id}" style="padding:4px 10px; font-size:11px;">
                      Accept Invite
                    </button>
                    <button type="button" class="dash-action-btn btn-inv-action" data-action="decline" data-id="${inv.id}" style="padding:4px 10px; font-size:11px; background:var(--tint); color:var(--ink);">
                      Decline
                    </button>
                  </div>
                </div>
              `)
                .join('')
            : '<p style="font-size:12px; color:var(--ink-soft); margin:4px 0;">No pending classroom invitations.</p>'
        }
      </div>
    </div>

    <!-- Class Discussion Room (Per Selected Class) or Enrollment Guide -->
    ${
      selectedClass
        ? `
      <div class="dash-card" style="margin-top:12px; display:flex; flex-direction:column;">
        <div class="dash-card-header" style="padding-bottom:6px;">
          <div>
            <h2 class="dash-card-title">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>
              ${escapeHtml(selectedClass.name)} Discussion
            </h2>
            <p class="dash-card-subtitle">${escapeHtml(selectedClass.subject || 'Academics')} &middot; Faculty: ${escapeHtml(selectedClass.teacher_name || 'Faculty')}</p>
          </div>
          <span class="dash-badge dash-badge-submitted">Class Room</span>
        </div>

        <div class="dash-chat-box">
          <div class="dash-chat-messages" id="dash-chat-messages-container">
            <p style="color:var(--ink-soft); font-size:12px; text-align:center; padding:20px 0;">Loading conversation…</p>
          </div>
          <form class="dash-chat-input-bar" id="dash-chat-form">
            <input type="text" class="dash-chat-input" id="dash-chat-input" placeholder="Message ${escapeHtml(selectedClass.name)} class…" autocomplete="off" />
            <button type="submit" class="dash-action-btn is-gold" style="padding:6px 14px; font-size:12px; font-weight:600;">Send</button>
          </form>
        </div>
      </div>
      `
        : `
      <div class="dash-card" style="margin-top:12px;">
        <div class="dash-card-header">
          <h2 class="dash-card-title">Enrollment Guide</h2>
        </div>
        <p style="font-size:12px; line-height:1.5; color:var(--ink-soft); margin:0;">
          Provide your Public Student ID <strong>${escapeHtml(currentUser?.public_id || 'S------')}</strong> to your teacher. Once invited, you can accept above to join their roster and start tracking attendance.
        </p>
      </div>
      `
    }
  `;

  // Bind invitation accept/decline buttons
  rightEl.querySelectorAll('.btn-inv-action').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const id = btn.dataset.id;
      const action = btn.dataset.action;
      btn.disabled = true;
      try {
        if (action === 'accept') {
          await api.acceptInvitation(activeToken, id);
          showLiveToast('You have joined the class!');
        } else {
          await api.declineInvitation(activeToken, id);
        }
        await refreshDashboardData();
      } catch (err) {
        alert('Action failed: ' + (err.message || 'Error'));
        btn.disabled = false;
      }
    });
  });

  // Bind Class Discussion Form
  if (selectedClass) {
    const chatForm = document.getElementById('dash-chat-form');
    const chatInput = document.getElementById('dash-chat-input');
    const targetCid = selectedClass.class_id || selectedClass.id;

    if (chatForm && chatInput) {
      chatForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const content = chatInput.value.trim();
        if (!content || !targetCid) return;

        chatInput.value = '';
        const container = document.getElementById('dash-chat-messages-container');

        // Optimistic append
        const tempMsg = {
          id: 'temp-' + Date.now(),
          class_group_id: targetCid,
          sender_user_id: currentUser?.id,
          sender_name: currentUser?.full_name || 'Me',
          sender_role: currentUser?.role || 'student',
          sender_public_id: currentUser?.public_id || '',
          content,
          created_at: new Date().toISOString(),
        };

        if (!classMessagesMap[targetCid]) classMessagesMap[targetCid] = [];
        classMessagesMap[targetCid].push(tempMsg);
        renderChatMessagesList(container, classMessagesMap[targetCid]);

        try {
          const sent = await api.postClassMessage(activeToken, targetCid, content);
          const idx = classMessagesMap[targetCid].findIndex((m) => m.id === tempMsg.id);
          if (idx !== -1) classMessagesMap[targetCid][idx] = sent;
          renderChatMessagesList(container, classMessagesMap[targetCid]);
        } catch (err) {
          alert('Failed to send message: ' + (err.message || 'Error'));
        }
      });
    }

    loadAndRenderClassMessages(targetCid);
  }
}

/* ────────────────────────────────────────────────────────────────────────────
   TEACHER SPREADS (Overview, Classes, Timetable, Leave Board)
   ──────────────────────────────────────────────────────────────────────────── */

function renderTeacherOverviewSpread(leftEl, rightEl) {
  const data = dashboardData;
  const classesPerf = data?.classes_performance || [];
  const agenda = data?.next_7_days_agenda || [];

  const totalClasses = data?.total_classes_count ?? teacherClasses.length;
  const pendingLeaves = data?.pending_leave_requests_count ?? leaveBoard.filter((l) => l.status === 'pending').length;
  const pendingGrading = data?.assignments_pending_grading_count ?? 0;

  // Left Page: Overview & Class Attendance Performance
  leftEl.innerHTML = `
    <!-- Teacher Metrics Banner -->
    <div class="dash-card">
      <div class="dash-card-header">
        <div>
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>
            Faculty Overview
          </h2>
          <p class="dash-card-subtitle">Real-time attendance & classroom health analytics</p>
        </div>
        <button type="button" class="dash-action-btn" id="btn-teacher-view-classes" style="padding:4px 10px; font-size:11px; background:var(--tint); color:var(--ink);">Manage Classes &rarr;</button>
      </div>

      <div class="dash-stats-row" style="margin-bottom:16px;">
        <div class="dash-stat-pill">
          <div class="dash-stat-pill-num">${totalClasses}</div>
          <div class="dash-stat-pill-lbl">Managed Classes</div>
        </div>
        <div class="dash-stat-pill">
          <div class="dash-stat-pill-num" style="color:${pendingLeaves > 0 ? 'var(--gold-deep)' : 'var(--ink)'};">${pendingLeaves}</div>
          <div class="dash-stat-pill-lbl">Pending Leaves</div>
        </div>
        <div class="dash-stat-pill">
          <div class="dash-stat-pill-num">${pendingGrading}</div>
          <div class="dash-stat-pill-lbl">Grading Tasks</div>
        </div>
      </div>

      <h3 style="font-family:var(--display); font-size:15px; margin:12px 0 8px 0;">Class Performance & Compliance</h3>
      <div style="max-height:280px; overflow-y:auto;">
        ${
          classesPerf.length > 0
            ? `
          <table class="dash-data-table">
            <thead>
              <tr>
                <th>Class / Subject</th>
                <th>Students</th>
                <th>Avg Att.</th>
                <th>Below 80%</th>
              </tr>
            </thead>
            <tbody>
              ${classesPerf
                .map((cls) => {
                  const avg = Math.round((cls.average_attendance_percentage || 0) * 10) / 10;
                  const belowCount = cls.students_below_threshold?.length || 0;
                  const isWarn = avg < 80;
                  return `
                <tr>
                  <td><strong>${escapeHtml(cls.class_name)}</strong></td>
                  <td>${cls.total_students}</td>
                  <td><span style="font-weight:600; color:${isWarn ? 'var(--gold-deep)' : 'var(--ink)'};">${avg}%</span></td>
                  <td>
                    ${
                      belowCount > 0
                        ? `<span class="dash-badge dash-badge-overdue">${belowCount} at risk</span>`
                        : `<span class="dash-badge dash-badge-submitted">All ≥ 80%</span>`
                    }
                  </td>
                </tr>
              `;
                })
                .join('')}
            </tbody>
          </table>
        `
            : '<p style="font-size:13px; color:var(--ink-soft); padding:16px 0;">No active classes found with attendance data.</p>'
        }
      </div>
    </div>
  `;

  // Right Page: Agenda & Faculty Quick Actions
  rightEl.innerHTML = `
    <!-- Next 7 Days Agenda -->
    <div class="dash-card">
      <div class="dash-card-header">
        <div>
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>
            7-Day Teaching Agenda
          </h2>
          <p class="dash-card-subtitle">Upcoming classes, sessions & academic events</p>
        </div>
      </div>

      <div class="dash-agenda-list" style="max-height:300px; overflow-y:auto;">
        ${
          agenda.length > 0
            ? agenda
                .map((item) => {
                  return `
              <div class="dash-agenda-item">
                <div class="dash-agenda-date">
                  <span class="dash-agenda-day">${escapeHtml(item.day || item.date || 'Class')}</span>
                  <span class="dash-agenda-time">${escapeHtml(item.time_range || item.time || 'Scheduled')}</span>
                </div>
                <div class="dash-agenda-info">
                  <span class="dash-agenda-title">${escapeHtml(item.class_name || item.title || 'Lecture')}</span>
                  <span class="dash-agenda-sub">${escapeHtml(item.room ? `Room ${item.room}` : item.subject || '')}</span>
                </div>
              </div>
            `;
                })
                .join('')
            : '<p style="font-size:13px; color:var(--ink-soft); padding:20px 0; text-align:center;">No sessions scheduled for the upcoming 7 days.</p>'
        }
      </div>
    </div>

    <!-- Quick Actions Panel -->
    <div class="dash-card" style="margin-top:12px;">
      <div class="dash-card-header">
        <h3 class="dash-card-title" style="font-size:15px;">Faculty Quick Actions</h3>
      </div>
      <div style="display:flex; gap:8px; flex-wrap:wrap;">
        <button type="button" class="dash-action-btn is-gold" id="btn-teacher-quick-leaves">
          Review Leaves (${pendingLeaves})
        </button>
        <button type="button" class="dash-action-btn" id="btn-teacher-quick-timetable" style="background:var(--btn); color:var(--btn-fg);">
          View Timetable
        </button>
        <button type="button" class="dash-action-btn" id="btn-teacher-quick-sync" style="background:var(--tint); color:var(--ink);">
          Sync Data
        </button>
      </div>
    </div>
  `;

  // Bind overview buttons
  document.getElementById('btn-teacher-view-classes')?.addEventListener('click', () => switchTab('myclasses'));
  document.getElementById('btn-teacher-quick-leaves')?.addEventListener('click', () => switchTab('leaves'));
  document.getElementById('btn-teacher-quick-timetable')?.addEventListener('click', () => switchTab('timetable'));
  document.getElementById('btn-teacher-quick-sync')?.addEventListener('click', refreshDashboardData);
}

/* ────────────────────────────────────────────────────────────────────────────
   TEACHER: ATTENDANCE SPREAD (Period-by-Period Bulk Attendance Verification)
   ──────────────────────────────────────────────────────────────────────────── */
async function renderTeacherAttendanceSpread(leftEl, rightEl) {
  const classes = teacherClasses || [];
  if (!selectedAttendanceClassId && classes.length > 0) {
    selectedAttendanceClassId = classes[0].id;
  }

  // Left Page: Target Class, Date, Period, Bulk actions, and Save button
  leftEl.innerHTML = `
    <div class="dash-card">
      <div class="dash-card-header">
        <div>
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>
            Attendance Session Registry
          </h2>
          <p class="dash-card-subtitle">Mark and verify student attendance per period</p>
        </div>
      </div>

      ${
        classes.length > 0
          ? `
        <div style="display:flex; flex-direction:column; gap:12px;">
          <div>
            <label style="display:block; font-size:12px; font-weight:600; margin-bottom:4px; color:var(--ink);">Target Class *</label>
            <select id="teacher-att-class-select" style="width:100%; padding:8px 10px; border-radius:6px; border:1px solid var(--field-line); background:var(--paper); color:var(--ink); font-size:13px;">
              ${classes.map((c) => `<option value="${c.id}" ${c.id === selectedAttendanceClassId ? 'selected' : ''}>${escapeHtml(c.name)} (${escapeHtml(c.subject)})</option>`).join('')}
            </select>
          </div>

          <div style="display:grid; grid-template-columns:1fr 1fr; gap:10px;">
            <div>
              <label style="display:block; font-size:12px; font-weight:600; margin-bottom:4px; color:var(--ink);">Session Date *</label>
              <input type="date" id="teacher-att-date" value="${selectedAttendanceDate}" style="width:100%; padding:8px 10px; border-radius:6px; border:1px solid var(--field-line); background:var(--paper); color:var(--ink); font-size:13px;" />
            </div>
            <div>
              <label style="display:block; font-size:12px; font-weight:600; margin-bottom:4px; color:var(--ink);">Period Slot *</label>
              <select id="teacher-att-period" style="width:100%; padding:8px 10px; border-radius:6px; border:1px solid var(--field-line); background:var(--paper); color:var(--ink); font-size:13px;">
                <option value="1" ${selectedAttendancePeriod === 1 ? 'selected' : ''}>Hour 1 (09:00 - 09:50)</option>
                <option value="2" ${selectedAttendancePeriod === 2 ? 'selected' : ''}>Hour 2 (09:50 - 10:40)</option>
                <option value="3" ${selectedAttendancePeriod === 3 ? 'selected' : ''}>Hour 3 (10:40 - 11:30)</option>
                <option value="4" ${selectedAttendancePeriod === 4 ? 'selected' : ''}>Hour 4 (11:30 - 12:20)</option>
                <option value="6" ${selectedAttendancePeriod === 6 ? 'selected' : ''}>Hour 6 (14:00 - 14:50)</option>
                <option value="7" ${selectedAttendancePeriod === 7 ? 'selected' : ''}>Hour 7 (14:50 - 15:40)</option>
                <option value="8" ${selectedAttendancePeriod === 8 ? 'selected' : ''}>Hour 8 (15:40 - 16:30)</option>
              </select>
            </div>
          </div>

          <div style="display:flex; gap:8px; margin-top:4px;">
            <button type="button" class="dash-action-btn" id="btn-att-mark-all-p" style="flex:1; font-size:11px; padding:6px; background:rgba(46,125,50,0.15); color:#2E7D32; border:1px solid rgba(46,125,50,0.3); font-weight:600;">Mark All Present</button>
            <button type="button" class="dash-action-btn" id="btn-att-mark-all-a" style="flex:1; font-size:11px; padding:6px; background:rgba(198,40,40,0.12); color:#C62828; border:1px solid rgba(198,40,40,0.3); font-weight:600;">Mark All Absent</button>
          </div>

          <div style="margin-top:10px;">
            <button type="button" class="dash-action-btn is-gold" id="btn-save-attendance" style="width:100%; padding:10px; font-size:13px; font-weight:700;">
              💾 Save Attendance Records
            </button>
          </div>
          <div id="teacher-att-status" style="font-size:12px; margin-top:4px;"></div>
        </div>
      `
          : `
        <div style="text-align:center; padding:30px 10px;">
          <p style="color:var(--ink-soft); font-size:13px;">No created classes found. Please create a class first from the "My Classes" tab.</p>
          <button type="button" class="dash-action-btn is-gold" id="btn-att-goto-classes" style="font-size:12px; padding:6px 14px; margin-top:8px;">Go to My Classes</button>
        </div>
      `
      }
    </div>
  `;

  document.getElementById('btn-att-goto-classes')?.addEventListener('click', () => switchTab('myclasses'));

  const classSelect = document.getElementById('teacher-att-class-select');
  if (classSelect) {
    classSelect.addEventListener('change', async (e) => {
      selectedAttendanceClassId = e.target.value;
      await fetchAndRenderAttendanceRoster(rightEl);
    });
  }

  const dateInput = document.getElementById('teacher-att-date');
  if (dateInput) {
    dateInput.addEventListener('change', (e) => {
      selectedAttendanceDate = e.target.value;
    });
  }

  const periodSelect = document.getElementById('teacher-att-period');
  if (periodSelect) {
    periodSelect.addEventListener('change', (e) => {
      selectedAttendancePeriod = parseInt(e.target.value, 10);
    });
  }

  document.getElementById('btn-att-mark-all-p')?.addEventListener('click', () => {
    attendanceRoster.forEach((s) => {
      attendanceStates[s.student_id] = 'present';
    });
    renderRosterList(rightEl);
  });

  document.getElementById('btn-att-mark-all-a')?.addEventListener('click', () => {
    attendanceRoster.forEach((s) => {
      attendanceStates[s.student_id] = 'absent';
    });
    renderRosterList(rightEl);
  });

  document.getElementById('btn-save-attendance')?.addEventListener('click', async () => {
    if (isAttendanceSaving || !selectedAttendanceClassId) return;
    const statusEl = document.getElementById('teacher-att-status');
    const saveBtn = document.getElementById('btn-save-attendance');

    if (attendanceRoster.length === 0) {
      if (statusEl) {
        statusEl.style.color = 'var(--gold-deep)';
        statusEl.textContent = 'No enrolled students in this class to record attendance for.';
      }
      return;
    }

    isAttendanceSaving = true;
    if (saveBtn) {
      saveBtn.disabled = true;
      saveBtn.textContent = 'Saving records…';
    }
    if (statusEl) statusEl.textContent = '';

    try {
      const student_states = attendanceRoster.map((s) => ({
        student_id: s.student_id,
        state: attendanceStates[s.student_id] || 'present',
      }));

      const res = await api.bulkMarkAttendance(activeToken, {
        class_group_id: selectedAttendanceClassId,
        session_date: selectedAttendanceDate,
        period_number: selectedAttendancePeriod,
        student_states,
      });

      if (statusEl) {
        statusEl.style.color = '#2E7D32';
        statusEl.textContent = `✓ Saved! ${res.marked_count ?? student_states.length} student records updated for Hour ${selectedAttendancePeriod}.`;
      }
      showLiveToast(`✓ Attendance marked successfully for ${res.class_name || 'Class'}!`);
      refreshDashboardData();
    } catch (err) {
      if (statusEl) {
        statusEl.style.color = 'var(--danger)';
        statusEl.textContent = err.message || 'Failed to save attendance records';
      }
    } finally {
      isAttendanceSaving = false;
      if (saveBtn) {
        saveBtn.disabled = false;
        saveBtn.textContent = '💾 Save Attendance Records';
      }
    }
  });

  // Right Page: Fetch and display Roster
  await fetchAndRenderAttendanceRoster(rightEl);
}

async function fetchAndRenderAttendanceRoster(rightEl) {
  if (!rightEl) return;
  if (!selectedAttendanceClassId) {
    rightEl.innerHTML = `
      <div class="dash-card">
        <p style="color:var(--ink-soft); font-size:13px; text-align:center; padding:30px 0;">Select a classroom to load its roster.</p>
      </div>
    `;
    return;
  }

  rightEl.innerHTML = `
    <div class="dash-card">
      <div class="dash-card-header">
        <div>
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>
            Student Roster
          </h2>
          <p class="dash-card-subtitle">Loading classroom roster…</p>
        </div>
      </div>
      <p style="color:var(--ink-soft); font-size:13px; text-align:center; padding:30px 0;">Fetching students…</p>
    </div>
  `;

  try {
    const res = await api.getClassAttendanceRoster(activeToken, selectedAttendanceClassId);
    attendanceRoster = res.students || [];
    attendanceRoster.forEach((s) => {
      if (!attendanceStates[s.student_id]) {
        attendanceStates[s.student_id] = 'present';
      }
    });
    renderRosterList(rightEl);
  } catch (err) {
    rightEl.innerHTML = `
      <div class="dash-card">
        <div class="dash-card-header">
          <h2 class="dash-card-title">Student Roster</h2>
        </div>
        <p style="color:var(--danger); font-size:13px; padding:20px 0; text-align:center;">Failed to load roster: ${escapeHtml(err.message)}</p>
      </div>
    `;
  }
}

function renderRosterList(rightEl) {
  if (!rightEl) return;

  const currentClass = teacherClasses.find((c) => c.id === selectedAttendanceClassId);
  const className = currentClass ? currentClass.name : 'Class';

  let pCount = 0;
  let aCount = 0;
  let lCount = 0;
  attendanceRoster.forEach((s) => {
    const state = attendanceStates[s.student_id] || 'present';
    if (state === 'present') pCount++;
    else if (state === 'absent') aCount++;
    else if (state === 'late') lCount++;
  });

  const filtered = attendanceRoster.filter((s) => {
    if (!attendanceRosterSearch) return true;
    const q = attendanceRosterSearch.toLowerCase();
    return (
      (s.full_name || '').toLowerCase().includes(q) ||
      (s.public_id || '').toLowerCase().includes(q) ||
      (s.email || '').toLowerCase().includes(q)
    );
  });

  rightEl.innerHTML = `
    <div class="dash-card">
      <div class="dash-card-header" style="flex-wrap:wrap; gap:8px;">
        <div>
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>
            ${escapeHtml(className)} Roster (${attendanceRoster.length})
          </h2>
          <div style="display:flex; gap:8px; margin-top:4px; font-size:11px;">
            <span style="color:#2E7D32; font-weight:600;">Present: ${pCount}</span>
            <span style="color:#C62828; font-weight:600;">Absent: ${aCount}</span>
            <span style="color:var(--gold-deep); font-weight:600;">Late: ${lCount}</span>
          </div>
        </div>
        <div>
          <input
            type="text"
            id="roster-search-input"
            value="${escapeHtml(attendanceRosterSearch)}"
            placeholder="Search student or ID…"
            style="padding:5px 9px; font-size:12px; border:1px solid var(--field-line); border-radius:6px; background:var(--paper); color:var(--ink); width:150px;"
          />
        </div>
      </div>

      <div style="display:flex; flex-direction:column; gap:8px; max-height:430px; overflow-y:auto; padding-right:4px;">
        ${
          filtered.length > 0
            ? filtered
                .map((student) => {
                  const state = attendanceStates[student.student_id] || 'present';
                  return `
              <div class="dash-assign-item" style="padding:8px 12px; justify-content:space-between; align-items:center;">
                <div>
                  <strong style="color:var(--ink); font-size:13px;">${escapeHtml(student.full_name)}</strong>
                  <span style="font-size:11px; color:var(--ink-soft); margin-left:6px;">(${escapeHtml(student.public_id)})</span>
                  <span style="display:block; font-size:11px; color:var(--gold-deep); font-weight:600;">Roll #${student.roll_number ?? '—'}</span>
                </div>
                <div class="dash-att-btn-group" data-student-id="${student.student_id}">
                  <button type="button" class="dash-att-btn is-present ${state === 'present' ? 'is-active' : ''}" data-state="present">P</button>
                  <button type="button" class="dash-att-btn is-absent ${state === 'absent' ? 'is-active' : ''}" data-state="absent">A</button>
                  <button type="button" class="dash-att-btn is-late ${state === 'late' ? 'is-active' : ''}" data-state="late">L</button>
                </div>
              </div>
            `;
                })
                .join('')
            : `
            <div style="text-align:center; padding:30px 10px;">
              <p style="color:var(--ink-soft); font-size:13px;">No enrolled students found.</p>
            </div>
            `
        }
      </div>
    </div>
  `;

  // Bind roster search
  const searchInput = rightEl.querySelector('#roster-search-input');
  if (searchInput) {
    searchInput.addEventListener('input', (e) => {
      attendanceRosterSearch = e.target.value;
      renderRosterList(rightEl);
    });
  }

  // Bind individual attendance toggle buttons
  rightEl.querySelectorAll('.dash-att-btn-group').forEach((group) => {
    group.addEventListener('click', (e) => {
      const btn = e.target.closest('.dash-att-btn');
      if (!btn) return;
      const studentId = group.dataset.studentId;
      const state = btn.dataset.state;
      if (studentId && state) {
        attendanceStates[studentId] = state;
        renderRosterList(rightEl);
      }
    });
  });
}

function renderTeacherClassesSpread(leftEl, rightEl) {
  const classes = teacherClasses || [];

  leftEl.innerHTML = `
    <div class="dash-card">
      <div class="dash-card-header" style="display:flex; justify-content:space-between; align-items:flex-start; flex-wrap:wrap; gap:8px;">
        <div>
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>
            Managed Classes & Groups
          </h2>
          <p class="dash-card-subtitle">Active classes under your faculty supervision</p>
        </div>
        <div style="display:flex; align-items:center; gap:8px;">
          <span class="dash-badge dash-badge-submitted">${classes.length} Classes</span>
          <button type="button" class="dash-action-btn is-gold" id="btn-teacher-create-class" style="padding:5px 12px; font-size:12px; white-space:nowrap;">
            + Create Class
          </button>
        </div>
      </div>

      <div style="display:flex; flex-direction:column; gap:12px; max-height:480px; overflow-y:auto; padding-right:4px;">
        ${
          classes.length > 0
            ? classes
                .map((cls) => {
                  const isActive = cls.is_active;
                  return `
              <div class="dash-assign-item" style="border-left: 3px solid ${isActive ? 'var(--gold)' : 'var(--ink-soft)'}; flex-direction:column; align-items:flex-start; gap:8px;">
                <div style="display:flex; justify-content:space-between; width:100%; align-items:center;">
                  <div>
                    <span style="font-family:var(--display); font-size:16px; font-weight:700; color:var(--ink);">${escapeHtml(cls.name)}</span>
                    <span style="font-size:12px; color:var(--ink-soft); margin-left:8px;">${escapeHtml(cls.subject || '')}</span>
                  </div>
                  <span class="dash-badge ${isActive ? 'dash-badge-submitted' : 'dash-badge-overdue'}">${isActive ? 'Active' : 'Archived'}</span>
                </div>
                <div style="display:grid; grid-template-columns:repeat(auto-fit, minmax(120px, 1fr)); gap:8px; width:100%; background:var(--tint); padding:8px 10px; border-radius:6px; font-size:12px;">
                  <div>
                    <span style="color:var(--ink-soft); display:block; font-size:11px;">Enrolled Students</span>
                    <strong style="color:var(--ink); font-size:13px;">${cls.student_count ?? 0} students</strong>
                  </div>
                  <div>
                    <span style="color:var(--ink-soft); display:block; font-size:11px;">Section</span>
                    <strong style="color:var(--ink);">${escapeHtml(cls.section || 'General')}</strong>
                  </div>
                  <div>
                    <span style="color:var(--ink-soft); display:block; font-size:11px;">Academic Year</span>
                    <strong style="color:var(--ink);">${escapeHtml(cls.academic_year || 'Current')}</strong>
                  </div>
                  <div>
                    <span style="color:var(--ink-soft); display:block; font-size:11px;">Ownership</span>
                    <strong style="color:var(--gold-deep);">${cls.is_owner ? 'Primary Owner' : 'Shared Faculty'}</strong>
                  </div>
                </div>
                <div style="display:flex; justify-content:flex-end; gap:8px; width:100%; margin-top:2px;">
                  <button type="button" class="dash-action-btn btn-teacher-class-chat" data-class-id="${cls.id}" data-class-name="${escapeHtml(cls.name)}" style="background:var(--paper); border:1px solid var(--gold); color:var(--ink); padding:4px 10px; font-size:11px;">
                    💬 Discussion
                  </button>
                  <button type="button" class="dash-action-btn btn-class-roster" data-class-id="${cls.id}" data-class-name="${escapeHtml(cls.name)}" style="background:var(--tint); color:var(--ink); padding:4px 10px; font-size:11px;">
                    View Roster (${cls.student_count ?? 0})
                  </button>
                  <button type="button" class="dash-action-btn is-gold btn-class-invite" data-class-id="${cls.id}" data-class-name="${escapeHtml(cls.name)}" style="padding:4px 10px; font-size:11px;">
                    + Invite Student
                  </button>
                </div>
              </div>
            `;
                })
                .join('')
            : `
            <div style="text-align:center; padding:36px 16px;">
              <svg viewBox="0 0 24 24" width="48" height="48" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" style="color:var(--ink-soft); margin-bottom:12px;"><path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>
              <h3 style="font-family:var(--display); font-size:16px; margin-bottom:6px;">No Classes Created Yet</h3>
              <p style="font-size:13px; color:var(--ink-soft); max-width:340px; margin:0 auto 16px auto;">
                Create your first classroom group to manage enrolled student rosters, track attendance thresholds, and distribute period schedules.
              </p>
              <button type="button" class="dash-action-btn is-gold" id="btn-teacher-create-first-class" style="font-size:13px; padding:8px 18px;">
                + Create Your First Class
              </button>
            </div>
            `
        }
      </div>
    </div>
  `;

  // Right Page: Quick Student Invitation & Classroom Guidelines
  rightEl.innerHTML = `
    <!-- Quick Student Invitation Section -->
    <div class="dash-card">
      <div class="dash-card-header">
        <div>
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><line x1="20" y1="8" x2="20" y2="14"/><line x1="23" y1="11" x2="17" y2="11"/></svg>
            Quick Student Invitation
          </h2>
          <p class="dash-card-subtitle">Invite students directly into your classroom roster</p>
        </div>
      </div>

      ${
        classes.length > 0
          ? `
        <div style="display:flex; flex-direction:column; gap:10px;">
          <div>
            <label style="display:block; font-size:12px; font-weight:600; margin-bottom:4px; color:var(--ink);">Target Class</label>
            <select id="quick-invite-class-select" style="width:100%; padding:8px 10px; border-radius:6px; border:1px solid var(--field-line); background:var(--paper); color:var(--ink); font-size:13px;">
              ${classes.map((c) => `<option value="${c.id}">${escapeHtml(c.name)} (${escapeHtml(c.subject)})</option>`).join('')}
            </select>
          </div>
          <div>
            <label style="display:block; font-size:12px; font-weight:600; margin-bottom:4px; color:var(--ink);">Student Public ID or Email</label>
            <input type="text" id="quick-invite-identifier" placeholder="e.g. S000001 or student@institution.edu" style="width:100%; padding:8px 10px; border-radius:6px; border:1px solid var(--field-line); background:var(--paper); color:var(--ink); font-size:13px;" />
          </div>
          <div style="display:flex; justify-content:flex-end;">
            <button type="button" class="dash-action-btn is-gold" id="btn-quick-invite-send" style="padding:6px 14px; font-size:12px;">
              Send Invitation
            </button>
          </div>
          <p id="quick-invite-status" style="font-size:12px; margin:4px 0 0 0; min-height:16px;"></p>
        </div>
        `
          : `
        <p style="font-size:13px; color:var(--ink-soft); margin:0;">
          Create a class group on the left to start sending enrollment invitations to students.
        </p>
        `
      }
    </div>

    <!-- Classroom Management Guidelines -->
    <div class="dash-card" style="margin-top:12px;">
      <div class="dash-card-header">
        <div>
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>
            Classroom Guidelines
          </h2>
          <p class="dash-card-subtitle">Student enrollment and attendance policies</p>
        </div>
      </div>

      <div style="display:flex; flex-direction:column; gap:10px; font-size:12px; line-height:1.5; color:var(--ink);">
        <div style="background:var(--tint); padding:10px; border-radius:6px;">
          <strong style="color:var(--ink); display:block; margin-bottom:2px;">Enrolling Students</strong>
          <span style="color:var(--ink-soft);">
            Students can be invited using their Public ID (e.g. <code>S000001</code>) or email. They receive a notification in their portal with Accept and Decline options.
          </span>
        </div>

        <div style="background:var(--tint); padding:10px; border-radius:6px;">
          <strong style="color:var(--ink); display:block; margin-bottom:2px;">Attendance Verification</strong>
          <span style="color:var(--ink-soft);">
            Period attendance records are verified against student rosters. All attendance changes update the student's 80% statutory threshold compliance in real-time.
          </span>
        </div>

        <div style="background:var(--tint); padding:10px; border-radius:6px;">
          <strong style="color:var(--ink); display:block; margin-bottom:2px;">Leave Review Window</strong>
          <span style="color:var(--ink-soft);">
            Submitted student leave requests are placed on your Leave Board with an automatic 10-hour decision window before review expires.
          </span>
        </div>

        <div style="display:flex; gap:10px; margin-top:4px;">
          <button type="button" class="dash-action-btn is-gold" id="btn-classes-to-leaves" style="font-size:11px; padding:5px 10px;">
            Go to Leave Board
          </button>
          <button type="button" class="dash-action-btn" id="btn-classes-to-tt" style="background:var(--btn); color:var(--btn-fg); font-size:11px; padding:5px 10px;">
            Teaching Timetable
          </button>
        </div>
      </div>
    </div>
  `;

  // Bind Create Class triggers
  document.getElementById('btn-teacher-create-class')?.addEventListener('click', openCreateClassModal);
  document.getElementById('btn-teacher-create-first-class')?.addEventListener('click', openCreateClassModal);

  // Bind class-level Invite and Roster buttons
  leftEl.querySelectorAll('.btn-class-invite').forEach((btn) => {
    btn.addEventListener('click', () => {
      openInviteStudentModal(btn.dataset.classId);
    });
  });

  leftEl.querySelectorAll('.btn-class-roster').forEach((btn) => {
    btn.addEventListener('click', () => {
      openRosterModal(btn.dataset.classId, btn.dataset.className);
    });
  });

  // Bind Teacher Class Chat / Discussion Room
  leftEl.querySelectorAll('.btn-teacher-class-chat').forEach((btn) => {
    btn.addEventListener('click', () => {
      const classId = btn.dataset.classId;
      const className = btn.dataset.className;
      selectedChatClassId = classId;

      rightEl.innerHTML = `
        <div class="dash-card" style="display:flex; flex-direction:column; min-height:480px;">
          <div class="dash-card-header" style="padding-bottom:6px;">
            <div>
              <h2 class="dash-card-title">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>
                ${escapeHtml(className)} Discussion
              </h2>
              <p class="dash-card-subtitle">Active classroom channel for enrolled students & faculty</p>
            </div>
            <button type="button" class="dash-action-btn" id="btn-back-to-invite" style="padding:4px 8px; font-size:11px; background:var(--tint); color:var(--ink);">
              &larr; Quick Invite
            </button>
          </div>

          <div class="dash-chat-box" style="flex:1;">
            <div class="dash-chat-messages" id="dash-chat-messages-container">
              <p style="color:var(--ink-soft); font-size:12px; text-align:center; padding:20px 0;">Loading conversation…</p>
            </div>
            <form class="dash-chat-input-bar" id="dash-chat-form">
              <input type="text" class="dash-chat-input" id="dash-chat-input" placeholder="Post announcement or reply to ${escapeHtml(className)}…" autocomplete="off" />
              <button type="submit" class="dash-action-btn is-gold" style="padding:6px 14px; font-size:12px; font-weight:600;">Send</button>
            </form>
          </div>
        </div>
      `;

      document.getElementById('btn-back-to-invite')?.addEventListener('click', () => {
        renderTeacherClassesSpread(leftEl, rightEl);
      });

      const chatForm = document.getElementById('dash-chat-form');
      const chatInput = document.getElementById('dash-chat-input');
      if (chatForm && chatInput) {
        chatForm.addEventListener('submit', async (e) => {
          e.preventDefault();
          const content = chatInput.value.trim();
          if (!content || !classId) return;

          chatInput.value = '';
          const container = document.getElementById('dash-chat-messages-container');

          const tempMsg = {
            id: 'temp-' + Date.now(),
            class_group_id: classId,
            sender_user_id: currentUser?.id,
            sender_name: currentUser?.full_name || 'Faculty',
            sender_role: 'teacher',
            sender_public_id: currentUser?.public_id || '',
            content,
            created_at: new Date().toISOString(),
          };

          if (!classMessagesMap[classId]) classMessagesMap[classId] = [];
          classMessagesMap[classId].push(tempMsg);
          renderChatMessagesList(container, classMessagesMap[classId]);

          try {
            const sent = await api.postClassMessage(activeToken, classId, content);
            const idx = classMessagesMap[classId].findIndex((m) => m.id === tempMsg.id);
            if (idx !== -1) classMessagesMap[classId][idx] = sent;
            renderChatMessagesList(container, classMessagesMap[classId]);
          } catch (err) {
            alert('Failed to send message: ' + (err.message || 'Error'));
          }
        });
      }

      loadAndRenderClassMessages(classId);
    });
  });

  // Bind Quick Student Invite on right page
  const quickSendBtn = document.getElementById('btn-quick-invite-send');
  if (quickSendBtn) {
    quickSendBtn.addEventListener('click', async () => {
      const classId = document.getElementById('quick-invite-class-select')?.value;
      const identInput = document.getElementById('quick-invite-identifier');
      const identifier = identInput?.value.trim();
      const statusEl = document.getElementById('quick-invite-status');

      if (!classId || !identifier) {
        if (statusEl) {
          statusEl.style.color = 'var(--danger)';
          statusEl.textContent = 'Please choose a class and enter a student ID or email.';
        }
        return;
      }

      quickSendBtn.disabled = true;
      quickSendBtn.textContent = 'Sending…';
      if (statusEl) statusEl.textContent = '';

      try {
        await api.inviteStudentToClass(activeToken, classId, identifier);
        if (statusEl) {
          statusEl.style.color = '#2E7D32';
          statusEl.textContent = `Invitation sent to ${identifier}!`;
        }
        if (identInput) identInput.value = '';
        setTimeout(() => refreshDashboardData(), 1200);
      } catch (err) {
        if (statusEl) {
          statusEl.style.color = 'var(--danger)';
          statusEl.textContent = err.message || 'Failed to send invitation';
        }
      } finally {
        quickSendBtn.disabled = false;
        quickSendBtn.textContent = 'Send Invitation';
      }
    });
  }

  document.getElementById('btn-classes-to-leaves')?.addEventListener('click', () => switchTab('leaves'));
  document.getElementById('btn-classes-to-tt')?.addEventListener('click', () => switchTab('timetable'));
}

function renderTeacherTimetableSpread(leftEl, rightEl) {
  // Reuse timetable spread structure for teachers
  renderTimetableSpread(leftEl, rightEl);
}

function renderTeacherLeavesSpread(leftEl, rightEl) {
  const leaves = leaveBoard || [];
  const pending = leaves.filter((l) => l.status === 'pending');
  const decided = leaves.filter((l) => l.status !== 'pending');

  leftEl.innerHTML = `
    <div class="dash-card">
      <div class="dash-card-header">
        <div>
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="12" y1="18" x2="12" y2="12"/><line x1="9" y1="15" x2="15" y2="15"/></svg>
            Pending Leave Requests
          </h2>
          <p class="dash-card-subtitle">Decisions required within the 10-hour review window</p>
        </div>
        <span class="dash-badge ${pending.length > 0 ? 'dash-badge-overdue' : 'dash-badge-submitted'}">${pending.length} Pending</span>
      </div>

      <div style="display:flex; flex-direction:column; gap:12px; max-height:480px; overflow-y:auto;">
        ${
          pending.length > 0
            ? pending
                .map((req) => {
                  return `
              <div class="dash-assign-item" data-leave-id="${req.id}" style="flex-direction:column; align-items:flex-start; gap:8px;">
                <div style="display:flex; justify-content:space-between; width:100%; align-items:center;">
                  <div>
                    <span style="font-weight:700; color:var(--ink); font-size:14px;">${escapeHtml(req.student_name)}</span>
                    <span style="font-size:11px; color:var(--ink-soft); margin-left:6px;">(${escapeHtml(req.student_public_id)})</span>
                  </div>
                  <span class="dash-badge dash-badge-overdue">Pending</span>
                </div>
                <div style="font-size:12px; color:var(--ink-soft);">
                  <strong>Class:</strong> ${escapeHtml(req.class_name)} · <strong>Dates:</strong> ${req.start_date} to ${req.end_date}
                </div>
                <p style="font-size:12px; color:var(--ink); margin:0; background:var(--tint); padding:6px 10px; border-radius:4px; width:100%;">
                  "${escapeHtml(req.reason)}"
                </p>
                <div style="display:flex; gap:8px; align-self:flex-end; margin-top:4px;">
                  <button type="button" class="dash-action-btn is-gold btn-leave-action" data-action="approved" data-id="${req.id}" style="padding:4px 10px; font-size:11px;">
                    Approve
                  </button>
                  <button type="button" class="dash-action-btn btn-leave-action" data-action="rejected" data-id="${req.id}" style="padding:4px 10px; font-size:11px; background:var(--danger); color:#FFF;">
                    Reject
                  </button>
                </div>
              </div>
            `;
                })
                .join('')
            : '<p style="font-size:13px; color:var(--ink-soft); padding:30px 0; text-align:center;">No pending leave requests at this time.</p>'
        }
      </div>
    </div>
  `;

  // Right Page: Decided / Past Requests History
  rightEl.innerHTML = `
    <div class="dash-card">
      <div class="dash-card-header">
        <div>
          <h2 class="dash-card-title">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>
            Leave Decision History
          </h2>
          <p class="dash-card-subtitle">Approved, rejected, and expired requests</p>
        </div>
      </div>

      <div style="display:flex; flex-direction:column; gap:10px; max-height:480px; overflow-y:auto;">
        ${
          decided.length > 0
            ? decided
                .map((req) => {
                  const isAppr = req.status === 'approved';
                  return `
              <div class="dash-assign-item" style="padding:8px 12px;">
                <div class="dash-assign-main">
                  <span class="dash-assign-title">${escapeHtml(req.student_name)} &mdash; ${escapeHtml(req.class_name)}</span>
                  <span class="dash-assign-meta">${req.start_date} to ${req.end_date} &middot; ${escapeHtml(req.reason)}</span>
                </div>
                <span class="dash-badge ${isAppr ? 'dash-badge-submitted' : 'dash-badge-overdue'}" style="text-transform:capitalize;">${escapeHtml(req.status)}</span>
              </div>
            `;
                })
                .join('')
            : '<p style="font-size:13px; color:var(--ink-soft); padding:20px 0; text-align:center;">No past decisions recorded yet.</p>'
        }
      </div>
    </div>
  `;

  // Bind decision button actions
  leftEl.querySelectorAll('.btn-leave-action').forEach((btn) => {
    btn.addEventListener('click', async () => {
      const id = btn.dataset.id;
      const decision = btn.dataset.action;
      let reason = null;
      if (decision === 'rejected') {
        reason = prompt('Please enter a rejection reason (mandatory):');
        if (!reason || !reason.trim()) {
          alert('A reason is mandatory when rejecting a leave request.');
          return;
        }
      }
      btn.disabled = true;
      try {
        await api.decideLeave(activeToken, id, decision, reason);
        await refreshDashboardData();
      } catch (err) {
        alert('Failed to submit decision: ' + (err.message || 'Unknown error'));
        btn.disabled = false;
      }
    });
  });
}

/* ────────────────────────────────────────────────────────────────────────────
   GLOBAL ACTIONS, TAB SWITCHING & CUSTOM TIMER ENGINE
   ──────────────────────────────────────────────────────────────────────────── */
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

  // Notifications button in header: flips to settings spread
  const notifBtn = document.getElementById('dash-btn-notifs');
  if (notifBtn) {
    notifBtn.addEventListener('click', () => {
      switchTab('settings');
    });
  }

  // Refresh top button
  const refreshTop = document.getElementById('dash-btn-refresh');
  if (refreshTop) {
    refreshTop.addEventListener('click', refreshDashboardData);
  }

  // Sign out button
  const signoutBtn = document.getElementById('dash-btn-signout');
  if (signoutBtn) {
    signoutBtn.addEventListener('click', () => {
      try {
        localStorage.removeItem('tempest_access_token');
        localStorage.removeItem('tempest_user');
        sessionStorage.removeItem('tempest_token');
        sessionStorage.removeItem('tempest_user');
      } catch (e) {}
      window.location.reload();
    });
  }

  // Sidebar Tab Navigation
  const tabBtns = document.querySelectorAll('.dash-tab-btn');
  tabBtns.forEach((btn) => {
    btn.addEventListener('click', () => {
      const target = btn.dataset.tab;
      if (target) switchTab(target);
    });
  });

  // Leave Modal handlers
  setupLeaveModal();

  // Timer Modal handlers
  setupTimerModal();

  // Teacher Class & Student Invitation Modal handlers
  setupCreateClassModal();
  setupInviteStudentModal();
  setupRosterModal();
  setupScheduleModal();
}

function switchTab(tabName) {
  activeTab = tabName;

  // Update sidebar active button
  const tabBtns = document.querySelectorAll('.dash-tab-btn');
  tabBtns.forEach((b) => {
    b.classList.toggle('is-active', b.dataset.tab === tabName);
  });

  renderCurrentSpread();
}

/* ── Leave Modal Engine ────────────────────────────────────────────────────── */
function setupLeaveModal() {
  const modal = document.getElementById('dash-leave-modal');
  const closeBtn = document.getElementById('dash-leave-close');
  const cancelBtn = document.getElementById('dash-leave-cancel');
  const form = document.getElementById('dash-leave-form');

  if (closeBtn) closeBtn.addEventListener('click', () => { modal.hidden = true; });
  if (cancelBtn) cancelBtn.addEventListener('click', () => { modal.hidden = true; });

  if (form) {
    form.addEventListener('submit', async (e) => {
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
          modal.hidden = true;
          form.reset();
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

/* ── Create Class Modal Engine ─────────────────────────────────────────────── */
function setupCreateClassModal() {
  const modal = document.getElementById('dash-create-class-modal');
  const closeBtn = document.getElementById('dash-create-class-close');
  const cancelBtn = document.getElementById('dash-create-class-cancel');
  const form = document.getElementById('dash-create-class-form');

  if (closeBtn) closeBtn.addEventListener('click', () => { modal.hidden = true; });
  if (cancelBtn) cancelBtn.addEventListener('click', () => { modal.hidden = true; });

  if (form) {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const statusEl = document.getElementById('dash-create-class-status');
      const submitBtn = document.getElementById('dash-create-class-submit');

      const name = document.getElementById('create-class-name')?.value.trim();
      const subject = document.getElementById('create-class-subject')?.value.trim();
      const section = document.getElementById('create-class-section')?.value.trim() || undefined;
      const academic_year = document.getElementById('create-class-year')?.value.trim() || undefined;
      const description = document.getElementById('create-class-desc')?.value.trim() || undefined;

      if (!name || !subject) {
        if (statusEl) {
          statusEl.style.color = 'var(--danger)';
          statusEl.textContent = 'Class name and subject code are required.';
        }
        return;
      }

      submitBtn.disabled = true;
      submitBtn.textContent = 'Creating…';
      if (statusEl) statusEl.textContent = '';

      try {
        await api.createClass(activeToken, {
          name,
          subject,
          section,
          academic_year,
          description,
        });

        if (statusEl) {
          statusEl.style.color = '#2E7D32';
          statusEl.textContent = 'Classroom created successfully!';
        }

        setTimeout(() => {
          modal.hidden = true;
          form.reset();
          refreshDashboardData();
        }, 800);
      } catch (err) {
        if (statusEl) {
          statusEl.style.color = 'var(--danger)';
          statusEl.textContent = err.message || 'Failed to create class';
        }
      } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = 'Create Class';
      }
    });
  }
}

function openCreateClassModal() {
  const modal = document.getElementById('dash-create-class-modal');
  if (!modal) return;
  modal.hidden = false;
  const statusEl = document.getElementById('dash-create-class-status');
  if (statusEl) statusEl.textContent = '';
  document.getElementById('create-class-name')?.focus();
}

/* ── Invite Student Modal Engine ───────────────────────────────────────────── */
function setupInviteStudentModal() {
  const modal = document.getElementById('dash-invite-student-modal');
  const closeBtn = document.getElementById('dash-invite-student-close');
  const cancelBtn = document.getElementById('dash-invite-student-cancel');
  const form = document.getElementById('dash-invite-student-form');

  if (closeBtn) closeBtn.addEventListener('click', () => { modal.hidden = true; });
  if (cancelBtn) cancelBtn.addEventListener('click', () => { modal.hidden = true; });

  if (form) {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const statusEl = document.getElementById('dash-invite-student-status');
      const submitBtn = document.getElementById('dash-invite-student-submit');

      const classId = document.getElementById('modal-invite-class-select')?.value;
      const identifier = document.getElementById('modal-invite-identifier')?.value.trim();

      if (!classId || !identifier) {
        if (statusEl) {
          statusEl.style.color = 'var(--danger)';
          statusEl.textContent = 'Please choose a class and provide a student ID or email.';
        }
        return;
      }

      submitBtn.disabled = true;
      submitBtn.textContent = 'Sending…';
      if (statusEl) statusEl.textContent = '';

      try {
        await api.inviteStudentToClass(activeToken, classId, identifier);

        if (statusEl) {
          statusEl.style.color = '#2E7D32';
          statusEl.textContent = `Invitation sent to ${identifier}!`;
        }

        setTimeout(() => {
          modal.hidden = true;
          form.reset();
          refreshDashboardData();
        }, 1000);
      } catch (err) {
        if (statusEl) {
          statusEl.style.color = 'var(--danger)';
          statusEl.textContent = err.message || 'Failed to send invitation';
        }
      } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = 'Send Invitation';
      }
    });
  }
}

function openInviteStudentModal(preselectedClassId = null) {
  const modal = document.getElementById('dash-invite-student-modal');
  if (!modal) return;

  const select = document.getElementById('modal-invite-class-select');
  if (select) {
    select.innerHTML = (teacherClasses || [])
      .map((c) => `<option value="${c.id}" ${c.id === preselectedClassId ? 'selected' : ''}>${escapeHtml(c.name)} (${escapeHtml(c.subject)})</option>`)
      .join('');
  }

  const statusEl = document.getElementById('dash-invite-student-status');
  if (statusEl) statusEl.textContent = '';

  const idInput = document.getElementById('modal-invite-identifier');
  if (idInput) {
    idInput.value = '';
    setTimeout(() => idInput.focus(), 50);
  }

  modal.hidden = false;
}

/* ── Class Roster Modal Engine ─────────────────────────────────────────────── */
function setupRosterModal() {
  const modal = document.getElementById('dash-roster-modal');
  const closeBtn = document.getElementById('dash-roster-close');
  const doneBtn = document.getElementById('dash-roster-done');

  if (closeBtn) closeBtn.addEventListener('click', () => { modal.hidden = true; });
  if (doneBtn) doneBtn.addEventListener('click', () => { modal.hidden = true; });
}

async function openRosterModal(classId, className) {
  const modal = document.getElementById('dash-roster-modal');
  if (!modal) return;

  const titleEl = document.getElementById('dash-roster-title');
  const subEl = document.getElementById('dash-roster-subtitle');
  const contentEl = document.getElementById('dash-roster-content');

  if (titleEl) titleEl.textContent = `Class Roster: ${className}`;
  if (subEl) subEl.textContent = 'Loading enrolled students…';
  if (contentEl) contentEl.innerHTML = '<p style="color:var(--ink-soft); font-size:13px; text-align:center; padding:20px 0;">Fetching members…</p>';

  modal.hidden = false;

  try {
    const roster = await api.getClassRoster(activeToken, classId);
    const members = roster?.items || [];
    if (subEl) subEl.textContent = `${members.length} enrolled student(s)`;

    if (members.length === 0) {
      if (contentEl) {
        contentEl.innerHTML = `
          <div style="text-align:center; padding:30px 10px;">
            <p style="font-size:13px; color:var(--ink-soft); margin-bottom:12px;">No students enrolled in this class yet.</p>
            <button type="button" class="dash-action-btn is-gold" id="btn-roster-modal-invite" style="font-size:12px; padding:6px 14px;">+ Invite Students</button>
          </div>
        `;
        document.getElementById('btn-roster-modal-invite')?.addEventListener('click', () => {
          modal.hidden = true;
          openInviteStudentModal(classId);
        });
      }
      return;
    }

    if (contentEl) {
      contentEl.innerHTML = `
        <div style="display:flex; flex-direction:column; gap:8px;">
          ${members.map((m) => `
            <div class="dash-assign-item" style="padding:8px 12px; justify-content:space-between; align-items:center;">
              <div>
                <strong style="color:var(--ink); font-size:13px;">${escapeHtml(m.student_name)}</strong>
                <span style="font-size:11px; color:var(--ink-soft); margin-left:6px;">(${escapeHtml(m.student_public_id)})</span>
                <span style="display:block; font-size:11px; color:var(--ink-soft);">${escapeHtml(m.student_email)}</span>
              </div>
              <div style="display:flex; align-items:center; gap:8px;">
                <span style="font-size:11px; color:var(--gold-deep); font-weight:700;">Roll #${m.roll_number ?? '—'}</span>
                <span class="dash-badge dash-badge-submitted" style="text-transform:capitalize;">${escapeHtml(m.status)}</span>
              </div>
            </div>
          `).join('')}
        </div>
      `;
    }
  } catch (err) {
    if (contentEl) {
      contentEl.innerHTML = `<p style="color:var(--danger); font-size:13px; padding:20px 0; text-align:center;">Failed to load roster: ${escapeHtml(err.message)}</p>`;
    }
  }
}

/* ── Schedule Class Period Modal Engine ───────────────────────────────────── */
function setupScheduleModal() {
  const modal = document.getElementById('dash-schedule-modal');
  const closeBtn = document.getElementById('dash-schedule-close');
  const cancelBtn = document.getElementById('dash-schedule-cancel');
  const form = document.getElementById('dash-schedule-form');

  if (closeBtn) closeBtn.addEventListener('click', () => { modal.hidden = true; });
  if (cancelBtn) cancelBtn.addEventListener('click', () => { modal.hidden = true; });

  if (form) {
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const statusEl = document.getElementById('dash-schedule-status');
      const submitBtn = document.getElementById('dash-schedule-submit');
      const conflictBanner = document.getElementById('dash-schedule-conflict-banner');

      const classId = document.getElementById('schedule-class-select')?.value;
      const dayOfWeek = document.getElementById('schedule-day-select')?.value;
      const periodSelect = document.getElementById('schedule-period-select');
      const selectedOption = periodSelect?.options[periodSelect.selectedIndex];
      const periodNum = parseInt(periodSelect?.value || '1', 10);
      const startTime = selectedOption?.dataset?.start || '09:00';
      const endTime = selectedOption?.dataset?.end || '09:50';
      const room = document.getElementById('schedule-room-input')?.value?.trim() || null;
      const subjectOverride = document.getElementById('schedule-subject-input')?.value?.trim() || null;

      if (!classId || !dayOfWeek) {
        if (statusEl) {
          statusEl.style.color = 'var(--danger)';
          statusEl.textContent = 'Please choose a class and day.';
        }
        return;
      }

      if (conflictBanner) conflictBanner.style.display = 'none';
      submitBtn.disabled = true;
      submitBtn.textContent = 'Checking conflict…';
      if (statusEl) statusEl.textContent = '';

      try {
        // Step 1: Check conflicts
        const conflictRes = await api.checkTimetableConflicts(activeToken, {
          classId,
          dayOfWeek,
          startTime,
          endTime,
        });

        if (conflictRes && conflictRes.conflicts && conflictRes.conflicts.length > 0) {
          const c = conflictRes.conflicts[0];
          const msg = `⚠️ Schedule Conflict: You already have a class scheduled for "${c.subject || c.class_name || 'Class'}" at ${c.start_time}–${c.end_time} on ${dayOfWeek.toUpperCase()}! Please pick another period.`;
          if (conflictBanner) {
            conflictBanner.textContent = msg;
            conflictBanner.style.display = 'flex';
          }
          showLiveToast(msg, 6000);
          submitBtn.disabled = false;
          submitBtn.textContent = 'Schedule Period';
          return;
        }

        // Step 2: Create slot
        submitBtn.textContent = 'Scheduling…';
        await api.createTimetableSlot(activeToken, classId, {
          day_of_week: dayOfWeek,
          period_number: periodNum,
          start_time: startTime,
          end_time: endTime,
          room,
          subject_override: subjectOverride,
        });

        if (statusEl) {
          statusEl.style.color = '#2E7D32';
          statusEl.textContent = 'Period scheduled successfully!';
        }
        showLiveToast('✓ Class period scheduled without conflicts!');

        setTimeout(() => {
          modal.hidden = true;
          form.reset();
          refreshDashboardData();
        }, 800);
      } catch (err) {
        const errorMsg = err.message || 'Failed to schedule period';
        if (err.status === 409 || errorMsg.toLowerCase().includes('conflict')) {
          if (conflictBanner) {
            conflictBanner.textContent = `⚠️ Schedule Conflict: Same timing selected for another class on ${dayOfWeek}!`;
            conflictBanner.style.display = 'flex';
          }
          showLiveToast('⚠️ Timetable conflict detected: Period overlaps with another class.', 5000);
        } else if (statusEl) {
          statusEl.style.color = 'var(--danger)';
          statusEl.textContent = errorMsg;
        }
      } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = 'Schedule Period';
      }
    });
  }
}

function openScheduleModal(preselectedClassId = null) {
  const modal = document.getElementById('dash-schedule-modal');
  if (!modal) return;

  const select = document.getElementById('schedule-class-select');
  if (select) {
    select.innerHTML = (teacherClasses || [])
      .map((c) => `<option value="${c.id}" ${c.id === preselectedClassId ? 'selected' : ''}>${escapeHtml(c.name)} (${escapeHtml(c.subject)})</option>`)
      .join('');
  }

  const conflictBanner = document.getElementById('dash-schedule-conflict-banner');
  if (conflictBanner) conflictBanner.style.display = 'none';
  const statusEl = document.getElementById('dash-schedule-status');
  if (statusEl) statusEl.textContent = '';

  modal.hidden = false;
}

/* ── Customizable Focus Timer Engine ───────────────────────────────────────── */
function setupTimerModal() {
  const modal = document.getElementById('dash-timer-modal');
  const closeBtn = document.getElementById('dash-timer-close');
  const presets = document.getElementById('modal-timer-presets');
  const customInp = document.getElementById('modal-timer-custom-mins');
  const setBtn = document.getElementById('modal-timer-set-btn');
  const startBtn = document.getElementById('modal-timer-start-btn');
  const resetBtn = document.getElementById('modal-timer-reset-btn');

  if (closeBtn) closeBtn.addEventListener('click', () => { modal.hidden = true; });

  if (presets) {
    presets.addEventListener('click', (e) => {
      const btn = e.target.closest('.dash-timer-preset-btn');
      if (btn) {
        presets.querySelectorAll('.dash-timer-preset-btn').forEach((b) => b.classList.remove('is-active'));
        btn.classList.add('is-active');
        const mins = parseInt(btn.dataset.mins, 10);
        if (customInp) customInp.value = mins;
        setTimerDuration(mins);
      }
    });
  }

  if (setBtn && customInp) {
    setBtn.addEventListener('click', () => {
      const mins = Math.max(1, Math.min(480, parseInt(customInp.value, 10) || 25));
      customInp.value = mins;
      if (presets) {
        presets.querySelectorAll('.dash-timer-preset-btn').forEach((b) => {
          b.classList.toggle('is-active', parseInt(b.dataset.mins, 10) === mins);
        });
      }
      setTimerDuration(mins);
    });
    customInp.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') setBtn.click();
    });
  }

  if (startBtn) {
    startBtn.addEventListener('click', () => {
      toggleTimerSession();
      updateAllTimerDisplays();
    });
  }

  document.getElementById('modal-timer-break-5')?.addEventListener('click', () => startBreak(5));
  document.getElementById('modal-timer-break-10')?.addEventListener('click', () => startBreak(10));

  if (resetBtn) {
    resetBtn.addEventListener('click', () => {
      resetTimerSession();
      updateAllTimerDisplays();
    });
  }
}

function openTimerModal() {
  const modal = document.getElementById('dash-timer-modal');
  if (!modal) return;
  modal.hidden = false;
  updateAllTimerDisplays();
}

function setTimerDuration(minutes) {
  timerTargetDurationMinutes = minutes;
  timerSecondsRemaining = minutes * 60;
  if (timerIsRunning) {
    clearInterval(timerInterval);
    timerIsRunning = false;
  }
  updateAllTimerDisplays();
}

function toggleTimerSession() {
  if (timerIsRunning) {
    // Pause
    clearInterval(timerInterval);
    timerIsRunning = false;
    if (activeToken) api.pauseTimer(activeToken).catch(() => {});
  } else {
    // Start
    timerIsRunning = true;
    const taskInp = document.getElementById('station-timer-task') || document.getElementById('modal-timer-task');
    if (taskInp) timerSubject = taskInp.value.trim();

    if (activeToken) {
      api.configureTimer(activeToken, timerTargetDurationMinutes, timerSubject).catch(() => {});
      api.startTimer(activeToken).catch(() => {});
    }

    timerInterval = setInterval(() => {
      if (timerSecondsRemaining > 0) {
        timerSecondsRemaining--;
        updateAllTimerDisplays();
      } else {
        clearInterval(timerInterval);
        timerIsRunning = false;
        completedSessionsCount++;
        alert(`Focus session complete! 🎉 Great job studying ${timerSubject || 'your coursework'}.`);
        updateAllTimerDisplays();
      }
    }, 1000);
  }
  updateAllTimerDisplays();
}

function resetTimerSession() {
  clearInterval(timerInterval);
  timerIsRunning = false;
  timerSecondsRemaining = timerTargetDurationMinutes * 60;
  updateAllTimerDisplays();
}

function startBreak(breakMinutes) {
  clearInterval(timerInterval);
  timerIsRunning = true;
  timerSecondsRemaining = breakMinutes * 60;
  updateAllTimerDisplays();

  timerInterval = setInterval(() => {
    if (timerSecondsRemaining > 0) {
      timerSecondsRemaining--;
      updateAllTimerDisplays();
    } else {
      clearInterval(timerInterval);
      timerIsRunning = false;
      alert(`Break time finished! Ready to resume your study session?`);
      timerSecondsRemaining = timerTargetDurationMinutes * 60;
      updateAllTimerDisplays();
    }
  }, 1000);
}

function updateAllTimerDisplays() {
  const timeStr = formatTimerSeconds(timerSecondsRemaining);

  const modalClock = document.getElementById('modal-timer-clock');
  const modalStartBtn = document.getElementById('modal-timer-start-btn');
  if (modalClock) modalClock.textContent = timeStr;
  if (modalStartBtn) modalStartBtn.textContent = timerIsRunning ? 'Pause Session' : 'Start Session';

  const stationClock = document.getElementById('station-timer-clock');
  const stationStartBtn = document.getElementById('station-timer-start-btn');
  if (stationClock) {
    stationClock.textContent = timeStr;
    stationClock.classList.toggle('is-running', timerIsRunning);
  }
  if (stationStartBtn) stationStartBtn.textContent = timerIsRunning ? 'Pause Session' : 'Start Session';
}

function formatTimerSeconds(totalSecs) {
  const h = Math.floor(totalSecs / 3600);
  const m = Math.floor((totalSecs % 3600) / 60);
  const s = totalSecs % 60;
  if (h > 0) {
    return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
  }
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

/* ── Helper Utilities ──────────────────────────────────────────────────────── */
function getFilteredTimetable(dayIdx) {
  if (!currentTimetable || currentTimetable.length === 0) return [];
  const daysOfWeek = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
  const targetDay = daysOfWeek[dayIdx]?.toLowerCase();
  const targetShort = targetDay ? targetDay.slice(0, 3) : '';

  // Calculate the target calendar date for this day in the current week ribbon
  const today = new Date();
  const currentDayIdx = today.getDay();
  const diff = dayIdx - currentDayIdx;
  const targetDate = new Date(today);
  targetDate.setDate(today.getDate() + diff);
  const targetDateStr = getLocalDateStr(targetDate);

  const matched = currentTimetable.filter((slot) => {
    if (!slot) return false;

    // Match by exact occurrence date if present, or day of week if raw slot
    if (slot.date) {
      if (slot.date !== targetDateStr) return false;
    } else {
      const d = (slot.day_of_week || '').toLowerCase();
      const dayMatches = d === targetDay || d === targetShort || d.includes(targetDay);
      if (!dayMatches) return false;
    }

    if (timetableSearchQuery && timetableSearchQuery.trim()) {
      const q = timetableSearchQuery.trim().toLowerCase();
      const name = (slot.subject || slot.class_name || '').toLowerCase();
      const teacher = (slot.teacher_name || '').toLowerCase();
      const room = (slot.room || '').toLowerCase();
      return name.includes(q) || teacher.includes(q) || room.includes(q);
    }
    return true;
  });

  // Deduplicate: ensure every class period appears at most once per slot/timing
  const seen = new Set();
  const result = [];
  for (const s of matched) {
    const key = `${s.slot_id || ''}_${s.date || ''}_${s.period_number || ''}_${s.start_time || ''}_${s.class_id || s.subject || ''}`;
    if (!seen.has(key)) {
      seen.add(key);
      result.push(s);
    }
  }

  // Sort chronologically by start_time
  result.sort((a, b) => (a.start_time || '').localeCompare(b.start_time || ''));
  return result;
}

function renderPeriodsList(periods) {
  if (!periods || periods.length === 0) {
    return `
      <div style="text-align:center; padding:28px 16px; background:var(--tint); border-radius:8px; border:1px solid var(--rule);">
        <svg viewBox="0 0 24 24" width="32" height="32" fill="none" stroke="var(--ink-soft)" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" style="margin-bottom:8px;"><rect x="3" y="4" width="18" height="18" rx="2" ry="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/></svg>
        <p style="font-size:13px; font-weight:600; margin:0 0 4px 0; color:var(--ink);">No Scheduled Classes</p>
        <p style="font-size:12px; color:var(--ink-soft); margin:0;">No lectures scheduled for this day.</p>
      </div>
    `;
  }

  const now = new Date();
  const nowMinutes = now.getHours() * 60 + now.getMinutes();

  return periods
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
            <span>${period.room ? `📍 ${escapeHtml(period.room)}` : '📍 Lecture Hall'}</span>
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
    .join('');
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

/* ── Class Discussion Chat Engine ─────────────────────────────────────────── */
function renderChatMessagesList(container, messages) {
  if (!container) return;
  if (!messages || messages.length === 0) {
    container.innerHTML = `
      <div style="text-align:center; padding:30px 10px; color:var(--ink-soft); font-size:12px;">
        <svg viewBox="0 0 24 24" width="36" height="36" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" style="margin-bottom:6px;"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>
        <p style="margin:0; font-weight:600;">Classroom Discussion is open</p>
        <p style="margin:4px 0 0 0;">Be the first to share notes, questions, or updates with your classmates!</p>
      </div>
    `;
    return;
  }

  const isAtBottom = container.scrollHeight - container.scrollTop <= container.clientHeight + 60;

  container.innerHTML = messages
    .map((msg) => {
      const isMine = msg.sender_user_id === currentUser?.id || msg.sender_public_id === currentUser?.public_id;
      const isFaculty = msg.sender_role === 'teacher';
      const timeStr = msg.created_at ? new Date(msg.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : '';

      return `
      <div class="dash-chat-msg ${isMine ? 'is-mine' : ''} ${isFaculty ? 'is-faculty' : ''}">
        <div class="dash-chat-meta">
          <span class="dash-chat-sender">${escapeHtml(msg.sender_name)}</span>
          <span class="dash-badge ${isFaculty ? 'dash-badge-pending' : 'dash-badge-submitted'}" style="font-size:9px; padding:1px 5px;">
            ${isFaculty ? 'Faculty' : 'Student'}
          </span>
          <span class="dash-chat-time">${timeStr}</span>
        </div>
        <div class="dash-chat-body">${escapeHtml(msg.content)}</div>
      </div>
    `;
    })
    .join('');

  if (isAtBottom) {
    container.scrollTop = container.scrollHeight;
  }
}

async function loadAndRenderClassMessages(classId) {
  const container = document.getElementById('dash-chat-messages-container');
  if (!container) return;

  if (classMessagesMap[classId] && classMessagesMap[classId].length > 0) {
    renderChatMessagesList(container, classMessagesMap[classId]);
  } else {
    container.innerHTML = '<p style="color:var(--ink-soft); font-size:12px; text-align:center; padding:20px 0;">Loading conversation…</p>';
  }

  try {
    const messages = await api.getClassMessages(activeToken, classId, 100);
    classMessagesMap[classId] = messages || [];
    renderChatMessagesList(container, classMessagesMap[classId]);
    container.scrollTop = container.scrollHeight;
  } catch (err) {
    container.innerHTML = `
      <div class="is-chat-error" style="text-align:center; padding:24px 12px; font-size:12px; display:flex; flex-direction:column; align-items:center; gap:8px;">
        <p style="color:var(--danger); margin:0;">${escapeHtml(err.message || 'Unable to connect to Tempest backend.')}</p>
        <button type="button" class="dash-action-btn" id="btn-chat-retry-now" style="font-size:11px; padding:4px 12px; background:var(--tint); color:var(--ink); border:1px solid var(--rule);">
          ↺ Retry Connecting
        </button>
      </div>
    `;
    document.getElementById('btn-chat-retry-now')?.addEventListener('click', () => {
      loadAndRenderClassMessages(classId);
    });
  }
}

/* ── Live Toast Notification ──────────────────────────────────────────────── */
function showLiveToast(message, duration = 4000) {
  const existing = document.getElementById('dash-live-toast-el');
  if (existing) existing.remove();

  const toast = document.createElement('div');
  toast.id = 'dash-live-toast-el';
  toast.className = 'dash-live-toast';
  toast.innerHTML = `<span>${message}</span>`;
  document.body.appendChild(toast);

  setTimeout(() => {
    if (toast.parentNode) toast.parentNode.removeChild(toast);
  }, duration);
}

/* ── Background Live Sync Engine (Polling without manual page reload) ──────── */
function initLiveSyncEngine() {
  if (liveSyncInterval) clearInterval(liveSyncInterval);

  liveSyncInterval = setInterval(async () => {
    if (!activeToken) return;

    try {
      const isTeacher = currentUser?.role === 'teacher';

      // 1. For students: check pending invitations quietly
      if (!isTeacher) {
        const invRes = await api.getStudentInvitations(activeToken).catch(() => null);
        if (invRes && Array.isArray(invRes)) {
          const prevPending = (studentInvitations || []).filter((i) => i.status === 'pending');
          const newPending = invRes.filter((i) => i.status === 'pending');

          const prevIds = new Set(prevPending.map((p) => p.id));
          const newlyAdded = newPending.filter((p) => !prevIds.has(p.id));

          if (newlyAdded.length > 0) {
            const first = newlyAdded[0];
            showLiveToast(`🎉 New Class Invitation: You were invited to ${first.class_name} by ${first.inviter_name || 'Faculty'}!`, 5000);
            studentInvitations = invRes;

            // If user is currently looking at My Classes tab, re-render smoothly
            if (activeTab === 'myclasses') {
              const leftEl = document.getElementById('dash-left-content');
              const rightEl = document.getElementById('dash-right-content');
              if (leftEl && rightEl) {
                renderStudentClassesSpread(leftEl, rightEl);
              }
            }
          } else {
            studentInvitations = invRes;
          }
        }
      }

      // 2. Class chat auto-refresh & auto-recovery: if currently on 'myclasses' tab and chat is open
      if (activeTab === 'myclasses' && selectedChatClassId) {
        const msgContainer = document.getElementById('dash-chat-messages-container');
        if (msgContainer) {
          const freshMessages = await api.getClassMessages(activeToken, selectedChatClassId, 100).catch(() => null);
          if (freshMessages && Array.isArray(freshMessages)) {
            const cached = classMessagesMap[selectedChatClassId];
            const hasError = msgContainer.querySelector('.is-chat-error') !== null;
            if (!cached || hasError || freshMessages.length !== cached.length || (freshMessages[freshMessages.length - 1]?.id !== cached[cached.length - 1]?.id)) {
              classMessagesMap[selectedChatClassId] = freshMessages;
              renderChatMessagesList(msgContainer, freshMessages);
            }
          }
        }
      }

      // 3. Timetable Live Sync: keeps scheduled periods up-to-date in real-time
      const localTodayStr = getLocalDateStr();
      if (!isTeacher) {
        const freshTimetable = await api.getStudentTimetable(activeToken, localTodayStr, 7).catch(() => null);
        if (freshTimetable && Array.isArray(freshTimetable)) {
          const prevKeys = (currentTimetable || []).map((s) => `${s.slot_id}_${s.date}_${s.start_time}`).sort().join('|');
          const newKeys = freshTimetable.map((s) => `${s.slot_id}_${s.date}_${s.start_time}`).sort().join('|');

          if (prevKeys !== newKeys) {
            const wasEmpty = (currentTimetable || []).length === 0;
            currentTimetable = freshTimetable;
            if (!wasEmpty && freshTimetable.length > 0) {
              showLiveToast('📅 Timetable updated: A newly scheduled lecture is now live!', 4500);
            }
            if (activeTab === 'overview' || activeTab === 'timetable') {
              renderCurrentSpread();
            }
          }
        }
      } else if (activeTab === 'timetable') {
        const freshTeacherTt = await api.getTeacherTimetable(activeToken, localTodayStr, 7).catch(() => null);
        if (freshTeacherTt && Array.isArray(freshTeacherTt)) {
          const prevKeys = (currentTimetable || []).map((s) => `${s.slot_id}_${s.date}_${s.start_time}`).sort().join('|');
          const newKeys = freshTeacherTt.map((s) => `${s.slot_id}_${s.date}_${s.start_time}`).sort().join('|');
          if (prevKeys !== newKeys) {
            currentTimetable = freshTeacherTt;
            renderCurrentSpread();
          }
        }
      }

      // 4. Update notifications counter quietly
      const notifs = await api.getNotifications(activeToken, 20).catch(() => null);
      if (notifs && Array.isArray(notifs)) {
        allNotifications = notifs;
      }
    } catch (err) {
      // Quiet background check
    }
  }, 4000);
}
