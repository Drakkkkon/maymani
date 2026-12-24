'use strict';
/* Чтение: статья, положение, выделения, заметки, закладки, поиск внутри. */
let reading = null, readRun = 0;
const withHtml = async it => it.html !== undefined ? it : {...it, html: (await DB.bodies({ids: [it.id]}))[it.id] || ''};
const HL = {yellow: '#ffe06b', green: '#a8e6a1', blue: '#a9d4ff', pink: '#ffc0d4'};

async function openItem(n, quiet) {
  const it = shown[n]; if (!it) return;
  const old = cur; cur = n;
  $(`#list [data-n="${old}"]`)?.classList.remove('cur');
  const el = $(`#list [data-n="${n}"]`); el?.classList.add('cur'); if (quiet) el?.scrollIntoView({block: 'nearest'});
  if (n > shown.length - 8) loadList(false);
  await openReader(it);
}
async function openReader(it) {
  const run = ++readRun;
  savePos();
  const a = await DB.get({id: it.id}); if (!a || run !== readRun) return;
  const f = feedBy(it.feed);
  reading = {it, a, full: !!a.full, status: '', tr: null, ai: null, pos: a.pos};
  if (!it.read) markRead(it);
  const el = $('#reader'), was = el.hidden; el.hidden = false; document.body.classList.add('reading');
  if (was && viewMode() !== 'three') history.pushState({reader: 1}, '');
  drawReader(); el.scrollTop = 0; restorePos();
  if (window.aiCached) aiCached();
  if (!a.full && a.link && (set.autofull || f?.autofull) && !isGNews(a) && !isSpecial(a.feed) && !isYT(a)) loadFull(true);
}
const bodyHtml = () => reading.full && reading.a.full ? reading.a.full : reading.a.html || '';
function drawReader() {
  const {it, a, status, tr} = reading, yt = isYT(a), html = clean(bodyHtml(), a.link || a.feed, a.saved || a.fav || a.later);
  const short = plain(html).length, news = isGNews(a), overlay = viewMode() !== 'three' || page !== 'feed';
  const el = $('#reader');
  const pic = a.img && !/<img/i.test(html) && set.images ? `<img src="${esc(picUrl(a.img))}" alt="" referrerpolicy="no-referrer">` : '';
  el.innerHTML = `<div class="rbar">${overlay ? `<button class="ib" data-r="back" title="Назад (Esc)" aria-label="Назад">${ic('back')}</button>` : ''}
${a.link && !news && !isSpecial(a.feed) && !yt ? `<button data-r="full" class="${reading.full ? 'on' : ''}">${ic('paper')}${reading.full ? 'Из ленты' : 'Целиком'}</button>` : ''}
<span class="grow"></span>
${rb('fav', it.fav ? 'staron' : 'star', 'В избранное (S)', it.fav)}${rb('later', it.later ? 'lateron' : 'later', 'Прочитать позже (L)', it.later)}${rb('speak', 'speak', 'Озвучить')}${isForeign(a.title + ' ' + plain(html).slice(0, 600)) && !tr ? rb('tr', 'translate', 'Перевести на русский') : ''}${window.aiReady?.() ? rb('ai', 'ai', 'Локальный ИИ') : ''}${rb('mark', 'bookmark', 'Закладка в этом месте')}${rb('find', 'find', 'Найти в статье (Ctrl+F)')}${rb('type', 'font', 'Размер и шрифт')}${rb('wide', document.body.classList.contains('fullread') ? 'unfull' : 'full', 'Во весь экран (F)')}${rb('more', 'more', 'Ещё')}</div>
<div id="rfind" hidden><input type="search" placeholder="Найти в статье" aria-label="Найти в статье"><span class="meta"></span><button class="ib s" data-r="fprev" aria-label="Предыдущее">${ic('up')}</button><button class="ib s" data-r="fnext" aria-label="Следующее">${ic('down')}</button><button class="ib s" data-r="fclose" aria-label="Закрыть поиск">${ic('close')}</button></div>
<article class="rbody" lang="${isForeign(a.title) ? 'en' : 'ru'}"><h2>${esc(a.title)}</h2><p class="meta">${esc(srcName(a))}${a.author ? ', ' + esc(a.author) : ''}. ${new Date(a.date).toLocaleString('ru-RU', {day: 'numeric', month: 'long', year: 'numeric', hour: '2-digit', minute: '2-digit'})}${a.saved ? '. Сохранена для чтения без интернета' : ''}</p>
${a.audio ? `<button class="main" data-r="play">${ic('play')}Слушать</button>` : ''}${status ? `<p class="note" role="status">${esc(status)}</p>` : ''}<div id="aibox"></div>${tr ? trHtml(tr) : ''}
${yt ? `<a class="ytbox" href="${esc(a.link)}" target="_blank" rel="noopener noreferrer"><img src="${esc(picUrl('https://i.ytimg.com/vi/' + yt[1] + '/hqdefault.jpg'))}" alt=""><span>${ic('play')}Смотреть на YouTube</span></a>` : pic}<div id="rtext">${html || '<p class="meta">В ленте нет текста, только заголовок.</p>'}</div>
${!reading.full && !status && !yt && !a.audio && short < 700 && a.link && !isSpecial(a.feed) ? `<p class="note">${news ? 'Google Новости отдают только заголовок. Полный текст читайте на сайте.' : 'Это весь текст, который сайт отдал в ленте.'}</p>` : ''}
${a.link ? `<p class="line"><a class="btn main" href="${esc(a.link)}" target="_blank" rel="noopener noreferrer">${ic('open')}Открыть на сайте</a></p>` : ''}${dupsHtml(it)}<div id="rnotes"></div></article>`;
  drawNotes();
}
const rb = (a, icon, title, on) => `<button class="ib ${on ? 'on' : ''}" data-r="${a}" title="${title}" aria-label="${title}">${ic(icon)}</button>`;
function closeReader(stay) {
  if (!reading) { $('#reader').hidden = true; return; }
  savePos(); reading = null; readRun++; $('#reader').hidden = true; $('#reader').innerHTML = ''; document.body.classList.remove('reading', 'fullread'); $('#sel')?.remove();
  if (stay && history.state?.reader) history.back();
  if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
}
addEventListener('popstate', () => { if (reading && !history.state?.reader) closeReader(); });
addEventListener('keydown', e => {
  if (e.key !== 'Escape' || !reading || $('#dlg').open) return;
  if (!$('#rfind')?.hidden) return findClose();
  if (document.body.classList.contains('fullread')) return fullReader();
  if (viewMode() !== 'three' || page !== 'feed') history.state?.reader ? history.back() : closeReader();
});
function fullReader() {
  const on = document.body.classList.toggle('fullread');
  if (window.Win) Win.fullscreen(on); else if (on) document.documentElement.requestFullscreen?.().catch(() => {}); else if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
  const b = $('#reader [data-r=wide]'); if (b) b.innerHTML = ic(on ? 'unfull' : 'full');
}
document.addEventListener('fullscreenchange', () => { if (!document.fullscreenElement) document.body.classList.remove('fullread'); });

async function loadFull(auto) {
  const r = reading; r.status = 'Загружаю статью целиком…'; drawReader();
  try {
    const html = await loadArticle(r.a);
    // если со страницы получилось меньше, чем уже есть в ленте, оставляем ленту
    if (plain(html).length < plain(r.a.html).length * 0.8) throw new Error('на странице нашлось меньше текста, чем в ленте');
    r.a.full = clean(html, r.a.link).replace(/ src="[^"]*"( data-u=")([^"]*)"/g, ' src="$2"$1$2"'); r.full = true; r.status = '';
    await DB.full({id: r.a.id, html: r.a.full});
  } catch (e) { r.status = auto && !e.message ? '' : 'Показан текст из ленты: ' + (e.message || 'сайт не ответил') + (/[.!]$/.test(e.message) ? '' : '.'); }
  if (reading === r) { const y = $('#reader').scrollTop; drawReader(); $('#reader').scrollTop = y; }
}
// Сохранение для чтения без интернета: текст и картинки остаются, пока статью не уберут.
async function keepOffline(it, loud) {
  if (!window.Win && !loud) return;
  const a = await DB.get({id: it.id}); if (!a) return;
  if (!a.full && a.link && !isGNews(a) && !isSpecial(a.feed) && !isYT(a)) { try { const h = clean(await loadArticle(a), a.link).replace(/ src="[^"]*"( data-u=")([^"]*)"/g, ' src="$2"$1$2"'); if (plain(h).length >= plain(a.html).length * 0.8) { a.full = h; await DB.full({id: a.id, html: h}); } } catch { /* останется текст из ленты */ } }
  const pics = [...(a.full || a.html || '').matchAll(/<img[^>]*\ssrc="([^"]+)"/gi)].map(m => https(safeUrl(Rules.decode(m[1]), a.link))).filter(Boolean);
  if (a.img) pics.push(a.img);
  if (window.Win) await Win.keep([...new Set(pics)].slice(0, 40));
  await DB.mark({ids: [a.id], set: {saved: 1}}); it.saved = 1;
  if (reading?.a.id === a.id) { reading.a.saved = 1; if (a.full) reading.a.full = a.full; }
  if (loud) toast(window.Win ? 'Сохранена с картинками: ' + pics.length : 'Текст сохранён');
}

/* ---------- положение ---------- */
let posTimer;
const posNow = () => { const r = $('#reader'), h = r.scrollHeight - r.clientHeight; return h > 200 ? Math.min(1, r.scrollTop / h) : 0; };
function savePos() { if (!reading) return; const p = posNow(), r = reading; if (Math.abs(p - (r.pos || 0)) > 0.01) { r.pos = p; r.it.pos = p; DB.mark({ids: [r.a.id], set: {pos: p}}).catch(() => {}); } }
function restorePos() { const p = reading.a.pos; if (p > 0.03 && p < 0.97) requestAnimationFrame(() => { const r = $('#reader'); r.scrollTop = p * (r.scrollHeight - r.clientHeight); toast('Открыто там, где вы остановились', {label: 'В начало', run: () => r.scrollTop = 0}); }); }
$('#reader').addEventListener('scroll', () => { clearTimeout(posTimer); posTimer = setTimeout(savePos, 600); $('#sel')?.remove(); }, {passive: true});

/* ---------- выделения и заметки ---------- */
// Место в тексте запоминаем самой цитатой и её номером: так пометка переживает повторную загрузку статьи.
function textMap(root) { const nodes = [], w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT); let text = ''; while (w.nextNode()) { nodes.push([w.currentNode, text.length]); text += w.currentNode.data; } return {nodes, text}; }
function wrapText(root, from, to, make) {
  const {nodes} = textMap(root), out = [];
  for (const [n, at] of nodes) {
    const a = Math.max(from, at), b = Math.min(to, at + n.length); if (a >= b) continue;
    let t = n; if (b < at + n.length) t.splitText(b - at); if (a > at) t = t.splitText(a - at);
    const m = make(); t.replaceWith(m); m.append(t); out.push(m);
  }
  return out;
}
function drawNotes() {
  const {a} = reading, root = $('#rtext');
  for (const n of a.notes) if (n.quote && n.kind !== 'mark') {
    const {text} = textMap(root); let i = -1; for (let k = 0; k <= n.nth; k++) { const j = text.indexOf(n.quote, i + 1); if (j < 0) break; i = j; }
    if (i >= 0) wrapText(root, i, i + n.quote.length, () => { const m = document.createElement('mark'); m.className = 'hl'; m.dataset.note = n.id; m.style.setProperty('--hl1', HL[n.color] || HL.yellow); if (n.text) m.title = n.text; return m; });
  }
  $('#rnotes').innerHTML = a.notes.length || a.id ? `<h3>Мои заметки</h3>${a.notes.map(n => `<div class="nt ${n.kind}"><button class="lnk" data-goto="${n.id}">${n.kind === 'mark' ? ic('bookmark') + ' Закладка: ' : ''}${esc((n.quote || '').slice(0, 220))}</button>${n.text ? `<p>${esc(n.text)}</p>` : ''}<button class="ib s" data-nedit="${n.id}" aria-label="Изменить заметку">${ic('edit')}</button><button class="ib s" data-ndel="${n.id}" aria-label="Удалить">${ic('delete')}</button></div>`).join('')}<button data-r="note">${ic('note')}Заметка к статье</button>` : '';
}
async function addNote(kind, quote, nth, color, text = '') {
  const r = reading, n = {id: 'n' + Date.now().toString(36) + Math.random().toString(36).slice(2, 6), article: r.a.id, kind, quote, nth, color, text, created: Date.now(), updated: Date.now()};
  await DB.note({n}); r.a.notes.push(n); r.it.noted = 1; redrawRow(r.it); recount(); syncTouch();
  if (reading === r) { const y = $('#reader').scrollTop; drawReader(); $('#reader').scrollTop = y; }
}
function selected() {
  const s = getSelection(), root = $('#rtext'); if (!root || !s.rangeCount || s.isCollapsed) return null;
  const g = s.getRangeAt(0); if (!root.contains(g.commonAncestorContainer)) return null;
  const {nodes, text} = textMap(root), off = (n, o) => { if (n.nodeType !== 3) { const r = document.createRange(); r.setStart(root, 0); r.setEnd(n, o); return r.toString().length; } return (nodes.find(x => x[0] === n)?.[1] || 0) + o; };
  let a = off(g.startContainer, g.startOffset), b = off(g.endContainer, g.endOffset);
  while (a < b && /\s/.test(text[a])) a++; while (b > a && /\s/.test(text[b - 1])) b--;
  const quote = text.slice(a, b); if (quote.length < 2 || quote.length > 5000) return null;
  let nth = 0; for (let i = text.indexOf(quote); i >= 0 && i < a; i = text.indexOf(quote, i + 1)) nth++;
  return {quote, nth, rect: g.getBoundingClientRect()};
}
document.addEventListener('selectionchange', () => { clearTimeout(selTimer); selTimer = setTimeout(selBar, 250); });
let selTimer;
function selBar() {
  $('#sel')?.remove(); if (!reading) return;
  const s = selected(); if (!s) return;
  const b = document.createElement('div'); b.id = 'sel';
  b.innerHTML = Object.entries(HL).map(([k, c]) => `<button class="dot" data-hl="${k}" style="background:${c}" title="Выделить" aria-label="Выделить: ${k}"></button>`).join('') + `<button data-hl="note">${ic('note')}Заметка</button><button data-hl="copy">${ic('copy')}Копировать</button>`;
  document.body.append(b);
  b.style.left = Math.max(8, Math.min(innerWidth - b.offsetWidth - 8, s.rect.left + s.rect.width / 2 - b.offsetWidth / 2)) + 'px';
  b.style.top = (s.rect.top > 60 ? s.rect.top - b.offsetHeight - 8 : s.rect.bottom + 8) + 'px';
  b.onpointerdown = e => e.preventDefault();
  b.onclick = async e => {
    const k = e.target.closest('[data-hl]')?.dataset.hl; if (!k) return;
    b.remove(); getSelection().removeAllRanges();
    if (k === 'copy') return copyText(s.quote);
    if (k === 'note') { const t = await askText('Заметка', '', 'Сохранить', s.quote.slice(0, 160)); if (t) addNote('note', s.quote, s.nth, 'yellow', t); return; }
    addNote('hl', s.quote, s.nth, k);
  };
}
function addBookmark() {
  const top = $('#reader').getBoundingClientRect().top + 60, el = $$('#rtext p, #rtext li, #rtext h2, #rtext h3, #rtext blockquote').find(x => x.getBoundingClientRect().bottom > top && x.textContent.trim().length > 10);
  const quote = (el?.textContent.trim() || reading.a.title).slice(0, 160);
  addNote('mark', quote, 0, ''); toast('Закладка поставлена. Список закладок внизу статьи.');
}

/* ---------- поиск внутри ---------- */
let hits = [], hit = 0;
function readerFind() { const b = $('#rfind'); b.hidden = false; const i = b.querySelector('input'); i.focus(); i.select(); }
function findClear() { for (const m of $$('#rtext mark.fd')) m.replaceWith(...m.childNodes); $('#rtext')?.normalize(); hits = []; }
function findClose() { findClear(); $('#rfind').hidden = true; }
function findRun(q) {
  findClear(); const root = $('#rtext'), n = Rules.norm(q);
  if (n.length > 1) { const {text} = textMap(root), t = Rules.norm(text), at = []; for (let i = t.indexOf(n); i >= 0 && at.length < 500; i = t.indexOf(n, i + n.length)) at.push(i);
    hits = at.map(i => wrapText(root, i, i + n.length, () => { const m = document.createElement('mark'); m.className = 'fd'; return m; })[0]).filter(Boolean); }
  hit = 0; findGo(0);
}
function findGo(d) { if (!$('#rfind')) return; hits[hit]?.classList.remove('now'); if (hits.length) { hit = (hit + d + hits.length) % hits.length; hits[hit].classList.add('now'); hits[hit].scrollIntoView({block: 'center'}); } $('#rfind .meta').textContent = hits.length ? hit + 1 + ' из ' + hits.length : $('#rfind input').value.length > 1 ? 'нет' : ''; }
document.addEventListener('input', e => { if (e.target.closest('#rfind')) findRun(e.target.value); });
document.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.closest?.('#rfind')) { e.preventDefault(); findGo(e.shiftKey ? -1 : 1); } });

/* ---------- кнопки ---------- */
document.addEventListener('click', async e => {
  const t = e.target.closest('#reader button, #reader mark.hl'); if (!t || !reading) return;
  const {it, a} = reading, d = t.dataset;
  if (d.goto) { const n = a.notes.find(x => x.id === d.goto), el = $(`#rtext [data-note="${d.goto}"]`) || $$('#rtext p, #rtext li, #rtext h2, #rtext h3, #rtext blockquote').find(x => x.textContent.trim().startsWith(n.quote.slice(0, 60))); return el?.scrollIntoView({block: 'center'}); }
  if (d.ndel) { await DB.unnote({id: d.ndel}); a.notes = a.notes.filter(n => n.id !== d.ndel); noteGone(d.ndel); it.noted = a.notes.length ? 1 : 0; const y = $('#reader').scrollTop; drawReader(); $('#reader').scrollTop = y; redrawRow(it); recount(); return; }
  if (d.nedit || d.note) { const n = a.notes.find(x => x.id === (d.nedit || d.note)); if (!n) return; const v = await askText('Заметка', n.text, 'Сохранить', n.quote.slice(0, 160)); if (v !== null) { n.text = v; n.updated = Date.now(); if (n.kind === 'hl' && v) n.kind = 'note'; await DB.note({n}); syncTouch(); drawReader(); } return; }
  switch (d.r) {
    case 'back': history.state?.reader ? history.back() : closeReader(); break;
    case 'full': if (reading.full) { reading.full = false; drawReader(); } else if (a.full) { reading.full = true; drawReader(); } else loadFull(); break;
    case 'fav': case 'later': await toggle(it, d.r); drawBar(); break;
    case 'speak': speak([{...a, link: '', html: reading.tr ? reading.tr.body.map(p => `<p>${esc(p)}</p>`).join('') : bodyHtml(), title: reading.tr?.title || a.title}]); break;
    case 'tr': { const r = reading; t.disabled = true; toast('Перевожу…'); try { r.tr = await translateItem(a, bodyHtml()); if (reading === r) drawReader(); } catch (err) { toast('Не получилось перевести: ' + err.message); t.disabled = false; } break; }
    case 'ai': aiMenu(t); break;
    case 'mark': addBookmark(); break;
    case 'note': { const v = await askText('Заметка к статье', '', 'Сохранить'); if (v) addNote('note', '', 0, '', v); break; }
    case 'find': readerFind(); break;
    case 'fprev': findGo(-1); break; case 'fnext': findGo(1); break; case 'fclose': findClose(); break;
    case 'type': typePanel(t); break;
    case 'wide': fullReader(); break;
    case 'play': playAudio(a); break;
    case 'more': popup(t, [a.link && {icon: 'link', name: 'Скопировать ссылку', run: () => copyText(a.link)}, {icon: 'share', name: 'Поделиться', run: () => shareItem(a)}, {icon: a.saved ? 'saved' : 'save', name: a.saved ? 'Уже сохранена, обновить' : 'Сохранить для чтения без интернета', run: () => { toast('Сохраняю…'); keepOffline(it, true); }}, {icon: 'read', name: 'Отметить непрочитанной', run: () => markRead(it, false)}, {icon: 'important', name: it.important ? 'Снять пометку «Важное»' : 'Пометить важным', run: () => toggle(it, 'important')}, {icon: 'archive', name: it.archived ? 'Вернуть из архива' : 'В архив', run: () => toggle(it, 'archived')}, {icon: 'print', name: 'Печать', run: () => print()}]); break;
  }
});
function drawBar() { const y = $('#reader').scrollTop; drawReader(); $('#reader').scrollTop = y; }
function typePanel(btn) {
  const p = $('#pop'); popup(btn, [{name: ''}]);
  p.onclick = null;
  p.innerHTML = `<div class="type">${sel('face', 'Шрифт', [['sans', 'Без засечек'], ['serif', 'С засечками'], ['book', 'Книжный']])}${rng('font', 'Размер', 0.8, 1.8, 0.05, '×')}${rng('lead', 'Интервал', 1.2, 2.2, 0.05)}${rng('width', 'Ширина', 480, 1000, 20, ' пикс.')}</div>`;
  p.querySelector('select').value = set.face;
  const r = btn.getBoundingClientRect(); p.style.left = Math.max(8, Math.min(r.right - p.offsetWidth, innerWidth - p.offsetWidth - 8)) + 'px';
}
function playAudio(it) {
  const a = $('#audio'); $('#player').hidden = false; $('#ptitle').textContent = it.title; a.src = it.audio;
  stopSpeak(); a.dataset.key = it.audio; const pos = load('pos', {})[it.audio]; if (pos) a.addEventListener('loadedmetadata', () => a.currentTime = pos, {once: true});
  a.playbackRate = a.defaultPlaybackRate = +$('#speed').value; a.play().catch(() => toast('Нажмите ▶ в плеере'));
}
let lastPos = 0;
$('#audio').addEventListener('timeupdate', e => { const a = e.target; if (Date.now() - lastPos > 5000 && a.currentTime > 5) { lastPos = Date.now(); const p = load('pos', {}); p[a.dataset.key] = a.currentTime; save('pos', p); } });
$('#pclose').addEventListener('click', () => { $('#audio').pause(); $('#player').hidden = true; });
