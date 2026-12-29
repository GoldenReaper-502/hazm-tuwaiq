const API_BASE_URL = (
  window.HAZM_API_BASE_URL
  || document.querySelector('meta[name="hazm-api-base"]')?.content
  || `${window.location.origin}/api/v1`
).replace(/\/$/, '');

const PAGES = {
  smartrisk: 'التنبؤ بالمخاطر',
  dashboard: 'لوحة التحكم',
  cameras: 'الكاميرات',
  detection: 'الكشف الذكي',
  chatbot: 'المساعد الذكي',
  incidents: 'الحوادث',
  risk: 'تقييم المخاطر',
  inspections: 'التفتيش',
  reports: 'التقارير',
};

const state = {
  theme: localStorage.getItem('hazm-theme') || 'light',
  language: localStorage.getItem('hazm-language') || 'ar',
  currentPage: 'dashboard',
  chatHistory: JSON.parse(localStorage.getItem('hazm-chat-history') || '[]'),
  token: localStorage.getItem('hazm-access-token') || '',
  user: JSON.parse(localStorage.getItem('hazm-user') || 'null'),
  incidents: [],
};

let healthIntervalId = null;

function escapeHtml(value) {
  return String(value ?? '').replace(/[&<>'"]/g, (character) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#039;', '"': '&quot;',
  }[character]));
}

function formatDate(value) {
  if (!value) return '—';
  const parsed = new Date(value);
  return Number.isNaN(parsed.valueOf())
    ? escapeHtml(value)
    : new Intl.DateTimeFormat(state.language === 'ar' ? 'ar-SA' : 'en-US', {
      dateStyle: 'medium', timeStyle: 'short',
    }).format(parsed);
}

function asArray(value) {
  if (Array.isArray(value)) return value;
  if (Array.isArray(value?.items)) return value.items;
  if (Array.isArray(value?.data)) return value.data;
  return [];
}

function showToast(message, tone = 'info') {
  const region = document.getElementById('toastRegion');
  if (!region) return;
  const toast = document.createElement('div');
  toast.className = `toast toast-${tone}`;
  toast.setAttribute('role', 'status');
  toast.textContent = message;
  region.append(toast);
  window.setTimeout(() => toast.remove(), 4500);
}

function setBusy(element, isBusy, label) {
  if (!element) return;
  element.disabled = isBusy;
  element.setAttribute('aria-busy', String(isBusy));
  if (label) element.dataset.originalLabel ||= element.innerHTML;
  if (isBusy && label) element.textContent = label;
  if (!isBusy && element.dataset.originalLabel) element.innerHTML = element.dataset.originalLabel;
}

function updateSystemStatus(connected, detail = '') {
  const target = document.getElementById('systemStatus');
  if (!target) return;
  target.classList.toggle('is-disconnected', !connected);
  target.innerHTML = connected
    ? '<span class="status-dot"></span><span>الخدمة متاحة</span>'
    : `<span class="status-dot"></span><span>الخدمة غير متاحة</span>${detail ? `<small class="status-error">${escapeHtml(detail)}</small>` : ''}`;
}

async function pingHealth() {
  try {
    const response = await fetch(`${API_BASE_URL}/health`, {
      headers: { Accept: 'application/json' },
      signal: AbortSignal.timeout(5000),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok || !['ok', 'healthy'].includes(data.status)) throw new Error(`HTTP ${response.status}`);
    updateSystemStatus(true);
  } catch (error) {
    updateSystemStatus(false, error.message);
  }
}

function startHealthMonitor() {
  window.clearInterval(healthIntervalId);
  pingHealth();
  healthIntervalId = window.setInterval(pingHealth, 15000);
}

function clearSession() {
  state.token = '';
  state.user = null;
  localStorage.removeItem('hazm-access-token');
  localStorage.removeItem('hazm-user');
  updateSessionButton();
}

function updateSessionButton() {
  const button = document.getElementById('sessionButton');
  if (!button) return;
  if (state.user) {
    button.textContent = `خروج · ${state.user.username || state.user.full_name || 'المستخدم'}`;
    button.onclick = () => logout();
  } else {
    button.textContent = 'تسجيل الدخول';
    button.onclick = () => openLoginModal();
  }
}

function openLoginModal() {
  const modal = document.getElementById('loginModal');
  modal?.classList.add('active');
  document.getElementById('loginUsername')?.focus();
}

function closeModal(id) {
  document.getElementById(id)?.classList.remove('active');
}

async function apiFetch(path, options = {}) {
  const isFormData = options.body instanceof FormData;
  const headers = { Accept: 'application/json', ...(options.headers || {}) };
  if (!isFormData && options.body !== undefined) headers['Content-Type'] = 'application/json';
  if (state.token) headers.Authorization = `Bearer ${state.token}`;

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
    signal: options.signal || AbortSignal.timeout(15000),
  });
  const payload = await response.json().catch(() => ({}));

  if (response.status === 401 && !options.skipLoginPrompt) {
    clearSession();
    openLoginModal();
  }
  if (!response.ok || payload.ok === false) {
    const detail = payload?.error?.message || payload?.detail?.message || payload?.detail || `HTTP ${response.status}`;
    throw new Error(typeof detail === 'string' ? detail : 'تعذر إتمام الطلب.');
  }
  return payload.data ?? payload;
}

async function hydrateSession() {
  if (!state.token) return false;
  try {
    state.user = await apiFetch('/auth/me', { skipLoginPrompt: true });
    localStorage.setItem('hazm-user', JSON.stringify(state.user));
    updateSessionButton();
    return true;
  } catch {
    clearSession();
    return false;
  }
}

async function login(event) {
  event.preventDefault();
  const username = document.getElementById('loginUsername').value.trim();
  const password = document.getElementById('loginPassword').value;
  const error = document.getElementById('loginError');
  const submit = document.querySelector('#loginForm button[type="submit"]');
  error.hidden = true;
  setBusy(submit, true, 'جارٍ التحقق…');

  try {
    const result = await apiFetch('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
      skipLoginPrompt: true,
    });
    state.token = result.access_token;
    state.user = result.user || { username };
    localStorage.setItem('hazm-access-token', state.token);
    localStorage.setItem('hazm-user', JSON.stringify(state.user));
    updateSessionButton();
    closeModal('loginModal');
    showToast('تم تسجيل الدخول بنجاح.', 'success');
    await loadPageData(state.currentPage);
  } catch (exception) {
    error.textContent = exception.message || 'تعذر تسجيل الدخول. تحقق من البيانات.';
    error.hidden = false;
  } finally {
    setBusy(submit, false);
  }
}

async function logout() {
  try {
    await apiFetch('/auth/logout', { method: 'POST', skipLoginPrompt: true });
  } catch {
    // Local logout remains correct even when the session has already expired.
  }
  clearSession();
  showToast('تم إنهاء الجلسة.', 'info');
  renderPublicDashboard();
}

function requireSession() {
  if (state.token) return true;
  openLoginModal();
  showToast('سجّل الدخول للوصول إلى بيانات السلامة.', 'info');
  return false;
}

function navigateTo(pageName) {
  document.querySelectorAll('.page').forEach((page) => page.classList.remove('active'));
  document.getElementById(`${pageName}Page`)?.classList.add('active');
  document.querySelectorAll('.nav-item').forEach((nav) => nav.classList.toggle('active', nav.dataset.page === pageName));
  state.currentPage = pageName;
  document.getElementById('pageTitle').textContent = PAGES[pageName] || PAGES.dashboard;
  document.getElementById('breadcrumbPage').textContent = PAGES[pageName] || PAGES.dashboard;
  history.replaceState(null, '', `#${pageName}`);
  loadPageData(pageName);
}

async function loadPageData(pageName) {
  if (!requireSession()) return;
  const loaders = {
    dashboard: loadDashboard,
    cameras: loadCameras,
    detection: loadDetectionHistory,
    chatbot: loadChatHistory,
    incidents: loadIncidents,
    risk: loadRisks,
    inspections: loadInspections,
    reports: loadReports,
    smartrisk: loadSmartRisk,
  };
  await (loaders[pageName] || loadDashboard)();
}

function renderPublicDashboard() {
  ['camerasCount', 'detectionsCount', 'incidentsCount', 'chatsCount'].forEach((id) => {
    const element = document.getElementById(id);
    if (element) element.textContent = '—';
  });
  const message = '<div class="empty-state"><strong>لوحة متابعة مركزية وآمنة</strong><p>سجّل الدخول لعرض مؤشرات الموقع والحوادث والكاميرات.</p><button class="btn btn-primary" type="button" data-onclick="openLoginModal()">تسجيل الدخول</button></div>';
  document.getElementById('recentIncidents').innerHTML = message;
  document.getElementById('recentDetections').innerHTML = message;
}

async function loadDashboard() {
  try {
    const data = await apiFetch('/dashboard/overview');
    const counters = data.counters || {};
    document.getElementById('camerasCount').textContent = counters.cameras_active ?? '—';
    document.getElementById('detectionsCount').textContent = asArray(data.last_detections).length;
    document.getElementById('incidentsCount').textContent = counters.incidents_open ?? '—';
    document.getElementById('chatsCount').textContent = state.chatHistory.length;
    renderActivityList('recentIncidents', asArray(data.last_incidents), 'title');
    renderActivityList('recentDetections', asArray(data.last_detections), 'event_type');
  } catch (error) {
    renderError('recentIncidents', error);
    renderError('recentDetections', error);
  }
}

function renderActivityList(targetId, rows, titleKey) {
  const target = document.getElementById(targetId);
  if (!target) return;
  target.innerHTML = rows.length
    ? rows.slice(0, 6).map((row) => `<article class="activity-row"><strong>${escapeHtml(row[titleKey] || 'حدث سلامة')}</strong><small>${formatDate(row.created_at)}</small></article>`).join('')
    : '<div class="empty-state"><strong>لا توجد سجلات حديثة</strong><p>ستظهر هنا التحديثات فور تسجيلها.</p></div>';
}

function renderError(targetId, error) {
  const target = document.getElementById(targetId);
  if (target) target.innerHTML = `<div class="error">${escapeHtml(error.message)}</div>`;
}

async function loadCameras() {
  const target = document.getElementById('camerasGrid');
  try {
    const cameras = asArray(await apiFetch('/cameras'));
    target.innerHTML = cameras.length
      ? cameras.map((camera) => `<article class="camera-card"><div class="camera-card-top"><span class="camera-status ${escapeHtml(camera.status || 'unknown')}"></span><span>${escapeHtml(camera.status || 'unknown')}</span></div><h4>${escapeHtml(camera.name)}</h4><p>${escapeHtml(camera.site || '—')} · ${escapeHtml(camera.location || '—')}</p><button class="btn btn-secondary" type="button" data-onclick="checkCameraHealth(${Number(camera.id)})">فحص الحالة</button></article>`).join('')
      : '<div class="empty-state"><strong>لا توجد كاميرات مسجلة</strong><p>أضف أول كاميرا لبدء المراقبة.</p></div>';
  } catch (error) {
    renderError('camerasGrid', error);
  }
}

async function checkCameraHealth(id) {
  try {
    const health = await apiFetch(`/cameras/${id}/health`);
    showToast(`حالة الكاميرا: ${health.status || 'غير معروفة'}`, health.status === 'healthy' ? 'success' : 'info');
  } catch (error) {
    showToast(error.message, 'error');
  }
}

function showAddCameraModal() {
  document.getElementById('cameraName').value = '';
  document.getElementById('cameraUrl').value = '';
  document.getElementById('addCameraModal')?.classList.add('active');
  document.getElementById('cameraName')?.focus();
}

async function addCamera() {
  const name = document.getElementById('cameraName').value.trim();
  const streamUrl = document.getElementById('cameraUrl').value.trim();
  if (!name || !streamUrl) {
    showToast('أدخل اسم الكاميرا ورابط البث.', 'error');
    return;
  }
  try {
    await apiFetch('/cameras', { method: 'POST', body: JSON.stringify({ name, site: 'غير محدد', location: 'غير محدد', stream_url: streamUrl }) });
    closeModal('addCameraModal');
    showToast('تمت إضافة الكاميرا.', 'success');
    loadCameras();
  } catch (error) {
    showToast(error.message, 'error');
  }
}

function setupDetectionUpload() {
  const input = document.getElementById('detectionFile');
  const area = document.getElementById('uploadArea');
  const acceptFile = (file) => {
    if (!file?.type.startsWith('image/')) {
      showToast('اختر ملف صورة صالحاً.', 'error');
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      showToast('حجم الصورة يجب ألا يتجاوز 10MB.', 'error');
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      document.getElementById('previewImage').src = reader.result;
      document.getElementById('detectionPreview').style.display = 'block';
      document.getElementById('detectBtn').style.display = 'inline-flex';
    };
    reader.readAsDataURL(file);
  };
  input?.addEventListener('change', () => acceptFile(input.files?.[0]));
  area?.addEventListener('dragover', (event) => { event.preventDefault(); area.classList.add('is-dragover'); });
  area?.addEventListener('dragleave', () => area.classList.remove('is-dragover'));
  area?.addEventListener('drop', (event) => {
    event.preventDefault();
    area.classList.remove('is-dragover');
    const file = event.dataTransfer.files?.[0];
    if (file) {
      const transfer = new DataTransfer();
      transfer.items.add(file);
      input.files = transfer.files;
      acceptFile(file);
    }
  });
}

async function detectObjects() {
  const file = document.getElementById('detectionFile').files?.[0];
  const button = document.getElementById('detectBtn');
  if (!file) return;
  setBusy(button, true, 'جارٍ التحليل…');
  try {
    const body = new FormData();
    body.append('image', file);
    const result = await apiFetch('/vision/detect/image', { method: 'POST', body });
    const objects = asArray(result.objects || result.detections);
    document.getElementById('detectionResults').innerHTML = `<section class="result-summary"><strong>اكتمل التحليل</strong><span>${objects.length} كائن/ملاحظة مكتشفة</span></section>${objects.length ? `<div class="detection-list">${objects.map((object) => `<div class="detection-chip"><strong>${escapeHtml(object.class || object.label || 'كائن')}</strong><span>${Math.round(Number(object.confidence || 0) * 100)}%</span></div>`).join('')}</div>` : '<div class="empty-state"><strong>لم تُسجل كائنات مطابقة</strong><p>راجع جودة الصورة أو إعدادات النموذج.</p></div>'}`;
    showToast('اكتمل تحليل الصورة.', 'success');
    loadDetectionHistory();
  } catch (error) {
    renderError('detectionResults', error);
  } finally {
    setBusy(button, false);
  }
}

async function loadDetectionHistory() {
  try {
    const rows = asArray(await apiFetch('/vision/events'));
    document.getElementById('detectionHistory').innerHTML = rows.length
      ? rows.slice(0, 20).map((row) => `<article class="activity-row"><strong>${escapeHtml(row.event_type || row.type || 'حدث كشف')}</strong><small>${formatDate(row.created_at)}</small></article>`).join('')
      : '<div class="empty-state"><strong>لا يوجد سجل كشف</strong><p>سيظهر السجل بعد أول تحليل ناجح.</p></div>';
  } catch (error) {
    renderError('detectionHistory', error);
  }
}

function loadChatHistory() {
  const target = document.getElementById('chatMessages');
  if (!target) return;
  const welcome = '<div class="chat-welcome"><p class="eyebrow">مساعد السلامة</p><h4>كيف يمكنني مساعدتك اليوم؟</h4><p>اسأل عن إجراءات السلامة أو الإبلاغ أو متطلبات الموقع.</p><div class="quick-questions"><button class="quick-btn" data-onclick="sendQuickQuestion(\'ما هي إجراءات السلامة الأساسية؟\')">إجراءات السلامة</button><button class="quick-btn" data-onclick="sendQuickQuestion(\'كيف أبلغ عن حادثة؟\')">الإبلاغ عن حادثة</button><button class="quick-btn" data-onclick="sendQuickQuestion(\'ما هي معايير ISO 45001؟\')">معايير ISO 45001</button></div></div>';
  target.innerHTML = welcome + state.chatHistory.map((message) => `<div class="chat-bubble ${message.role === 'user' ? 'user-bubble' : 'assistant-bubble'}">${escapeHtml(message.text)}</div>`).join('');
  target.scrollTop = target.scrollHeight;
}

function sendQuickQuestion(question) {
  document.getElementById('chatInput').value = question;
  sendChat();
}

function clearChat() {
  state.chatHistory = [];
  localStorage.setItem('hazm-chat-history', '[]');
  loadChatHistory();
}

async function sendChat() {
  if (!requireSession()) return;
  const input = document.getElementById('chatInput');
  const message = input.value.trim();
  if (!message) return;
  state.chatHistory.push({ role: 'user', text: message });
  input.value = '';
  loadChatHistory();
  try {
    const result = await apiFetch('/assistant/chat', { method: 'POST', body: JSON.stringify({ message }) });
    state.chatHistory.push({ role: 'assistant', text: result.reply || result.answer || 'لم أتمكن من صياغة رد الآن.' });
  } catch (error) {
    state.chatHistory.push({ role: 'assistant', text: `تعذر إرسال السؤال: ${error.message}` });
  }
  localStorage.setItem('hazm-chat-history', JSON.stringify(state.chatHistory.slice(-50)));
  loadChatHistory();
}

async function loadIncidents() {
  try {
    state.incidents = asArray(await apiFetch('/incidents'));
    filterIncidents();
  } catch (error) {
    renderError('incidentsList', error);
  }
}

function filterIncidents() {
  const severity = document.getElementById('severityFilter').value;
  const rows = severity ? state.incidents.filter((row) => String(row.severity).toLowerCase() === severity) : state.incidents;
  document.getElementById('incidentsList').innerHTML = rows.length
    ? rows.map((incident) => `<article class="incident-card"><div><span class="severity severity-${escapeHtml(String(incident.severity || 'medium').toLowerCase())}">${escapeHtml(incident.severity || 'medium')}</span><h4>${escapeHtml(incident.title)}</h4><p>${escapeHtml(incident.description || 'لا يوجد وصف')}</p></div><small>${escapeHtml(incident.status || 'open')} · ${formatDate(incident.created_at)}</small></article>`).join('')
    : '<div class="empty-state"><strong>لا توجد حوادث مطابقة</strong><p>تظهر الحوادث التي تم الإبلاغ عنها في هذه المساحة.</p></div>';
}

function showAddIncidentModal() {
  document.getElementById('incidentTitle').value = '';
  document.getElementById('incidentDescription').value = '';
  document.getElementById('addIncidentModal')?.classList.add('active');
  document.getElementById('incidentTitle')?.focus();
}

async function submitIncident() {
  const title = document.getElementById('incidentTitle').value.trim();
  const description = document.getElementById('incidentDescription').value.trim();
  const severity = document.getElementById('incidentSeverity').value;
  if (!title || !description) {
    showToast('العنوان والوصف مطلوبان.', 'error');
    return;
  }
  try {
    await apiFetch('/incidents', { method: 'POST', body: JSON.stringify({ title, description, site: 'غير محدد', department: 'غير محدد', severity, likelihood: 3, status: 'open' }) });
    closeModal('addIncidentModal');
    showToast('تم تسجيل الحادثة.', 'success');
    loadIncidents();
  } catch (error) {
    showToast(error.message, 'error');
  }
}

async function loadRisks() {
  try {
    const rows = asArray(await apiFetch('/risks'));
    document.getElementById('riskList').innerHTML = rows.length
      ? rows.map((risk) => `<article class="incident-card"><div><h4>${escapeHtml(risk.hazard || 'خطر')}</h4><p>${escapeHtml(risk.controls || 'لا توجد ضوابط مسجلة')}</p></div><small>المتبقي: ${escapeHtml(risk.residual_risk ?? '—')}</small></article>`).join('')
      : '<div class="empty-state"><strong>لا توجد تقييمات مخاطر</strong><p>أضف تقييماً لتظهر الأولويات هنا.</p></div>';
  } catch (error) {
    renderError('riskList', error);
  }
}

async function showAddRiskModal() {
  const hazard = window.prompt('اكتب وصف الخطر:');
  if (!hazard) return;
  try {
    await apiFetch('/risks', { method: 'POST', body: JSON.stringify({ hazard, site: 'غير محدد', department: 'غير محدد', controls: 'قيد المراجعة', severity: 3, likelihood: 3 }) });
    showToast('تمت إضافة تقييم المخاطر.', 'success');
    loadRisks();
  } catch (error) { showToast(error.message, 'error'); }
}

async function loadInspections() {
  try {
    const rows = asArray(await apiFetch('/inspections'));
    document.getElementById('inspectionsList').innerHTML = rows.length
      ? rows.map((inspection) => `<article class="incident-card"><div><h4>${escapeHtml(inspection.site || 'موقع غير محدد')}</h4><p>${escapeHtml(inspection.department || '—')}</p></div><small>${escapeHtml(inspection.status || 'scheduled')} · ${formatDate(inspection.scheduled_date)}</small></article>`).join('')
      : '<div class="empty-state"><strong>لا توجد تفتيشات مجدولة</strong><p>جدول أول تفتيش لبدء المتابعة.</p></div>';
  } catch (error) { renderError('inspectionsList', error); }
}

async function showAddInspectionModal() {
  try {
    await apiFetch('/inspections', { method: 'POST', body: JSON.stringify({ site: 'غير محدد', department: 'السلامة', template_id: 1, scheduled_date: new Date().toISOString().slice(0, 10) }) });
    showToast('تمت جدولة التفتيش.', 'success');
    loadInspections();
  } catch (error) { showToast(error.message, 'error'); }
}

async function loadReports() {
  try {
    const report = await apiFetch('/reports/weekly');
    document.getElementById('reportsList').innerHTML = `<article class="report-card"><span>أحدث تقرير أسبوعي</span><h4>${escapeHtml(report.title || 'ملخص السلامة الأسبوعي')}</h4><p>حالة التقرير: ${escapeHtml(report.status || 'متاح')}</p><button class="btn btn-secondary" type="button" data-onclick="generateReport()">تصدير التقرير</button></article>`;
  } catch (error) { renderError('reportsList', error); }
}

async function generateReport() {
  try {
    const result = await apiFetch('/reports/export?type=weekly');
    showToast(`تم تجهيز التقرير${result.filename ? `: ${result.filename}` : ''}`, 'success');
  } catch (error) { showToast(error.message, 'error'); }
}

function exportReports() { return generateReport(); }

function toggleTheme() {
  state.theme = state.theme === 'light' ? 'dark' : 'light';
  document.body.classList.toggle('dark-theme', state.theme === 'dark');
  localStorage.setItem('hazm-theme', state.theme);
  document.getElementById('themeIcon').textContent = state.theme === 'dark' ? '☀️' : '🌙';
}

function toggleLanguage() {
  state.language = state.language === 'ar' ? 'en' : 'ar';
  document.documentElement.lang = state.language;
  document.documentElement.dir = state.language === 'ar' ? 'rtl' : 'ltr';
  document.getElementById('langText').textContent = state.language === 'ar' ? 'EN' : 'عر';
  localStorage.setItem('hazm-language', state.language);
  showToast(state.language === 'ar' ? 'تم تفعيل العربية.' : 'English mode is active.', 'info');
}

document.addEventListener('DOMContentLoaded', async () => {
  document.body.classList.toggle('dark-theme', state.theme === 'dark');
  document.getElementById('themeIcon').textContent = state.theme === 'dark' ? '☀️' : '🌙';
  document.documentElement.lang = state.language;
  document.documentElement.dir = state.language === 'ar' ? 'rtl' : 'ltr';
  document.getElementById('langText').textContent = state.language === 'ar' ? 'EN' : 'عر';

  document.querySelectorAll('.nav-item').forEach((nav) => nav.addEventListener('click', (event) => {
    event.preventDefault();
    navigateTo(nav.dataset.page);
  }));
  document.getElementById('sidebarToggle')?.addEventListener('click', () => document.getElementById('sidebar')?.classList.toggle('collapsed'));
  document.getElementById('themeToggle')?.addEventListener('click', toggleTheme);
  document.getElementById('langToggle')?.addEventListener('click', toggleLanguage);
  document.getElementById('loginForm')?.addEventListener('submit', login);
  document.getElementById('chatInput')?.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); sendChat(); }
  });
  document.querySelectorAll('.modal').forEach((modal) => modal.addEventListener('click', (event) => {
    if (event.target === modal) modal.classList.remove('active');
  }));

  setupDetectionUpload();
  updateSessionButton();
  startHealthMonitor();
  const initialPage = location.hash.slice(1);
  if (PAGES[initialPage]) navigateTo(initialPage);
  else if (await hydrateSession()) loadDashboard();
  else renderPublicDashboard();
});
