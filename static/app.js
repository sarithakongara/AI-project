const form = document.querySelector('#ask-form');
const input = document.querySelector('#question');
const thread = document.querySelector('#thread');
const intro = document.querySelector('#intro');
const documentList = document.querySelector('#document-list');
const fileInput = document.querySelector('#document-file');
const uploadStatus = document.querySelector('#upload-status');
const checklistResult = document.querySelector('#checklist-result');
const escapeHtml = (value) => String(value).replace(/[&<>'"]/g, (char) => ({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[char]));

function addMessage(question, data) {
  intro.classList.add('compact');
  const card = document.createElement('article');
  card.className = 'result';
  const providers = (data.providers || []).map((provider) => `<div class="provider"><strong>${escapeHtml(provider.name)}</strong><span>NPI ${escapeHtml(provider.npi)} · ${escapeHtml(provider.specialty)} · ${escapeHtml(provider.location)}</span><a href="${encodeURI(provider.source)}" target="_blank" rel="noopener noreferrer">CMS source</a></div>`).join('');
  data.message = `${data.clarification || data.message}${providers}`;
  card.innerHTML = `<div class="question">${question.replace(/[<>]/g, '')}</div><div class="trace"><div class="trace-head"><span>TRACE</span><button aria-label="Toggle activity">⌃</button></div><div class="steps">${data.activity.map((step, i) => `<div><b>${String(i + 1).padStart(2, '0')}</b>${step}</div>`).join('')}</div><p class="answer">${data.message}</p><small>Generated ${data.timestamp}${data.source ? ` · <a href="${data.source}" target="_blank" rel="noreferrer">View CMS source</a>` : ''}</small></div>`;
  thread.append(card);
  card.querySelector('button').onclick = (event) => { const steps = card.querySelector('.steps'); const open = !steps.hidden; steps.hidden = open; event.target.textContent = open ? '⌄' : '⌃'; };
  card.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

form.addEventListener('submit', async (event) => {
  event.preventDefault(); const question = input.value.trim(); if (!question) return;
  const response = await fetch('/api/ask', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({message: question}) });
  const data = await response.json(); if (response.ok) { addMessage(question, data); input.value = ''; }
});
async function refreshDocuments() {
  if (!documentList) return;
  try { const response = await fetch('/api/documents'); const data = await response.json(); documentList.innerHTML = data.documents?.length ? data.documents.map((doc) => `<div class="document-row"><span>${escapeHtml(doc.filename)}</span><small>${escapeHtml(doc.status)}</small><button data-delete="${doc.id}">Delete</button></div>`).join('') : '<span>No documents uploaded yet.</span>'; documentList.querySelectorAll('[data-delete]').forEach((button) => button.onclick = async () => { await fetch(`/api/documents/${button.dataset.delete}`, {method:'DELETE'}); refreshDocuments(); }); } catch { documentList.textContent = 'Document storage is unavailable.'; }
}
fileInput?.addEventListener('change', async () => {
  const file = fileInput.files[0]; if (!file) return;
  if (uploadStatus) uploadStatus.innerHTML = `<span class="upload-chip">📄 ${escapeHtml(file.name)} <em>Uploading…</em></span>`;
  const formData = new FormData(); formData.append('file', file);
  try {
    const response = await fetch('/api/documents', {method:'POST', body: formData}); const data = await response.json();
    if (uploadStatus) uploadStatus.innerHTML = response.ok ? `<span class="upload-chip success">✓ ${escapeHtml(data.filename)} uploaded · ${data.chunks} chunks indexed</span>` : `<span class="upload-chip error">${escapeHtml(data.error || 'Upload failed.')}</span>`;
  } catch { if (uploadStatus) uploadStatus.innerHTML = '<span class="upload-chip error">Upload failed. Make sure PostgreSQL is running with Docker Compose.</span>'; }
  refreshDocuments(); fileInput.value = '';
});
refreshDocuments();
document.querySelector('#check-referral')?.addEventListener('click', async () => {
  checklistResult.textContent = 'Checking required fields…';
  const response = await fetch('/api/referrals/check', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({service_type: 'Cardiology', urgency: 'Routine'})});
  const data = await response.json();
  checklistResult.innerHTML = `<strong>${escapeHtml(data.status)}</strong><p>${data.missing.length ? `Missing: ${escapeHtml(data.missing.join(', '))}` : 'All demo fields are present.'}</p><small>${escapeHtml(data.disclaimer)}</small>`;
});
document.querySelectorAll('[data-prompt]').forEach((button) => button.addEventListener('click', () => { input.value = button.dataset.prompt; input.focus(); }));
document.querySelector('#new-chat').addEventListener('click', () => { intro.classList.remove('compact'); thread.innerHTML = '<article class="welcome-card"><span class="card-number">01</span><b>Start with an operational question</b><p>The assistant explains what it checked, so the next step is easy to trust.</p></article>'; input.value = ''; });
