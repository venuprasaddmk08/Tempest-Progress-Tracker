/**
 * frontend/src/api.js
 * ───────────────────
 * Real API client communicating with Tempest Progress Tracker backend on Render.
 * Configured via VITE_API_BASE_URL.
 */

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1'
).replace(/\/+$/, '');

async function request(endpoint, options = {}) {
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
    if (err.name === 'TypeError' && err.message.includes('fetch')) {
      throw new Error(
        'Unable to connect to Tempest backend. Please ensure the backend is running and CORS allows this origin.'
      );
    }
    throw err;
  }
}

export const api = {
  // Authentication
  login(identifier, password, role) {
    return request('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ identifier, password, role }),
    });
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

  // Health
  checkHealth() {
    return request('/health/live', { method: 'GET' });
  },
};

