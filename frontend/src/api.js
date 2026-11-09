/**
 * frontend/src/api.js
 * ───────────────────
 * Real API client communicating with Tempest Progress Tracker backend on Render.
 * Configured via VITE_API_BASE_URL.
 */

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1'
).replace(/\/+$/, '');

async function request(endpoint, options = {}, retries = 1) {
  const url = `${API_BASE_URL}${endpoint.startsWith('/') ? endpoint : '/' + endpoint}`;
  const headers = {
    'Content-Type': 'application/json',
    ...(options.headers || {}),
  };

  const config = {
    ...options,
    headers,
  };

  try {
    const res = await fetch(url, config);
    let data;
    const contentType = res.headers.get('content-type');
    if (contentType && contentType.includes('application/json')) {
      data = await res.json();
    } else {
      const text = await res.text();
      data = { message: text };
    }

    if (!res.ok) {
      const errorMsg =
        (data && data.error && data.error.message) ||
        (data && data.detail) ||
        data.message ||
        `Request failed with status ${res.status}`;
      const err = new Error(errorMsg);
      err.status = res.status;
      err.data = data;
      throw err;
    }

    return data;
  } catch (err) {
    if (retries > 0 && err.name === 'TypeError' && err.message.includes('fetch')) {
      // Auto-retry once to handle Render container cold-start spin up
      await new Promise((r) => setTimeout(r, 1200));
      return request(endpoint, options, retries - 1);
    }
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      throw new Error(
        'Unable to connect to Tempest backend. Please ensure the backend is running and CORS allows this origin.'
      );
    }
    throw err;
  }
}

// Fast in-memory cache for repeated login requests (5 min TTL)
const _loginMemCache = new Map();

export const api = {
  // Authentication
  async login(identifier, password, role) {
    const normId = (identifier || '').trim().toLowerCase();
    const cacheKey = `${role}:${normId}:${password}`;
    const now = Date.now();

    const cached = _loginMemCache.get(cacheKey);
    if (cached && now < cached.expiry) {
      return cached.data;
    }

    const data = await request('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ identifier, password, role }),
    });

    // Cache successful login for 5 minutes for instant repeated sign-in
    _loginMemCache.set(cacheKey, { data, expiry: now + 5 * 60 * 1000 });
    return data;
  },

  clearLoginCache() {
    _loginMemCache.clear();
  },

  registerStudent(payload) {
    return request('/auth/register/student', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  registerTeacher(payload) {
    return request('/auth/register/teacher', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  logout(token, refreshToken) {
    return request('/auth/logout', {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });
  },

  getMe(token) {
    return request('/auth/me', {
      method: 'GET',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  // Password Recovery
  forgotPassword(email) {
    return request('/auth/password/forgot', {
      method: 'POST',
      body: JSON.stringify({ email }),
    });
  },

  verifyPasswordResetOtp(email, otp) {
    return request('/auth/password/reset/verify', {
      method: 'POST',
      body: JSON.stringify({ email, otp }),
    });
  },

  completePasswordReset(resetGrant, newPassword, newPasswordConfirmation) {
    return request('/auth/password/reset/complete', {
      method: 'POST',
      body: JSON.stringify({
        reset_grant: resetGrant,
        new_password: newPassword,
        new_password_confirmation: newPasswordConfirmation,
      }),
    });
  },

  // Email Verification & OTP Resend
  requestEmailVerification(email) {
    return request('/auth/verify-email/request', {
      method: 'POST',
      body: JSON.stringify({ email }),
    });
  },

  confirmEmailVerification(email, otp) {
    return request('/auth/verify-email/confirm', {
      method: 'POST',
      body: JSON.stringify({ email, otp }),
    });
  },

  resendOtp(email, purpose = 'password_reset') {
    return request('/auth/otp/resend', {
      method: 'POST',
      body: JSON.stringify({ email, purpose }),
    });
  },

  // Student Dashboard & Analytics
  getStudentDashboard(token) {
    return request('/dashboard/student', {
      method: 'GET',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  getTeacherDashboard(token) {
    return request('/dashboard/teacher', {
      method: 'GET',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  // Timetable
  getStudentTimetable(token, startDate, days = 7) {
    const params = new URLSearchParams();
    if (startDate) params.set('start_date', startDate);
    params.set('days', String(days));
    return request(`/timetable/student/upcoming?${params.toString()}`, {
      method: 'GET',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  // Attendance
  getAttendanceSummary(token) {
    return request('/attendance/summary', {
      method: 'GET',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  calculateAttendanceShortage(token, payload = {}) {
    return request('/analytics/attendance/calculator', {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
      body: JSON.stringify(payload),
    });
  },

  // Assignments
  getUpcomingAssignments(token) {
    return request('/assignments/upcoming', {
      method: 'GET',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  togglePersonalAssignmentCompletion(token, assignmentId, isCompleted) {
    return request(`/assignments/${assignmentId}/complete`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
      body: JSON.stringify({ is_completed: isCompleted }),
    });
  },

  // Daily Goals
  getGoals(token, date) {
    const endpoint = date ? `/goals?date=${encodeURIComponent(date)}` : '/goals';
    return request(endpoint, {
      method: 'GET',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  createGoal(token, payload) {
    return request('/goals', {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
      body: JSON.stringify(payload),
    });
  },

  completeGoal(token, goalId) {
    return request(`/goals/${goalId}/complete`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  reopenGoal(token, goalId) {
    return request(`/goals/${goalId}/reopen`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  deleteGoal(token, goalId) {
    return request(`/goals/${goalId}`, {
      method: 'DELETE',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  // Notifications
  getNotifications(token, limit = 20) {
    return request(`/notifications?limit=${limit}`, {
      method: 'GET',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  getUnreadCount(token) {
    return request('/notifications/unread-count', {
      method: 'GET',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  markNotificationRead(token, notificationId) {
    return request(`/notifications/${notificationId}/read`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  markAllNotificationsRead(token) {
    return request('/notifications/read-all', {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  // Announcements
  getAnnouncements(token, limit = 10) {
    return request(`/announcements?limit=${limit}`, {
      method: 'GET',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  // Timer
  getActiveTimer(token) {
    return request('/timer/active', {
      method: 'GET',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  startTimer(token) {
    return request('/timer/start', {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  pauseTimer(token) {
    return request('/timer/pause', {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  configureTimer(token, targetDurationMinutes, subject) {
    return request('/timer/configure', {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
      body: JSON.stringify({
        target_duration_minutes: targetDurationMinutes,
        subject: subject || null,
      }),
    });
  },

  // Leaves & Classes
  getMyClasses(token) {
    return request('/classes/student/my-classes', {
      method: 'GET',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  getTeacherClasses(token) {
    return request('/classes', {
      method: 'GET',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  createClass(token, payload) {
    return request('/classes', {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
      body: JSON.stringify(payload),
    });
  },

  inviteStudentToClass(token, classId, identifier) {
    return request(`/classes/${classId}/invitations`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
      body: JSON.stringify({ identifier }),
    });
  },

  getStudentInvitations(token) {
    return request('/classes/invitations/me', {
      method: 'GET',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  acceptInvitation(token, invitationId) {
    return request(`/classes/invitations/${invitationId}/accept`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  declineInvitation(token, invitationId) {
    return request(`/classes/invitations/${invitationId}/decline`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  getClassRoster(token, classId) {
    return request(`/classes/${classId}/roster`, {
      method: 'GET',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  // Class Discussion / Chat Room
  getClassMessages(token, classId, limit = 100) {
    return request(`/classes/${classId}/messages?limit=${limit}`, {
      method: 'GET',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  postClassMessage(token, classId, content) {
    return request(`/classes/${classId}/messages`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
      body: JSON.stringify({ content }),
    });
  },

  // Timetable Scheduling & Conflicts
  createTimetableSlot(token, classId, payload) {
    return request(`/timetable/classes/${classId}/slots`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
      body: JSON.stringify(payload),
    });
  },

  checkTimetableConflicts(token, { classId, dayOfWeek, startTime, endTime }) {
    const params = new URLSearchParams({
      class_id: classId,
      day_of_week: dayOfWeek,
      start_time: startTime,
      end_time: endTime,
    });
    return request(`/timetable/conflicts?${params.toString()}`, {
      method: 'GET',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  // Teacher Attendance Marking
  getClassAttendanceRoster(token, classId, search = '') {
    const q = search ? `?search=${encodeURIComponent(search)}` : '';
    return request(`/attendance/classes/${classId}/roster${q}`, {
      method: 'GET',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  bulkMarkAttendance(token, payload) {
    return request('/attendance/mark', {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
      body: JSON.stringify(payload),
    });
  },

  getLeaveBoard(token) {
    return request('/leaves/board', {
      method: 'GET',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  decideLeave(token, leaveId, decision, reason) {
    return request(`/leaves/${leaveId}/decision`, {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
      body: JSON.stringify({ decision, reason: reason || null }),
    });
  },

  getTeacherTimetable(token, startDate, days = 7) {
    const params = new URLSearchParams();
    if (startDate) params.set('start_date', startDate);
    params.set('days', String(days));
    return request(`/timetable/teacher/upcoming?${params.toString()}`, {
      method: 'GET',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  submitLeaveRequest(token, payload) {
    return request('/leaves', {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
      body: JSON.stringify(payload),
    });
  },

  // Exams & Marks
  getExamHistory(token, studentId) {
    const endpoint = studentId ? `/marks/history?student_id=${encodeURIComponent(studentId)}` : '/marks/history';
    return request(endpoint, {
      method: 'GET',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  getUpcomingExams(token) {
    return request('/exams/upcoming', {
      method: 'GET',
      headers: { Authorization: `Bearer ${token}` },
    });
  },

  // Attendance Appeals
  submitAttendanceAppeal(token, payload) {
    return request('/attendance/appeals', {
      method: 'POST',
      headers: { Authorization: `Bearer ${token}` },
      body: JSON.stringify(payload),
    });
  },

  // Health
  checkHealth() {
    return request('/health/live', { method: 'GET' });
  },
};

