/**
 * frontend/src/main.js
 * ────────────────────
 * Production controller for Tempest Progress Tracker book-themed interface.
 * Connects all screens to real backend APIs with 6-box OTP auto-verification,
 * role management, theme switching, and accessible feedback.
 */
import { api } from './api.js';
import { initDashboard } from './dashboard.js';

(function () {
  var $ = function (id) { return document.getElementById(id); };
  var stage = $('stage'), spread = $('spread'), pool = $('pool'), ctl = $('ctl');
  var P = {
    brand: $('pg-brand'), login: $('pg-login'), regs: $('pg-regs'), regt: $('pg-regt'),
    forgot: $('pg-forgot'), send: $('pg-send'), verify: $('pg-verify'), inbox: $('pg-inbox'),
    newp: $('pg-newp'), cont: $('pg-cont')
  };

  /* Spread index -> [left page, right page] */
  var SPREADS = [[P.brand, P.login], [P.regs, P.regt], [P.forgot, P.send], [P.verify, P.inbox], [P.newp, P.cont]];
  /* Leaf index -> [front (right page), back (left page)] */
  var LEAVES = [null, [P.login, P.regs], [P.regt, P.forgot], [P.send, P.verify], [P.inbox, P.newp], [P.cont, null]];
  var ALL = Object.keys(P).map(function (k) { return P[k]; });
  var N = 6, current = 0, busy = false, mobile = false, leaves = [], cards = [];
  var mq = window.matchMedia('(max-width: 780px)');
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var EMBLEM = '<svg class="emblem" viewBox="0 0 96 96" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 74V62h10v12M36 74V50h10v24M56 74V38h10v36M76 74V26h10v48"/><path d="M10 84h82"/><path d="M12 52 40 36l16 8 26-24M70 20h12v12"/></svg>';

  /* ---------- State ---------- */
  var authState = {
    user: null,
    accessToken: null,
    refreshToken: null,
    currentEmail: '',
    otpPurpose: 'password_reset', // 'password_reset' | 'email_verification'
    resetGrant: null,
    isVerifyingOtp: false,
    resendTimer: null,
    lastVerifiedCode: '',
  };

  /* ---------- Building the book ---------- */
  function build() {
    ALL.forEach(function (p) { if (p) pool.appendChild(p); });
    spread.innerHTML = '';
    leaves = []; cards = [];
    mobile = mq.matches;
    if (mobile) buildMobile(); else buildDesktop();
    refreshInert();
  }

  function buildDesktop() {
    spread.className = 'spread';
    var h = '<div class="book3d no-trans" id="book"><div class="shadow" aria-hidden="true"></div><div class="rblock" aria-hidden="true"></div>';
    h += '<div class="leaf cover"><div class="face front" aria-hidden="true"><span class="hinge"></span>' + EMBLEM + '</div><div class="face back"><div class="endpaper"></div></div></div>';
    for (var i = 1; i < N; i++) h += '<div class="leaf"><div class="face front paper"></div><div class="face back paper"></div></div>';
    h += '</div>';
    spread.innerHTML = h;
    var book = $('book');
    leaves = [].slice.call(book.querySelectorAll('.leaf'));
    leaves[0].querySelector('.endpaper').appendChild(P.brand);
    for (var k = 1; k < N; k++) {
      var f = leaves[k].querySelector('.front'), b = leaves[k].querySelector('.back');
      f.appendChild(LEAVES[k][0]);
      if (LEAVES[k][1]) b.appendChild(LEAVES[k][1]);
    }
    leaves.forEach(function (lf, k) {
      var fl = k <= current;
      lf.classList.toggle('is-flipped', fl);
      lf.style.zIndex = fl ? (k + 1) : (N - k);
    });
    void book.offsetWidth;
    book.classList.remove('no-trans');
  }

  function buildMobile() {
    spread.className = 'spread is-mobile';
    spread.innerHTML = '<div class="mbook" id="mbook"></div>';
    var mb = $('mbook');
    SPREADS.forEach(function (pair, s) {
      var c = document.createElement('div');
      c.className = 'mcard';
      pair.forEach(function (p) { if (p) c.appendChild(p); });
      c.hidden = (s !== current);
      mb.appendChild(c);
      cards.push(c);
    });
    mb.insertAdjacentHTML('beforeend', '<div class="mcover" aria-hidden="true">' + EMBLEM + '</div>');
  }

  var busySafetyTimer = null;

  function refreshInert() {
    ALL.forEach(function (p) {
      if (p) {
        var isCurrentSpread = SPREADS[current] && SPREADS[current].indexOf(p) >= 0;
        p.inert = busy || !isCurrentSpread;
      }
    });
  }

  /* ---------- Turning pages ---------- */
  function flipLeaf(k, forward) {
    var lf = leaves[k];
    if (!lf) return;
    lf.style.zIndex = 30 + (forward ? (N - k) : k);
    lf.classList.toggle('is-flipped', forward);
    setTimeout(function () { lf.style.zIndex = forward ? (k + 1) : (N - k); }, reduce ? 40 : 1080);
  }

  function goTo(t, after) {
    if (busy || t === current) { if (after && t === current) after(); return; }
    busy = true; refreshInert();
    clearTimeout(busySafetyTimer);

    var from = current, total;
    if (mobile) {
      var old = cards[from], neu = cards[t];
      if (neu) neu.hidden = false;
      if (reduce) { total = 20; }
      else {
        if (t > from && old) old.classList.add('out');
        else if (neu) neu.classList.add('in');
        total = 640;
      }
      setTimeout(function () {
        if (old) { old.hidden = true; old.classList.remove('out'); }
        if (neu) neu.classList.remove('in');
        try { window.scrollTo(0, 0); } catch (e) {}
      }, total);
    } else {
      var gap = reduce ? 0 : 240, dur = reduce ? 30 : 1100, steps = [], k;
      if (t > from) for (k = from + 1; k <= t; k++) steps.push([k, true]);
      else for (k = from; k > t; k--) steps.push([k, false]);
      steps.forEach(function (s, idx) { setTimeout(function () { flipLeaf(s[0], s[1]); }, idx * gap); });
      total = (steps.length - 1) * gap + dur;
    }

    // Safety fallback: ensure busy state never stays stuck if tab visibility or timing lags
    busySafetyTimer = setTimeout(function () {
      if (busy) {
        current = t;
        busy = false;
        refreshInert();
      }
    }, total + 350);

    setTimeout(function () {
      clearTimeout(busySafetyTimer);
      current = t; busy = false; refreshInert();
      if (after) after(); else focusArrival();
    }, total + 40);
  }

  var FOCUS = { 0: 'uid', 1: 'rs-name', 2: 'fe-email', 3: 'otp-0', 4: 'np1' };
  function focusEl(el) {
    if (mobile || !el || el.readOnly) return;
    try { el.focus({ preventScroll: true }); } catch (e) {}
  }
  function focusArrival() { focusEl($(FOCUS[current])); }

  document.addEventListener('click', function (e) {
    var b = e.target.closest ? e.target.closest('[data-go]') : null;
    if (!b) return;
    var t = parseInt(b.getAttribute('data-go'), 10);
    if (t === 0) resetFlow();
    goTo(t);
  });

  /* ---------- Intro ---------- */
  var INTRO_MS = 2200, timer;
  function setPhase(p) {
    stage.setAttribute('data-phase', p);
    ctl.textContent = p === 'intro' ? 'Skip intro' : 'Replay intro';
    refreshInert();
  }
  function dismissIntro() {
    if (stage.getAttribute('data-phase') === 'intro') {
      clearTimeout(timer);
      setPhase('done');
    }
  }

  // Any user click or touch immediately dismisses intro so page is responsive instantly
  stage.addEventListener('pointerdown', dismissIntro, { passive: true, capture: true });
  stage.addEventListener('keydown', dismissIntro, { passive: true, capture: true });

  function play() {
    clearTimeout(timer);
    resetFlow();
    current = 0; busy = false;
    stage.setAttribute('data-phase', 'done');
    build();
    void stage.offsetWidth;
    setPhase('intro');
    timer = setTimeout(function () { setPhase('done'); }, INTRO_MS);
  }
  ctl.addEventListener('click', function () {
    if (stage.getAttribute('data-phase') === 'intro') { clearTimeout(timer); setPhase('done'); }
    else { play(); }
  });
  if (mq.addEventListener) mq.addEventListener('change', function () { busy = false; build(); });
  else if (mq.addListener) mq.addListener(function () { busy = false; build(); });

  /* ---------- Shared form helpers ---------- */
  function setErr(input, msg) {
    if (!input) return;
    var el = $(input.id + '-err');
    if (el) {
      if (msg) { el.textContent = msg; el.hidden = false; input.setAttribute('aria-invalid', 'true'); }
      else { el.hidden = true; input.removeAttribute('aria-invalid'); }
    }
  }
  function isEmail(v) { return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v); }
  function setLit(btn, on) {
    if (!btn) return;
    btn.classList.toggle('is-lit', on);
    btn.classList.toggle('is-locked', !on);
    btn.setAttribute('aria-disabled', on ? 'false' : 'true');
  }

  /* ---------- Sign In & Roles ---------- */
  var uid = $('uid'), pw = $('pw'), loginStatus = $('status'), go = $('go'), goLabel = $('go-label'), reveal = $('reveal');
  var ROLES = {
    student: { eyebrow: 'Student sign in', label: 'Student ID or email', ph: 'e.g. S123456 or name@example.com', lede: "Sign in to see today's attendance and your study progress.", err: 'Enter your student ID or email.' },
    teacher: { eyebrow: 'Teacher sign in', label: 'Teacher ID or email', ph: 'e.g. T123456 or name@faculty.com', lede: 'Sign in to mark attendance and follow your classes.', err: 'Enter your teacher ID or email.' }
  };
  var role = 'student', roleTimer = null;
  var roleBtns = [].slice.call(document.querySelectorAll('.role'));
  var swapEls = [$('login-eyebrow'), $('login-lede'), $('uid-label'), $('uid-err')];

  function paintRole() {
    var R = ROLES[role];
    $('login-eyebrow').textContent = R.eyebrow;
    $('login-lede').textContent = R.lede;
    $('uid-label').textContent = R.label;
    uid.placeholder = R.ph;
    setErr(uid, ''); setErr(pw, ''); loginStatus.textContent = '';
  }

  function setRole(r) {
    if (r === role) return;
    role = r;
    roleBtns.forEach(function (b) {
      var on = b.getAttribute('data-role') === r;
      b.classList.toggle('is-on', on);
      b.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    if (reduce) { paintRole(); return; }
    clearTimeout(roleTimer);
    swapEls.forEach(function (el) { if (el) el.classList.add('is-out'); });
    uid.classList.add('ph-out');
    roleTimer = setTimeout(function () {
      paintRole();
      swapEls.forEach(function (el) { if (el) el.classList.remove('is-out'); });
      uid.classList.remove('ph-out');
    }, 520);
  }

  roleBtns.forEach(function (b) { b.addEventListener('click', function () { setRole(b.getAttribute('data-role')); }); });
  uid.addEventListener('input', function () { setErr(uid, ''); });
  pw.addEventListener('input', function () { setErr(pw, ''); });

  reveal.addEventListener('click', function () {
    var show = pw.type === 'password';
    pw.type = show ? 'text' : 'password';
    reveal.textContent = show ? 'Hide' : 'Show';
    reveal.setAttribute('aria-pressed', show ? 'true' : 'false');
  });

  // Handle Real Login
  $('login').addEventListener('submit', async function (ev) {
    ev.preventDefault();
    loginStatus.textContent = '';
    var first = null, u = uid.value.trim(), p = pw.value;
    if (!u) { setErr(uid, ROLES[role].err); first = uid; }
    else if (u.indexOf('@') > -1 && !isEmail(u)) { setErr(uid, 'That email address looks incomplete.'); first = uid; }
    else { setErr(uid, ''); }

    if (!p) { setErr(pw, 'Enter your password.'); first = first || pw; }
    else { setErr(pw, ''); }

    if (first) { first.focus(); return; }

    go.disabled = true;
    goLabel.textContent = 'Signing in…';

    try {
      const data = await api.login(u, p, role);
      authState.accessToken = data.access_token;
      authState.refreshToken = data.refresh_token;
      authState.user = data;

      loginStatus.className = 'status is-success';
      loginStatus.innerHTML = `Signed in as <strong>${escapeHtml(data.full_name)}</strong> (${escapeHtml(data.public_id)}). Role: ${escapeHtml(data.role)}. Opening your dashboard…`;
      goLabel.textContent = 'Signed in';

      // Store in session storage & local storage
      try {
        localStorage.setItem('tempest_last_uid', u);
        localStorage.setItem('tempest_last_role', role);
        localStorage.setItem('tempest_access_token', data.access_token);
        localStorage.setItem('tempest_refresh_token', data.refresh_token);
        localStorage.setItem('tempest_user', JSON.stringify(data));
        sessionStorage.setItem('tempest_token', data.access_token);
        sessionStorage.setItem('tempest_user', JSON.stringify(data));
      } catch (e) {}

      // Fast, responsive transition to dashboard
      setTimeout(function () {
        initDashboard(data.access_token, data);
      }, 50);

    } catch (err) {
      if (err.status === 403 && (err.message || '').includes('verification required')) {
        // Needs email verification
        authState.currentEmail = u;
        authState.otpPurpose = 'email_verification';
        loginStatus.className = 'status';
        loginStatus.textContent = 'Your email address is not verified yet. Redirecting to verification…';
        $('v-email').textContent = u;
        clearOtp();
        setTimeout(function () { goTo(3); }, 1200);
      } else {
        loginStatus.className = 'status is-error';
        loginStatus.textContent = err.message || 'Invalid credentials or account role.';
      }
    } finally {
      go.disabled = false;
      if (goLabel.textContent === 'Signing in…') goLabel.textContent = 'Sign in';
    }
  });

  $('forgot').addEventListener('click', function () {
    loginStatus.textContent = '';
    resetFlow();
    goTo(2);
  });

  /* ---------- Real Registration (Student & Teacher) ---------- */
  function setupRegForm(prefix, regRole) {
    var name = $(prefix + '-name'), em = $(prefix + '-email'), pwd = $(prefix + '-pw'), cpw = $(prefix + '-cpw');
    var st = $(prefix + '-status');
    var btn = $('form-' + prefix).querySelector('button[type="submit"]');

    [name, em, pwd, cpw].forEach(function (i) {
      if (i) i.addEventListener('input', function () { setErr(i, ''); st.textContent = ''; });
    });

    $('form-' + prefix).addEventListener('submit', async function (ev) {
      ev.preventDefault();
      st.textContent = '';
      var first = null;
      function chk(input, ok, msg) {
        if (ok) setErr(input, '');
        else { setErr(input, msg); first = first || input; }
      }

      chk(name, name.value.trim().length >= 2, 'Enter your full name.');
      chk(em, isEmail(em.value.trim()), 'Enter a valid email address.');
      chk(pwd, pwd.value.length >= 8, 'Use at least 8 characters.');
      if (!cpw.value) chk(cpw, false, 'Confirm your password.');
      else chk(cpw, cpw.value === pwd.value, 'The two passwords do not match.');

      if (first) { first.focus(); return; }

      btn.disabled = true;
      var origBtnText = btn.querySelector('span').textContent;
      btn.querySelector('span').textContent = 'Creating account…';

      try {
        var payload = {
          full_name: name.value.trim(),
          email: em.value.trim(),
          password: pwd.value,
          password_confirmation: cpw.value,
        };

        var res = regRole === 'student'
          ? await api.registerStudent(payload)
          : await api.registerTeacher(payload);

        st.className = 'status is-success';
        st.textContent = res.public_id
          ? 'Account created! Public ID: ' + res.public_id + '. Verifying your email…'
          : 'Verification code sent to ' + res.email + '! Check your inbox.';

        authState.currentEmail = res.email;
        authState.otpPurpose = 'email_verification';
        $('v-email').textContent = res.email;
        clearOtp();
        startCooldown(30);

        setTimeout(function () {
          goTo(3);
        }, 50);

      } catch (err) {
        st.className = 'status is-error';
        st.textContent = err.message || 'Registration failed. Please check your details.';
      } finally {
        btn.disabled = false;
        btn.querySelector('span').textContent = origBtnText;
      }
    });
  }

  setupRegForm('rs', 'student');
  setupRegForm('rt', 'teacher');

  /* ---------- Forgot Password Flow ---------- */
  var feEmail = $('fe-email'), changeBtn = $('change-pw'), changeHint = $('change-hint');
  var sendBtn = $('send-otp'), sendStatus = $('send-status');
  var vEmail = $('v-email'), vStatus = $('v-status');
  var resend = $('resend'), resendLabel = $('resend-label');
  var np1 = $('np1'), np2 = $('np2'), npStatus = $('np-status'), updateBtn = $('update-pw'), updateLabel = $('update-label');
  var contBtn = $('continue-btn'), contHint = $('cont-hint'), contLede = $('cont-lede');
  var emailVerified = false, pwUpdated = false;
  var CONT_LEDE = 'Update your password on the left page. This button turns gold when you are ready.';

  feEmail.addEventListener('input', function () { setErr(feEmail, ''); sendStatus.textContent = ''; });
  feEmail.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); sendBtn.click(); } });

  sendBtn.addEventListener('click', async function () {
    var v = feEmail.value.trim();
    if (!isEmail(v)) {
      setErr(feEmail, v ? 'Enter a valid email address.' : 'Enter your email address first.');
      sendStatus.textContent = 'Fill in your email on the left page, then press Send OTP again.';
      focusEl(feEmail);
      return;
    }
    setErr(feEmail, ''); sendStatus.textContent = '';
    sendBtn.disabled = true;
    var origText = sendBtn.querySelector('span').textContent;
    sendBtn.querySelector('span').textContent = 'Sending…';

    try {
      await api.forgotPassword(v);
      authState.currentEmail = v;
      authState.otpPurpose = 'password_reset';
      vEmail.textContent = v;
      clearOtp();
      startCooldown(30);
      goTo(3);
    } catch (err) {
      sendStatus.className = 'status is-error';
      sendStatus.textContent = err.message || 'Failed to request code. Please try again.';
    } finally {
      sendBtn.disabled = false;
      sendBtn.querySelector('span').textContent = origText;
    }
  });

  /* ---------- 6-Box OTP Mandatory Interface ---------- */
  var otp = [0, 1, 2, 3, 4, 5].map(function (i) { return $('otp-' + i); });
  var otpFeedback = $('otp-feedback') || $('v-status');

  function clearOtp() {
    otp.forEach(function (inp) {
      inp.value = '';
      inp.disabled = false;
      inp.classList.remove('is-success', 'is-error');
      inp.removeAttribute('aria-invalid');
    });
    setOtpFeedback('', '');
    authState.lastVerifiedCode = '';
  }

  function setOtpFeedback(msg, type) {
    if (!otpFeedback) return;
    otpFeedback.className = 'otp-feedback' + (type ? ' is-' + type : '');
    if (!msg) {
      otpFeedback.innerHTML = '';
      return;
    }

    var icon = '';
    if (type === 'success') {
      icon = '<svg viewBox="0 0 20 20" width="18" height="18" fill="currentColor"><path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clip-rule="evenodd"/></svg>';
    } else if (type === 'error') {
      icon = '<svg viewBox="0 0 20 20" width="18" height="18" fill="currentColor"><path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clip-rule="evenodd"/></svg>';
    } else if (type === 'loading') {
      icon = '<span class="otp-spinner"></span>';
    }

    otpFeedback.innerHTML = `${icon}<span>${escapeHtml(msg)}</span>`;
  }

  function markOtpBoxes(statusClass) {
    otp.forEach(function (inp) {
      inp.classList.remove('is-success', 'is-error');
      if (statusClass) {
        inp.classList.add(statusClass);
        if (statusClass === 'is-error') inp.setAttribute('aria-invalid', 'true');
        else inp.removeAttribute('aria-invalid');
      }
    });
  }

  // Automatic submission when all 6 digits entered
  async function triggerOtpVerification() {
    var code = otp.map(function (i) { return i.value; }).join('');
    if (code.length < 6) return;
    if (authState.isVerifyingOtp) return;
    if (code === authState.lastVerifiedCode) return;

    authState.isVerifyingOtp = true;
    authState.lastVerifiedCode = code;

    // Loading state
    setOtpFeedback('Verifying code…', 'loading');
    otp.forEach(function (inp) { inp.disabled = true; });

    try {
      if (authState.otpPurpose === 'email_verification') {
        var verifyRes = await api.confirmEmailVerification(authState.currentEmail, code);
        markOtpBoxes('is-success');
        var idMsg = verifyRes && verifyRes.public_id ? ' Your ID: ' + verifyRes.public_id + '.' : '';
        setOtpFeedback('Code verified!' + idMsg + ' Account activated!', 'success');
        emailVerified = true;

        setTimeout(function () {
          goTo(0, function () {
            resetFlow();
            var finalId = (verifyRes && verifyRes.public_id) || authState.currentEmail;
            uid.value = finalId;
            loginStatus.className = 'status is-success';
            loginStatus.textContent = verifyRes && verifyRes.public_id
              ? 'Email verified! Your ID is ' + verifyRes.public_id + '. Please sign in.'
              : 'Email verified! Please sign in with your credentials.';
            focusEl(pw);
          });
        }, 100);

      } else {
        // Password reset verification
        var res = await api.verifyPasswordResetOtp(authState.currentEmail, code);
        authState.resetGrant = res.reset_grant;
        emailVerified = true;
        markOtpBoxes('is-success');
        setOtpFeedback('Code verified.', 'success');

        setTimeout(function () {
          goTo(2, function () {
            setLit(changeBtn, true);
            changeHint.textContent = 'Email verified. Press Change password to continue.';
            if (!mobile) focusEl(changeBtn);
          });
        }, 100);
      }
    } catch (err) {
      markOtpBoxes('is-error');
      var errMsg = err.message || 'Incorrect code. Try again.';
      setOtpFeedback(errMsg, 'error');
      authState.lastVerifiedCode = ''; // Allow retry
    } finally {
      authState.isVerifyingOtp = false;
      otp.forEach(function (inp) { inp.disabled = false; });
      if (!emailVerified) {
        // Focus the last or first box for easy correction
        focusEl(otp[5]);
      }
    }
  }

  // Set up 6-box keyboard and paste handling
  otp.forEach(function (inp, i) {
    // Only accept numeric digits
    inp.addEventListener('input', function (e) {
      var val = inp.value.replace(/\D/g, '');
      inp.value = val ? val.slice(-1) : '';
      markOtpBoxes('');
      setOtpFeedback('', '');

      if (inp.value && i < 5) {
        otp[i + 1].focus();
      }

      var full = otp.map(function (x) { return x.value; }).join('');
      if (full.length === 6) {
        triggerOtpVerification();
      }
    });

    inp.addEventListener('keydown', function (e) {
      if (e.key === 'Backspace') {
        if (!inp.value && i > 0) {
          e.preventDefault();
          otp[i - 1].value = '';
          otp[i - 1].focus();
        } else {
          inp.value = '';
        }
        markOtpBoxes('');
        setOtpFeedback('', '');
      } else if (e.key === 'ArrowLeft' && i > 0) {
        e.preventDefault();
        otp[i - 1].focus();
      } else if (e.key === 'ArrowRight' && i < 5) {
        e.preventDefault();
        otp[i + 1].focus();
      } else if (e.key === 'Enter') {
        e.preventDefault();
        triggerOtpVerification();
      }
    });

    // 6-digit Paste handling
    inp.addEventListener('paste', function (e) {
      var clipboard = (e.clipboardData || window.clipboardData);
      if (!clipboard) return;
      var text = clipboard.getData('text').replace(/\D/g, '').slice(0, 6);
      if (!text) return;
      e.preventDefault();

      var digits = text.split('');
      digits.forEach(function (d, idx) {
        if (otp[idx]) otp[idx].value = d;
      });

      markOtpBoxes('');
      setOtpFeedback('', '');

      if (digits.length === 6) {
        triggerOtpVerification();
      } else if (digits.length < 6) {
        focusEl(otp[digits.length]);
      }
    });
  });

  // Verify button is accessible fallback for manual trigger
  $('verify-btn').addEventListener('click', function () {
    var code = otp.map(function (i) { return i.value; }).join('');
    if (code.length < 6) {
      markOtpBoxes('is-error');
      setOtpFeedback('Enter all 6 digits.', 'error');
      return;
    }
    triggerOtpVerification();
  });

  // Resend cooldown timer
  function startCooldown(sec) {
    clearInterval(authState.resendTimer);
    var s = sec || 30;
    resend.disabled = true;
    resendLabel.textContent = 'Resend in ' + s + 's';
    authState.resendTimer = setInterval(function () {
      s--;
      if (s <= 0) {
        clearInterval(authState.resendTimer);
        resend.disabled = false;
        resendLabel.textContent = 'Resend code';
      } else {
        resendLabel.textContent = 'Resend in ' + s + 's';
      }
    }, 1000);
  }

  // Resend code button
  resend.addEventListener('click', async function () {
    if (!authState.currentEmail) {
      setOtpFeedback('No active email session. Return to email entry.', 'error');
      return;
    }

    resend.disabled = true;
    resendLabel.textContent = 'Resending…';
    clearOtp();

    try {
      var res = await api.resendOtp(authState.currentEmail, authState.otpPurpose);
      setOtpFeedback('A new verification code has been sent.', 'success');
      startCooldown(res.cooldown_seconds || 30);
      focusEl(otp[0]);
    } catch (err) {
      setOtpFeedback(err.message || 'Failed to resend code.', 'error');
      resend.disabled = false;
      resendLabel.textContent = 'Resend code';
    }
  });

  changeBtn.addEventListener('click', function () {
    if (!emailVerified) {
      changeHint.textContent = 'Verify the code first. Press Send OTP on the right page.';
      return;
    }
    goTo(4, function () { focusEl(np1); refreshInert(); });
  });

  /* ---------- New Password Form ---------- */
  np1.addEventListener('input', function () { setErr(np1, ''); npStatus.textContent = ''; });
  np2.addEventListener('input', function () { setErr(np2, ''); npStatus.textContent = ''; });

  $('form-newp').addEventListener('submit', async function (ev) {
    ev.preventDefault();
    if (pwUpdated) return;

    var a = np1.value, b = np2.value, first = null;
    if (a.length < 8) { setErr(np1, 'Use at least 8 characters.'); first = np1; } else setErr(np1, '');
    if (!b) { setErr(np2, 'Confirm your new password.'); first = first || np2; }
    else if (b !== a) { setErr(np2, 'The two passwords do not match.'); first = first || np2; }
    else setErr(np2, '');

    if (first) { first.focus(); return; }

    if (!authState.resetGrant) {
      npStatus.className = 'status is-error';
      npStatus.textContent = 'Password reset session invalid. Please verify your OTP again.';
      return;
    }

    updateBtn.disabled = true;
    updateLabel.textContent = 'Updating…';

    try {
      await api.completePasswordReset(authState.resetGrant, a, b);
      pwUpdated = true;
      np1.readOnly = true; np2.readOnly = true;
      updateLabel.textContent = 'Password updated';
      npStatus.className = 'status is-success';
      npStatus.textContent = 'Your password has been changed successfully.';
      contLede.textContent = 'Your password is updated. Continue to sign in with the new one.';
      setLit(contBtn, true);
      contHint.textContent = '';
      if (!mobile) focusEl(contBtn);
    } catch (err) {
      npStatus.className = 'status is-error';
      npStatus.textContent = err.message || 'Password update failed.';
      updateBtn.disabled = false;
      updateLabel.textContent = 'Update password';
    }
  });

  contBtn.addEventListener('click', function () {
    if (!pwUpdated) {
      contHint.textContent = 'Update your password on the left page first.';
      return;
    }
    var em = authState.currentEmail || feEmail.value.trim();
    goTo(0, function () {
      resetFlow();
      uid.value = em;
      loginStatus.className = 'status is-success';
      loginStatus.textContent = 'Password changed. Sign in with your new password.';
      focusEl(pw);
    });
  });

  function resetFlow() {
    emailVerified = false;
    pwUpdated = false;
    authState.resetGrant = null;
    authState.lastVerifiedCode = '';
    clearInterval(authState.resendTimer);

    feEmail.value = '';
    feEmail.readOnly = false;
    setErr(feEmail, '');
    setLit(changeBtn, false);
    changeHint.textContent = 'Locked until you verify the code we send.';
    sendStatus.textContent = '';
    vStatus.textContent = '';
    clearOtp();

    resend.disabled = false;
    resendLabel.textContent = 'Resend code';
    np1.value = ''; np2.value = '';
    np1.readOnly = false; np2.readOnly = false;
    setErr(np1, ''); setErr(np2, '');
    npStatus.textContent = '';
    updateBtn.disabled = false;
    updateLabel.textContent = 'Update password';
    setLit(contBtn, false);
    contHint.textContent = '';
    contLede.textContent = CONT_LEDE;
  }

  /* ---------- Theme Toggle ---------- */
  var root = document.documentElement, themeBtn = $('theme'), themeLabel = $('theme-label');
  var sysDark = window.matchMedia('(prefers-color-scheme: dark)');

  function applyTheme(m) {
    root.setAttribute('data-theme', m);
    var next = m === 'dark' ? 'light' : 'dark';
    themeLabel.textContent = next === 'dark' ? 'Dark' : 'Light';
    themeBtn.setAttribute('aria-label', 'Switch to ' + next + ' mode');
  }

  var savedTheme = null;
  try { savedTheme = localStorage.getItem('tempest-theme'); } catch (e) {}
  applyTheme(savedTheme === 'dark' || savedTheme === 'light' ? savedTheme : (sysDark.matches ? 'dark' : 'light'));

  themeBtn.addEventListener('click', function () {
    var m = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    applyTheme(m);
    try { localStorage.setItem('tempest-theme', m); } catch (e) {}
  });

  function escapeHtml(str) {
    if (!str) return '';
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;');
  }

  /* ---------- Auto-resume Authenticated Dashboard Session ---------- */
  (async function checkExistingAuth() {
    var storedToken = null;
    var storedUser = null;
    try {
      storedToken = localStorage.getItem('tempest_access_token') || sessionStorage.getItem('tempest_token');
      var uStr = localStorage.getItem('tempest_user') || sessionStorage.getItem('tempest_user');
      if (uStr) storedUser = JSON.parse(uStr);
    } catch (e) {}

    // Instant session resumption: If token and user cache exist, open dashboard immediately
    if (storedToken && storedUser) {
      initDashboard(storedToken, storedUser);
      // Revalidate in background; cleanly log out only if unauthorized
      api.getMe(storedToken).catch(function (err) {
        if (err && err.status === 401) {
          try {
            localStorage.removeItem('tempest_access_token');
            localStorage.removeItem('tempest_user');
            sessionStorage.removeItem('tempest_token');
            sessionStorage.removeItem('tempest_user');
          } catch (e) {}
          window.location.reload();
        }
      });
      return;
    } else if (storedToken) {
      try {
        var profile = await api.getMe(storedToken);
        initDashboard(storedToken, profile);
        return;
      } catch (err) {
        try {
          localStorage.removeItem('tempest_access_token');
          localStorage.removeItem('tempest_user');
          sessionStorage.removeItem('tempest_token');
          sessionStorage.removeItem('tempest_user');
        } catch (e) {}
      }
    }

    // Pre-fill last used credentials for faster repeated sign-in
    try {
      var lastUid = localStorage.getItem('tempest_last_uid');
      if (lastUid && uid) uid.value = lastUid;
      var lastRole = localStorage.getItem('tempest_last_role');
      if (lastRole && ROLES[lastRole]) setRole(lastRole);
    } catch (e) {}

    build();
    var hasSeenIntro = false;
    try {
      hasSeenIntro = sessionStorage.getItem('tempest_seen_intro') === '1' || localStorage.getItem('tempest_last_uid');
    } catch (e) {}

    if (reduce || hasSeenIntro) {
      setPhase('done');
    } else {
      try { sessionStorage.setItem('tempest_seen_intro', '1'); } catch (e) {}
      setPhase('intro');
      timer = setTimeout(function () { setPhase('done'); }, INTRO_MS);
    }
  })();
})();

