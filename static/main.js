/* ════════════════════════════════
   STATE
════════════════════════════════ */
let CU = null;       // current user object
let isAdmin = false;
let allTasks = [];   // cached tasks for current view
let allNotes = [];   // cached notes for current view
let allFiles = [];
let editTaskAssignees = [];
let editTaskAssigneeNames = {};

/* ════════════════════════════════
   API HELPER
════════════════════════════════ */
async function api(url, opts = {}) {
  const defaults = { headers: {} };
  if (opts.body && !(opts.body instanceof FormData)) {
    defaults.headers['Content-Type'] = 'application/json';
    if (typeof opts.body === 'object') opts.body = JSON.stringify(opts.body);
  }
  const res = await fetch(url, { ...defaults, ...opts, headers: { ...defaults.headers, ...(opts.headers || {}) } });
  if (!res.ok) {
    let msg = 'Request failed';
    let rawData = null;
    try { rawData = await res.json(); msg = rawData.error || msg; } catch {}
    const err = new Error(msg);
    err.data = rawData;
    throw err;
  }
  const ct = res.headers.get('content-type') || '';
  if (ct.includes('application/json')) return res.json();
  return res;
}

/* ════════════════════════════════
   THEME
════════════════════════════════ */
function applyTheme(light) {
  document.body.classList.toggle('light', light);
  const icon = document.getElementById('theme-icon');
  if (icon) icon.innerHTML = light
    ? '<circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/>'
    : '<path d="M21 12.79A9 9 0 1111.21 3 7 7 0 0021 12.79z"/>';
  const t = document.getElementById('dark-toggle');
  if (t) t.checked = light;
}

function toggleTheme() {
  const isLight = document.body.classList.contains('light');
  applyTheme(!isLight);
  if (CU) api('/api/preferences', { method: 'PUT', body: { dark_mode: isLight } }).catch(() => {});
}

/* ════════════════════════════════
   AUTH UI HELPERS
════════════════════════════════ */
function togglePw(id, btn) {
  const el = document.getElementById(id);
  el.type = el.type === 'text' ? 'password' : 'text';
  btn.querySelector('svg').innerHTML = el.type === 'text'
    ? '<path d="M17.94 17.94A10.07 10.07 0 0112 20c-7 0-11-8-11-8a18.45 18.45 0 015.06-5.94M9.9 4.24A9.12 9.12 0 0112 4c7 0 11 8 11 8a18.5 18.5 0 01-2.16 3.19m-6.72-1.07a3 3 0 11-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23"/>'
    : '<path d="M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8z"/><circle cx="12" cy="12" r="3"/>';
}

function checkStrength(pw) {
  const el = document.getElementById('pw-strength-bar');
  const fill = document.getElementById('pw-fill');
  const lbl = document.getElementById('pw-label');
  if (!pw) { el.classList.remove('show'); return; }
  el.classList.add('show');
  let s = 0;
  if (pw.length >= 6) s++; if (pw.length >= 10) s++;
  if (/[A-Z]/.test(pw)) s++; if (/[0-9]/.test(pw)) s++; if (/[^A-Za-z0-9]/.test(pw)) s++;
  const lvls = [{ w: '18%', c: 'var(--red)', t: 'Very Weak' }, { w: '36%', c: 'var(--red)', t: 'Weak' }, { w: '54%', c: 'var(--yellow)', t: 'Fair' }, { w: '75%', c: 'var(--yellow)', t: 'Good' }, { w: '100%', c: 'var(--green)', t: 'Strong' }];
  const l = lvls[Math.max(0, s - 1)];
  fill.style.width = l.w; fill.style.background = l.c;
  lbl.textContent = l.t; lbl.style.color = l.c;
}

let unameTimer = null;
function checkUname(v) {
  const el = document.getElementById('uname-status');
  clearTimeout(unameTimer);
  if (!v || v.length < 3) { el.textContent = ''; return; }
  el.innerHTML = '<span style="color:var(--text3)">Checking…</span>';
  unameTimer = setTimeout(async () => {
    try {
      const d = await api(`/api/check-username?username=${encodeURIComponent(v)}`);
      if (d.available === null) el.textContent = '';
      else if (d.available) el.innerHTML = '<span style="color:var(--green)">✓ Available</span>';
      else el.innerHTML = `<span style="color:var(--red)">✕ ${d.reason || 'Username taken'}</span>`;
    } catch { el.textContent = ''; }
  }, 400);
}

function authTab(t) {
  document.getElementById('login-form').style.display = t === 'login' ? 'block' : 'none';
  document.getElementById('register-form').style.display = t === 'register' ? 'block' : 'none';
  document.querySelectorAll('.auth-tab').forEach((b, i) => b.classList.toggle('active', (t === 'login' && i === 0) || (t === 'register' && i === 1)));
  clearAuthAlerts();
}

function clearAuthAlerts() {
  ['main-alert', 'main-success'].forEach(id => { const e = document.getElementById(id); if (e) { e.className = 'alert'; e.textContent = ''; } });
}

function showAuthAlert(msg, type = 'error') {
  const id = type === 'success' ? 'main-success' : 'main-alert';
  const el = document.getElementById(id);
  if (!el) return;
  el.innerHTML = `<span>${type === 'error' ? '✕' : '✓'}</span><span>${esc(msg)}</span>`;
  el.className = `alert alert-${type} show`;
}

function showLogin() { document.getElementById('auth-main').style.display = 'block'; document.getElementById('forgot-form').style.display = 'none'; document.getElementById('reset-form').style.display = 'none'; document.getElementById('admin-form').style.display = 'none'; authTab('login'); }
function showForgot() { document.getElementById('auth-main').style.display = 'none'; document.getElementById('forgot-form').style.display = 'block'; document.getElementById('reset-form').style.display = 'none'; document.getElementById('admin-form').style.display = 'none'; }
function showReset() { document.getElementById('auth-main').style.display = 'none'; document.getElementById('forgot-form').style.display = 'none'; document.getElementById('reset-form').style.display = 'block'; document.getElementById('admin-form').style.display = 'none'; }
function showAdminLogin() { document.getElementById('auth-main').style.display = 'none'; document.getElementById('forgot-form').style.display = 'none'; document.getElementById('reset-form').style.display = 'none'; document.getElementById('admin-form').style.display = 'block'; }

/* ════════════════════════════════
   AUTH ACTIONS
════════════════════════════════ */
async function doLogin() {
  clearAuthAlerts();
  const username = v('li-user'), password = v('li-pw');
  if (!username || !password) { showAuthAlert('Please fill all fields'); return; }
  setBtnLoading('login-btn', true, 'Sign In');
  try {
    const data = await api('/api/login', { method: 'POST', body: { username, password } });
    CU = data; isAdmin = false;
    applyTheme(!data.dark_mode);
    toast(`Welcome back, ${data.username}! 👋`, 'success');
    launchApp();
  } catch (e) {
    if (e.data && e.data.requires_verification) {
        window.currentUserId = e.data.user_id;
        document.getElementById("register-form").style.display = "none";
        document.getElementById("login-form").style.display = "none";
        document.getElementById("otp-form").style.display = "block";
        document.getElementById("otp-alert").className = "alert alert-error";
        document.getElementById("otp-alert").innerText = e.message || "Please verify your account.";
        document.getElementById("otp-alert").style.display = "block";
        return;
    }
    showAuthAlert(e.message);
    document.getElementById('login-btn').style.animation = 'shake .4s ease';
    setTimeout(() => document.getElementById('login-btn').style.animation = '', 400);
  } finally { setBtnLoading('login-btn', false, 'Sign In', '<svg fill="none" stroke="currentColor" viewBox="0 0 24 24" style="width:16px;height:16px"><path d="M15 3h4a2 2 0 012 2v14a2 2 0 01-2 2h-4"/><polyline points="10 17 15 12 10 7"/><line x1="15" y1="12" x2="3" y2="12"/></svg>'); }
}

async function doRegister() {
  clearAuthAlerts();
  const fn = v('rg-fn'), ln = v('rg-ln'), un = v('rg-user'), em = v('rg-email'), pw = v('rg-pw'), cpw = v('rg-cpw');
  if (!fn || !ln) return showAuthAlert('First and last name are required');
  if (!un || un.length < 3) return showAuthAlert('Username must be at least 3 characters');
  if (!/^[a-zA-Z0-9_]+$/.test(un)) return showAuthAlert('Username: letters, numbers, underscores only');
  if (!em || !/\S+@\S+\.\S+/.test(em)) return showAuthAlert('Valid email required');
  const ph = v('rg-phone');
  if (!ph || ph.trim() === '') return showAuthAlert('Phone number is required');
  if (!pw || pw.length < 6) return showAuthAlert('Password must be at least 6 characters');
  if (pw !== cpw) return showAuthAlert('Passwords do not match');
  if (!document.getElementById('rg-terms').checked) return showAuthAlert('Please accept the Terms of Service');
  setBtnLoading('register-btn', true, 'Create Account');
  try {
    const data = await api('/api/register', {
      method: 'POST', body: {
        username: un, email: em, password: pw,
        first_name: fn, last_name: ln, phone: v('rg-phone'),
        date_of_birth: v('rg-dob'), gender: v('rg-gender'),
        occupation: v('rg-occ'), address: v('rg-addr')
      }
    });
    if (data && data.requires_verification) {
        window.currentUserId = data.user_id;
        document.getElementById("register-form").style.display = "none";
        document.getElementById("login-form").style.display = "none";
        document.getElementById("otp-form").style.display = "block";
        document.getElementById("otp-alert").className = "alert alert-success";
        document.getElementById("otp-alert").innerText = data.message || "OTP sent successfully.";
        document.getElementById("otp-alert").style.display = "block";
        return;
    }
    showAuthAlert('Account created successfully! You can now sign in.', 'success');
    setTimeout(() => authTab('login'), 1800);
  } catch (e) { showAuthAlert(e.message); }
  finally { setBtnLoading('register-btn', false, 'Create Account', '<svg fill="none" stroke="currentColor" viewBox="0 0 24 24" style="width:16px;height:16px"><path d="M16 21v-2a4 4 0 00-4-4H6a4 4 0 00-4 4v2"/><circle cx="9" cy="7" r="4"/><line x1="19" y1="8" x2="19" y2="14"/><line x1="22" y1="11" x2="16" y2="11"/></svg>'); }
}

async function doForgot() {
  const el = document.getElementById('forgot-alert');
  try {
    const data = await api('/api/forgot-password', { method: 'POST', body: { username: v('fp-user'), email: v('fp-email') } });
    document.getElementById('fp-token').textContent = data.reset_token;
    document.getElementById('fp-token-box').style.display = 'block';
    el.innerHTML = '<span>✓</span><span>Token generated! Copy it and click "Use Token →"</span>';
    el.className = 'alert alert-success show';
  } catch (e) {
    el.innerHTML = `<span>✕</span><span>${esc(e.message)}</span>`;
    el.className = 'alert alert-error show';
  }
}

async function doReset() {
  const el = document.getElementById('reset-alert');
  try {
    await api('/api/reset-password', { method: 'POST', body: { token: v('rt-token'), new_password: v('rt-pw') } });
    el.innerHTML = '<span>✓</span><span>Password reset! Redirecting to sign in…</span>';
    el.className = 'alert alert-success show';
    setTimeout(showLogin, 2000);
  } catch (e) {
    el.innerHTML = `<span>✕</span><span>${esc(e.message)}</span>`;
    el.className = 'alert alert-error show';
  }
}

async function doAdminLogin() {
  const el = document.getElementById('admin-alert');
  try {
    const data = await api('/api/admin/login', { method: 'POST', body: { username: v('adm-user'), password: v('adm-pw') } });
    isAdmin = true;
    CU = CU || { username: 'admin', email: 'admin@focusio', id: null, avatar_url: '', dark_mode: true };
    toast('Admin panel unlocked! 🛡️', 'success');
    launchApp();
    setTimeout(() => gotoPage('admin'), 100);
  } catch (e) {
    el.innerHTML = `<span>✕</span><span>${esc(e.message)}</span>`;
    el.className = 'alert alert-error show';
  }
}

async function doLogout() {
  try { await api('/api/logout', { method: 'POST' }); } catch {}
  CU = null; isAdmin = false; allTasks = []; allNotes = [];
  document.getElementById('app').classList.remove('active');
  document.getElementById('app').style.display = 'none';
  document.getElementById('auth-screen').style.display = 'flex';
  showLogin();
  toast('Logged out successfully', 'info');
}

async function doAdminLogout() {
  try { await api('/api/admin/logout', { method: 'POST' }); } catch {}
  isAdmin = false;
  document.getElementById('admin-nav-wrap').style.display = 'none';
  gotoPage('dashboard');
  toast('Admin session ended', 'info');
}

/* ════════════════════════════════
   GOOGLE OAUTH
════════════════════════════════ */
let googleClientId = '';
async function initGoogleAuth() {
  try {
    const d = await api('/api/auth/google/status');
    googleClientId = d.client_id;
    if (d.enabled && typeof google !== 'undefined') {
      google.accounts.id.initialize({ client_id: googleClientId, callback: handleGoogleLogin });
      
      // Replace custom buttons with official Google buttons
      document.querySelectorAll('.btn-google').forEach(btn => {
         const container = document.createElement('div');
         container.style.marginTop = '12px';
         container.style.display = 'flex';
         container.style.justifyContent = 'center';
         container.style.width = '100%';
         btn.parentNode.replaceChild(container, btn);
         google.accounts.id.renderButton(container, { theme: "outline", size: "large", width: 280, shape: "rectangular" });
      });
      
      google.accounts.id.prompt();
    }
  } catch {}
}

function triggerGoogleLogin() {
  toast('Please click the official Google button', 'info');
}

async function handleGoogleLogin(response) {
  clearAuthAlerts();
  try {
    const data = await api('/api/auth/google/token', { method: 'POST', body: { credential: response.credential } });
    CU = data; isAdmin = false;
    applyTheme(!data.dark_mode);
    toast(`Welcome, ${data.username}! 🎉`, 'success');
    launchApp();
  } catch (e) { showAuthAlert(e.message); }
}



/* ════════════════════════════════
   APP LAUNCH
════════════════════════════════ */
function launchApp() {
  document.getElementById('auth-screen').style.display = 'none';
  document.getElementById('app').style.display = 'flex';
  document.getElementById('app').classList.add('active');
  if (CU) {
    document.getElementById('sb-uname').textContent = CU.username;
    document.getElementById('sb-email').textContent = CU.email;
    document.getElementById('s-username').textContent = CU.username;
    document.getElementById('s-email').textContent = CU.email;
    setAvatarAll(CU.avatar_url, CU.username);
    loadSettings();
    applyTheme(!CU.dark_mode);
  }
  if (isAdmin) document.getElementById('admin-nav-wrap').style.display = 'block';
  renderDashboard();
  renderNotifs();
  loadAIProviderStatus();
  setInterval(renderNotifs, 30000);
}

function setAvatarAll(url, name) {
  ['sb-avatar', 'settings-avatar'].forEach(id => {
    const el = document.getElementById(id);
    if (!el) return;
    if (url && url.length > 0) el.innerHTML = `<img src="${url}" alt="avatar"/>`;
    else el.textContent = (name || 'U')[0].toUpperCase();
  });
}

/* ════════════════════════════════
   NAVIGATION
════════════════════════════════ */
const PAGE_TITLES = { dashboard: 'Dashboard', tasks: 'Tasks', reminders: 'Reminders', calendar: 'Local Calendar', notes: 'Notes', files: 'Files', contacts: 'Contacts & Network', finance: 'Expense Tracker', focus: 'Focus Timer', ai: 'AI Assistant', chatbot: 'Chatbot', faq: 'FAQ', settings: 'Settings', admin: 'Admin Panel' };

function gotoPage(p) {
  document.querySelectorAll('.page').forEach(e => e.classList.remove('active'));
  document.querySelectorAll('.nav-item').forEach(e => e.classList.remove('active'));
  const pg = document.getElementById('page-' + p);
  const nv = document.getElementById('nav-' + p);
  if (pg) pg.classList.add('active');
  if (nv) nv.classList.add('active');
  document.getElementById('topbar-title').textContent = PAGE_TITLES[p] || p;
  closeNotif(); closeSB();
  if (p === 'dashboard') renderDashboard();
  if (p === 'tasks') renderTasks();
  if (p === 'reminders') renderReminders();
  if (p === 'calendar') renderCalendar();
  if (p === 'notes') { renderNotes(); loadNotesForAI(); }
  if (p === 'files') renderFiles();
  if (p === 'contacts') renderContacts();
  if (p === 'finance') renderFinance();
  if (p === 'focus') loadFocusTasks();
  if (p === 'faq') renderFAQ();
  if (p === 'chatbot') loadChatHistory();
  if (p === 'admin' && isAdmin) renderAdmin();
}

/* ════════════════════════════════
   DASHBOARD
════════════════════════════════ */
async function renderDashboard() {
  const h = new Date().getHours();
  const greeting = h < 12 ? 'Good morning' : h < 18 ? 'Good afternoon' : 'Good evening';
  document.getElementById('dash-greeting').textContent = greeting + (CU && CU.first_name ? ' ' + CU.first_name : '') + ' 👋';
  document.getElementById('dash-date').textContent = new Date().toLocaleDateString('en-US', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' });

  if (!CU || !CU.user_id) {
    document.getElementById('stats-grid').innerHTML = '<div style="color:var(--text2);font-size:13px">Log in as a user to see your dashboard.</div>';
    return;
  }

  try {
    const d = await api('/api/dashboard');
    const s = d.stats;
    const total = s.total_tasks, done = s.completed, rate = total ? Math.round(done / total * 100) : 0;

    document.getElementById('stats-grid').innerHTML =
      statCard('Total Tasks', s.total_tasks, 'blue', taskSvg(), "gotoPage('tasks')") +
      statCard('Completed', s.completed, 'green', checkSvg(), "gotoPage('tasks')") +
      statCard('Pending', s.pending, 'yellow', clockSvg(), "gotoPage('tasks')") +
      statCard('In Progress', s.in_progress, 'purple', spinSvg(), "gotoPage('tasks')") +
      statCard('Notes', s.notes, 'cyan', noteSvg(), "gotoPage('notes')") +
      statCard('Files', s.files, 'green', fileSvg(), "gotoPage('files')") +
      statCard('Completion', rate + '%', 'blue', chartSvg(), "gotoPage('tasks')", rate + '% done') +
      statCard('High Priority', s.high, 'red', warnSvg(), "gotoPage('tasks')");

    const mx = Math.max(s.high, s.medium, s.low, 1);
    
    if (window.userChartInstance) window.userChartInstance.destroy();
    const ctx = document.getElementById('userChart');
    if (ctx) {
      window.userChartInstance = new Chart(ctx, {
        type: 'doughnut',
        data: {
          labels: ['Pending', 'In Progress', 'Completed'],
          datasets: [{
            data: [s.pending, s.in_progress, s.completed],
            backgroundColor: ['#F59E0B', '#8B5CF6', '#10B981'],
            borderWidth: 0
          }]
        },
        options: { responsive: true, maintainAspectRatio: false, cutout: '75%', plugins: { legend: { position: 'right', labels: { color: 'var(--text2)' } } } }
      });
    }

    document.getElementById('pbar-container').innerHTML =
      pBar('High', s.high, mx, 'var(--red)') + pBar('Medium', s.medium, mx, 'var(--yellow)') + pBar('Low', s.low, mx, 'var(--green)');

    document.getElementById('recent-tasks').innerHTML = d.recent_tasks.length
      ? d.recent_tasks.map(t => `<div class="recent-row" onclick="gotoPage('tasks')"><span class="rdot ${t.priority}"></span><span class="r-title">${esc(t.title)}</span><span class="r-badge tag-${t.status}">${t.status.replace('_', ' ')}</span></div>`).join('')
      : '<div style="text-align:center;padding:24px;color:var(--text3);font-size:13px">No tasks yet</div>';

    document.getElementById('recent-notes').innerHTML = d.recent_notes.length
      ? d.recent_notes.map(n => `<div class="recent-row" onclick="gotoPage('notes')"><span class="rdot ${n.category}"></span><span class="r-title">${esc(n.title)}</span><span class="r-badge" style="background:var(--bg3);color:var(--text2)">${n.category}</span></div>`).join('')
      : '<div style="text-align:center;padding:24px;color:var(--text3);font-size:13px">No notes yet</div>';

    // Deadline banner
    if (d.deadline_tasks && d.deadline_tasks.length) {
      const banner = document.getElementById('dash-banner');
      document.getElementById('dash-banner-items').innerHTML = d.deadline_tasks.map(t => `<strong>${esc(t.title)}</strong> — due ${t.due_date}`).join(' &nbsp;·&nbsp; ');
      banner.classList.add('show');
    }

    // Update tasks badge
    if (s.pending > 0) { const b = document.getElementById('tasks-badge'); b.textContent = s.pending; b.style.display = 'block'; }

    document.getElementById('ai-status-dash').innerHTML = `
      <div style="display:flex;flex-direction:column;gap:10px">
        ${aiStatusRow('Smart Demo AI', 'Always Active', 'green')}
        ${aiStatusRow('HuggingFace (Zephyr)', document.getElementById('ai-provider-sub')?.dataset.hf === 'true' ? 'Connected' : 'Checking…', 'blue')}
        ${aiStatusRow('OpenAI GPT', document.getElementById('ai-provider-sub')?.dataset.openai === 'true' ? 'Connected' : 'Not Set', 'red')}
        ${aiStatusRow('Collaborative Tasks', s.collaborative_tasks + ' assigned to you', 'purple')}
        ${aiStatusRow('Unread Notifications', s.unread_notifications + ' unread', s.unread_notifications > 0 ? 'yellow' : 'green')}
      </div>
      <div style="margin-top:12px;font-size:11px;color:var(--text3)">All AI features work without API keys ✓</div>`;
  } catch (e) { console.error('Dashboard error:', e); }
}

function aiStatusRow(name, status, color) {
  return `<div style="display:flex;align-items:center;gap:8px;font-size:13px"><span style="color:var(--${color});font-size:16px">●</span><span>${name}</span><span style="color:var(--text3);font-size:11px;margin-left:auto">${status}</span></div>`;
}

async function loadAIProviderStatus() {
  if (!CU || !CU.user_id) return;
  try {
    const d = await api('/api/ai/provider-status');
    const sub = document.getElementById('ai-provider-sub');
    if (sub) {
      sub.textContent = `Provider: ${d.active_provider} ${d.openai ? '· OpenAI ✓' : ''} ${d.huggingface ? '· HuggingFace ✓' : ''}`;
      sub.dataset.hf = d.huggingface;
      sub.dataset.openai = d.openai;
    }
  } catch {}
}

function statCard(label, val, color, icon, click, sub = '') {
  return `<div class="stat-card stat-${color}" onclick="${click}"><div class="stat-icon">${icon}</div><div class="stat-val">${val ?? 0}</div><div class="stat-lbl">${label}</div>${sub ? `<div class="stat-sub">${sub}</div>` : ''}</div>`;
}
function pBar(label, val, max, color) {
  const pct = Math.round(val / max * 100);
  return `<div class="pbar-row"><span class="pbar-label" style="color:${color}">${label}</span><div class="pbar-track"><div class="pbar-fill" style="width:${pct}%;background:${color}"></div></div><span class="pbar-count">${val}</span></div>`;
}

/* ════════════════════════════════
   TASKS
════════════════════════════════ */
async function renderTasks() {
  if (!CU || !CU.user_id) return;
  const status = v('task-status-f') || 'all';
  const priority = v('task-priority-f') || 'all';
  const category = v('task-category-f') || 'all';
  const search = v('task-search') || '';
  const sort = v('task-sort-f') || 'newest';

  try {
    const params = new URLSearchParams();
    if (status !== 'all') params.set('status', status);
    if (priority !== 'all') params.set('priority', priority);
    if (category !== 'all') params.set('category', category);
    if (search) params.set('search', search);
    const tasks = await api('/api/tasks?' + params.toString());
    allTasks = tasks;

    // Sort client-side
    const po = { high: 0, medium: 1, low: 2 };
    if (sort === 'newest') tasks.sort((a, b) => b.id - a.id);
    else if (sort === 'oldest') tasks.sort((a, b) => a.id - b.id);
    else if (sort === 'due') tasks.sort((a, b) => { if (!a.due_date && !b.due_date) return 0; if (!a.due_date) return 1; if (!b.due_date) return -1; return new Date(a.due_date) - new Date(b.due_date); });
    else if (sort === 'priority') tasks.sort((a, b) => (po[a.priority] || 1) - (po[b.priority] || 1));

    const list = document.getElementById('tasks-list');
    if (!tasks.length) { list.innerHTML = emptyState('No tasks found', 'Create your first task or adjust your filters.'); return; }

    list.innerHTML = tasks.map(t => {
      const days = daysUntil(t.due_date);
      const isOver = days !== null && days < 0 && t.status !== 'completed';
      const isSoon = days !== null && days >= 0 && days <= 2 && t.status !== 'completed';
      let dateClass = '', dateSuffix = '';
      if (isOver) { dateClass = 'overdue'; dateSuffix = ` (${Math.abs(days)}d overdue)`; }
      else if (isSoon) { dateClass = 'soon'; dateSuffix = ` (${days === 0 ? 'today' : days + 'd'})`; }
      const isCollab = t.owner !== 'you';
      return `<div class="task-card${isCollab ? ' collab' : ''}${isSoon ? ' deadline-warn' : ''}" onclick="openTaskModal(${t.id})">
        <div class="task-check${t.status === 'completed' ? ' checked' : ''}" onclick="event.stopPropagation();toggleTask(${t.id},'${t.status}')">
          <svg viewBox="0 0 24 24"><polyline points="20 6 9 17 4 12"/></svg>
        </div>
        <div class="task-body">
          <div class="task-title${t.status === 'completed' ? ' striked' : ''}">${esc(t.title)}${isCollab ? ` <span style="font-size:11px;color:var(--purple)">👥 ${esc(t.owner)}</span>` : ''}${isSoon && t.status !== 'completed' ? ' <span class="deadline-chip">⚠ Soon</span>' : ''}</div>
          ${t.description ? `<div class="task-desc">${esc(t.description)}</div>` : ''}
          <div class="task-meta">
            <span class="tag tag-${t.priority}">${t.priority}</span>
            <span class="tag tag-${t.status}">${t.status.replace('_', ' ')}</span>
            ${t.category ? `<span class="tag tag-${t.category}">${t.category}</span>` : ''}
            ${t.due_date ? `<span class="task-date ${dateClass}">📅 ${t.due_date}${dateSuffix}</span>` : ''}
            ${(t.tags || '').split(',').filter(Boolean).slice(0, 2).map(tag => `<span style="font-size:10px;color:var(--text3)">#${esc(tag.trim())}</span>`).join('')}
          </div>
        </div>
        <div class="task-actions">
          ${!isCollab ? `<button class="btn-icon" onclick="event.stopPropagation();confirmDeleteTask(${t.id})" title="Delete"><svg fill="none" stroke="currentColor" viewBox="0 0 24 24"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14H6L5 6"/><path d="M10 11v6M14 11v6"/><path d="M9 6V4h6v2"/></svg></button>` : ''}
        </div>
      </div>`;
    }).join('');

    // Deadline banner
    const urgentTasks = tasks.filter(t => { const d = daysUntil(t.due_date); return d !== null && d >= 0 && d <= 2 && t.status !== 'completed'; });
    const tasksBanner = document.getElementById('tasks-banner');
    if (urgentTasks.length) {
      document.getElementById('tasks-banner-items').innerHTML = urgentTasks.map(t => `<strong>${esc(t.title)}</strong> — due ${t.due_date}`).join(' &nbsp;·&nbsp; ');
      tasksBanner.classList.add('show');
    }

    const pending = tasks.filter(t => t.status === 'pending' && t.owner === 'you').length;
    const badge = document.getElementById('tasks-badge');
    if (pending > 0) { badge.textContent = pending; badge.style.display = 'block'; } else badge.style.display = 'none';
  } catch (e) { console.error('Tasks error:', e); }
}

async function toggleTask(id, currentStatus) {
  const newStatus = currentStatus === 'completed' ? 'pending' : 'completed';
  try {
    await api(`/api/tasks/${id}`, { method: 'PUT', body: { status: newStatus } });
    if (newStatus === 'completed') toast('Task completed! 🏆', 'success');
    renderTasks(); renderDashboard();
  } catch (e) { toast(e.message, 'error'); }
}

async function confirmDeleteTask(id) {
  if (!confirm('Delete this task?')) return;
  try { await api(`/api/tasks/${id}`, { method: 'DELETE' }); toast('Task deleted', 'info'); renderTasks(); renderDashboard(); }
  catch (e) { toast(e.message, 'error'); }
}

async function openTaskModal(id) {
  editTaskAssignees = []; editTaskAssigneeNames = {};
  document.getElementById('task-edit-id').value = id || '';
  document.getElementById('task-alert').className = 'alert alert-error';
  document.getElementById('due-warn').style.display = 'none';
  document.getElementById('assign-ac').classList.remove('show');
  sv('t-assign-search', '');

  if (id) {
    document.getElementById('task-modal-title').textContent = 'Edit Task';
    document.getElementById('task-del-btn').style.display = 'block';
    const task = allTasks.find(t => t.id === id);
    if (task) {
      sv('t-title', task.title); sv('t-desc', task.description || ''); sv('t-priority', task.priority);
      sv('t-status', task.status); sv('t-category', task.category || 'work');
      sv('t-due', task.due_date || ''); sv('t-tags', task.tags || '');
      if (task.due_date) checkDueWarn(task.due_date);
      // Load assignees
      try {
        const assignees = await api(`/api/tasks/${id}/assignees`);
        editTaskAssignees = assignees.map(a => a.user_id);
        assignees.forEach(a => { editTaskAssigneeNames[a.user_id] = a.username; });
        renderAssigneeChips();
      } catch {}
    }
  } else {
    document.getElementById('task-modal-title').textContent = 'New Task';
    ['t-title', 't-desc', 't-tags', 't-due'].forEach(x => sv(x, ''));
    sv('t-priority', 'medium'); sv('t-status', 'pending'); sv('t-category', 'work');
    document.getElementById('task-del-btn').style.display = 'none';
    renderAssigneeChips();
  }
  openModal('task-modal');
  setTimeout(() => document.getElementById('t-title').focus(), 100);
}

function checkDueWarn(d) {
  const days = daysUntil(d);
  document.getElementById('due-warn').style.display = (days !== null && days >= 0 && days <= 2) ? 'block' : 'none';
}

async function saveTask() {
  const title = v('t-title').trim();
  if (!title) { showAlert('task-alert', 'Title is required', 'error'); return; }
  const id = v('task-edit-id');
  const payload = { title, description: v('t-desc'), priority: v('t-priority'), status: v('t-status'), category: v('t-category'), due_date: v('t-due'), tags: v('t-tags') };
  setBtnLoading('task-save-btn', true, 'Save Task');
  try {
    if (id) {
      await api(`/api/tasks/${id}`, { method: 'PUT', body: payload });
      // Handle new assignees
      for (const uid of editTaskAssignees) {
        try { await api(`/api/tasks/${id}/assign`, { method: 'POST', body: { username: editTaskAssigneeNames[uid] } }); } catch {}
      }
    } else {
      const res = await api('/api/tasks', { method: 'POST', body: payload });
      const newId = res.id;
      for (const uid of editTaskAssignees) {
        try { await api(`/api/tasks/${newId}/assign`, { method: 'POST', body: { username: editTaskAssigneeNames[uid] } }); } catch {}
      }
    }
    closeModal('task-modal');
    toast(id ? 'Task updated' : 'Task created', 'success');
    renderTasks(); renderDashboard();
  } catch (e) { showAlert('task-alert', e.message, 'error'); }
  finally { setBtnLoading('task-save-btn', false, 'Save Task'); }
}

async function deleteTaskConfirm() {
  const id = v('task-edit-id');
  if (!confirm('Delete this task?')) return;
  try { await api(`/api/tasks/${id}`, { method: 'DELETE' }); closeModal('task-modal'); toast('Task deleted', 'info'); renderTasks(); renderDashboard(); }
  catch (e) { showAlert('task-alert', e.message, 'error'); }
}

/* assign autocomplete */
let assignTimer = null;
async function searchAssign(q) {
  clearTimeout(assignTimer);
  const list = document.getElementById('assign-ac');
  if (!q || q.length < 2) { list.classList.remove('show'); return; }
  assignTimer = setTimeout(async () => {
    try {
      const users = await api(`/api/users/search?q=${encodeURIComponent(q)}`);
      const filtered = users.filter(u => !editTaskAssignees.includes(u.id));
      if (!filtered.length) { list.classList.remove('show'); return; }
      list.innerHTML = filtered.map(u => `<div class="ac-item" onclick="addAssignee(${u.id},'${esc(u.username)}')">${esc(u.username)}</div>`).join('');
      list.classList.add('show');
    } catch { list.classList.remove('show'); }
  }, 300);
}

function addAssignee(uid, uname) {
  if (!editTaskAssignees.includes(uid)) { editTaskAssignees.push(uid); editTaskAssigneeNames[uid] = uname; renderAssigneeChips(); }
  document.getElementById('assign-ac').classList.remove('show');
  sv('t-assign-search', '');
}

function removeAssignee(uid) { editTaskAssignees = editTaskAssignees.filter(x => x !== uid); renderAssigneeChips(); }

function renderAssigneeChips() {
  document.getElementById('assignee-chips').innerHTML = editTaskAssignees.map(uid =>
    `<div class="a-chip">👤 ${esc(editTaskAssigneeNames[uid] || uid)}<button onclick="removeAssignee(${uid})">✕</button></div>`
  ).join('');
}

/* ════════════════════════════════
   REMINDERS
════════════════════════════════ */
async function renderReminders() {
  if (!CU || !CU.user_id) return;
  const el = document.getElementById('reminders-content');
  el.innerHTML = '<div class="page-loader"><span class="spinner" style="border-color:rgba(59,130,246,.25);border-top-color:var(--blue)"></span> Loading reminders…</div>';
  try {
    const d = await api('/api/tasks/reminders');
    const groups = d;
    const total = (groups.overdue?.length || 0) + (groups.due_today?.length || 0) + (groups.due_soon?.length || 0);

    const badge = document.getElementById('rem-badge');
    if (total > 0) { badge.textContent = total; badge.style.display = 'block'; } else badge.style.display = 'none';

    if (!total) { el.innerHTML = emptyState('No upcoming deadlines', 'All caught up! No tasks due soon 🎉'); return; }

    let html = '';
    if (groups.overdue?.length) html += remGroup('overdue', '🚨 Overdue', groups.overdue);
    if (groups.due_today?.length) html += remGroup('today', '⏰ Due Today', groups.due_today);
    if (groups.due_soon?.length) html += remGroup('soon', '📅 Due Soon (2 days)', groups.due_soon);
    el.innerHTML = html;
  } catch (e) { el.innerHTML = emptyState('Error loading reminders', e.message); }
}

function remGroup(cls, title, items) {
  return `<div class="rem-group ${cls}">
    <div class="rem-group-title ${cls}">${title} (${items.length})</div>
    ${items.map(t => `<div class="rem-item" onclick="openTaskModal(${t.id})">
      <span class="rem-lbl">${t.label || (t.days_left < 0 ? Math.abs(t.days_left) + 'd overdue' : t.days_left === 0 ? 'Today' : t.days_left + 'd left')}</span>
      <span class="rem-title">${esc(t.title)}</span>
      <span class="tag tag-${t.priority}">${t.priority}</span>
    </div>`).join('')}
  </div>`;
}

/* ════════════════════════════════
   NOTES
════════════════════════════════ */
async function renderNotes() {
  if (!CU || !CU.user_id) return;
  const cat = v('note-cat-f') || 'all';
  const search = (v('note-search') || '').toLowerCase();
  try {
    const params = new URLSearchParams();
    if (cat !== 'all') params.set('category', cat);
    let notes = await api('/api/notes?' + params.toString());
    allNotes = notes;
    if (search) notes = notes.filter(n => n.title.toLowerCase().includes(search) || (n.content || '').toLowerCase().includes(search));
    const grid = document.getElementById('notes-grid');
    if (!notes.length) { grid.innerHTML = emptyState('No notes found', 'Start writing your first note!'); return; }
    grid.innerHTML = notes.map(n => `
      <div class="note-card" onclick="openNoteModal(${n.id})" style="border-top:3px solid ${n.color}">
        <div class="note-card-title">${esc(n.title)}</div>
        ${n.content ? `<div class="note-card-preview">${esc(n.content)}</div>` : ''}
        <div class="note-card-footer">
          <span class="note-cat">${n.category}</span>
          <span class="note-date">${n.updated_at}</span>
        </div>
      </div>`).join('');
  } catch (e) { console.error(e); }
}

function openNoteModal(id) {
  document.getElementById('note-alert').className = 'alert alert-error';
  if (id) {
    const n = allNotes.find(x => x.id === id);
    if (!n) return;
    document.getElementById('note-modal-title').textContent = 'Edit Note';
    sv('note-edit-id', id); sv('n-title', n.title); sv('n-content', n.content || '');
    sv('n-category', n.category || 'general'); sv('n-color', n.color || '#3B82F6');
    document.getElementById('note-del-btn').style.display = 'block';
  } else {
    document.getElementById('note-modal-title').textContent = 'New Note';
    sv('note-edit-id', ''); sv('n-title', ''); sv('n-content', ''); sv('n-category', 'general'); sv('n-color', '#3B82F6');
    document.getElementById('note-del-btn').style.display = 'none';
  }
  openModal('note-modal');
  setTimeout(() => document.getElementById('n-title').focus(), 100);
}

async function saveNote() {
  const title = v('n-title').trim();
  if (!title) { showAlert('note-alert', 'Title is required', 'error'); return; }
  const id = v('note-edit-id');
  const payload = { title, content: v('n-content'), category: v('n-category'), color: v('n-color') };
  try {
    if (id) await api(`/api/notes/${id}`, { method: 'PUT', body: payload });
    else await api('/api/notes', { method: 'POST', body: payload });
    closeModal('note-modal');
    toast(id ? 'Note updated' : 'Note saved', 'success');
    renderNotes(); loadNotesForAI();
  } catch (e) { showAlert('note-alert', e.message, 'error'); }
}

async function deleteNoteConfirm() {
  const id = v('note-edit-id');
  if (!confirm('Delete this note?')) return;
  try { await api(`/api/notes/${id}`, { method: 'DELETE' }); closeModal('note-modal'); toast('Note deleted', 'info'); renderNotes(); }
  catch (e) { showAlert('note-alert', e.message, 'error'); }
}

/* ════════════════════════════════
   FILES
════════════════════════════════ */
async function renderFiles() {
  if (!CU || !CU.user_id) return;
  try {
    const files = await api('/api/files');
    allFiles = files;
    const search = (v('file-search') || '').toLowerCase();
    const filtered = search ? files.filter(f => f.original_name.toLowerCase().includes(search)) : files;
    const list = document.getElementById('files-list');
    if (!filtered.length) { list.innerHTML = emptyState('No files uploaded', 'Upload your first file above!'); return; }
    list.innerHTML = filtered.map(f => `
      <div class="file-row">
        <div class="file-type-badge">${(f.file_type || 'file').toUpperCase()}</div>
        <div class="file-info">
          <div class="file-name">${esc(f.original_name)}</div>
          <div class="file-meta">${f.file_size} · ${f.uploaded_at}</div>
        </div>
        <div class="file-actions">
          <button class="btn btn-sm btn-secondary" onclick="downloadFile(${f.id})">↓ Download</button>
          <button class="btn-icon" onclick="deleteFile(${f.id})"><svg fill="none" stroke="currentColor" viewBox="0 0 24 24" style="width:14px;height:14px"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14H6L5 6"/></svg></button>
        </div>
      </div>`).join('');
  } catch (e) { console.error(e); }
}

async function handleFileUpload(input) {
  const file = input.files[0];
  if (!file) return;
  const fd = new FormData();
  fd.append('file', file);
  try {
    await api('/api/files/upload', { method: 'POST', body: fd });
    toast('File uploaded!', 'success');
    renderFiles();
  } catch (e) { toast(e.message, 'error'); }
  input.value = '';
}

function handleFileDrop(e) {
  e.preventDefault();
  document.getElementById('upload-zone').classList.remove('drag');
  if (e.dataTransfer.files[0]) {
    const input = document.getElementById('file-input');
    const dt = new DataTransfer(); dt.items.add(e.dataTransfer.files[0]); input.files = dt.files;
    handleFileUpload(input);
  }
}

function downloadFile(id) { window.location.href = `/api/files/${id}/download`; }

async function deleteFile(id) {
  if (!confirm('Delete this file?')) return;
  try { await api(`/api/files/${id}`, { method: 'DELETE' }); toast('File deleted', 'info'); renderFiles(); }
  catch (e) { toast(e.message, 'error'); }
}

/* ════════════════════════════════
   CONTACTS
════════════════════════════════ */
let allContacts = [];
async function renderContacts() {
  if (!CU || !CU.user_id) return;
  const grid = document.getElementById('contacts-grid');
  grid.innerHTML = '<div class="page-loader"><span class="spinner" style="border-color:rgba(59,130,246,.25);border-top-color:var(--blue)"></span> Loading contacts…</div>';
  try {
    const d = await api('/api/contacts');
    allContacts = d;
    filterContacts();
  } catch (e) { grid.innerHTML = emptyState('Error loading contacts', e.message); }
}

function filterContacts() {
  const q = document.getElementById('contact-search').value.toLowerCase();
  const r = document.getElementById('contact-rel-f').value;
  const filtered = allContacts.filter(c => {
    if (r !== 'all' && c.relationship !== r) return false;
    if (q && !c.name.toLowerCase().includes(q) && !(c.notes||'').toLowerCase().includes(q)) return false;
    return true;
  });
  const grid = document.getElementById('contacts-grid');
  if (!filtered.length) { grid.innerHTML = emptyState('No contacts found', 'Try adding a new contact!'); return; }
  grid.innerHTML = filtered.map(c => `
    <div class="note-card" onclick="openContactModal(${c.id})">
      <div class="note-header">
        <div class="note-cat" style="background:var(--bg3);color:var(--text2)">${c.relationship.toUpperCase()}</div>
      </div>
      <div class="note-title">${esc(c.name)}</div>
      <div class="note-preview" style="font-size:13px; margin-top:8px;">
        ${c.phone ? `<div>📞 ${esc(c.phone)}</div>` : ''}
        ${c.email ? `<div>✉️ ${esc(c.email)}</div>` : ''}
        ${c.birthday ? `<div>🎂 ${esc(c.birthday)}</div>` : ''}
      </div>
    </div>`).join('');
}

function openContactModal(id=null) {
  const al = document.getElementById('contact-alert');
  al.style.display = 'none';
  if (!id) {
    document.getElementById('contact-edit-id').value = '';
    document.getElementById('contact-modal-title').textContent = 'New Contact';
    document.getElementById('c-name').value = '';
    document.getElementById('c-rel').value = 'friend';
    document.getElementById('c-phone').value = '';
    document.getElementById('c-email').value = '';
    document.getElementById('c-bday').value = '';
    document.getElementById('c-notes').value = '';
    document.getElementById('contact-del-btn').style.display = 'none';
  } else {
    const c = allContacts.find(x => x.id === id);
    if(!c) return;
    document.getElementById('contact-edit-id').value = c.id;
    document.getElementById('contact-modal-title').textContent = 'Edit Contact';
    document.getElementById('c-name').value = c.name;
    document.getElementById('c-rel').value = c.relationship;
    document.getElementById('c-phone').value = c.phone || '';
    document.getElementById('c-email').value = c.email || '';
    document.getElementById('c-bday').value = c.birthday || '';
    document.getElementById('c-notes').value = c.notes || '';
    document.getElementById('contact-del-btn').style.display = 'block';
  }
  document.getElementById('contact-modal').classList.add('open');
}

async function saveContact() {
  const id = document.getElementById('contact-edit-id').value;
  const data = {
    name: document.getElementById('c-name').value.trim(),
    relationship: document.getElementById('c-rel').value,
    phone: document.getElementById('c-phone').value.trim(),
    email: document.getElementById('c-email').value.trim(),
    birthday: document.getElementById('c-bday').value,
    notes: document.getElementById('c-notes').value.trim()
  };
  const al = document.getElementById('contact-alert');
  if(!data.name){ al.textContent='Name is required'; al.style.display='block'; return; }
  try {
    if(id) await api('/api/contacts/'+id, {method:'PUT', body:data});
    else await api('/api/contacts', {method:'POST', body:data});
    closeModal('contact-modal');
    renderContacts();
    toast(id ? 'Contact updated' : 'Contact added', 'success');
  } catch(e) { al.textContent = e.message; al.style.display='block'; }
}

async function deleteContactConfirm() {
  if(!confirm('Are you sure you want to delete this contact?')) return;
  const id = document.getElementById('contact-edit-id').value;
  try {
    await api('/api/contacts/'+id, {method:'DELETE'});
    closeModal('contact-modal');
    renderContacts();
    toast('Contact deleted', 'info');
  } catch(e) { alert(e.message); }
}

/* ════════════════════════════════
   FINANCE TRACKER
════════════════════════════════ */
async function renderFinance() {
  if (!CU || !CU.user_id) return;
  try {
    const [expenses, bRes] = await Promise.all([
      api('/api/finance'),
      api('/api/budget')
    ]);
    const budgetAmt = bRes.budget || 0;
    
    const tbody = document.getElementById('fin-list');
    
    if (!expenses.length) {
      tbody.innerHTML = '<tr><td colspan="5" style="text-align:center;padding:20px;color:var(--text3)">No expenses recorded yet.</td></tr>';
      document.getElementById('fin-total').textContent = '0.00';
      if (window.financeChartInstance) window.financeChartInstance.destroy();
      return;
    }
    
    let total = 0;
    const catTotals = {};
    
    tbody.innerHTML = expenses.map(e => {
      total += e.amount;
      catTotals[e.category] = (catTotals[e.category] || 0) + e.amount;
      return `
        <tr>
          <td>${e.date.split(' ')[0]}</td>
          <td>${esc(e.description)}</td>
          <td><span class="badge" style="background:var(--bg3);color:var(--text2)">${e.category.toUpperCase()}</span></td>
          <td style="font-weight:bold">PKR ${e.amount.toFixed(2)}</td>
          <td><button class="btn btn-danger btn-sm" onclick="deleteExpense(${e.id})">Delete</button></td>
        </tr>
      `;
    }).join('');
    
    document.getElementById('fin-total').textContent = total.toFixed(2);
    
    // Budget Math
    document.getElementById('fin-budget-amt').value = budgetAmt > 0 ? budgetAmt : '';
    const budgetTxt = document.getElementById('budget-text');
    const budgetFill = document.getElementById('budget-fill');
    
    if (budgetAmt > 0) {
      budgetTxt.textContent = `${total.toFixed(0)} / ${budgetAmt.toFixed(0)} PKR`;
      let pct = (total / budgetAmt) * 100;
      if (pct > 100) pct = 100;
      budgetFill.style.width = pct + '%';
      if (pct > 90) budgetFill.style.background = 'var(--red)';
      else if (pct > 75) budgetFill.style.background = 'var(--yellow)';
      else budgetFill.style.background = 'var(--green)';
    } else {
      budgetTxt.textContent = `No Budget Set`;
      budgetFill.style.width = '0%';
    }
    
    // Render Chart
    if (window.financeChartInstance) window.financeChartInstance.destroy();
    const ctx = document.getElementById('financeChart');
    if (ctx) {
      const labels = Object.keys(catTotals);
      const data = Object.values(catTotals);
      window.financeChartInstance = new Chart(ctx, {
        type: 'pie',
        data: {
          labels: labels,
          datasets: [{
            data: data,
            backgroundColor: ['#3B82F6', '#10B981', '#F59E0B', '#EF4444', '#8B5CF6'],
            borderWidth: 0
          }]
        },
        options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'bottom', labels: {color:'var(--text2)'} } } }
      });
    }
    
  } catch (e) { toast(e.message, 'error'); }
}

async function addExpense() {
  const desc = document.getElementById('fin-desc').value.trim();
  const amt = document.getElementById('fin-amt').value;
  const cat = document.getElementById('fin-cat').value;
  const al = document.getElementById('fin-alert');
  
  if (!desc || !amt) { al.textContent = 'Description and Amount required'; al.style.display='block'; return; }
  
  try {
    await api('/api/finance', { method: 'POST', body: { description: desc, amount: parseFloat(amt), category: cat } });
    document.getElementById('fin-desc').value = '';
    document.getElementById('fin-amt').value = '';
    al.style.display = 'none';
    renderFinance();
    toast('Expense added', 'success');
  } catch (e) { al.textContent = e.message; al.style.display='block'; }
}

async function deleteExpense(id) {
  if (!confirm('Delete this expense?')) return;
  try {
    await api('/api/finance/'+id, { method: 'DELETE' });
    renderFinance();
    toast('Expense deleted', 'info');
  } catch(e) { alert(e.message); }
}

async function setBudget() {
  let amt = document.getElementById('fin-budget-amt').value;
  if (!amt) amt = 0;
  try {
    await api('/api/budget', { method: 'POST', body: { amount: parseFloat(amt) } });
    toast(amt > 0 ? 'Budget saved' : 'Budget cleared', 'success');
    renderFinance();
  } catch (e) { toast(e.message, 'error'); }
}

/* ════════════════════════════════
   FOCUS TIMER
════════════════════════════════ */
let focusTime = 25 * 60;
let focusInterval = null;

async function loadFocusTasks() {
  if (!CU || !CU.user_id) return;
  try {
    const tasks = await api('/api/tasks');
    const pending = tasks.filter(t => t.status !== 'completed');
    document.getElementById('focus-task-select').innerHTML = '<option value="">-- Select a pending task --</option>' + pending.map(t => `<option value="${t.id}">${esc(t.title)}</option>`).join('');
  } catch(e) {}
}

function updateFocusDisplay() {
  const m = Math.floor(focusTime / 60).toString().padStart(2, '0');
  const s = (focusTime % 60).toString().padStart(2, '0');
  document.getElementById('focus-display').textContent = `${m}:${s}`;
}

function startFocusTimer() {
  if (focusInterval) return;
  document.getElementById('focus-start-btn').style.display = 'none';
  document.getElementById('focus-pause-btn').style.display = 'inline-block';
  focusInterval = setInterval(() => {
    if (focusTime > 0) {
      focusTime--;
      updateFocusDisplay();
    } else {
      clearInterval(focusInterval);
      focusInterval = null;
      notifyBrowser('Focus Session Complete!', 'Great job focusing. Take a 5 minute break!');
      resetFocusTimer();
    }
  }, 1000);
}

function pauseFocusTimer() {
  if (focusInterval) clearInterval(focusInterval);
  focusInterval = null;
  document.getElementById('focus-start-btn').style.display = 'inline-block';
  document.getElementById('focus-start-btn').textContent = '▶ Resume';
  document.getElementById('focus-pause-btn').style.display = 'none';
}

function resetFocusTimer() {
  if (focusInterval) clearInterval(focusInterval);
  focusInterval = null;
  focusTime = 25 * 60;
  updateFocusDisplay();
  document.getElementById('focus-start-btn').style.display = 'inline-block';
  document.getElementById('focus-start-btn').textContent = '▶ Start Focus';
  document.getElementById('focus-pause-btn').style.display = 'none';
}

function notifyBrowser(title, body) {
  if (Notification.permission === 'granted') {
    new Notification(title, { body });
  } else if (Notification.permission !== 'denied') {
    Notification.requestPermission().then(p => { if(p==='granted') new Notification(title, { body }); });
  } else toast(body, 'info');
}

/* ════════════════════════════════
   AI ASSISTANT
════════════════════════════════ */
function switchAITab(tab) {
  document.querySelectorAll('.ai-tab').forEach((t, i) => t.classList.toggle('active', ['prioritize', 'summarize', 'tips'][i] === tab));
  document.querySelectorAll('.ai-section').forEach(s => s.classList.remove('active'));
  document.getElementById('ai-' + tab).classList.add('active');
}

async function runPrioritize() {
  if (!CU || !CU.user_id) return;
  setBtnLoading('btn-prioritize', true, 'Analyse My Tasks');
  try {
    const d = await api('/api/ai/prioritize', { method: 'POST' });
    document.getElementById('res-prioritize').innerHTML = renderMD(d.response);
    document.getElementById('res-prioritize').classList.add('show');
    document.getElementById('prov-prioritize').textContent = `⚙ Provider: ${d.provider}`;
  } catch (e) { toast(e.message, 'error'); }
  finally { setBtnLoading('btn-prioritize', false, 'Analyse My Tasks', '<svg fill="none" stroke="currentColor" viewBox="0 0 24 24" style="width:15px;height:15px"><path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z"/></svg>'); }
}

async function exportCalendar() {
  try {
    const d = await api('/api/tasks/calendar_url');
    document.getElementById('cal-sync-url').value = d.url;
    openModal('calendar-modal');
  } catch(e) { toast(e.message, 'error'); }
}

function copyCalUrl() {
  const input = document.getElementById('cal-sync-url');
  input.select();
  document.execCommand('copy');
  toast('Calendar URL copied to clipboard!', 'success');
  closeModal('calendar-modal');
}

let fCalendar = null;
async function renderCalendar() {
  const el = document.getElementById('local-calendar');
  if (!el) return;
  if (!fCalendar) {
    fCalendar = new FullCalendar.Calendar(el, {
      initialView: 'dayGridMonth',
      headerToolbar: { left: 'prev,next today', center: 'title', right: 'dayGridMonth,timeGridWeek,listWeek' },
      height: 650,
      events: async function(info, successCallback, failureCallback) {
        try {
          const tasks = await api('/api/tasks');
          const events = tasks.filter(t => t.due_date).map(t => ({
            id: t.id,
            title: t.title,
            start: t.due_date,
            backgroundColor: t.status === 'completed' ? '#10B981' : (t.priority === 'high' ? '#EF4444' : (t.priority === 'medium' ? '#F59E0B' : '#3B82F6')),
            borderColor: 'transparent',
            extendedProps: { status: t.status }
          }));
          successCallback(events);
        } catch(e) { failureCallback(e); }
      },
      eventClick: function(info) { openTaskModal(info.event.id); }
    });
    fCalendar.render();
  } else {
    fCalendar.refetchEvents();
  }
}

async function loadNotesForAI() {
  if (!CU || !CU.user_id) return;
  try {
    const notes = await api('/api/notes');
    const sel = document.getElementById('sum-note-sel');
    sel.innerHTML = notes.length
      ? '<option value="">— Select a note —</option>' + notes.map(n => `<option value="${n.id}">${esc(n.title)}</option>`).join('')
      : '<option value="">No notes available</option>';
  } catch {}
}

async function runSummarize() {
  const noteId = v('sum-note-sel');
  if (!noteId) { toast('Please select a note first', 'warning'); return; }
  setBtnLoading('btn-summarize', true, 'Summarise Note');
  try {
    const d = await api('/api/ai/summarize', { method: 'POST', body: { note_id: parseInt(noteId) } });
    document.getElementById('res-summarize').innerHTML = renderMD(d.response);
    document.getElementById('res-summarize').classList.add('show');
    document.getElementById('prov-summarize').textContent = `⚙ Provider: ${d.provider}`;
  } catch (e) { toast(e.message, 'error'); }
  finally { setBtnLoading('btn-summarize', false, 'Summarise Note', '<svg fill="none" stroke="currentColor" viewBox="0 0 24 24" style="width:15px;height:15px"><path d="M4 6h16M4 12h8M4 18h6"/></svg>'); }
}

async function runTips() {
  if (!CU || !CU.user_id) return;
  setBtnLoading('btn-tips', true, 'Get My Tips');
  try {
    const d = await api('/api/ai/tips', { method: 'POST' });
    document.getElementById('res-tips').innerHTML = renderMD(d.response);
    document.getElementById('res-tips').classList.add('show');
    document.getElementById('prov-tips').textContent = `⚙ Provider: ${d.provider}`;
  } catch (e) { toast(e.message, 'error'); }
  finally { setBtnLoading('btn-tips', false, 'Get My Tips', '<svg fill="none" stroke="currentColor" viewBox="0 0 24 24" style="width:15px;height:15px"><circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/></svg>'); }
}

/* ════════════════════════════════
   CHATBOT & VOICE ASSISTANT
════════════════════════════════ */
// Speech Recognition & Synthesis
let recognition;
let isVoiceActive = false;
if ('webkitSpeechRecognition' in window || 'SpeechRecognition' in window) {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  recognition = new SR();
  recognition.continuous = false;
  recognition.interimResults = false;
  recognition.lang = 'en-US';
  
  recognition.onstart = () => {
    isVoiceActive = true;
    document.getElementById('mic-btn').style.color = 'var(--red)';
    document.getElementById('chat-input').placeholder = "Listening...";
  };
  
  recognition.onresult = (e) => {
    const text = e.results[0][0].transcript;
    document.getElementById('chat-input').value = text;
    sendMsg(true); // pass true to auto-speak response
  };
  
  recognition.onerror = (e) => {
    toast('Microphone error: ' + e.error, 'error');
    stopVoiceChat();
  };
  
  recognition.onend = () => {
    stopVoiceChat();
  };
}

function startVoiceChat() {
  if (!recognition) return toast('Voice input not supported in this browser.', 'error');
  if (isVoiceActive) recognition.stop();
  else recognition.start();
}

function stopVoiceChat() {
  isVoiceActive = false;
  document.getElementById('mic-btn').style.color = 'var(--text2)';
  document.getElementById('chat-input').placeholder = "Type a message… (Enter = send, Shift+Enter = newline)";
}

function speakText(text) {
  if (!('speechSynthesis' in window)) return;
  window.speechSynthesis.cancel();
  const ut = new SpeechSynthesisUtterance(text.replace(/<[^>]+>/g, '').replace(/[*#]/g, ''));
  window.speechSynthesis.speak(ut);
}
async function loadChatHistory() {
  if (!CU || !CU.user_id) return;
  try {
    const msgs = await api('/api/chat/history');
    const el = document.getElementById('chat-msgs');
    if (!msgs.length) { el.innerHTML = '<div class="bubble bot">👋 Hi! I\'m your <strong>FocusioAI</strong> assistant. Ask me anything!</div>'; return; }
    el.innerHTML = msgs.map(m => `<div class="bubble ${m.role}">
      ${m.role === 'assistant' ? renderMD(m.message) : esc(m.message)}
      <div class="bubble-time">${m.created_at}</div>
    </div>`).join('');
    el.scrollTop = el.scrollHeight;
  } catch {}
}

async function sendMsg(speakResponse = false) {
  if (!CU || !CU.user_id) { toast('Please log in to use the chatbot', 'warning'); return; }
  const input = document.getElementById('chat-input');
  const msg = input.value.trim();
  if (!msg) return;
  input.value = ''; input.style.height = 'auto';
  const msgs = document.getElementById('chat-msgs');
  msgs.innerHTML += `<div class="bubble user">${esc(msg)}</div>`;
  msgs.innerHTML += `<div class="bubble bot" id="typing-ind"><div class="typing-dots"><span></span><span></span><span></span></div></div>`;
  msgs.scrollTop = msgs.scrollHeight;
  document.getElementById('chat-send').disabled = true;
  try {
    const d = await api('/api/chat', { method: 'POST', body: { message: msg } });
    const ti = document.getElementById('typing-ind');
    if (ti) ti.outerHTML = `<div class="bubble bot">${renderMD(d.response)}<div class="bubble-time">via ${d.provider}</div></div>`;
    msgs.scrollTop = msgs.scrollHeight;
    if (speakResponse === true) speakText(d.response);
  } catch (e) {
    const ti = document.getElementById('typing-ind');
    if (ti) ti.outerHTML = `<div class="bubble bot" style="color:var(--red2)">Error: ${esc(e.message)}</div>`;
  } finally { document.getElementById('chat-send').disabled = false; }
}

function sendQuickMsg(msg) {
  document.getElementById('chat-input').value = msg;
  sendMsg();
}

async function clearChat() {
  if (!confirm('Clear all chat history?')) return;
  try { await api('/api/chat/clear', { method: 'DELETE' }); loadChatHistory(); toast('Chat cleared', 'info'); }
  catch (e) { toast(e.message, 'error'); }
}

/* ════════════════════════════════
   FAQ
════════════════════════════════ */
async function renderFAQ() {
  try {
    const faqs = await api('/api/faqs');
    const el = document.getElementById('faq-list');
    if (!faqs.length) { el.innerHTML = emptyState('No FAQs yet', 'Admin can add FAQs via the Admin Panel.'); return; }
    el.innerHTML = faqs.map(f => `
      <div class="faq-item">
        <div class="faq-q" onclick="toggleFaq(this)">
          <span>${esc(f.question)}</span>
          <span class="faq-cat">${f.category}</span>
          <svg fill="none" stroke="currentColor" viewBox="0 0 24 24"><polyline points="6 9 12 15 18 9"/></svg>
        </div>
        <div class="faq-a">${esc(f.answer)}</div>
      </div>`).join('');
  } catch (e) { console.error(e); }
}

function toggleFaq(el) { el.classList.toggle('open'); el.nextElementSibling.classList.toggle('open'); }

/* ════════════════════════════════
   SETTINGS
════════════════════════════════ */
function loadSettings() {
  if (!CU) return;
  sv('s-fn', CU.first_name || ''); sv('s-ln', CU.last_name || ''); sv('s-phone', CU.phone || '');
  sv('s-dob', CU.date_of_birth || ''); sv('s-gender', CU.gender || ''); sv('s-occ', CU.occupation || '');
  sv('s-addr', CU.city ? CU.city + (CU.country ? ', ' + CU.country : '') : CU.address || '');
  const extra = [CU.phone ? '📞 ' + CU.phone : '', CU.occupation ? '💼 ' + CU.occupation : ''].filter(Boolean).join(' · ');
  document.getElementById('s-extra').textContent = extra;
  setAvatarAll(CU.avatar_url, CU.username);
}

async function saveProfile() {
  try {
    const addrVal = v('s-addr');
    const data = await api('/api/preferences', {
      method: 'PUT', body: {
        first_name: v('s-fn'), last_name: v('s-ln'), phone: v('s-phone'),
        date_of_birth: v('s-dob'), gender: v('s-gender'), occupation: v('s-occ'),
        address: addrVal, dark_mode: CU.dark_mode
      }
    });
    Object.assign(CU, data);
    loadSettings();
    showAlert('profile-alert', 'Profile saved successfully!', 'success');
    toast('Profile updated!', 'success');
  } catch (e) { showAlert('profile-alert', e.message, 'error'); }
}

async function uploadAvatar(input) {
  const file = input.files[0];
  if (!file) return;
  const fd = new FormData();
  fd.append('avatar', file);
  try {
    const d = await api('/api/upload-avatar', { method: 'POST', body: fd });
    CU.avatar_url = d.url;
    setAvatarAll(d.url, CU.username);
    toast('Avatar updated!', 'success');
  } catch (e) { toast(e.message, 'error'); }
  input.value = '';
}

async function doChangePw() {
  const old = v('s-oldpw'), np = v('s-newpw'), cp = v('s-conpw');
  if (np.length < 6) { showAlert('pw-change-alert', 'New password must be at least 6 characters', 'error'); return; }
  if (np !== cp) { showAlert('pw-change-alert', 'Passwords do not match', 'error'); return; }
  try {
    await api('/api/change-password', { method: 'POST', body: { old_password: old, new_password: np } });
    ['s-oldpw', 's-newpw', 's-conpw'].forEach(id => sv(id, ''));
    showAlert('pw-change-alert', 'Password changed successfully!', 'success');
    toast('Password updated!', 'success');
  } catch (e) { showAlert('pw-change-alert', e.message, 'error'); }
}

function exportUserPDF() { window.location.href = '/api/user/export/pdf'; }

async function deleteAccount() {
  if (!confirm('⚠️ This will permanently delete your account and ALL data. This cannot be undone!')) return;
  const conf = prompt('Type DELETE to confirm:');
  if (conf !== 'DELETE') { toast('Account deletion cancelled', 'info'); return; }
  try {
    // Admin deletes the user via admin API, or user can just logout and ask admin
    toast('Please contact admin to delete your account, or use the Admin Panel.', 'info');
  } catch (e) { toast(e.message, 'error'); }
}

/* ════════════════════════════════
   NOTIFICATIONS
════════════════════════════════ */
async function renderNotifs() {
  if (!CU || !CU.user_id) return;
  try {
    const notifs = await api('/api/notifications');
    const unread = notifs.filter(n => !n.read).length;
    document.getElementById('notif-dot').classList.toggle('show', unread > 0);
    const list = document.getElementById('notif-list');
    if (!notifs.length) { list.innerHTML = '<div class="notif-empty">No notifications</div>'; return; }
    list.innerHTML = notifs.map(n => `
      <div class="notif-item${!n.read ? ' unread' : ''}" onclick="markNotifRead(${n.id}, this)">
        <span class="notif-dot2 ${n.type}"></span>
        <div>
          <div class="n-title">${esc(n.title)}</div>
          <div class="n-msg">${esc(n.message)}</div>
          <div class="n-time">${n.created_at}</div>
        </div>
      </div>`).join('');
  } catch {}
}

async function markNotifRead(id, el) {
  try { await api(`/api/notifications/${id}/read`, { method: 'PUT' }); if (el) el.classList.remove('unread'); renderNotifs(); } catch {}
}

async function markAllRead() {
  try { await api('/api/notifications/read-all', { method: 'PUT' }); renderNotifs(); toast('All marked read', 'info'); } catch {}
}

function toggleNotif() { document.getElementById('notif-panel').classList.toggle('open'); }
function closeNotif() { document.getElementById('notif-panel').classList.remove('open'); }

/* ════════════════════════════════
   ADMIN
════════════════════════════════ */
async function renderAdmin() {
  if (!isAdmin) return;
  try {
    const d = await api('/api/admin/stats');
    const s = d.summary;
    document.getElementById('adm-summary').innerHTML = [
      { l: 'Total Users', v: s.total_users, c: 'blue' }, { l: 'Total Tasks', v: s.total_tasks, c: 'green' },
      { l: 'Total Notes', v: s.total_notes, c: 'yellow' }, { l: 'Files', v: s.total_files, c: 'purple' },
      { l: 'AI Uses', v: s.total_ai, c: 'cyan' }, { l: 'FAQs', v: s.total_faqs, c: 'red' },
      { l: 'Google Users', v: s.google_users, c: 'green' }
    ].map(x => `<div class="sum-card"><div class="sum-val" style="color:var(--${x.c}2)">${x.v}</div><div class="sum-lbl">${x.l}</div></div>`).join('');

    if (window.adminChartInstance) window.adminChartInstance.destroy();
    const ctx = document.getElementById('adminChart');
    if (ctx) {
      window.adminChartInstance = new Chart(ctx, {
        type: 'bar',
        data: {
          labels: ['Total Users', 'Tasks Created', 'Notes Saved', 'AI Queries', 'Google Logins'],
          datasets: [{
            label: 'System Engagement Analytics',
            data: [s.total_users, s.total_tasks, s.total_notes, s.total_ai, s.google_users],
            backgroundColor: ['#3B82F6', '#10B981', '#F59E0B', '#06B6D4', '#8B5CF6'],
            borderRadius: 6
          }]
        },
        options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } } }
      });
    }

    document.getElementById('adm-users-body').innerHTML = d.users.map(u => `
      <tr>
        <td style="font-family:var(--f3);font-size:11px">${u.id}</td>
        <td><strong>${esc(u.username)}</strong></td>
        <td>${esc((u.first_name || '') + ' ' + (u.last_name || '')).trim() || '—'}</td>
        <td>${esc(u.email)}</td>
        <td>${u.tasks}</td>
        <td>${u.notes}</td>
        <td>${u.google ? '✓' : '✗'}</td>
        <td style="font-size:11px;color:var(--text3)">${u.joined}</td>
        <td style="display:flex;gap:4px">
          <button class="btn btn-xs btn-secondary" onclick="openChangeUserPwModal(${u.id},'${esc(u.username)}')">🔑</button>
          <button class="btn btn-xs btn-danger" onclick="adminDeleteUser(${u.id},'${esc(u.username)}')">Del</button>
        </td>
      </tr>`).join('');

    document.getElementById('adm-logs-body').innerHTML = d.logs.map(l => `
      <tr>
        <td><strong>${esc(l.action)}</strong></td>
        <td style="font-size:11px;color:var(--text2)">${esc(l.detail)}</td>
        <td style="font-size:11px;color:var(--text3)">${l.ip || '—'}</td>
        <td style="font-size:11px;color:var(--text3)">${l.time}</td>
      </tr>`).join('');

    // Notify user select
    const sel = document.getElementById('notify-user');
    sel.innerHTML = '<option value="all">All Users</option>' + d.users.map(u => `<option value="${u.id}">${esc(u.username)}</option>`).join('');

    renderAdminFaqs();
    loadSecurityStatus();
  } catch (e) { console.error('Admin error:', e); }
}

async function adminDeleteUser(id, username) {
  if (!confirm(`Delete user "${username}" and ALL their data? This cannot be undone.`)) return;
  try {
    await api(`/api/admin/delete-user/${id}`, { method: 'DELETE' });
    toast(`User "${username}" deleted`, 'success');
    renderAdmin();
  } catch (e) { toast(e.message, 'error'); }
}

function openChangeUserPwModal(id, username) {
  sv('cup-user-id', id);
  document.getElementById('cup-username').textContent = username;
  document.getElementById('cup-alert').className = 'alert';
  sv('cup-pw', '');
  openModal('change-user-pw-modal');
}

async function adminChangeUserPassword() {
  const id = v('cup-user-id');
  const pw = v('cup-pw');
  try {
    await api('/api/admin/change-password', { method: 'POST', body: { user_id: parseInt(id), new_password: pw } });
    closeModal('change-user-pw-modal');
    toast('Password changed successfully', 'success');
  } catch (e) { showAlert('cup-alert', e.message, 'error'); }
}

async function adminSendNotif() {
  const uid = document.getElementById('notify-user').value;
  const title = v('notify-title').trim();
  const message = v('notify-msg').trim();
  const type = v('notify-type');
  if (!title || !message) { showAlert('notify-alert', 'Title and message required', 'error'); return; }
  try {
    const d = await api('/api/admin/notify', { method: 'POST', body: { user_id: uid === 'all' ? 'all' : parseInt(uid), title, message, type } });
    showAlert('notify-alert', d.message, 'success');
    sv('notify-title', ''); sv('notify-msg', '');
    toast(d.message, 'success');
  } catch (e) { showAlert('notify-alert', e.message, 'error'); }
}

function switchAdmTab(tab) {
  document.querySelectorAll('.adm-tab').forEach((b, i) => b.classList.toggle('active', ['overview', 'users', 'logs', 'notify', 'faqs', 'security'][i] === tab));
  document.querySelectorAll('.adm-section').forEach(s => s.classList.remove('active'));
  document.getElementById('adm-' + tab).classList.add('active');
  if (tab === 'security') loadSecurityStatus();
}

async function loadSecurityStatus() {
  if (!isAdmin) return;
  try {
    const d = await api('/api/admin/security-status');
    document.getElementById('sec-status-list').innerHTML = [
      { l: 'Last Login', v: d.last_login }, { l: 'Last Login IP', v: d.last_login_ip || '—' },
      { l: 'Failed Attempts', v: d.failed_attempts }, { l: 'Account Locked', v: d.is_locked ? '🔒 Yes' : '✓ No' },
      { l: 'Session Timeout', v: d.session_timeout_minutes + ' minutes' },
      { l: 'Session Expires In', v: d.session_expires_in_sec ? Math.ceil(d.session_expires_in_sec / 60) + ' min' : 'N/A' }
    ].map(r => `<div class="sec-row"><span class="sec-label">${r.l}</span><span class="sec-val">${esc(String(r.v))}</span></div>`).join('');
  } catch {}
}

async function changeAdminPassword() {
  const old = v('adm-old-pw'), np = v('adm-new-pw'), con = v('adm-con-pw');
  try {
    await api('/api/admin/change-admin-password', { method: 'POST', body: { old_password: old, new_password: np, confirm_password: con } });
    ['adm-old-pw', 'adm-new-pw', 'adm-con-pw'].forEach(id => sv(id, ''));
    showAlert('admin-pw-alert', 'Admin password changed successfully!', 'success');
    toast('Admin password updated!', 'success');
  } catch (e) { showAlert('admin-pw-alert', e.message, 'error'); }
}

async function renderAdminFaqs() {
  try {
    const faqs = await api('/api/faqs');
    document.getElementById('adm-faq-list').innerHTML = faqs.map(f => `
      <div class="faq-item" style="margin-bottom:6px">
        <div class="faq-q" style="cursor:default">
          <span>${esc(f.question)}</span>
          <span class="faq-cat">${f.category}</span>
          <button class="btn btn-xs btn-secondary" onclick="openFaqModal(${f.id})" style="margin-left:8px">Edit</button>
        </div>
      </div>`).join('');
  } catch {}
}

function openFaqModal(id) {
  if (id) {
    openModal('faq-modal');
    api('/api/faqs').then(faqs => {
      const f = faqs.find(x => x.id === id);
      if (!f) return;
      document.getElementById('faq-modal-title').textContent = 'Edit FAQ';
      sv('faq-edit-id', f.id); sv('faq-q', f.question); sv('faq-a', f.answer);
      sv('faq-cat', f.category); sv('faq-order', f.order_num || 0);
      document.getElementById('faq-del-btn').style.display = 'block';
    });
  } else {
    document.getElementById('faq-modal-title').textContent = 'Add FAQ';
    sv('faq-edit-id', ''); sv('faq-q', ''); sv('faq-a', ''); sv('faq-cat', 'general'); sv('faq-order', 0);
    document.getElementById('faq-del-btn').style.display = 'none';
    openModal('faq-modal');
  }
}

async function saveFaq() {
  const id = v('faq-edit-id');
  const payload = { question: v('faq-q'), answer: v('faq-a'), category: v('faq-cat'), order_num: parseInt(v('faq-order')) || 0 };
  if (!payload.question || !payload.answer) { toast('Question and answer required', 'error'); return; }
  try {
    if (id) await api(`/api/faqs/${id}`, { method: 'PUT', body: payload });
    else await api('/api/faqs', { method: 'POST', body: payload });
    closeModal('faq-modal');
    toast(id ? 'FAQ updated' : 'FAQ created', 'success');
    renderAdminFaqs();
  } catch (e) { toast(e.message, 'error'); }
}

async function deleteFaqConfirm() {
  const id = v('faq-edit-id');
  if (!confirm('Delete this FAQ?')) return;
  try { await api(`/api/faqs/${id}`, { method: 'DELETE' }); closeModal('faq-modal'); toast('FAQ deleted', 'info'); renderAdminFaqs(); }
  catch (e) { toast(e.message, 'error'); }
}

function exportCSV() { window.location.href = '/api/admin/export/csv'; }
function exportAdminPDF() { window.location.href = '/api/admin/export/pdf'; }

/* ════════════════════════════════
   MODAL HELPERS
════════════════════════════════ */
function openModal(id) { document.getElementById(id).classList.add('open'); }
function closeModal(id) { document.getElementById(id).classList.remove('open'); }
document.addEventListener('click', e => {
  if (e.target.classList.contains('modal-overlay')) e.target.classList.remove('open');
  if (!e.target.closest('#notif-panel') && !e.target.closest('.notif-wrap')) closeNotif();
  if (!e.target.closest('.ac-wrap')) document.querySelectorAll('.ac-list').forEach(l => l.classList.remove('show'));
});
document.addEventListener('keydown', e => {
  if (e.key === 'Escape') { document.querySelectorAll('.modal-overlay.open').forEach(m => m.classList.remove('open')); closeNotif(); }
});

/* ════════════════════════════════
   TOAST
════════════════════════════════ */
function toast(msg, type = 'info', dur = 3500) {
  const icons = { success: '✓', error: '✕', info: 'ℹ', warning: '⚠' };
  const el = document.createElement('div');
  el.className = `toast ${type}`;
  el.innerHTML = `<span>${icons[type] || 'ℹ'}</span>${esc(msg)}`;
  document.getElementById('toast-container').appendChild(el);
  setTimeout(() => { el.style.opacity = '0'; el.style.transform = 'translateX(110%)'; el.style.transition = '.3s'; setTimeout(() => el.remove(), 300); }, dur);
}

/* ════════════════════════════════
   SIDEBAR MOBILE
════════════════════════════════ */
function toggleSB() { document.getElementById('sidebar').classList.toggle('sb-open'); document.getElementById('sb-backdrop').classList.toggle('show'); }
function closeSB() { document.getElementById('sidebar').classList.remove('sb-open'); document.getElementById('sb-backdrop').classList.remove('show'); }

/* ════════════════════════════════
   MARKDOWN RENDERER
════════════════════════════════ */
function renderMD(text) {
  if (!text) return '';
  return text
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>').replace(/\*(.+?)\*/g, '<em>$1</em>')
    .replace(/_(.+?)_/g, '<em>$1</em>').replace(/`(.+?)`/g, '<code>$1</code>')
    .replace(/^### (.+)$/gm, '<h3>$1</h3>').replace(/^## (.+)$/gm, '<h2>$1</h2>').replace(/^# (.+)$/gm, '<h1>$1</h1>')
    .replace(/^- (.+)$/gm, '<li>$1</li>').replace(/^\d+\. (.+)$/gm, '<li>$1</li>')
    .replace(/(<li>[\s\S]*?<\/li>(\n|$))+/g, s => `<ul>${s}</ul>`)
    .replace(/^---$/gm, '<hr>').replace(/\n\n/g, '</p><p>').replace(/\n/g, '<br>');
}

/* ════════════════════════════════
   UTILITIES
════════════════════════════════ */
const v = id => (document.getElementById(id)?.value || '').trim();
const sv = (id, val) => { const el = document.getElementById(id); if (el) el.value = val; };
const esc = s => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

function daysUntil(dateStr) {
  if (!dateStr) return null;
  const today = new Date(); today.setHours(0, 0, 0, 0);
  const due = new Date(dateStr); due.setHours(0, 0, 0, 0);
  return Math.ceil((due - today) / 86400000);
}

function emptyState(title, msg) {
  return `<div class="empty-state"><svg fill="none" stroke="currentColor" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg><h3>${title}</h3>${msg ? `<p>${msg}</p>` : ''}</div>`;
}

function showAlert(id, msg, type = 'error') {
  const el = document.getElementById(id);
  if (!el) return;
  el.textContent = msg; el.className = `alert alert-${type} show`;
}

function setBtnLoading(id, loading, label, iconHtml = '') {
  const btn = document.getElementById(id);
  if (!btn) return;
  btn.disabled = loading;
  btn.innerHTML = loading ? `<span class="spinner"></span> Loading…` : `${iconHtml}${label}`;
}

/* SVG icons */
const taskSvg = () => `<svg fill="none" stroke="currentColor" viewBox="0 0 24 24"><path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 01-2 2H5a2 2 0 01-2-2V5a2 2 0 012-2h11"/></svg>`;
const checkSvg = () => `<svg fill="none" stroke="currentColor" viewBox="0 0 24 24"><polyline points="20 6 9 17 4 12"/></svg>`;
const clockSvg = () => `<svg fill="none" stroke="currentColor" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>`;
const spinSvg = () => `<svg fill="none" stroke="currentColor" viewBox="0 0 24 24"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 11-2.12-9.36L23 10"/></svg>`;
const noteSvg = () => `<svg fill="none" stroke="currentColor" viewBox="0 0 24 24"><path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z"/><polyline points="14 2 14 8 20 8"/></svg>`;
const fileSvg = () => `<svg fill="none" stroke="currentColor" viewBox="0 0 24 24"><path d="M22 19a2 2 0 01-2 2H4a2 2 0 01-2-2V5a2 2 0 012-2h5l2 3h9a2 2 0 012 2z"/></svg>`;
const chartSvg = () => `<svg fill="none" stroke="currentColor" viewBox="0 0 24 24"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>`;
const warnSvg = () => `<svg fill="none" stroke="currentColor" viewBox="0 0 24 24"><path d="M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>`;

/* ════════════════════════════════
   INIT
════════════════════════════════ */
window.addEventListener('DOMContentLoaded', async () => {
  // Check existing session
  try {
    const data = await api('/api/me');
    if (data.logged_in) {
      CU = data;
      applyTheme(!data.dark_mode);
      // Check admin session too
      try {
        const sec = await api('/api/admin/security-status');
        if (sec) isAdmin = true;
      } catch {}
      launchApp();
    }
  } catch {}

  // Init Google auth
  window.addEventListener('load', () => { if (typeof google !== 'undefined') initGoogleAuth(); });
  setTimeout(initGoogleAuth, 2000);

  // Chat textarea auto-resize
  const ta = document.getElementById('chat-input');
  if (ta) ta.addEventListener('input', function () { this.style.height = 'auto'; this.style.height = Math.min(this.scrollHeight, 120) + 'px'; });
});

async function verifyOTP(type) {
    if(!window.currentUserId) return;
    const groupId = type === 'email' ? 'otp-email-group' : 'otp-phone-group';
    const inputs = document.querySelectorAll(`#${groupId} .otp-box`);
    let otpVal = '';
    inputs.forEach(inp => otpVal += inp.value);
    otpVal = otpVal.trim();
    if(!otpVal || otpVal.length < 6) {
        document.getElementById("otp-alert").className = "alert alert-error";
        document.getElementById("otp-alert").innerText = "Please enter the 6-digit OTP.";
        document.getElementById("otp-alert").style.display = "block";
        return;
    }
    try {
        const btn = document.getElementById(type === 'email' ? 'btn-verify-email' : 'btn-verify-phone');
        btn.innerText = "Verifying...";
        btn.disabled = true;
        
        let res = await fetch("/api/verify-otp", {
            method:"POST", headers:{"Content-Type":"application/json"},
            body:JSON.stringify({user_id: window.currentUserId, type: type, otp: otpVal})
        });
        let data = await res.json();
        
        btn.innerText = type === 'email' ? 'Verify Email' : 'Verify Phone';
        btn.disabled = false;
        
        if(data.error) {
            document.getElementById("otp-alert").className = "alert alert-error";
            document.getElementById("otp-alert").innerText = data.error;
            document.getElementById("otp-alert").style.display = "block";
        } else {
            document.getElementById("otp-alert").className = "alert alert-success";
            document.getElementById("otp-alert").innerText = data.message;
            document.getElementById("otp-alert").style.display = "block";
            
            if(data.activated) {
                setTimeout(() => {
                    document.getElementById("otp-form").style.display = "none";
                    document.getElementById("login-form").style.display = "block";
                    document.getElementById("main-success").innerText = "Account activated successfully! Please sign in.";
                    document.getElementById("main-success").style.display = "block";
                }, 2000);
            }
        }
    } catch(e) {
        console.error(e);
        document.getElementById("otp-alert").className = "alert alert-error";
        document.getElementById("otp-alert").innerText = "Network error. Try again.";
        document.getElementById("otp-alert").style.display = "block";
    }
}

async function resendOTP(type) {
    if(!window.currentUserId) return;
    try {
        let res = await fetch("/api/resend-otp", {
            method:"POST", headers:{"Content-Type":"application/json"},
            body:JSON.stringify({user_id: window.currentUserId, type: type})
        });
        let data = await res.json();
        if(data.error) {
            document.getElementById("otp-alert").className = "alert alert-error";
            document.getElementById("otp-alert").innerText = data.error;
        } else {
            document.getElementById("otp-alert").className = "alert alert-success";
            document.getElementById("otp-alert").innerText = "New OTP sent to your " + type + ".";
        }
        document.getElementById("otp-alert").style.display = "block";
    } catch(e) {
        console.error(e);
    }
}

// OTP Input Handlers
function moveToNext(elem, event) {
    if (elem.value.length === 1) {
        let next = elem.nextElementSibling;
        if (next && next.classList.contains("otp-box")) {
            next.focus();
        }
    }
}
function handleBackspace(elem, event) {
    if (event.key === "Backspace" && elem.value.length === 0) {
        let prev = elem.previousElementSibling;
        if (prev && prev.classList.contains("otp-box")) {
            prev.focus();
            prev.value = "";
        }
    }
}
function handlePaste(elem, event) {
    event.preventDefault();
    let pasteData = (event.clipboardData || window.clipboardData).getData('text').replace(/\D/g,'').slice(0,6);
    if (!pasteData) return;
    let group = elem.parentElement;
    let inputs = group.querySelectorAll(".otp-box");
    for (let i = 0; i < pasteData.length; i++) {
        if(inputs[i]) {
            inputs[i].value = pasteData[i];
            if(i < 5) inputs[i+1].focus();
            else inputs[i].focus();
        }
    }
}
