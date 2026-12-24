const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];

/* ---------- upload ---------- */
const form = $('#upload-form');
if (form) {
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const status = $('#status');
    const go = $('#go');
    const data = new FormData(form);
    if (!data.get('file')?.name) data.delete('file');
    if (!data.get('text')?.trim()) data.delete('text');
    if (!data.get('file') && !data.get('text')) {
      status.hidden = false; status.className = 'status err';
      status.textContent = 'PDF ಅಥವಾ ಪಠ್ಯ ಬೇಕು · upload a PDF or paste text';
      return;
    }
    go.disabled = true;
    status.hidden = false; status.className = 'status';
    status.textContent = 'Document AI ಓದುತ್ತಿದೆ… 105B ಪಾಠ ಬರೆಯುತ್ತಿದೆ… Bulbul ಧ್ವನಿ ಮಾಡುತ್ತಿದೆ…';
    try {
      const res = await fetch('/api/lessons', { method: 'POST', body: data });
      const body = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(body.detail || `HTTP ${res.status}`);
      location.href = body.redirect;
    } catch (err) {
      status.className = 'status err';
      status.textContent = 'ವಿಫಲವಾಯಿತು · ' + err.message;
      go.disabled = false;
    }
  });
}

/* ---------- lesson: play question, record answer ---------- */
const list = $('#questions');
if (list) {
  const lessonId = list.dataset.lesson;
  const qaudio = $('#qaudio');
  let recorder = null, chunks = [], activeIndex = null;

  $$('[data-play]').forEach(btn => btn.addEventListener('click', async () => {
    const i = btn.dataset.play;
    qaudio.src = `/api/lessons/${lessonId}/question-audio/${i}`;
    try { await qaudio.play(); } catch (_) { /* user gesture needed */ }
  }));

  const setScore = (p) => {
    const el = $('#score');
    if (el && p) el.textContent = `ಅಂಕ ${p.score}/${p.max_score}`;
  };

  const render = (i, data) => {
    const box = $(`[data-result="${i}"]`);
    const a = data.attempt || {};
    const verdict = a.verdict || 'incorrect';
    const label = { correct: 'ಸರಿ · correct', partial: 'ಭಾಗಶಃ · partial', incorrect: 'ತಪ್ಪು · incorrect' }[verdict] || verdict;
    box.hidden = false;
    box.innerHTML = `
      <div><span class="verdict v-${verdict}">${label}</span></div>
      <p class="said">ನೀವು ಹೇಳಿದ್ದು: ${escapeHtml(a.transcript || '—')}</p>
      <p>${escapeHtml(a.feedback || '')}</p>
      ${data.feedback_audio ? `<audio controls preload="none" src="${data.feedback_audio}"></audio>` : ''}
      <p class="said">ಉತ್ತರ: ${escapeHtml(a.model_answer || '')}</p>`;
    setScore(data.progress);
  };

  $$('[data-rec]').forEach(btn => btn.addEventListener('click', async () => {
    const i = Number(btn.dataset.rec);
    if (recorder && recorder.state === 'recording' && activeIndex === i) {
      recorder.stop();
      return;
    }
    if (recorder && recorder.state === 'recording') return;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      chunks = [];
      recorder = new MediaRecorder(stream, { mimeType: MediaRecorder.isTypeSupported('audio/webm') ? 'audio/webm' : '' });
      activeIndex = i;
      recorder.ondataavailable = (e) => { if (e.data.size) chunks.push(e.data); };
      recorder.onstop = async () => {
        stream.getTracks().forEach(t => t.stop());
        btn.classList.remove('on');
        btn.textContent = '● ಉತ್ತರಿಸಿ';
        btn.disabled = true;
        const box = $(`[data-result="${i}"]`);
        box.hidden = false;
        box.innerHTML = '<p class="said">Saaras ಕೇಳುತ್ತಿದೆ… 105B ಮೌಲ್ಯಮಾಪನ ಮಾಡುತ್ತಿದೆ…</p>';
        const blob = new Blob(chunks, { type: 'audio/webm' });
        const fd = new FormData();
        fd.append('index', i);
        fd.append('audio', blob, 'answer.webm');
        try {
          const res = await fetch(`/api/lessons/${lessonId}/attempts`, { method: 'POST', body: fd });
          const body = await res.json().catch(() => ({}));
          if (!res.ok) throw new Error(body.detail || `HTTP ${res.status}`);
          render(i, body);
        } catch (err) {
          box.innerHTML = `<p class="said">ವಿಫಲವಾಯಿತು · ${escapeHtml(err.message)}</p>`;
        }
        btn.disabled = false;
      };
      recorder.start();
      btn.classList.add('on');
      btn.textContent = '■ ನಿಲ್ಲಿಸಿ';
      // Saaras transcribes at most 30 seconds per call, so stop by itself just before that.
      clearTimeout(recorder._maxTimer);
      recorder._maxTimer = setTimeout(() => {
        if (recorder && recorder.state === 'recording') recorder.stop();
      }, 28000);
    } catch (err) {
      const box = $(`[data-result="${i}"]`);
      box.hidden = false;
      box.innerHTML = `<p class="said">ಮೈಕ್ ಸಿಗಲಿಲ್ಲ · microphone unavailable (${escapeHtml(err.message)})</p>`;
    }
  }));

  function escapeHtml(s) {
    return String(s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  }
}

/* ---------- custom audio players ---------- */
$$('.player').forEach((el) => {
  const audio = new Audio(el.dataset.src);
  audio.preload = 'metadata';
  const pp = $('.pp', el), time = $('.time', el), bar = $('.bar', el), fill = $('.fill', el);
  const fmt = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;
  pp.addEventListener('click', () => {
    if (audio.paused) { $$('.player').forEach(p => p._a && p._a.pause()); audio.play(); }
    else audio.pause();
  });
  audio.addEventListener('play', () => { pp.textContent = '❚❚'; });
  audio.addEventListener('pause', () => { pp.textContent = '▶'; });
  audio.addEventListener('ended', () => { pp.textContent = '▶'; fill.style.width = '0%'; });
  audio.addEventListener('timeupdate', () => {
    if (audio.duration) fill.style.width = `${(audio.currentTime / audio.duration) * 100}%`;
    time.textContent = fmt(audio.currentTime);
  });
  bar.addEventListener('click', (e) => {
    if (!audio.duration) return;
    const r = bar.getBoundingClientRect();
    audio.currentTime = ((e.clientX - r.left) / r.width) * audio.duration;
  });
  el._a = audio;
});

/* ---------- file name echo ---------- */
const fileInput = $('#file');
if (fileInput) {
  fileInput.addEventListener('change', () => {
    const name = fileInput.files?.[0]?.name;
    $('#fname').textContent = name || 'PDF · TXT · MD';
    $('#drop').classList.toggle('hot', !!name);
  });
}
