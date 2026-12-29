const SR_LEVELS = { critical: 'حرج', high: 'مرتفع', medium: 'متوسط', low: 'منخفض' };

function srTable(headers, rows) {
  if (!rows.length) return '<p>لا توجد بيانات بعد.</p>';
  return `<table class="sr-table"><thead><tr>${headers.map((h) => `<th>${h}</th>`).join('')}</tr></thead><tbody>${rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
}

async function loadSmartRisk() {
  try {
    const data = await apiFetch('/smart-risk/overview');
    const auc = data.model.auc;
    document.getElementById('srNote').textContent = (data.simulated ? 'تنبيه: توجد بيانات محاكاة، لا تعتمد على النتائج في قرار سلامة. ' : '')
      + (auc == null ? '' : `دقة التمييز (AUC): ${auc.toFixed(2)}`);
    document.getElementById('srRisks').innerHTML = srTable(
      ['الموقع', 'الدرجة', 'المستوى', 'نوع الخطر', 'التأثير من 5', 'احتمال حادث خلال 7 أيام'],
      data.locations.map((l) => [escapeHtml(l.location), l.score, SR_LEVELS[l.level], escapeHtml(l.hazard), l.impact,
        l.probability == null ? 'غير متاح' : `${Math.round(l.probability * 100)}%`]),
    );
    document.getElementById('srActions').innerHTML = srTable(
      ['الموقع', 'الإجراء', 'الحالة', ''],
      data.actions.map((a) => [escapeHtml(a.location), escapeHtml(a.action), escapeHtml(a.status),
        `<button class="btn-link" type="button" data-onclick="srDone(${Number(a.id)})">تم الإنجاز</button>`]),
    );
  } catch (error) {
    renderError('srRisks', error);
  }
}

async function srDone(id) {
  try {
    await apiFetch(`/smart-risk/actions/${id}`, { method: 'PATCH', body: JSON.stringify({ status: 'منجز' }) });
    await loadSmartRisk();
  } catch (error) { showToast(error.message, 'error'); }
}

document.getElementById('srDemo').addEventListener('click', async () => {
  try {
    await apiFetch('/smart-risk/demo', { method: 'POST' });
    await loadSmartRisk();
  } catch (error) { showToast(error.message, 'error'); }
});

document.getElementById('srFile').addEventListener('change', async (event) => {
  const [file] = event.target.files;
  if (!file) return;
  const form = new FormData();
  form.append('file', file);
  try {
    const result = await apiFetch('/smart-risk/import', { method: 'POST', body: form });
    showToast(`تم استيراد ${result.saved} قراءة`);
    await loadSmartRisk();
  } catch (error) { showToast(error.message, 'error'); }
  event.target.value = '';
});
