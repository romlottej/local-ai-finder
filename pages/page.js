const token = new URLSearchParams(location.search).get('t'), $ = s => document.querySelector(s), esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
let S = null, now = 'speech', shown = '', said = '', sound = 0, asked = '';
async function api(path, body, raw) {
  const r = await fetch('/api/' + path, { method: body === undefined ? 'GET' : 'POST', headers: { 'x-token': token, ...(raw ? {} : { 'Content-Type': 'application/json' }) }, body: body === undefined ? undefined : raw ? body : JSON.stringify(body) });
  const d = await r.json().catch(() => ({})); if (!r.ok) throw Error(typeof d.detail === 'string' ? d.detail : 'That did not work.'); return d;
}
const gb = n => (n < 1 ? Math.round(n * 1000) + ' MB' : n + ' GB'), say = t => { $('#live').textContent = t; };

function bag(color, x, y, w, h, label = '') {   // a hand luggage case, seen from the front
  const hw = w * .3, r = Math.min(12, h / 4); let ribs = ''; for (let i = 1; i < 5; i++) ribs += `<path d="M${x + w * i / 5} ${y + 5}V${y + h - 5}" stroke="#12292c" stroke-opacity=".22" stroke-width="3"/>`;
  return `<path d="M${x + w / 2 - hw / 2} ${y}v-13h${hw}v13" fill="none" stroke="var(--steel-dark)" stroke-width="6"/><rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="var(--${color})"/>${ribs}` + (label ? `<rect x="${x + w / 2 - 46}" y="${y + h / 2 - 16}" width="92" height="32" rx="4" fill="#f6f8f5"/><text class="on" x="${x + w / 2}" y="${y + h / 2 + 8.5}" text-anchor="middle">${label}</text>` : '');
}
function sizer(t) {   // frame and bag on one scale: the inside of the frame is all the memory there is
  const no = t.short, cap = no ? no.have : t.on_card ? S.pc.card_memory : S.pc.memory, need = no ? no.want : t.model.need, H = 300, top = 90, floor = top + H, h = Math.max(36, Math.min(no ? 1.13 : 1, need / cap) * H);
  const what = no ? no.of : t.on_card ? 'on your graphics card' : 'of memory in your PC';
  return `<svg class="sizer" viewBox="0 0 330 450" role="img" aria-label="${esc(`${cap} GB ${what}. ${t.model ? t.model.title + ' needs' : 'The smallest model needs'} ${need} GB.`)}">
<text x="165" y="24" text-anchor="middle">${cap} GB ${what}</text><rect x="42" y="${top - 46}" width="246" height="${H + 46}" fill="#0f3539"/>
<g class="bag">${bag(t.id, 64, floor - h, 202, h, gb(need))}</g>
<path d="M36 ${top - 50}V442M294 ${top - 50}V442" stroke="var(--steel)" stroke-width="12"/><path d="M30 ${floor + 6}H300" stroke="var(--steel)" stroke-width="12"/><path d="M36 ${top}H294" stroke="var(--steel)" stroke-width="5"/><path d="M20 442H52M278 442H310" stroke="var(--steel-dark)" stroke-width="8"/></svg>`;
}
const status = t => t.missing ? 'Does not fit' : t.ready ? t.result ? 'Ready' : 'Here, not tested' : gb(t.model.size) + ' to download';
function belt() {
  $('#belt').innerHTML = S.tasks.map(t => `<button data-task="${t.id}" ${t.id === now ? 'aria-current="true"' : ''}><svg viewBox="0 0 60 72" aria-hidden="true">${bag(t.id, 3, 18, 54, 54)}</svg><b>${t.title}</b><small>${status(t)}</small></button>`).join('');
}
const OWN = {
  speech: ['Try it with your own recording', 'A sound file or a video', 'audio/*,video/*', 'Write it down'], picture: ['Try it with your own picture', 'A PNG or JPG picture', 'image/png,image/jpeg', 'Describe it'],
  chat: ['Ask it something', 'Your question', '', 'Ask'], voice: ['Let it read your text', 'Your text, in English', '', 'Read it aloud']
};
function result(t, r, id) {
  const pic = t.id === 'picture' && id === 'test' ? '<img class="test" src="test.jpg" width="720" height="480" alt="The test picture: a drawn man with a hammer, a shelf hangs behind him">' : '';
  return `<p class="speed">${esc(r.speed)}</p>${r.note ? `<p>${esc(r.note)}</p>` : ''}${pic}${r.sound ? (id === t.last ? `<audio controls src="/api/sound?t=${token}&n=${sound}"></audio>` : '') : ''}<blockquote>${esc(r.text)}</blockquote>`;
}
function answer(t) {
  const m = t.model, o = OWN[t.id], busy = !!S.job, mine = S.job && S.job.task === t.id; t.last = t.own ? 'own' : 'test';
  if (!m) return sizer(t) + `<div class="tag"><h2 id="fits">Nothing fits for this task</h2><p>${esc(t.missing)}</p></div>`;
  let s = `<h2 id="fits">${esc(m.title)} fits</h2><p>${esc(t.why)}</p><dl><div><dt>Download</dt><dd>${t.ready ? 'Done' : gb(m.size)}</dd></div><div><dt>While it works</dt><dd>${gb(m.need)} of memory</dd></div><div><dt>Made by</dt><dd>${esc(m.by)}</dd></div><div><dt>Licence</dt><dd>${esc(m.licence)}, also for work</dd></div></dl>`;
  if (mine) s += `<div><p id="step"></p><progress id="bar" max="1" aria-label="Progress"></progress></div><div class="row"><button class="btn" data-do="stop">Stop</button></div>`;
  else if (!t.engine) s += t.needs_ollama ? `<p>This model runs in Ollama, a free program. Install it and start it. This page notices it by itself.</p><div class="row"><a class="btn main" href="https://ollama.com/download" target="_blank" rel="noopener">Get Ollama</a></div>` : `<p class="error">This part does not run on a Mac with an Intel processor.</p>`;
  else if (!t.ready) s += `<div class="row"><button class="btn main" data-do="get" ${busy ? 'disabled' : ''}>Download and test it</button></div>`;
  else if (!t.result) s += `<p>The model is on your PC already${t.id === 'picture' || t.id === 'chat' ? '. The same one chats and describes pictures' : ''}.</p><div class="row"><button class="btn main" data-do="test" ${busy ? 'disabled' : ''}>Test it</button></div>`;
  if (t.error) s += `<p class="error" role="alert">${esc(t.error)}</p>`;
  if (t.ready && t.result && !mine) {
    s += t.own ? result(t, t.own, 'own') : result(t, t.result, 'test');
    s += `<div class="own"><h3>${o[0]}</h3><label for="mine">${o[1]}</label>` + (o[2] ? `<input type="file" id="mine" accept="${o[2]}">` : `<textarea id="mine"></textarea>`) + `<div class="row">` + (t.id === 'voice' ? `<label for="who">Voice</label><select id="who"><option value="af_heart">Heart, American</option><option value="am_michael">Michael, American</option><option value="bf_emma">Emma, British</option><option value="bm_george">George, British</option></select>` : '') + `<button class="btn main" data-do="own" ${busy ? 'disabled' : ''}>${o[3]}</button><button class="btn" data-do="test" ${busy ? 'disabled' : ''}>Test again</button></div></div>`;
  }
  if (t.needs_ollama && t.ready) s += `<p class="small">To use it every day, open Ollama and choose ${esc(m.name)}.</p>`;
  if (!mine && ((t.light && t.result) || t.lighter)) s += `<div class="row">` + (t.light ? `<button class="btn" data-do="lighter" ${busy ? 'disabled' : ''}>Too slow? Take ${esc(t.light.title)}${t.light.ready ? '' : ', ' + gb(t.light.size)}</button>` : '') + (t.lighter ? `<button class="btn" data-do="best" ${busy ? 'disabled' : ''}>Back to the best one</button>` : '') + '</div>';
  if (t.up) s += `<p class="small">${esc(t.up)}</p>`;
  return sizer(t) + `<div class="tag">${s}</div>`;
}
function draw() {
  const p = S.pc, t = S.tasks.find(t => t.id === now), key = JSON.stringify([now, S.tasks.map(t => ({ ...t, last: 0 })), S.job && S.job.task]);
  $('#pc').textContent = `Your PC has ${p.memory} GB of memory, ${p.card ? `${p.card} with ${p.card_memory} GB` : 'no graphics card that helps here'}, and ${p.disk} GB free on the disk.`;
  if (key !== shown) {
    const old = $('#mine') && $('#mine').tagName === 'TEXTAREA' ? $('#mine').value : '', who = $('#who') && $('#who').value, focus = document.activeElement, at = focus && focus.dataset ? focus.dataset : {}, same = shown && JSON.parse(shown)[0] === now, still = same && $('.bag');
    if (same && S.job === null) sound++; shown = key; belt(); $('#answer').innerHTML = answer(t).replace(/(\d) (GB|MB)/g, '$1\u00a0$2'); if (still) $('.sizer .bag').style.animation = 'none';
    if (same && old && $('#mine')) $('#mine').value = old; if (same && who && $('#who')) $('#who').value = who;
    const back = at.task ? $(`[data-task="${at.task}"]`) : at.do ? $(`[data-do="${at.do}"]`) || $('[data-do]') : focus && focus.id === 'mine' ? $('#mine') : null; if (back) back.focus({ preventScroll: true });
  }
  if (S.job && S.job.task === now) { $('#step').textContent = S.job.text + (S.job.part ? `, ${Math.floor(S.job.part * 100)} %` : ''); if (S.job.part) $('#bar').value = S.job.part; else $('#bar').removeAttribute('value'); }
  const word = S.job ? S.job.text.split(':')[0] : asked ? (S.tasks.find(t => t.id === asked).error || 'Finished') : ''; if (word !== said) say(said = word);
}
let timer; async function look() { clearTimeout(timer); try { S = await api('state'); draw(); } catch (e) { $('#pc').textContent = 'The program was closed. Start it again.'; } timer = setTimeout(look, S && S.job ? 500 : 3000); }
document.addEventListener('click', async e => {
  const b = e.target.closest('button'); if (!b) return;
  if (b.dataset.task) { now = b.dataset.task; draw(); return; }
  const d = b.dataset.do; if (!d) return; b.disabled = true; asked = now;
  try {
    if (d === 'stop') await api('stop', {});
    else if (d === 'lighter' || d === 'best') await api(`${now}/lighter`, { on: d === 'lighter' });
    else if (d !== 'own') await api(`${now}/${d}`, {});
    else if ($('#mine').type === 'file') { if (!$('#mine').files[0]) throw Error('Choose a file first.'); await api(`${now}/file`, $('#mine').files[0], true); }
    else await api(`${now}/text`, { text: $('#mine').value, speaker: $('#who') ? $('#who').value : 'af_heart' });
    await look();
  } catch (x) { b.disabled = false; let p = $('.tag > .error'); if (!p) { p = document.createElement('p'); p.className = 'error'; b.closest('.row').after(p); } p.textContent = x.message; say(x.message); }
});
look();
