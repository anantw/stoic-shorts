/* ================= app: cards, preview, export ================= */
'use strict';
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const breathe = (() => { const ch = new MessageChannel(), q = []; ch.port1.onmessage = () => { const r = q.shift(); if (r) r(); }; return () => new Promise(r => { q.push(r); ch.port2.postMessage(0); }); })();
const clock = s => (s < 60 ? `${Math.round(s)} s` : `${Math.floor(s / 60)} min ${String(Math.round(s % 60)).padStart(2, '0')} s`);

const DEFAULTS = {
  brand: 'BEVIRTUS', tagline: 'one Stoic practice a day', endCard: true,
  navy: '#1E1B3A', cream: '#F4F1EC', accent: '#C2552D', ukSafeOnly: true, minSec: 10, maxSec: 15,
  cta: 'One Stoic practice a day, right from your home screen. BeVirtus on the App Store.',
  tags: '#stoicism #stoic #philosophy #dailywisdom',
};
const PHIL_TAGS = { 'Marcus Aurelius': ['#marcusaurelius', '#meditations'], Seneca: ['#seneca'], Epictetus: ['#epictetus'] };
const THEME_TAGS = { fear: ['#anxiety', '#overthinking'], adversity: ['#resilience'], time: ['#timemanagement'], anger: ['#calm'], habit: ['#habits', '#selfimprovement'], others: ['#kindness'], duty: ['#discipline'], control: ['#mindset'], simplicity: ['#minimalism'] };

const store = { get: (k, d) => { try { const v = localStorage.getItem('ss.' + k); return v ? JSON.parse(v) : d; } catch (e) { return d; } },
  set: (k, v) => { try { localStorage.setItem('ss.' + k, JSON.stringify(v)); } catch (e) { console.warn('could not save', k, e); } } };
let S = { ...DEFAULTS, ...store.get('settings', {}) };
let EDITS = store.get('edits', {});
let SOURCE = store.get('cards', null);           // cards loaded from a CSV, or null for the built-in set
let CARDS = [];
function rebuildCards() {
  CARDS = (SOURCE || BUILTIN_CARDS).map(c => {
    const e = EDITS[c.id] || {}, raw = e.text ?? (c.split || c.text);
    return { ...c, text: raw.replace(/\s*\|\s*/g, ' '), split: raw.includes('|') ? raw : '', scene: e.scene ?? c.scene ?? '', enabled: e.enabled ?? (c.enabled !== false), edited: !!(e.text || e.scene || e.enabled === false) };
  });
}

/* ---------- CSV ---------- */
function parseCSV(text) {
  const rows = []; let row = [], f = '', q = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (q) { if (ch === '"') { if (text[i + 1] === '"') { f += '"'; i++; } else q = false; } else f += ch; }
    else if (ch === '"') q = true; else if (ch === ',') { row.push(f); f = ''; } else if (ch === '\n' || ch === '\r') { if (ch === '\r' && text[i + 1] === '\n') i++; row.push(f); rows.push(row); row = []; f = ''; } else f += ch;
  }
  if (f || row.length) { row.push(f); rows.push(row); }
  const head = (rows.shift() || []).map(h => h.trim());
  return rows.filter(r => r.some(v => v.trim())).map(r => Object.fromEntries(head.map((h, i) => [h, (r[i] ?? '').trim()])));
}
const csvCell = v => { v = String(v ?? ''); return /[",\n]/.test(v) ? `"${v.replace(/"/g, '""')}"` : v; };
const toCSV = rows => rows.length ? [Object.keys(rows[0]).join(','), ...rows.map(r => Object.values(r).map(csvCell).join(','))].join('\n') + '\n' : '';
const SHORTS = Object.fromEntries(BUILTIN_CARDS.map(c => [c.philosopher, c.philosopher_short]));
function cardsFromCSV(text) {
  const rows = parseCSV(text); if (!rows.length) throw new Error('The file has no rows.');
  const h = Object.keys(rows[0]);
  if (h.includes('widget_excerpt') && h.includes('status')) {   // BeVirtus content sheet, Cards tab
    return rows.filter(r => r.status === 'Approved' && r.widget_excerpt).map(r => ({
      id: r.id, text: r.widget_excerpt, split: '', philosopher: r.philosopher, philosopher_short: SHORTS[r.philosopher] || r.philosopher,
      work_code: r.work_code, citation: r.citation, translator: r.translator, reported_by: r.reported_by || '',
      themes: [r.theme_1, r.theme_2, r.theme_3].filter(Boolean), uk: (r['UK/EU safe'] || 'Check').trim(), scene: '' }));
  }
  if (h.includes('id') && h.includes('text')) {                  // stoic-shorts quotes.csv, or a sheet of your own
    return rows.filter(r => r.id && r.text).map(r => ({
      id: r.id, text: r.text, split: r.split || '', philosopher: r.philosopher || '', philosopher_short: r.philosopher_short || r.philosopher || '',
      work_code: r.work_code || '', citation: r.citation || '', translator: r.translator || '', reported_by: r.reported_by || '',
      themes: (r.themes || '').split(/[\s,]+/).filter(Boolean), uk: r.uk_eu_safe || 'Yes', scene: r.scene || '', enabled: !/^(no|0|false|n)$/i.test(r.enabled || '') }));
  }
  throw new Error('Expected the Cards tab of the content sheet (with status and widget_excerpt columns) or a CSV with id and text columns.');
}

/* ---------- list ---------- */
let current = null, selected = new Set(store.get('selected', []));
function visible() {
  const q = $('#q').value.trim().toLowerCase(), th = $('#fTheme').value, ph = $('#fPhil').value, sc = $('#fScene').value;
  return CARDS.filter(c => (!S.ukSafeOnly || c.uk === 'Yes') && (!th || c.themes.includes(th)) && (!ph || c.philosopher === ph)
    && (!sc || chooseScene(c, SCENES) === sc) && (!q || (c.text + ' ' + c.id + ' ' + c.philosopher).toLowerCase().includes(q)));
}
function fillFilters() {
  const th = [...new Set(CARDS.flatMap(c => c.themes))].sort(), ph = [...new Set(CARDS.map(c => c.philosopher))].sort();
  const keep = (sel, opts, label) => { const v = $(sel).value; $(sel).innerHTML = `<option value="">${label}</option>` + opts.map(o => `<option${o === v ? ' selected' : ''} value="${esc(o)}">${esc(SCENES[o] ? SCENES[o].title : o)}</option>`).join(''); };
  keep('#fTheme', th, 'All themes'); keep('#fPhil', ph, 'All philosophers'); keep('#fScene', Object.keys(SCENES), 'All scenes');
}
function renderList() {
  const v = visible();
  $('#list').innerHTML = v.map(c => `<div class="item${current && c.id === current.id ? ' on' : ''}${c.enabled ? '' : ' off'}" data-id="${esc(c.id)}">
    <input type="checkbox" aria-label="Select ${esc(c.id)}"${selected.has(c.id) ? ' checked' : ''}${c.enabled ? '' : ' disabled'}>
    <div><div class="qt">${esc(c.text)}</div><div class="meta">${esc(kickerOf(c))} · <span class="tag">${esc(SCENES[chooseScene(c, SCENES)].title)}</span>${c.edited ? ' · edited' : ''}${c.uk !== 'Yes' ? ' · US only' : ''}</div></div></div>`).join('') || '<p class="muted">No cards match.</p>';
  const nSel = [...selected].filter(id => CARDS.find(c => c.id === id && c.enabled)).length;
  $('#count').textContent = `${v.length} shown of ${CARDS.length}${SOURCE ? ' (from your CSV)' : ''}`;
  $('#bBatch').textContent = nSel ? `Export ${nSel} selected` : 'Export selected'; $('#bBatch').disabled = !nSel || busy;
  store.set('selected', [...selected]);
}

/* ---------- editor + preview ---------- */
const out = $('#out'), octx = out.getContext('2d');
let film = null, tNow = 0, playing = false, AC = null, srcNode = null, t0 = 0, busy = false, soundBuf = null, soundKey = '';
function pick(id) {
  current = CARDS.find(c => c.id === id) || CARDS[0]; if (!current) return;
  $('#eText').value = (EDITS[current.id] || {}).text ?? (current.split || current.text);
  $('#eScene').innerHTML = `<option value="">Automatic (${SCENES[chooseScene({ ...current, scene: '' }, SCENES)].title})</option>` + Object.entries(SCENES).map(([k, v]) => `<option value="${k}"${current.scene === k ? ' selected' : ''}>${v.title}: ${v.about}</option>`).join('');
  $('#eSkip').checked = !current.enabled; $('#eKick').textContent = kickerOf(current);
  $('#eTurn').textContent = 'Second beat: ' + (splitQuote(current.split || current.text)[1] || '(none, the whole quote shows at once)');
  rebuildFilm(); renderList(); store.set('current', current.id);
}
function rebuildFilm() { stop(); film = new Film(current, S); soundBuf = null; show(Math.min(film.tm.tEnd + 1.2, film.tm.dur - 0.6)); $('#caption').value = captionOf(current); }   // open on a frame with the whole quote
function show(t) { tNow = t; film.frame(octx, t); $('#time').textContent = `${t.toFixed(1)} / ${film.tm.dur.toFixed(1)} s`; $('#scrub').value = Math.round(t / film.tm.dur * 1000); }
function stop() { playing = false; if (srcNode) { try { srcNode.stop(); } catch (e) { /* already stopped */ } srcNode = null; } $('#bPlay').textContent = 'Play'; }
function tick() { if (!playing) return; const t = AC.currentTime - t0; if (t >= film.tm.dur) { show(film.tm.dur - 0.001); stop(); return; } show(t); requestAnimationFrame(tick); }
async function play() {
  if (busy) return; if (playing) return stop();
  AC = AC || new AudioContext({ sampleRate: SR }); await AC.resume();
  const key = current.id + film.sceneName + film.tm.dur;
  if (!soundBuf || soundKey !== key) { $('#bPlay').textContent = 'Loading…'; soundBuf = await film.sound(); soundKey = key; }
  if (tNow >= film.tm.dur - 0.1) tNow = 0;
  srcNode = AC.createBufferSource(); srcNode.buffer = soundBuf; srcNode.connect(AC.destination); srcNode.start(0, tNow);
  t0 = AC.currentTime - tNow; playing = true; $('#bPlay').textContent = 'Pause'; requestAnimationFrame(tick);
}
function saveEdit(patch) {
  const e = { ...(EDITS[current.id] || {}), ...patch };
  Object.keys(e).forEach(k => (e[k] === undefined || e[k] === '') && delete e[k]);
  if (Object.keys(e).length) EDITS[current.id] = e; else delete EDITS[current.id];
  store.set('edits', EDITS); rebuildCards(); pick(current.id);
}

function captionOf(c) {
  const tags = [...S.tags.split(/\s+/).filter(Boolean), ...(PHIL_TAGS[c.philosopher] || []), ...c.themes.flatMap(t => THEME_TAGS[t] || [])];
  const uniq = [...new Map(tags.map(t => [t.toLowerCase(), t])).values()];
  return [`“${c.text}”`, attributionOf(c), '', ...(S.cta ? [S.cta, ''] : []), uniq.join(' ')].join('\n') + '\n';
}

/* ---------- export ---------- */
let CODEC = null;
async function codec() {
  if (CODEC) return CODEC;
  for (const c of ['avc1.640033', 'avc1.4d0033', 'avc1.640028', 'avc1.42003e']) if ((await VideoEncoder.isConfigSupported({ codec: c, width: W, height: H, bitrate: 6e6, framerate: FPS })).supported) return (CODEC = c);
  throw new Error('This browser has no H.264 encoder for 1080 × 1920.');
}
const ACFG = { codec: 'mp4a.40.2', sampleRate: SR, numberOfChannels: 2, bitrate: 160000 };
let AAC = null;
async function aacOK() { if (AAC === null) AAC = 'AudioEncoder' in window && !!(await AudioEncoder.isConfigSupported(ACFG).catch(() => ({}))).supported; return AAC; }
const xc = canvas(W, H), xctx = xc.getContext('2d');
/* Render one card to an MP4 blob, plus its cover (JPEG) and its score (for a WAV when AAC is missing). */
async function encodeCard(card, progress, cancelled) {
  const f = new Film(card, S), tm = f.tm, audio = await f.sound(), aac = await aacOK();
  const { Muxer, ArrayBufferTarget } = window.Mp4Muxer;
  const mux = new Muxer({ target: new ArrayBufferTarget(), fastStart: 'in-memory', video: { codec: 'avc', width: W, height: H, frameRate: FPS }, ...(aac ? { audio: { codec: 'aac', numberOfChannels: 2, sampleRate: SR } } : {}) });
  let err = null, wake = null;
  const venc = new VideoEncoder({ output: (c, m) => mux.addVideoChunk(c, m), error: e => { err = e; if (wake) wake(); } });
  const room = () => new Promise(res => { const done = () => { venc.removeEventListener('dequeue', done); wake = null; res(); }; wake = done; venc.addEventListener('dequeue', done); });
  venc.configure({ codec: await codec(), width: W, height: H, bitrate: 6e6, framerate: FPS });
  const coverT = Math.min(tm.tEnd + 1.3, tm.dur - 0.5); let cover = null;
  for (let i = 0; i < tm.frames; i++) {
    if (cancelled && cancelled()) { venc.close(); throw new Error('cancelled'); }
    const t = i / FPS; f.frame(xctx, t);
    if (!cover && t >= coverT) cover = await new Promise(r => xc.toBlob(r, 'image/jpeg', 0.92));
    const vf = new VideoFrame(xc, { timestamp: Math.round(i * 1e6 / FPS), duration: Math.round(1e6 / FPS) });
    venc.encode(vf, { keyFrame: i % 60 === 0 }); vf.close();
    if (err) throw err;
    while (venc.encodeQueueSize > 6 && !err) await room();
    if (i % 8 === 0) { progress && progress(i / tm.frames); await breathe(); }
  }
  await venc.flush(); venc.close();
  if (aac) {
    const aenc = new AudioEncoder({ output: (c, m) => mux.addAudioChunk(c, m), error: e => { err = e; } }); aenc.configure(ACFG);
    const len = Math.min(audio.length, Math.round(tm.dur * SR)), L = audio.getChannelData(0), R = audio.getChannelData(1);
    for (let s0 = 0; s0 < len; s0 += 1024) { const fr = Math.min(1024, len - s0), data = new Float32Array(fr * 2); data.set(L.subarray(s0, s0 + fr), 0); data.set(R.subarray(s0, s0 + fr), fr);
      const ad = new AudioData({ format: 'f32-planar', sampleRate: SR, numberOfFrames: fr, numberOfChannels: 2, timestamp: Math.round(s0 * 1e6 / SR), data }); aenc.encode(ad); ad.close(); }
    await aenc.flush(); aenc.close(); if (err) throw err;
  }
  mux.finalize();
  return { mp4: new Blob([mux.target.buffer], { type: 'video/mp4' }), cover, audio, aac, film: f };
}
function wavOf(buf) {
  const n = buf.length, pcm = new Int16Array(n * 2), L = buf.getChannelData(0), R = buf.getChannelData(1);
  for (let i = 0; i < n; i++) { pcm[i * 2] = clamp(L[i], -1, 1) * 32767; pcm[i * 2 + 1] = clamp(R[i], -1, 1) * 32767; }
  const b = new ArrayBuffer(44 + pcm.byteLength), v = new DataView(b), str = (o, s) => [...s].forEach((ch, i) => v.setUint8(o + i, ch.charCodeAt(0)));
  str(0, 'RIFF'); v.setUint32(4, 36 + pcm.byteLength, true); str(8, 'WAVEfmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 2, true);
  v.setUint32(24, SR, true); v.setUint32(28, SR * 4, true); v.setUint16(32, 4, true); v.setUint16(34, 16, true); str(36, 'data'); v.setUint32(40, pcm.byteLength, true);
  new Int16Array(b, 44).set(pcm); return new Blob([b], { type: 'audio/wav' });
}
function download(blob, name) { const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 60000); }
const fileBase = id => String(id).replace(/[^A-Za-z0-9._-]+/g, '-');
function manifestRow(c, f) { return { id: c.id, video: fileBase(c.id) + '.mp4', cover: fileBase(c.id) + '.jpg', caption_file: fileBase(c.id) + '.txt', scene: f.sceneName, seconds: f.tm.dur, philosopher: c.philosopher, work: workOf(c)[0], citation: c.citation, themes: c.themes.join(' '), uk_eu_safe: c.uk, text: c.text }; }
function needEncoder(st) { if ('VideoEncoder' in window) return true; st.className = 'status bad'; st.textContent = 'This browser cannot write video. Use Chrome or Edge on a computer (Safari 17+ works without sound).'; return false; }

async function exportOne() {
  const st = $('#stOne'); st.className = 'status'; if (!needEncoder(st)) return;
  stop(); busy = true; $('#bOne').disabled = true; const began = performance.now();
  try {
    const r = await encodeCard(current, p => { st.textContent = `Rendering ${Math.round(p * 100)}%`; });
    download(r.mp4, fileBase(current.id) + '.mp4');
    if (!r.aac) download(wavOf(r.audio), fileBase(current.id) + '-sound.wav');
    st.textContent = `Done in ${clock((performance.now() - began) / 1000)}: ${fileBase(current.id)}.mp4 is in your downloads.` + (r.aac ? '' : ' This browser cannot encode AAC sound, so the MP4 is silent and the sound was saved beside it as a WAV.');
    $('#bCover').onclick = () => download(r.cover, fileBase(current.id) + '.jpg'); $('#bCover').disabled = false;
  } catch (e) { st.className = 'status bad'; st.textContent = 'Export failed: ' + e.message; }
  busy = false; $('#bOne').disabled = false; renderList();
}

let cancelBatch = false;
async function exportBatch() {
  const st = $('#stBatch'); st.className = 'status'; if (!needEncoder(st)) return;
  const todo = CARDS.filter(c => selected.has(c.id) && c.enabled); if (!todo.length) return;
  let dir = null;
  if ($('#toFolder').checked && window.showDirectoryPicker) {
    try { dir = await window.showDirectoryPicker({ mode: 'readwrite', id: 'stoic-shorts' }); } catch (e) { st.textContent = 'No folder chosen.'; return; }
  }
  stop(); busy = true; cancelBatch = false; $('#bBatch').disabled = true; $('#bCancel').hidden = false;
  const began = performance.now(), rows = [], skipped = [], failed = []; let done = 0, zipFiles = {}, zipN = 0, part = 1;
  const exists = async name => { try { await dir.getFileHandle(name); return true; } catch (e) { return false; } };
  const write = async (name, blob) => { const h = await dir.getFileHandle(name, { create: true }), w = await h.createWritable(); await w.write(blob); await w.close(); };
  const flushZip = async () => {
    if (!zipN) return; zipFiles['manifest.csv'] = [new TextEncoder().encode(toCSV(rows.slice(-zipN))), { level: 0 }];
    const z = window.fflate.zipSync(zipFiles, { level: 0 }); download(new Blob([z], { type: 'application/zip' }), `stoic-shorts-part-${part++}.zip`); zipFiles = {}; zipN = 0; await breathe();
  };
  for (let k = 0; k < todo.length && !cancelBatch; k++) {
    const c = todo[k], base = fileBase(c.id);
    const eta = done ? ` — about ${clock((performance.now() - began) / 1000 / done * (todo.length - k))} left` : '';
    try {
      if (dir && !$('#redo').checked && await exists(base + '.mp4')) { skipped.push(c.id); rows.push(manifestRow(c, new Film(c, S))); continue; }
      const r = await encodeCard(c, p => { st.textContent = `Video ${k + 1} of ${todo.length} (${c.id}): ${Math.round(p * 100)}%${eta}`; }, () => cancelBatch);
      const cap = new Blob([captionOf(c)], { type: 'text/plain' }); rows.push(manifestRow(c, r.film));
      if (dir) { await write(base + '.mp4', r.mp4); await write(base + '.jpg', r.cover); await write(base + '.txt', cap); if (!r.aac) await write(base + '-sound.wav', wavOf(r.audio)); }
      else {
        zipFiles[base + '.mp4'] = [new Uint8Array(await r.mp4.arrayBuffer()), { level: 0 }]; zipFiles[base + '.jpg'] = [new Uint8Array(await r.cover.arrayBuffer()), { level: 0 }];
        zipFiles[base + '.txt'] = new TextEncoder().encode(captionOf(c)); if (!r.aac) zipFiles[base + '-sound.wav'] = new Uint8Array(await wavOf(r.audio).arrayBuffer());
        if (++zipN >= 15) await flushZip();
      }
      done++;
    } catch (e) { if (e.message === 'cancelled') break; failed.push(`${c.id} (${e.message})`); }
  }
  if (dir) { try { await write('manifest.csv', new Blob([toCSV(rows)], { type: 'text/csv' })); } catch (e) { failed.push('manifest.csv (' + e.message + ')'); } } else await flushZip();
  const took = clock((performance.now() - began) / 1000);
  st.className = failed.length ? 'status bad' : 'status';
  st.textContent = `${cancelBatch ? 'Stopped' : 'Finished'} in ${took}: ${done} rendered` + (skipped.length ? `, ${skipped.length} already in the folder` : '') + (failed.length ? `, ${failed.length} failed: ${failed.join(', ')}` : '') + (dir ? `. Saved in “${dir.name}” with manifest.csv.` : '. Downloaded as zip files.');
  busy = false; $('#bCancel').hidden = true; renderList();
}

/* ---------- settings ---------- */
function openSettings() {
  for (const k of ['brand', 'tagline', 'cta', 'tags', 'navy', 'cream', 'accent']) $('#s_' + k).value = S[k];
  $('#s_endCard').checked = S.endCard; $('#dlgSet').showModal();
}
function saveSettings() {
  for (const k of ['brand', 'tagline', 'cta', 'tags', 'navy', 'cream', 'accent']) S[k] = $('#s_' + k).value.trim();
  S.endCard = $('#s_endCard').checked; store.set('settings', S); $('#dlgSet').close(); rebuildFilm(); renderList();
}

/* ---------- wiring ---------- */
async function boot() {
  await Promise.all(["500 40px 'EB Garamond'", "italic 500 40px 'EB Garamond'", '600 30px Cinzel', '700 30px Cinzel'].map(f => document.fonts.load(f)));
  rebuildCards(); fillFilters(); $('#ukOnly').checked = S.ukSafeOnly;
  pick(store.get('current', null) || (visible()[0] || CARDS[0]).id);
  $('#list').addEventListener('click', e => { const it = e.target.closest('.item'); if (!it) return; const id = it.dataset.id;
    if (e.target.type === 'checkbox') { e.target.checked ? selected.add(id) : selected.delete(id); renderList(); } else pick(id); });
  ['#q', '#fTheme', '#fPhil', '#fScene'].forEach(s => $(s).addEventListener('input', renderList));
  $('#ukOnly').onchange = e => { S.ukSafeOnly = e.target.checked; store.set('settings', S); renderList(); };
  $('#bAll').onclick = () => { visible().filter(c => c.enabled).forEach(c => selected.add(c.id)); renderList(); };
  $('#bNone').onclick = () => { selected.clear(); renderList(); };
  $('#bPlay').onclick = play;
  $('#scrub').oninput = e => { stop(); show(e.target.value / 1000 * (film.tm.dur - 0.001)); };
  let typing = 0; $('#eText').oninput = e => { clearTimeout(typing); typing = setTimeout(() => saveEdit({ text: e.target.value.trim() === (current.split || current.text) ? undefined : e.target.value.trim() }), 400); };
  $('#eScene').onchange = e => saveEdit({ scene: e.target.value || undefined });
  $('#eSkip').onchange = e => { if (e.target.checked) selected.delete(current.id); saveEdit({ enabled: e.target.checked ? false : undefined }); };
  $('#bReset').onclick = () => { delete EDITS[current.id]; store.set('edits', EDITS); rebuildCards(); pick(current.id); };
  $('#bCopy').onclick = async () => { try { await navigator.clipboard.writeText($('#caption').value); $('#bCopy').textContent = 'Copied'; } catch (e) { $('#caption').select(); document.execCommand('copy'); } setTimeout(() => ($('#bCopy').textContent = 'Copy caption'), 1500); };
  $('#bOne').onclick = exportOne; $('#bBatch').onclick = exportBatch; $('#bCancel').onclick = () => { cancelBatch = true; };
  $('#bSet').onclick = openSettings; $('#bSaveSet').onclick = saveSettings;
  $('#bDefaults').onclick = () => { S = { ...DEFAULTS }; store.set('settings', S); openSettings(); };
  $('#bCsv').onclick = () => $('#fileCsv').click();
  $('#fileCsv').onchange = async e => { const f = e.target.files[0]; if (!f) return;
    try { SOURCE = cardsFromCSV(await f.text()); store.set('cards', SOURCE); rebuildCards(); fillFilters(); pick(CARDS[0].id); $('#stCsv').className = 'status'; $('#stCsv').textContent = `Loaded ${SOURCE.length} cards from ${f.name}.`; }
    catch (err) { $('#stCsv').className = 'status bad'; $('#stCsv').textContent = err.message; } e.target.value = ''; };
  $('#bBuiltin').onclick = () => { SOURCE = null; store.set('cards', null); rebuildCards(); fillFilters(); pick(CARDS[0].id); $('#stCsv').textContent = `Using the ${BUILTIN_CARDS.length} built-in cards.`; };
  $('#toFolder').checked = !!window.showDirectoryPicker; $('#toFolder').disabled = !window.showDirectoryPicker;
  if (!window.showDirectoryPicker) $('#folderNote').textContent = 'This browser can’t write into a folder, so videos download as zip files of 15.';
  window.addEventListener('keydown', e => { if (e.code === 'Space' && !/INPUT|TEXTAREA|SELECT|BUTTON/.test(document.activeElement.tagName)) { e.preventDefault(); play(); } });
  window.__ready = true;
}
boot();
