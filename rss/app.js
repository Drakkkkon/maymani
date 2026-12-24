'use strict';
/* Экран: боковая панель, список записей в трёх видах, события. */
let page = 'feed', V = {type: 'smart', id: 'all'}, query = '';
let rows = [], shown = [], ended = true, loadingMore = false, listRun = 0, cur = -1, C = {feeds: {}, today: {}};
const wide = () => innerWidth >= 1000;
const viewMode = () => { const v = set.view || (wide() ? 'three' : 'mag'); return v === 'three' && !wide() ? 'mag' : v; };

const SMART = [
  ['all', 'Все новости', 'all'], ['today', 'Сегодня', 'today'], ['unread', 'Непрочитанное', 'unread'], ['important', 'Важное', 'important'],
  ['top', 'Главное за сутки', 'top'], ['fav', 'Избранное', 'star'], ['later', 'Прочитать позже', 'later'], ['archive', 'Архив', 'archive']];
const PAGES = [['paper', 'Моя газета', 'paper'], ['notes', 'Заметки', 'notes'], ['games', 'Игры', 'games'], ['sites', 'Мое_Сайты', 'sites'], ['mine', 'Своя RSS', 'mine'], ['subs', 'Подписки', 'subs'], ['stats', 'Статистика', 'stats']];
const VIEWS = [['compact', 'Компактный список'], ['mag', 'Журнал с картинками'], ['three', 'Три панели']];
const COLORS = {red: '#d13438', orange: '#e8641b', yellow: '#c19c00', green: '#107c10', teal: '#038387', blue: '#0f6cbd', violet: '#8764b8', gray: '#7a7574'};

/* ---------- счётчики и боковая панель ---------- */
const unreadOf = list => list.reduce((s, f) => s + (f.arch ? 0 : C.feeds[f.url] || 0), 0);
const smartCount = id => ({all: () => unreadOf(feeds), unread: () => unreadOf(feeds), today: () => feeds.reduce((s, f) => s + (f.arch ? 0 : C.today[f.url] || 0), 0),
  important: () => C.important, fav: () => C.fav, later: () => C.later, archive: () => C.archive}[id] || (() => 0))();
const num = n => n ? `<b class="cnt">${n > 9999 ? '9999+' : n}</b>` : '';
let countTimer;
function recount(now) {
  clearTimeout(countTimer);
  const go = async () => { try { C = await DB.counts({day: dayStart()}); } catch { return; } drawCounts(); window.Win?.badge?.(unreadOf(feeds)); };
  return now ? go() : (countTimer = setTimeout(go, 150));
}
function drawCounts() {
  const put = (el, n) => { const b = el.querySelector('.cnt'); if (b) b.remove(); if (n) el.insertAdjacentHTML('beforeend', num(n)); };
  $$('#side [data-v]').forEach(el => {
    const [t, id] = [el.dataset.v, el.dataset.id];
    put(el, t === 'smart' ? smartCount(id) : t === 'feed' ? C.feeds[id] : t === 'dir' ? unreadOf(feedsIn(id)) : 0);
  });
  document.title = unreadOf(feeds) ? `(${unreadOf(feeds)}) Мое_лента` : 'Мое_лента';
}
let sideFilter = '';
function favicon(f) {
  const h = FeedLite.isGame(f.url) ? '' : f.url.startsWith('https://news.google.com/') ? (decodeURIComponent(f.url).match(/site:([\w.-]+)/) || [])[1] || 'news.google.com' : f.url.startsWith('https://api.github.com/') ? 'github.com' : hostOf(f.site || f.url);
  if (!h || !h.includes('.') || set.images === false) return `<span class="fav0">${ic(FeedLite.isGame(f.url) ? 'games' : 'rss')}</span>`;
  return `<img class="fav0" src="${esc(window.Win ? Win.img('https://' + h + '/favicon.ico', 1) : 'https://www.google.com/s2/favicons?sz=32&domain=' + h)}" alt="" loading="lazy" referrerpolicy="no-referrer">`;
}
function sideRow(type, id, icon, name, n, extra = '', cls = '') {
  const on = page === 'feed' && V.type === type && V.id === id;
  return `<button class="nv ${on ? 'on' : ''} ${cls}" data-v="${type}" data-id="${esc(id)}" ${on ? 'aria-current="true"' : ''} ${extra}>${icon}<span>${esc(name)}</span>${num(n)}</button>`;
}
function drawSide() {
  const q = sideFilter.toLowerCase(), scroll = $('#side').scrollTop;
  const feedRow = (f, deep) => sideRow('feed', f.url, favicon(f), f.title || hostOf(f.url), C.feeds[f.url],
    `draggable="true" data-drag="feed" style="--d:${deep}${f.color ? ';--lab:' + COLORS[f.color] : ''}" title="${esc(f.error ? 'Не загружается: ' + f.error : f.title || f.url)}"`,
    (f.error ? 'bad ' : '') + (f.paused ? 'paused ' : '') + (f.color ? 'lab' : ''));
  const live = feeds.filter(f => !f.arch);
  const byName = (a, b) => (b.star || 0) - (a.star || 0) || (a.title || a.url).localeCompare(b.title || b.url);
  const walk = (id, deep) => kidsOf(id).map(d => {
    const inside = live.filter(f => f.dir === d.id).sort(byName);
    return `<div class="dir" data-dir="${d.id}"><div class="dirrow ${d.color ? 'lab' : ''}" style="--d:${deep}${d.color ? ';--lab:' + COLORS[d.color] : ''}"><button class="tw" data-act="twist" data-id="${d.id}" aria-label="${d.open ? 'Свернуть' : 'Развернуть'}" aria-expanded="${!!d.open}">${ic('right')}</button>${sideRow('dir', d.id, ic(d.open ? 'folderopen' : 'folder'), d.name, unreadOf(feedsIn(d.id)), 'draggable="true" data-drag="dir"')}</div>
${d.open ? `<div class="dirin">${walk(d.id, deep + 1)}${inside.map(f => feedRow(f, deep + 1)).join('')}</div>` : ''}</div>`;
  }).join('');
  const stars = live.filter(f => f.star).sort(byName);
  const tree = q ? live.filter(f => (f.title + ' ' + f.url).toLowerCase().includes(q)).sort(byName).map(f => feedRow(f, 0)).join('') || '<p class="meta pad">Нет такой подписки.</p>'
    : walk('', 0) + live.filter(f => !dirById(f.dir)).sort(byName).map(f => feedRow(f, 0)).join('');
  $('#side').innerHTML = `<div class="grp">${SMART.map(([id, name, icon]) => sideRow('smart', id, ic(icon), name, smartCount(id))).join('')}</div>
${set.topics.length ? `<div class="grp"><h3>Темы</h3>${set.topics.map(t => sideRow('topic', t.id, ic('topic'), t.name, 0)).join('')}</div>` : ''}
${stars.length && !q ? `<div class="grp"><h3>Избранные источники</h3>${stars.map(f => feedRow(f, 0)).join('')}</div>` : ''}
<div class="grp tree" data-dir=""><h3>Подписки<span><button class="ib s" data-act="newdir" title="Новая папка" aria-label="Новая папка">${ic('folder')}</button><button class="ib s" data-page="subs" title="Добавить подписку" aria-label="Добавить подписку">${ic('add')}</button></span></h3>
${live.length > 12 ? `<label class="mini">${ic('search')}<input id="sfind" type="search" placeholder="Найти подписку" aria-label="Найти подписку" value="${esc(sideFilter)}"></label>` : ''}${tree}</div>
<div class="grp">${PAGES.map(([id, name, icon]) => `<button class="nv ${page === id ? 'on' : ''}" data-page="${id}">${ic(icon)}<span>${name}</span></button>`).join('')}</div>`;
  $('#side').scrollTop = scroll;
}
function drawFrame() {
  document.body.dataset.page = page;
  document.body.dataset.view = viewMode();
  document.body.classList.toggle('noside', !set.side);
  $('#views').innerHTML = VIEWS.filter(v => v[0] !== 'three' || wide()).map(([id, name]) => `<button class="ib ${viewMode() === id ? 'on' : ''}" data-act="view" data-id="${id}" title="${name}" aria-label="${name}" aria-pressed="${viewMode() === id}">${ic(id)}</button>`).join('');
  $('#nav').innerHTML = [['feed', 'Лента', 'all'], ['paper', 'Газета', 'paper'], ['subs', 'Подписки', 'subs'], ['games', 'Игры', 'games'], ['settings', 'Настройки', 'settings']].map(([id, name, icon]) => `<button data-page="${id}" class="${page === id ? 'on' : ''}">${ic(icon)}<span>${name}</span></button>`).join('');
  $('#gear').classList.toggle('on', page === 'settings');
}
function drawBusy() {
  $('#refresh').classList.toggle('spin', busy); $('#refresh').disabled = busy;
  const b = $('#bar'); b.hidden = !busy; if (progress) b.style.width = Math.round(100 * progress.n / progress.all) + '%';
}

/* ---------- что показать ---------- */
const topicQuery = t => Rules.split(t.words).map(Rules.ftsQuery).filter(Boolean).map(x => '(' + x + ')').join(' OR ');
function viewName() {
  if (query) return 'Поиск: ' + query;
  return V.type === 'smart' ? SMART.find(s => s[0] === V.id)[1] : V.type === 'dir' ? dirById(V.id)?.name || 'Папка' : V.type === 'topic' ? set.topics.find(t => t.id === V.id)?.name || 'Тема' : feedBy(V.id)?.title || hostOf(V.id);
}
function where() {
  const live = () => feeds.filter(f => !f.arch).map(f => f.url);
  const base = {view: 'all', day: dayStart(), unread: set.unreadOnly && !query ? 1 : 0};
  if (query) return {...base, view: 'search', q: query, feeds: V.type === 'feed' ? [V.id] : V.type === 'dir' ? feedsIn(V.id).map(f => f.url) : null};
  if (V.type === 'feed') return {...base, feeds: [V.id]};
  if (V.type === 'dir') return {...base, feeds: feedsIn(V.id).filter(isLive).map(f => f.url)};
  if (V.type === 'topic') return {...base, match: topicQuery(set.topics.find(t => t.id === V.id) || {words: ''}) || '"—"'};
  if (V.id === 'top') return {...base, view: 'unread', from: Date.now() - DAY, feeds: live()};
  return {...base, view: V.id, unread: ['fav', 'later', 'archive'].includes(V.id) ? 0 : base.unread, feeds: ['fav', 'later', 'archive'].includes(V.id) ? null : live()};
}
const PAGE = 60;
async function loadList(reset = true) {
  if (!reset && (ended || loadingMore)) return;
  const run = reset ? ++listRun : listRun;
  loadingMore = true;
  const w = where(), sort = V.id === 'top' && !query ? 'new' : set.sort, last = rows.at(-1);
  const limit = V.id === 'top' && !query ? 600 : PAGE;
  let got = [];
  try { got = await DB.list({...w, sort, limit, offset: reset ? 0 : rows.length, after: reset || sort !== 'new' ? null : {date: last.date, id: last.id}}); }
  catch (e) { toast('Список не прочитался: ' + e.message); }
  if (run !== listRun) return;
  loadingMore = false;
  const from = reset ? 0 : shown.length;
  rows = reset ? got : rows.concat(got);
  ended = got.length < limit || limit === 600;
  shown = groupStories(rows);
  if (V.id === 'top' && !query) shown = topStories(shown);
  if (page !== 'feed') return;
  if (reset) { cur = -1; drawList(); } else {
    // при склейке новых записей с прежними порядок не меняется, поэтому дорисовываем только хвост
    $('#list').insertAdjacentHTML('beforeend', shown.slice(from).map((it, k) => rowHtml(it, from + k)).join(''));
    watchCovers(); drawTail();
  }
}
const timeOf = d => { const x = new Date(d), now = Date.now(); return now - d < 3600000 && d <= now ? Math.max(1, Math.round((now - d) / 60000)) + ' мин' : d >= dayStart() ? x.toLocaleTimeString('ru-RU', {hour: '2-digit', minute: '2-digit'}) : x.toLocaleDateString('ru-RU', {day: 'numeric', month: 'short', year: x.getFullYear() === new Date().getFullYear() ? undefined : 'numeric'}); };
const isYT = it => it.link.match(/(?:youtube\.com\/(?:watch\?v=|shorts\/)|youtu\.be\/)([\w-]{11})/);
function mark(text) {
  let out = esc(text);
  const list = query ? Rules.norm(query).match(/[\p{L}\p{N}]{2,}/gu) || [] : words().map(w => w.replace(/^=/, ''));
  for (const w of list) out = out.replace(new RegExp('(' + esc(w).replace(/[.*+?^${}()|[\]\\]/g, '\\$&').replace(/е/g, '[её]') + ')(?![^<&]*[>;])', 'gi'), '<mark>$1</mark>');
  return out;
}
const srcName = it => feedBy(it.feed)?.title || hostOf(it.feed);
const act = (a, icon, title, on) => `<button class="ib s ${on ? 'on' : ''}" data-act="${a}" title="${title}" aria-label="${title}" ${on === undefined ? '' : `aria-pressed="${!!on}"`}>${ic(icon)}</button>`;
function rowHtml(it, n) {
  const f = feedBy(it.feed), yt = isYT(it), mode = viewMode(), dup = dups.get(it);
  const cls = `row ${it.read ? 'read' : ''} ${it.important ? 'hit' : ''} ${n === cur ? 'cur' : ''} ${f?.color ? 'lab' : ''}`, style = f?.color ? ` style="--lab:${COLORS[f.color]}"` : '';
  const flags = (it.fav ? ic('staron') : '') + (it.later ? ic('lateron') : '') + (it.noted ? ic('notes') : '') + (it.audio ? ic('speak') : '');
  const meta = `<span class="meta">${f ? favicon(f) : ''}<span class="src">${esc(srcName(it))}</span><time>${timeOf(it.date)}</time>${flags}${dup ? `<span class="more1">ещё ${dup.length}</span>` : ''}</span>`;
  const title = `<a class="title" href="${esc(it.link || '#')}" data-act="open">${mark(it.title)}</a>`;
  const tools = `<span class="tools">${act('read1', it.read ? 'readon' : 'read', it.read ? 'Снова непрочитано' : 'Прочитано')}${act('fav', it.fav ? 'staron' : 'star', it.fav ? 'Убрать из избранного' : 'В избранное', !!it.fav)}${act('later', it.later ? 'lateron' : 'later', it.later ? 'Убрать из «Позже»' : 'Прочитать позже', !!it.later)}${act('menu', 'more', 'Ещё действия')}</span>`;
  const ex = it.excerpt && !Rules.norm(it.excerpt).startsWith(Rules.norm(it.title).slice(0, 60)) ? it.excerpt : '';
  if (mode === 'compact') return `<article class="${cls}"${style} data-n="${n}">${title}${meta}${tools}</article>`;
  const pic = set.images ? coverHtml(it, yt, f, mode) : '';
  if (mode === 'three') return `<article class="${cls}"${style} data-n="${n}"><div class="tx">${meta}${title}${ex ? `<p>${esc(ex.slice(0, 160))}</p>` : ''}</div>${pic}${tools}</article>`;
  return `<article class="${cls} ${n === 0 && pic && wide() ? 'lead' : ''}"${style} data-n="${n}">${pic}<div class="tx">${title}${ex ? `<p>${esc(ex)}</p>` : ''}${meta}</div>${tools}</article>`;
}
function emptyHtml() {
  if (!feeds.some(f => !isSpecial(f.url)) && V.type === 'smart' && V.id === 'all' && !query)
    return `<div class="empty"><h2>Подписок пока нет</h2><p>Добавьте свои сайты или начните с готового набора: Казахстан, мир, технологии, наука.</p><div class="line"><button class="main" data-act="starter">Добавить стартовый набор</button><button data-page="subs">Выбрать самому</button></div></div>`;
  const t = query ? 'Ничего не нашлось. Попробуйте одно слово или другую форму.' : busy ? 'Загружаю ленты…'
    : {unread: 'Всё прочитано.', today: 'Сегодня новых записей ещё не было.', fav: 'Нажмите на звёздочку у статьи, и она останется здесь навсегда.', later: 'Нажмите на часы у статьи, чтобы отложить её сюда.', important: words().length || set.rules.some(r => r.act === 'important') ? 'Пока ни одна запись не совпала с вашими словами и правилами.' : 'Сюда попадают записи с «моими словами» и по правилам. Впишите слова: Настройки, «Фильтры».', top: 'За последние сутки непрочитанного нет.', archive: 'Архив пуст. В архив статью отправляет меню «Ещё действия».'}[V.type === 'smart' ? V.id : ''] || (set.unreadOnly ? 'Непрочитанного здесь нет.' : 'Записей пока нет.');
  const err = V.type === 'feed' && feedBy(V.id)?.error;
  return `<div class="empty"><p>${esc(err ? 'Лента не загружается: ' + err + '.' : t)}</p>${err ? '<button data-act="retry1">Проверить ещё раз</button>' : ''}</div>`;
}
function headHtml() {
  const f = V.type === 'feed' && !query ? feedBy(V.id) : null, fixed = ['top'].includes(V.id);
  return `<div id="lhead"><h2>${esc(viewName())}</h2><span class="acts">${f ? act('editfeed', 'edit', 'Настроить подписку') : V.type === 'dir' && !query ? act('editdir', 'edit', 'Настроить папку') : ''}
${query ? `<button data-act="savetopic">Следить за темой</button>` : ''}${fixed ? '' : act('unreadonly', 'filter', 'Только непрочитанное', set.unreadOnly) + act('sort', 'sort', 'Порядок записей')}${act('speakall', 'speak', 'Озвучить подряд')}${act('readall', 'checkall', 'Отметить всё прочитанным')}</span></div>`;
}
function drawList() {
  const m = $('#main');
  m.innerHTML = headHtml() + `<div id="list" class="${viewMode()}" role="feed">${shown.map(rowHtml).join('') || emptyHtml()}</div><div id="tail"></div>`;
  m.scrollTop = 0; watchCovers(); drawTail();
}
const tailWatch = new IntersectionObserver(l => { if (l.some(e => e.isIntersecting)) loadList(false); }, {rootMargin: '900px'});
function drawTail() { const t = $('#tail'); if (!t) return; tailWatch.disconnect(); t.textContent = ended && shown.length > 20 ? 'Это всё.' : ''; if (!ended) tailWatch.observe(t); }
function redrawRow(it) {
  const n = shown.indexOf(it), el = n >= 0 && page === 'feed' && $(`#list [data-n="${n}"]`);
  if (el) { el.outerHTML = rowHtml(it, n); watchCovers(); }
}
function redrawRows() { if (page === 'feed') shown.forEach((it, n) => { const el = $(`#list [data-n="${n}"]`); if (el && el.classList.contains('read') !== !!it.read) el.classList.toggle('read', !!it.read); }); }

/* ---------- действия с записями ---------- */
const withDups = it => [it, ...(dups.get(it) || [])];
async function setItem(it, patch, group) {
  const list = group ? withDups(it) : [it];
  for (const i of list) Object.assign(i, patch);
  if (reading && reading.it !== it && reading.it.id === it.id) Object.assign(reading.it, patch);
  redrawRow(it);
  await DB.mark({ids: list.map(i => i.id), set: patch});
  if ('fav' in patch || 'later' in patch || 'read' in patch) syncTouch();
  recount();
}
const markRead = (it, value = true) => setItem(it, {read: value ? 1 : 0}, true);
async function toggle(it, k) {
  const on = it[k] ? 0 : 1;
  await setItem(it, {[k]: on});
  if (on && (k === 'fav' || k === 'later')) keepOffline(it);
  toast({fav: ['Убрано из избранного', 'В избранном'], later: ['Убрано из «Позже»', 'Отложено в «Прочитать позже»'], archived: ['Возвращено в ленту', 'В архиве'], important: ['Пометка снята', 'Помечено важным']}[k][on]);
}
async function readAll() {
  const w = where(), n = await DB.count({...w, unread: 1});
  if (!n) return toast('Непрочитанного здесь нет');
  if (n > 200 && !await ask(`Отметить прочитанными ${plural(n, 'запись', 'записи', 'записей')}?`, viewName(), 'Отметить')) return;
  const ids = await DB.ids({...w, unread: 1});
  await DB.mark({ids, set: {read: 1}});
  for (const r of rows) r.read = 1;
  redrawRows(); recount(); syncTouch();
  toast('Прочитано: ' + n, {label: 'Отменить', run: async () => { await DB.mark({ids, set: {read: 0}}); recount(); loadList(); }});
}

/* ---------- окна ---------- */
function dialog(html, wire) {
  const d = $('#dlg'); d.innerHTML = `<form method="dialog">${html}</form>`; d.returnValue = ''; d.showModal(); wire?.(d);
  return new Promise(ok => d.onclose = () => ok(d.returnValue));
}
const ask = async (title, text, yes = 'Да') => await dialog(`<h2>${esc(title)}</h2>${text ? `<p>${esc(text)}</p>` : ''}<div class="line end"><button value="">Отмена</button><button class="main" value="ok">${esc(yes)}</button></div>`) === 'ok';
async function askText(title, value = '', yes = 'Сохранить', hint = '') {
  let v = '';
  const r = await dialog(`<h2>${esc(title)}</h2>${hint ? `<p class="meta">${esc(hint)}</p>` : ''}<input name="v" value="${esc(value)}" aria-label="${esc(title)}" autofocus><div class="line end"><button value="" type="button" data-close>Отмена</button><button class="main" value="ok">${esc(yes)}</button></div>`,
    d => { d.querySelector('[data-close]').onclick = () => d.close(''); d.querySelector('input').select(); d.querySelector('form').onsubmit = () => { v = d.querySelector('input').value.trim(); }; });
  return r === 'ok' ? v : null;
}
function popup(anchor, list) {
  const p = $('#pop'), r = anchor.getBoundingClientRect();
  p.innerHTML = list.filter(Boolean).map((x, i) => x === '-' ? '<hr>' : `<button role="menuitem" data-i="${i}" class="${x.on ? 'on' : ''}">${ic(x.icon || 'right')}<span>${esc(x.name)}</span></button>`).join('');
  const items = list.filter(Boolean);
  p.hidden = false; p.style.left = '0'; p.style.top = '0';
  const w = p.offsetWidth, h = p.offsetHeight;
  p.style.left = Math.max(8, Math.min(r.right - w, innerWidth - w - 8)) + 'px';
  p.style.top = (r.bottom + h + 8 > innerHeight ? Math.max(8, r.top - h - 4) : r.bottom + 4) + 'px';
  p.onclick = e => { const b = e.target.closest('[data-i]'); if (b) { p.hidden = true; items[b.dataset.i].run(); } };
  p.querySelector('button')?.focus();
}
function itemMenu(btn, it) {
  popup(btn, [
    it.link && {icon: 'open', name: 'Открыть на сайте', run: () => { openLink(it.link); markRead(it); }},
    it.link && {icon: 'link', name: 'Скопировать ссылку', run: () => copyText(it.link)},
    {icon: 'share', name: 'Поделиться', run: () => shareItem(it)},
    {icon: 'speak', name: 'Озвучить', run: async () => { speak([await withHtml(it)]); markRead(it); }},
    '-',
    {icon: 'important', name: it.important ? 'Снять пометку «Важное»' : 'Пометить важным', run: () => toggle(it, 'important')},
    {icon: it.archived ? 'unarchive' : 'archive', name: it.archived ? 'Вернуть в ленту' : 'В архив', run: async () => { await toggle(it, 'archived'); dropRow(it); }},
    {icon: 'eyeoff', name: 'Скрыть запись', run: async () => { await setItem(it, {hidden: 1}); dropRow(it); toast('Запись скрыта', {label: 'Вернуть', run: async () => { await setItem(it, {hidden: 0}); loadList(); }}); }},
    '-',
    feedBy(it.feed) && {icon: 'rss', name: 'Все записи: ' + srcName(it), run: () => go('feed', it.feed)},
    {icon: 'checkall', name: 'Прочитано всё, что старше', run: async () => { const ids = await DB.ids({...where(), unread: 1, to: it.date}); await DB.mark({ids, set: {read: 1}}); recount(); loadList(); toast('Прочитано: ' + ids.length); }}]);
}
function dropRow(it) { const n = shown.indexOf(it); if (n >= 0) $(`#list [data-n="${n}"]`)?.classList.add('gone'); }
const copyText = t => navigator.clipboard.writeText(t).then(() => toast('Скопировано'), () => toast('Скопировать не удалось'));
function shareItem(it) { if (navigator.share && !window.Win) navigator.share({title: it.title, url: it.link || undefined}).catch(() => {}); else copyText(it.title + '\n' + it.link); }
function openLink(url) { const u = safeUrl(url); if (!u) return; if (window.Win) Win.open(u); else window.open(u, '_blank', 'noopener'); }

/* ---------- переходы ---------- */
function go(type, id) { page = 'feed'; V = {type, id}; query = ''; $('#search').value = ''; closeSide(); if (!wide() || viewMode() !== 'three') closeReader(true); render(); }
function openPage(p) { page = p; closeSide(); closeReader(true); render(); $('#main').scrollTop = 0; }
const closeSide = () => { document.body.classList.remove('sideopen'); $('#shade').hidden = true; };
const PAGE_HTML = () => ({subs: pageSubs, games: pageGames, sites: pageSites, mine: pageMine, settings: pageSettings, notes: pageNotes, paper: pagePaper, stats: pageStats});
function render() {
  drawFrame(); drawSide();
  if (page === 'feed') { loadList(); return; }
  const m = $('#main'), y = m.scrollTop, same = m.dataset.p === page;
  m.innerHTML = `<div class="pg pg-${page}">${PAGE_HTML()[page]()}</div>`; m.dataset.p = page;
  $$('select[data-set]').forEach(s => s.value = String(set[s.dataset.set]));
  if (page === 'settings') window.MMAccount?.mount('#account');
  m.scrollTop = same ? y : 0;
}
function theme() {
  const dark = set.theme === 'dark' || (set.theme === 'auto' && matchMedia('(prefers-color-scheme: dark)').matches), r = document.documentElement;
  Object.assign(r.dataset, {theme: dark ? 'dark' : 'light', skin: set.skin, glass: set.glass, face: set.face});
  r.style.setProperty('--fs', +set.font || 1); r.style.setProperty('--lead', +set.lead || 1.6); r.style.setProperty('--rw', (+set.width || 700) + 'px'); r.style.setProperty('--lw', (+set.listWidth || 400) + 'px');
  document.body.style.zoom = window.Win ? '' : +set.zoom === 1 ? '' : set.zoom;
  $('meta[name=theme-color]').content = getComputedStyle(r).getPropertyValue('--bg').trim();
  window.Win?.look?.({dark, zoom: +set.zoom || 1, bg: getComputedStyle(r).getPropertyValue('--bg').trim(), mica: set.skin !== 'classic'});
}
const applyFont = theme;

/* ---------- события ---------- */
document.addEventListener('click', async e => {
  if (!$('#pop')) return; // вкладка уступила базу другой
  if (!$('#pop').hidden && !e.target.closest('#pop')) $('#pop').hidden = true;
  const a = e.target.closest('a[href]');
  if (a && window.Win && /^https?:/.test(a.getAttribute('href')) && !a.dataset.act) { e.preventDefault(); return openLink(a.href); }
  const t = e.target.closest('button,a,[data-act]'); if (!t) {
    const row = e.target.closest('#list .row'); if (row && !getSelection().toString()) openItem(+row.dataset.n);
    return;
  }
  const d = t.dataset;
  if (t.id === 'menu') { if (wide()) { set.side = !set.side; saveSet(); drawFrame(); } else { document.body.classList.add('sideopen'); $('#shade').hidden = false; } return; }
  if (t.id === 'refresh') return feeds.length ? refresh(feeds, {}) : toast('Сначала добавьте подписки');
  if (d.page) { e.preventDefault(); return d.page === 'feed' && page === 'feed' ? go('smart', 'all') : openPage(d.page); }
  if (d.v) return go(d.v, d.id);
  const row = t.closest('#list [data-n]'), it = row && shown[row.dataset.n];
  switch (d.act) {
    case 'twist': { const x = dirById(d.id); x.open = !x.open; save('dirs', dirs); drawSide(); break; }
    case 'newdir': { const n = await askText('Новая папка', '', 'Создать'); if (n) { addDir(n); drawSide(); } break; }
    case 'view': set.view = d.id; saveSet(); if (page !== 'feed') page = 'feed'; closeReader(true); render(); break;
    case 'open': if (it) { if (e.ctrlKey || e.metaKey) { e.preventDefault(); openLink(it.link); markRead(it); break; } e.preventDefault(); openItem(+row.dataset.n); } break;
    case 'read1': markRead(it, !it.read); break;
    case 'fav': case 'later': if (it) toggle(it, d.act); break;
    case 'menu': if (it) itemMenu(t, it); break;
    case 'readall': readAll(); break;
    case 'speakall': speak(await Promise.all(shown.slice(0, 30).map(withHtml))); break;
    case 'unreadonly': set.unreadOnly = !set.unreadOnly; saveSet(); loadList(); break;
    case 'sort': popup(t, [['new', 'Сначала новые'], ['old', 'Сначала старые'], ['important', 'Сначала важные'], ['unread', 'Сначала непрочитанные'], ['source', 'По источникам']].map(([k, name]) => ({name, icon: set.sort === k ? 'checkall' : 'sort', on: set.sort === k, run: () => { set.sort = k; saveSet(); loadList(); }}))); break;
    case 'savetopic': { const n = await askText('Следить за темой', query, 'Следить', 'Тема появится слева. Можно вписать несколько слов через запятую.'); if (n) { set.topics.push({id: 't' + Date.now().toString(36), name: n.split(',')[0], words: n}); saveSet(); go('topic', set.topics.at(-1).id); } break; }
    case 'starter': for (const c of STARTER) addFeed(c[2], c[0], c[1], addDir(c[0]).id); render(); refresh(); break;
    case 'retry1': { const f = feedBy(V.id); if (f) { await refresh([f]); loadList(); } break; }
    case 'editfeed': editFeeds([feedBy(d.url || V.id)]); break;
    case 'editdir': editDir(dirById(d.id || V.id)); break;
  }
});
$('#shade').addEventListener('click', closeSide);
let typing;
$('#search').addEventListener('input', e => { clearTimeout(typing); typing = setTimeout(() => { query = e.target.value.trim(); if (page !== 'feed') { page = 'feed'; drawFrame(); drawSide(); } if (viewMode() !== 'three') closeReader(true); loadList(); }, 220); });
document.addEventListener('input', e => { if (e.target.id === 'sfind') { sideFilter = e.target.value; const p = e.target.selectionStart; drawSide(); const i = $('#sfind'); i?.focus(); i?.setSelectionRange(p, p); } });
document.addEventListener('contextmenu', e => {
  const row = e.target.closest('#list [data-n]'); if (row && !getSelection().toString()) { e.preventDefault(); return itemMenu(at(e), shown[row.dataset.n]); }
  const nv = e.target.closest('#side [data-v]'); if (!nv) return;
  if (nv.dataset.v === 'feed') { e.preventDefault(); feedMenu(at(e), feedBy(nv.dataset.id)); }
  if (nv.dataset.v === 'dir') { e.preventDefault(); dirMenu(at(e), dirById(nv.dataset.id)); }
  if (nv.dataset.v === 'topic') { e.preventDefault(); popup(at(e), [{icon: 'delete', name: 'Не следить за темой', run: () => { set.topics = set.topics.filter(x => x.id !== nv.dataset.id); saveSet(); go('smart', 'all'); }}]); }
});
const at = e => ({getBoundingClientRect: () => ({left: e.clientX, right: e.clientX + 200, top: e.clientY, bottom: e.clientY})});

/* ---------- перетаскивание ---------- */
let drag = null;
document.addEventListener('dragstart', e => { const el = e.target.closest?.('[data-drag]'); if (!el) return; drag = {kind: el.dataset.drag, id: el.dataset.id}; e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', el.dataset.id); });
const dropDir = e => drag && e.target.closest?.('#side [data-dir]');
document.addEventListener('dragover', e => { const el = dropDir(e); $$('#side .drop').forEach(x => x !== el && x.classList.remove('drop')); if (!el) return; e.preventDefault(); el.classList.add('drop'); });
document.addEventListener('drop', e => {
  const el = dropDir(e); if (!el) return;
  e.preventDefault();
  const to = el.dataset.dir;
  if (drag.kind === 'feed') { const f = feedBy(drag.id); f.dir = to; f.cat = catOf(f); save('feeds', feeds); toast('Перемещено: ' + (to ? dirById(to).name : 'без папки')); }
  else if (!moveDir(drag.id, to)) toast('Папку нельзя положить в саму себя');
  drag = null; drawSide();
});
document.addEventListener('dragend', () => { drag = null; $$('#side .drop').forEach(x => x.classList.remove('drop')); });

/* ---------- клавиши ---------- */
addEventListener('keydown', e => {
  if (e.key === 'Escape') { if (!$('#pop').hidden) { $('#pop').hidden = true; return; } if (document.body.classList.contains('sideopen')) return closeSide(); }
  if (e.ctrlKey && e.key.toLowerCase() === 'f' && !$('#dlg').open) { e.preventDefault(); if (reading) return readerFind(); return $('#search').focus(); }
  if (e.ctrlKey || e.altKey || e.metaKey || /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName) || $('#dlg').open) return;
  const it = reading?.it || shown[cur], step = n => { const to = Math.max(0, Math.min(shown.length - 1, cur + n)); if (shown[to] && page === 'feed') openItem(to, true); };
  const k = {j: () => step(1), k: () => step(-1), 'о': () => step(1), 'л': () => step(-1), n: () => step(1), p: () => step(-1), ArrowDown: () => viewMode() === 'three' && !e.target.closest?.('#reader') ? step(1) : 0, ArrowUp: () => viewMode() === 'three' && !e.target.closest?.('#reader') ? step(-1) : 0,
    s: () => it && toggle(it, 'fav'), 'ы': () => it && toggle(it, 'fav'), l: () => it && toggle(it, 'later'), 'д': () => it && toggle(it, 'later'), m: () => it && markRead(it, !it.read), 'ь': () => it && markRead(it, !it.read),
    o: () => it && openLink(it.link), 'щ': () => it && openLink(it.link), r: () => refresh(), 'к': () => refresh(), '/': () => $('#search').focus(), f: () => reading && fullReader(), 'а': () => reading && fullReader()}[e.key];
  if (k && k() !== 0) e.preventDefault();
});
let wasWide = wide();
addEventListener('resize', () => { if (wide() !== wasWide) { wasWide = wide(); closeSide(); render(); if (reading) drawBar(); } });
document.addEventListener('pointerdown', e => {
  if (!e.target.closest('#split')) return;
  const x0 = e.clientX, w0 = +set.listWidth, z = +set.zoom && !window.Win ? +set.zoom : 1;
  const move = ev => { set.listWidth = Math.max(300, Math.min(640, w0 + (ev.clientX - x0) / z)); document.documentElement.style.setProperty('--lw', set.listWidth + 'px'); };
  const up = () => { removeEventListener('pointermove', move); saveSet(); };
  addEventListener('pointermove', move); addEventListener('pointerup', up, {once: true}); e.preventDefault();
});
