const form = document.querySelector('#ask-form');
const input = document.querySelector('#question');
const thread = document.querySelector('#thread');
const intro = document.querySelector('#intro');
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
document.querySelectorAll('[data-prompt]').forEach((button) => button.addEventListener('click', () => { input.value = button.dataset.prompt; input.focus(); }));
document.querySelector('#new-chat').addEventListener('click', () => { intro.classList.remove('compact'); thread.innerHTML = '<article class="welcome-card"><span class="card-number">01</span><b>Start with an operational question</b><p>The assistant explains what it checked, so the next step is easy to trust.</p></article>'; input.value = ''; });
