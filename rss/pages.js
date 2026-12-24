'use strict';
/* Страницы: подписки, статистика, заметки, своя лента, настройки. */

/* ---------- подписки ---------- */
let picked = new Set(), subsQ = '', subsShow = 'all';
const dirOptions = sel => { const out = []; (function walk(id, deep) { for (const d of kidsOf(id)) { out.push(`<option value="${d.id}" ${d.id === sel ? 'selected' : ''}>${'  '.repeat(deep)}${esc(d.name)}</option>`); walk(d.id, deep + 1); } })('', 0); return `<option value="">Без папки</option>` + out.join(''); };
const EVERY = [[15, '15 минут'], [30, '30 минут'], [60, 'час'], [180, '3 часа'], [720, '12 часов'], [1440, 'сутки'], [0, 'только вручную']];
const everyName = f => f.every == null ? 'как у всех' : EVERY.find(e => e[0] === f.every)?.[1] || f.every + ' мин';
function subsList() {
  const q = subsQ.toLowerCase();
  return feeds.filter(f => (!q || (f.title + ' ' + f.url).toLowerCase().includes(q)) && {all: !f.arch, bad: f.error && !f.arch, paused: f.paused && !f.arch, arch: f.arch, star: f.star}[subsShow])
    .sort((a, b) => (a.title || a.url).localeCompare(b.title || b.url));
}
function subsTable() {
  const list = subsList();
  return `<div class="bulk" ${picked.size ? '' : 'hidden'}><b>Выбрано: ${picked.size}</b>
<button data-bulk="dir">${ic('folder')}В папку</button><button data-bulk="every">${ic('refresh')}Частота</button><button data-bulk="color">${ic('topic')}Цвет</button><button data-bulk="pause">${ic('pause')}Пауза</button><button data-bulk="arch">${ic('archive')}В архив</button><button data-bulk="del">${ic('delete')}Удалить</button></div>
<table class="tbl"><thead><tr><th><input type="checkbox" data-pick="*" aria-label="Выбрать все" ${list.length && list.every(f => picked.has(f.url)) ? 'checked' : ''}></th><th>Источник</th><th>Папка</th><th>Обновление</th><th>Непрочитано</th><th></th></tr></thead><tbody>
${list.map(f => `<tr class="${f.color ? 'lab' : ''} ${f.paused ? 'paused' : ''}" ${f.color ? `style="--lab:${COLORS[f.color]}"` : ''}><td><input type="checkbox" data-pick="${esc(f.url)}" ${picked.has(f.url) ? 'checked' : ''} aria-label="Выбрать ${esc(f.title || f.url)}"></td>
<td>${favicon(f)}<button class="lnk" data-v="feed" data-id="${esc(f.url)}">${esc(f.title || hostOf(f.url))}</button>${f.star ? ic('staron') : ''}<div class="meta">${esc(FeedLite.isGame(f.url) ? gameLabel(f.url) : f.url)}</div>${f.error ? `<div class="err">${ic('error')} ${esc(f.error)}</div>` : ''}</td>
<td>${esc(dirById(f.dir)?.name || '')}</td><td>${f.arch ? 'в архиве' : f.paused ? 'на паузе' : esc(everyName(f))}${f.ok ? `<div class="meta">${timeOf(f.ok)}</div>` : ''}</td><td class="r">${C.feeds[f.url] || ''}</td><td><button class="ib s" data-fmenu="${esc(f.url)}" aria-label="Действия: ${esc(f.title || f.url)}">${ic('more')}</button></td></tr>`).join('')}
</tbody></table>${list.length ? '' : '<p class="meta">Здесь пусто.</p>'}`;
}
function pageSubs() {
  const cat = Object.entries(CATALOG).map(([name, list]) => { const free = list.filter(x => !feedBy(x[1])).length;
    return `<details class="card" data-cat="${esc(name)}"><summary>${esc(name)} <span class="meta">${free ? plural(free, 'источник', 'источника', 'источников') : 'всё добавлено'}</span></summary>${list.map(([t, u], n) => `<div class="line"><span class="grow">${esc(t)}</span>${feedBy(u) ? '<span class="meta">добавлено</span>' : `<button data-preset="${esc(name)}|${n}">Добавить</button>`}</div>`).join('')}${free > 1 ? `<button data-preset="${esc(name)}|*">Добавить весь раздел</button>` : ''}</details>`; }).join('');
  return `<h2>Подписки</h2><form id="add" class="card"><label for="url">Адрес сайта или ленты, канал YouTube, репозиторий GitHub или слова для поиска новостей</label><div class="line"><input id="url" class="grow" required placeholder="https://"><select id="adir" aria-label="Папка">${dirOptions(kidsOf('')[0]?.id)}</select><button class="main">Подписаться</button></div></form>
${searchBlock()}
<h2>Каталог источников</h2><div class="cols">${cat}</div>
<h2>Мои подписки <span class="meta">${feeds.filter(f => !f.arch).length}</span></h2>
<div class="line"><input id="sq" type="search" class="grow" placeholder="Найти подписку" aria-label="Найти подписку" value="${esc(subsQ)}"><select id="sshow" aria-label="Какие показать">${[['all', 'Все действующие'], ['star', 'Избранные'], ['bad', 'С ошибками'], ['paused', 'На паузе'], ['arch', 'В архиве']].map(([k, n]) => `<option value="${k}" ${k === subsShow ? 'selected' : ''}>${n}</option>`).join('')}</select></div>
<div id="subs">${subsTable()}</div>
<h2>Перенос подписок (OPML)</h2><div class="line"><button data-act2="opmlout">${ic('save')}Сохранить OPML</button><label class="btn">${ic('upload')}Загрузить OPML<input type="file" id="opml" accept=".opml,.xml,text/xml" hidden></label></div>`;
}
const drawSubs = () => { if (page === 'subs' && $('#subs')) $('#subs').innerHTML = subsTable(); };
function feedsChanged() { save('feeds', feeds); drawSide(); drawSubs(); recount(); }
function feedMenu(btn, f) {
  popup(btn, [{icon: 'refresh', name: 'Обновить', run: async () => { await refresh([f], {full: 1}); drawSubs(); }}, {icon: 'edit', name: 'Настроить', run: () => editFeeds([f])},
    {icon: f.star ? 'staron' : 'star', name: f.star ? 'Убрать из избранных' : 'В избранные источники', run: () => { f.star = f.star ? 0 : 1; feedsChanged(); }},
    {icon: f.paused ? 'play' : 'pause', name: f.paused ? 'Снова обновлять' : 'Поставить на паузу', run: () => { f.paused = f.paused ? 0 : 1; feedsChanged(); }},
    {icon: f.arch ? 'unarchive' : 'archive', name: f.arch ? 'Вернуть из архива' : 'В архив подписок', run: () => { f.arch = f.arch ? 0 : 1; feedsChanged(); }},
    {icon: 'link', name: 'Скопировать адрес ленты', run: () => copyText(f.url)}, f.site && {icon: 'open', name: 'Открыть сайт', run: () => openLink(f.site)}, '-',
    {icon: 'delete', name: 'Удалить', run: () => deleteFeeds([f])}]);
}
async function deleteFeeds(list) {
  if (!await ask(list.length === 1 ? `Удалить «${list[0].title || hostOf(list[0].url)}»?` : `Удалить ${plural(list.length, 'подписку', 'подписки', 'подписок')}?`, 'Избранное, отложенное и статьи с заметками останутся.', 'Удалить')) return;
  await removeFeeds(list); picked.clear();
  if (V.type === 'feed' && !feedBy(V.id)) V = {type: 'smart', id: 'all'};
  render(); recount();
}
const colorPick = cur => `<div class="colors" role="radiogroup" aria-label="Цветовая метка">${[['', 'нет'], ...Object.entries(COLORS)].map(([k, c]) => `<label style="--lab:${k ? c : 'transparent'}"><input type="radio" name="color" value="${k}" ${k === (cur || '') ? 'checked' : ''}><i title="${k || 'без метки'}"></i></label>`).join('')}</div>`;
async function editFeeds(list) {
  const one = list.length === 1 && list[0]; if (!list[0]) return;
  let data;
  const r = await dialog(`<h2>${one ? 'Подписка' : 'Изменить ' + plural(list.length, 'подписку', 'подписки', 'подписок')}</h2>
${one ? `<label>Название<input name="title" value="${esc(one.title)}"></label><label>Адрес ленты<input name="url" value="${esc(one.url)}" ${isSpecial(one.url) ? 'disabled' : ''}></label>` : ''}
<label>Папка<select name="dir">${one ? '' : '<option value="=" selected>Не менять</option>'}${dirOptions(one?.dir)}</select></label>
<label>Обновлять<select name="every">${one ? '' : '<option value="=" selected>Не менять</option>'}<option value="">Как у всех</option>${EVERY.map(([v, n]) => `<option value="${v}" ${one && one.every === v ? 'selected' : ''}>${v ? 'Раз в ' : ''}${n}</option>`).join('')}</select></label>
<div class="lab0">Цветовая метка</div>${colorPick(one?.color)}
<label class="chk"><input type="checkbox" name="mute" ${one && set.nSkip.includes(one.url) ? 'checked' : ''}>Не присылать уведомления из ${one ? 'этой подписки' : 'этих подписок'}</label>
<label class="chk"><input type="checkbox" name="autofull" ${one?.autofull ? 'checked' : ''}>Сразу загружать статью целиком</label>
${one ? `<p class="meta">${one.ok ? 'Обновлялась ' + new Date(one.ok).toLocaleString('ru-RU') + '.' : 'Ещё не загружалась.'} ${one.error ? 'Ошибка: ' + esc(one.error) + '.' : ''} ${one.old ? 'Сайт переехал, прежний адрес: ' + esc(one.old) : ''}</p>` : ''}
<div class="line end"><button value="">Отмена</button><button class="main" value="ok">Сохранить</button></div>`, d => { d.querySelector('form').onsubmit = () => { data = Object.fromEntries(new FormData(d.querySelector('form'))); }; });
  if (r !== 'ok') return;
  for (const f of list) {
    if (data.dir !== '=') { f.dir = data.dir; f.cat = catOf(f); }
    if (data.every !== '=') { if (data.every === '') delete f.every; else f.every = +data.every; f.next = 0; }
    if (one || data.color) f.color = data.color;
    if (one || data.autofull) f.autofull = data.autofull ? 1 : 0;
    set.nSkip = set.nSkip.filter(u => u !== f.url); if (data.mute) set.nSkip.push(f.url);
  }
  if (one) {
    one.title = data.title.trim() || one.title;
    const u = data.url && safeUrl(data.url);
    if (u && u !== one.url) { if (feedBy(u)) toast('Такая подписка уже есть'); else { await DB.renameFeed({from: one.url, to: u}); if (V.id === one.url) V.id = u; one.url = u; one.etag = one.lastmod = ''; refresh([one], {full: 1}); } }
  }
  saveSet(); feedsChanged(); if (page === 'feed') loadList();
}
function dirMenu(btn, d) {
  popup(btn, [{icon: 'refresh', name: 'Обновить папку', run: () => refresh(feedsIn(d.id))}, {icon: 'edit', name: 'Настроить', run: () => editDir(d)}, {icon: 'folder', name: 'Вложенная папка', run: async () => { const n = await askText('Папка внутри «' + d.name + '»', '', 'Создать'); if (n) { d.open = true; addDir(n, d.id); drawSide(); } }}, '-', {icon: 'delete', name: 'Удалить папку', run: () => deleteDir(d)}]);
}
async function deleteDir(d) {
  if (!await ask(`Удалить папку «${d.name}»?`, 'Подписки и вложенные папки перейдут на уровень выше, ничего не потеряется.', 'Удалить')) return;
  for (const f of feeds) if (f.dir === d.id) f.dir = d.parent || '';
  for (const x of dirs) if (x.parent === d.id) x.parent = d.parent || '';
  dirs = dirs.filter(x => x !== d); save('dirs', dirs);
  if (V.id === d.id) V = {type: 'smart', id: 'all'};
  save('feeds', feeds); render();
}
async function editDir(d) {
  let data; const inside = new Set(dirTree(d.id));
  const r = await dialog(`<h2>Папка</h2><label>Название<input name="name" value="${esc(d.name)}" required></label><label>Находится в<select name="parent">${dirOptions(d.parent).replace('Без папки', 'Верхний уровень').replace(/<option value="([^"]+)"/g, (m, id) => inside.has(id) ? m + ' disabled' : m)}</select></label><div class="lab0">Цветовая метка</div>${colorPick(d.color)}
<div class="line end"><button value="" formnovalidate>Отмена</button><button class="main" value="ok">Сохранить</button></div>`, x => { x.querySelector('form').onsubmit = () => { data = Object.fromEntries(new FormData(x.querySelector('form'))); }; });
  if (r !== 'ok') return;
  d.name = data.name.trim() || d.name; d.color = data.color; if (data.parent !== (d.parent || '')) moveDir(d.id, data.parent);
  save('dirs', dirs); render();
}

/* ---------- статистика ---------- */
let statData = null;
function pageStats() {
  if (!statData) { Promise.all([DB.stats(), DB.size()]).then(([s, z]) => { statData = {...s, z}; if (page === 'stats') render(); statData = null; }, e => toast(e.message)); return '<h2>Статистика</h2><p class="meta">Считаю…</p>'; }
  const s = statData, by = Object.fromEntries(s.feeds.map(x => [x.feed, x])), tr = Object.fromEntries(s.traffic.map(x => [x.feed, x]));
  const max = Math.max(1, ...s.days.map(d => d.n)), mb = b => b > 1e6 ? (b / 1e6).toFixed(1).replace('.', ',') + ' МБ' : Math.round(b / 1e3) + ' КБ';
  const list = feeds.filter(f => !f.arch).map(f => ({f, ...(by[f.url] || {total: 0, week: 0, month: 0, read: 0, last: 0}), kb: tr[f.url]?.bytes || 0})).sort((a, b) => b.month - a.month);
  return `<h2>Статистика источников</h2><p class="meta">В базе ${plural(s.z.articles, 'статья', 'статьи', 'статей')}, ${mb(s.z.bytes)}.</p>
<div class="chart" role="img" aria-label="Статей по дням за месяц">${s.days.map(d => `<i style="height:${Math.round(100 * d.n / max)}%" title="${d.day}: ${d.n}, прочитано ${d.read}"><u style="height:${d.n ? Math.round(100 * d.read / d.n) : 0}%"></u></i>`).join('')}</div><p class="meta">Статьи по дням за 30 дней; закрашено прочитанное.</p>
<table class="tbl"><thead><tr><th>Источник</th><th>За неделю</th><th>За месяц</th><th>Прочитано</th><th>Последняя</th><th>Трафик</th></tr></thead><tbody>${list.map(x => `<tr><td>${favicon(x.f)}<button class="lnk" data-v="feed" data-id="${esc(x.f.url)}">${esc(x.f.title || hostOf(x.f.url))}</button></td><td class="r">${x.week || 0}</td><td class="r">${x.month || 0}</td><td class="r">${x.total ? Math.round(100 * x.read / x.total) : 0}%</td><td>${x.last ? timeOf(x.last) : 'нет'}${x.last && Date.now() - x.last > 30 * DAY ? '<div class="meta">давно молчит</div>' : ''}</td><td class="r">${x.kb ? mb(x.kb) : ''}</td></tr>`).join('')}</tbody></table>`;
}

/* ---------- заметки ---------- */
let noteData = null;
function pageNotes() {
  if (!noteData) { DB.notes().then(n => { noteData = n; if (page === 'notes') render(); noteData = null; }, e => toast(e.message)); return '<h2>Заметки</h2><p class="meta">Загружаю…</p>'; }
  const by = new Map(); for (const n of noteData) { if (!by.has(n.article)) by.set(n.article, []); by.get(n.article).push(n); }
  return `<h2>Заметки, выделения и закладки</h2>` + ([...by.values()].map(l => `<div class="card"><button class="lnk" data-aid="${l[0].article}"><b>${esc(l[0].title)}</b></button><div class="meta">${esc(srcName(l[0]))}, ${timeOf(l[0].date)}</div>${l.map(n => `<div class="nt ${n.kind}">${n.quote ? `<q>${esc(n.quote)}</q>` : ''}${n.text ? `<p>${esc(n.text)}</p>` : ''}</div>`).join('')}</div>`).join('') || '<p class="meta">Откройте статью и выделите текст: появятся кнопки «Выделить» и «Заметка».</p>') + (by.size ? `<button data-act2="notesout">${ic('save')}Сохранить заметки в файл</button>` : '');
}

/* ---------- своя лента ---------- */
function pageMine() {
  const field = (k, label) => `<label>${label}<input data-mine="${k}" value="${esc(mine[k])}"></label>`;
  return `<h2>Своя RSS-лента для вашего сайта</h2><p class="meta">Заполните, добавьте новости и скачайте файл feed.xml. Положите его в репозиторий сайта, и люди смогут подписаться.</p>
<div class="card">${field('title','Название сайта')}${field('link','Адрес сайта (https://…)')}${field('desc','Короткое описание')}</div>
<h2>Новая запись</h2><form id="entry" class="card"><label>Заголовок<input id="et" required></label><label>Ссылка (необязательно)<input id="el" type="url"></label><label>Текст<textarea id="ed" rows="3"></textarea></label><div class="line"><button class="main">Добавить запись</button></div></form>
${mine.entries.map((e, n) => `<div class="card" data-e="${n}"><b>${esc(e.title)}</b><div class="meta">${new Date(e.date).toLocaleDateString('ru-RU')}</div><div class="line"><button data-act2="edel">Удалить</button></div></div>`).join('')}
<div class="line"><button class="main" data-act2="xml">Скачать feed.xml</button><label class="btn">Открыть прежний feed.xml<input type="file" id="xmlin" accept=".xml,text/xml" hidden></label></div>`;
}

/* ---------- настройки ---------- */
let tab = 'look';
const TABS = () => [['look', 'Вид'], ['read', 'Чтение'], ['filter', 'Фильтры'], ['notify', 'Уведомления'], ['ai', 'Локальный ИИ'], ['data', 'Данные'], ['account', 'Аккаунт'], ['links', 'Связи'], ['help', 'Инструкции']];
const inp = (k, label, type = 'text', extra = '') => `<label>${label}<input type="${type}" data-set="${k}" value="${esc(set[k])}" ${extra}></label>`;
const sel = (k, label, list) => `<label>${label}<select data-set="${k}">${list.map(([v, n]) => `<option value="${v}">${n}</option>`).join('')}</select></label>`;
const chk = (k, label, note = '') => `<label class="chk"><input type="checkbox" data-set="${k}" ${set[k] ? 'checked' : ''}><span>${label}${note ? `<small>${note}</small>` : ''}</span></label>`;
const rng = (k, label, min, max, step, unit = '') => `<label>${label} <output>${String(set[k]).replace('.', ',')}${unit}</output><input type="range" data-set="${k}" data-unit="${unit}" min="${min}" max="${max}" step="${step}" value="${set[k]}"></label>`;
const SKINS = [['fluent', 'Windows 11 Fluent'], ['glass', 'iOS 27 Liquid Glass'], ['classic', 'Мое_лента 1.5']];
const ACTS = {hide: 'скрыть', important: 'пометить важным', read: 'сразу прочитано', later: 'в «Прочитать позже»', fav: 'в избранное', mute: 'без уведомления'};
const FIELDS = {any: 'заголовок или текст', title: 'заголовок', text: 'текст', source: 'источник', author: 'автор'};
function rulesHtml() {
  return set.rules.map((r, n) => `<div class="line rule"><label class="chk"><input type="checkbox" data-rule="${n}" ${r.on ? 'checked' : ''}><span>Если <b>${FIELDS[r.field]}</b> содержит «${esc(r.words)}»${r.where && r.where !== '*' ? ` (${esc(r.where.startsWith('dir:') ? 'папка ' + (dirById(r.where.slice(4))?.name || 'удалена') : feedBy(r.where)?.title || 'источник удалён')})` : ''}, то <b>${ACTS[r.act]}</b></span></label><button class="ib s" data-act2="ruledel" data-n="${n}" aria-label="Удалить правило">${ic('delete')}</button></div>`).join('');
}
const SETTINGS = {
  look: () => `<div class="card"><h3>Тема</h3><div class="skins">${SKINS.map(([k, n]) => `<button class="skin sk-${k} ${set.skin === k ? 'on' : ''}" data-act2="skin" data-id="${k}" aria-pressed="${set.skin === k}"><i></i>${n}</button>`).join('')}</div>
${sel('theme', 'Светлая или тёмная', [['auto', 'Как в системе'], ['light', 'Светлая'], ['dark', 'Тёмная']])}${set.skin === 'glass' ? sel('glass', 'Стекло', [['solid', 'Однотонное'], ['clear', 'Прозрачное']]) : ''}</div>
<div class="card"><h3>Лента</h3>${sel('view', 'Вид', [['', 'Подобрать по размеру экрана'], ...VIEWS])}${rng('zoom', 'Масштаб интерфейса', 0.8, 1.5, 0.05, '×')}${chk('images', 'Показывать картинки', 'Картинки загружаются, только когда доходят до экрана.')}${chk('dedup', 'Склеивать одинаковые новости', 'Одно событие из разных источников занимает одну строку.')}${chk('swipe', 'Свайпы на телефоне', 'Вправо: в избранное. Влево: прочитано.')}</div>
<div class="card"><h3>Обновление лент</h3>${sel('every', 'Проверять новые записи', EVERY.map(([v, n]) => [v, v ? 'Раз в ' + n : 'Только вручную']))}<p class="meta">Для отдельной подписки частоту можно задать свою: меню подписки, «Настроить».</p></div>${window.Win ? Win.settings() : ''}`,
  read: () => `<div class="card"><h3>Статья</h3>${sel('face', 'Шрифт', [['sans', 'Без засечек (Segoe UI)'], ['serif', 'С засечками (Georgia)'], ['book', 'Книжный (Sitka, Charter)']])}${rng('font', 'Размер текста', 0.8, 1.8, 0.05, '×')}${rng('lead', 'Межстрочный интервал', 1.2, 2.2, 0.05)}${rng('width', 'Ширина строки', 480, 1000, 20, ' пикс.')}
<div class="sample rbody"><p>Съешь же ещё этих мягких французских булок да выпей чаю. Так будет выглядеть текст статьи.</p></div>${chk('autofull', 'Сразу загружать статью целиком', 'Если выключено, сначала показывается текст из ленты, а целиком статью загружает кнопка.')}</div>`,
  filter: () => `<div class="card"><h3>Мои слова</h3>${inp('words', 'Записи с этими словами попадают в «Важное» и подсвечиваются', 'text', 'placeholder="скидка, тираж, издательство"')}</div>
<div class="card"><h3>Стоп-слова</h3>${inp('stop', 'Записи с этими словами скрываются', 'text', 'placeholder="гороскоп, футбол"')}<p class="meta">Слова через запятую. Знак равенства ищет слово целиком: <b>=кот</b> не заденет «который».</p></div>
<div class="card"><h3>Правила</h3>${rulesHtml() || '<p class="meta">Правил пока нет.</p>'}
<form id="rule" class="line"><span>Если</span><select name="field" aria-label="Где искать">${Object.entries(FIELDS).map(([k, n]) => `<option value="${k}">${n}</option>`).join('')}</select><input name="words" required placeholder="слова через запятую" aria-label="Слова" class="grow"><select name="where" aria-label="В каких подписках"><option value="*">во всех подписках</option>${dirs.map(d => `<option value="dir:${d.id}">папка ${esc(d.name)}</option>`).join('')}${feeds.map(f => `<option value="${esc(f.url)}">${esc(f.title || f.url)}</option>`).join('')}</select><select name="act" aria-label="Что сделать">${Object.entries(ACTS).map(([k, n]) => `<option value="${k}">${n}</option>`).join('')}</select><button class="main">Добавить правило</button></form></div>
<div class="card"><h3>Темы</h3><p class="meta">Тема собирает статьи со словами из всех подписок и стоит в боковой панели.</p>${set.topics.map((t, n) => `<div class="line"><span class="grow"><b>${esc(t.name)}</b> <span class="meta">${esc(t.words)}</span></span><button class="ib s" data-act2="topicdel" data-n="${n}" aria-label="Удалить тему">${ic('delete')}</button></div>`).join('')}<form id="topic" class="line"><input name="name" required placeholder="Название" aria-label="Название темы"><input name="words" required placeholder="слова через запятую" aria-label="Слова темы" class="grow"><button class="main">Следить</button></form></div>
<button data-act2="showhidden">${ic('eyeoff')}Посмотреть скрытые записи</button>`,
  notify: () => (window.Win ? Win.notifySettings() : notifyBlock()) + updateBlock(),
  ai: () => aiSettings(),
  data: () => `<div class="card"><h3>Хранение</h3>${sel('keep', 'Удалять прочитанные и старые статьи', [[14, 'Через 2 недели'], [30, 'Через месяц'], [90, 'Через 3 месяца'], [365, 'Через год'], [0, 'Никогда']])}<p class="meta">Избранное, «Позже», «Важное», архив, заметки и сохранённые статьи не удаляются никогда. У каждой подписки остаётся не меньше 100 последних записей.</p>${window.Win ? sel('cacheMb', 'Место для картинок на диске', [[100, '100 МБ'], [300, '300 МБ'], [1000, '1 ГБ'], [3000, '3 ГБ']]) : ''}<p class="meta" id="dbsize"></p><div class="line"><button data-act2="clean">Очистить сейчас</button></div></div>
<div class="card"><h3>Резервная копия</h3><p class="meta">Раз в сутки копия базы создаётся сама${window.Win ? ' и лежит в папке программы, хранятся последние 7' : ''}. Из неё база восстанавливается, если файл повредится.</p><div class="line"><button class="main" data-act2="backup">${ic('save')}Сохранить копию в файл</button><label class="btn">${ic('upload')}Восстановить из файла<input type="file" id="restore" accept=".json,.lenta,.db" hidden></label>${window.Win ? '<button data-act2="autocopies">Автоматические копии</button>' : ''}</div></div>
<div class="card"><h3>Экспорт</h3><p class="meta">Подписки, папки, настройки, избранное и заметки в открытом формате JSON. Этот же файл понимает «Мое_лента» на телефоне.</p><button data-act2="export">${ic('save')}Экспортировать данные</button></div>${window.Win ? Win.syncSettings() : ''}`,
  account: () => `<div id="account" class="card"></div><p class="meta">Между устройствами переносятся подписки, папки, избранное, прочитанное, заметки и настройки. Без входа всё остаётся только на этом устройстве.</p>`,
  links: () => `<div class="card"><h3>Telegram</h3>${inp('tgToken','Токен бота','password','autocomplete="off"')}${inp('tgChat','ID чата')}${chk('tgOn', 'Отправлять новые записи', 'Только с «моими словами», если они заданы. Работает, пока «Мое_лента» открыта.')}<div class="line"><button data-act2="tgtest">Проверить</button><a href="#help-tg" data-act2="help">Инструкция</a></div></div>
<div class="card"><h3>Цены Epic Games</h3>${inp('itad','Ключ IsThereAnyDeal (необязательно)','password','autocomplete="off"')}<a href="#help-itad" data-act2="help">Инструкция</a></div>
${window.Win ? '' : `<div class="card"><h3>Свой посредник</h3>${inp('proxy','Адрес с {url} (необязательно)')}<a href="#help-proxy" data-act2="help">Инструкция</a></div>`}`,
  help: () => HELP()
};
const HELP = () => `<details open><summary>Как пользоваться</summary><ul>
<li><b>Виды ленты:</b> кнопки вверху: компактный список, журнал с картинками, три панели.</li><li><b>Боковая панель:</b> подписку или папку можно перетащить в другую папку. Правая кнопка мыши открывает меню.</li><li><b>Статья целиком:</b> кнопка «Целиком». Получается не на всех сайтах; тогда остаётся текст из ленты и ссылка на оригинал.</li><li><b>Выделения и заметки:</b> выделите текст в статье.</li><li><b>Поиск:</b> ищет по всем сохранённым статьям, окончания слов не важны. Точная фраза: в кавычках. Лишнее слово: со знаком минус.</li><li><b>Важное и правила:</b> Настройки, «Фильтры».</li><li><b>Моя газета:</b> утренний и вечерний выпуск, итоги недели, печать и PDF.</li><li><b>YouTube, GitHub, подкасты:</b> вставьте ссылку на канал, репозиторий или страницу в «Подписках».</li><li><b>Игры:</b> слежение за ценами в Steam и Epic, бесплатные раздачи.</li><li><b>Свайпы на телефоне:</b> вправо в избранное, влево прочитано.</li></ul></details>
<details><summary>Клавиши</summary><p><kbd>J</kbd> <kbd>K</kbd> следующая и прежняя статья, <kbd>S</kbd> в избранное, <kbd>L</kbd> прочитать позже, <kbd>M</kbd> прочитано, <kbd>O</kbd> открыть сайт, <kbd>F</kbd> во весь экран, <kbd>R</kbd> обновить, <kbd>/</kbd> поиск, <kbd>Ctrl</kbd>+<kbd>F</kbd> поиск в статье, <kbd>Esc</kbd> назад.</p></details>
<details id="help-ai"><summary>Локальный ИИ: установка</summary><ol><li>Установите <a href="https://ollama.com/download" target="_blank" rel="noopener">Ollama</a> или <a href="https://lmstudio.ai/" target="_blank" rel="noopener">LM Studio</a>.</li><li>Для Ollama откройте командную строку и выполните <code>ollama pull ${esc(SET.aiModel)}</code>. Модель помещается в 6 ГБ видеопамяти.</li><li>В LM Studio скачайте модель и включите сервер: раздел Developer, Start Server.</li><li>В «Настройках», «Локальный ИИ», включите ИИ и нажмите «Проверить связь».</li></ol><p>Всё считается на вашем компьютере. Облачные модели Ollama программа не запускает.</p></details>
<details id="help-tg"><summary>Telegram: где взять токен и ID чата</summary><ol><li>Откройте <a href="https://t.me/BotFather" target="_blank" rel="noopener">@BotFather</a>, отправьте /newbot и скопируйте токен.</li><li>Напишите своему новому боту любое сообщение.</li><li>Откройте <a href="https://t.me/userinfobot" target="_blank" rel="noopener">@userinfobot</a>, он покажет ваш ID.</li></ol><p>Токен хранится только на этом устройстве и не попадает в резервную копию.</p></details>
<details id="help-itad"><summary>Игры: где взять ключ IsThereAnyDeal</summary><ol><li>Откройте <a href="https://isthereanydeal.com/apps/my/" target="_blank" rel="noopener">isthereanydeal.com/apps</a>, зарегистрируйтесь и подтвердите почту.</li><li>Создайте приложение (название любое) и скопируйте API Key.</li><li>Вставьте ключ в «Настройки», «Связи», и обновите ленты.</li></ol><p>Без ключа Epic сообщает только о своих раздачах и акциях. Ключ хранится на этом устройстве.</p></details>
<details id="help-tts"><summary>Если не слышно озвучку</summary><ol><li>Прибавьте громкость.</li><li>В Windows откройте «Параметры», «Время и язык», «Речь» и добавьте русский голос.</li><li>На Android найдите «Синтез речи», выберите «Речевые службы Google» и скачайте русский голос.</li></ol></details>
${window.Win ? '' : `<details><summary>Приложение для Android</summary><ol><li><a href="https://drakkkkon.github.io/maymani/lenta.html" target="_blank" rel="noopener">Откройте страницу «Мое_лента»</a> и скачайте архив с пометкой Android.</li><li>Распакуйте и откройте файл .apk, разрешите установку из этого источника.</li></ol><p>Подписки переносятся через общий аккаунт.</p></details>
<details id="help-proxy"><summary>Если ленты не загружаются</summary><p>Многие сайты не дают браузеру читать ленту напрямую, поэтому используются бесплатные посредники (r.jina.ai, allorigins, codetabs). Они видят адреса ваших лент и иногда не работают. Не добавляйте сюда личные ссылки с ключами. Программа для Windows обращается к сайтам напрямую, без посредников.</p><p>Надёжнее свой посредник, например на <a href="https://workers.cloudflare.com/" target="_blank" rel="noopener">Cloudflare Workers</a>. Впишите его адрес в виде https://…workers.dev/?url={url}</p></details>`}
<p class="meta">Мое_лента ${VERSION}. Статистика использования не собирается.</p>`;
function pageSettings() {
  if (tab === 'data') DB.size().then(z => { const el = $('#dbsize'); if (el) el.textContent = `Сейчас: ${plural(z.articles, 'статья', 'статьи', 'статей')}, ${Math.max(1, Math.round(z.bytes / 1e6))} МБ.` + (z.storage === 'idb' ? ' Этот браузер старый: база хранится целиком в памяти, лучше не держать много статей.' : ''); }).catch(() => {});
  return `<h2>Настройки</h2><div class="tabs" role="tablist">${TABS().map(([k, n]) => `<button role="tab" data-tab="${k}" aria-selected="${tab === k}" class="${tab === k ? 'on' : ''}">${n}</button>`).join('')}</div>${SETTINGS[tab]()}`;
}

/* ---------- копии и экспорт ---------- */
const publicSet = () => { const s = {...set}; for (const k of ['tgToken', 'tgChat', 'itad', 'proxy']) s[k] = ''; return s; };
async function exportJson() {
  const favs = await DB.favs(), notes = await DB.notes();
  return JSON.stringify({app: 'Мое_лента', version: VERSION, saved: new Date().toISOString(), feeds: feeds.map(f => ({...f, cat: catOf(f), etag: undefined, lastmod: undefined})), dirs, mine, set: {...publicSet(), theme: set.theme},
    fav: favs.filter(i => i.fav).map(i => ({feed: i.feed, id: i.gid, link: i.link, title: i.title, date: i.date, html: i.html, img: i.img, audio: i.audio, read: !!i.read, fav: true})),
    later: favs.filter(i => i.later && !i.fav).map(i => ({feed: i.feed, id: i.gid, link: i.link, title: i.title, date: i.date, html: i.html, img: i.img, audio: i.audio, read: !!i.read})),
    notes: notes.map(n => ({id: n.id, kind: n.kind, quote: n.quote, nth: n.nth, text: n.text, color: n.color, created: n.created, updated: n.updated, feed: n.feed, gid: n.gid, link: n.link, title: n.title, date: n.date}))}, null, 1);
}
const normDirs = l => l.filter(d => d && d.id && d.name).map(d => ({id: String(d.id).replace(/[^\w-]/g, ''), name: String(d.name).slice(0, 60), parent: String(d.parent || ''), n: +d.n || 0, open: !!d.open, color: COLORS[d.color] ? d.color : ''}));
const normFeeds = l => l.filter(f => f && (isSpecial(f.url) || safeUrl(f.url))).map(f => ({url: String(f.url), title: String(f.title || ''), cat: CATS.includes(f.cat) ? f.cat : 'Другое', dir: dirById(f.dir) ? f.dir : '', site: safeUrl(f.site), color: COLORS[f.color] ? f.color : '', star: f.star ? 1 : 0, paused: f.paused ? 1 : 0, arch: f.arch ? 1 : 0, autofull: f.autofull ? 1 : 0, ...(Number.isFinite(f.every) ? {every: f.every} : {})}));
async function importJson(b) {
  if (!Array.isArray(b.feeds)) throw new Error('это не копия «Мое_лента»');
  if (Array.isArray(b.dirs)) dirs = normDirs(b.dirs);
  feeds = normFeeds(b.feeds);
  for (const f of feeds) if (!f.dir && !b.dirs) f.dir = dirForCat(f.cat);
  mine = b.mine && Array.isArray(b.mine.entries) ? b.mine : mine;
  // токены, чат, посредник и отправку из файла не берём: они остаются как были
  for (const k of Object.keys(SET)) if (b.set && k in b.set && typeof b.set[k] === typeof SET[k] && !['tgToken', 'tgChat', 'tgOn', 'proxy', 'itad', 'aiUrl', 'aiOn', 'lan'].includes(k)) set[k] = b.set[k];
  const put = async (list, flag) => { for (const i of list || []) { if (!i || !(isSpecial(i.feed) || safeUrl(i.feed))) continue;
    await DB.ingest({feed: i.feed, first: true, opts: {}, items: [{id: String(i.id), link: safeUrl(i.link), title: String(i.title), date: +i.date || 0, html: String(i.html || ''), img: safeUrl(i.img), audio: safeUrl(i.audio), read: i.read}]});
    const a = await DB.find({feed: i.feed, gid: String(i.id)}); if (a) await DB.mark({ids: [a.id], set: {[flag]: 1}}); } };
  await put(b.fav, 'fav'); await put(b.later, 'later');
  for (const n of b.notes || []) await putNote(n);
  save('feeds', feeds); save('dirs', dirs); save('mine', mine); saveSet(); save('moved2', Date.now()); theme();
}
async function putNote(n) {
  let a = await DB.find({feed: n.feed, gid: n.gid, link: n.link});
  if (!a && safeUrl(n.feed)) { await DB.ingest({feed: n.feed, first: true, opts: {}, items: [{id: String(n.gid), link: safeUrl(n.link), title: String(n.title), date: +n.date || 0, html: n.quote ? '<p>' + esc(n.quote) + '</p>' : '', read: 1}]}); a = await DB.find({feed: n.feed, gid: n.gid}); }
  if (a) await DB.note({n: {...n, article: a.id, quote: String(n.quote || ''), text: String(n.text || '')}});
}
const stamp = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 16).replace('T', '_').replace(':', '-');
// В файл базы кладём и подписки с настройками, чтобы копия была полной.
async function packDb() { await DB.kvSet({k: 'pack', v: {feeds, dirs, mine, set: publicSet(), version: VERSION}}); return DB.dump(); }
async function restoreFile(bytes) {
  const head = new TextDecoder('latin1').decode(bytes.slice(0, 15));
  if (head === 'SQLite format 3') {
    await DB.restore({bytes});
    const p = await DB.kvGet({k: 'pack'});
    if (p) { const keep = {tgToken: set.tgToken, tgChat: set.tgChat, tgOn: set.tgOn, itad: set.itad, proxy: set.proxy}; dirs = normDirs(p.dirs); feeds = normFeeds(p.feeds).map(f => ({...f, loaded: true})); mine = p.mine; set = {...SET, ...p.set, ...keep}; save('feeds', feeds); save('dirs', dirs); save('mine', mine); saveSet(); theme(); }
  } else await importJson(JSON.parse(new TextDecoder().decode(bytes)));
  toast('Восстановлено'); render(); recount(true); refresh();
}
let reapplyTimer;
const reapply = () => { clearTimeout(reapplyTimer); reapplyTimer = setTimeout(async () => { await DB.reapply({opts: RULES(), feeds: Object.fromEntries(feeds.map(f => [f.url, feedInfo(f)]))}); recount(); }, 400); };

/* ---------- события ---------- */
document.addEventListener('click', async e => {
  const t = e.target.closest('button,a'); if (!t) return;
  const d = t.dataset;
  if (d.tab) { tab = d.tab; render(); return; }
  if (d.fmenu) return feedMenu(t, feedBy(d.fmenu));
  if (d.aid) { const it = await DB.get({id: +d.aid}); if (it) openReader(it); return; }
  if (d.preset) {
    const [name, n] = d.preset.split('|'), list = n === '*' ? CATALOG[name].filter(x => !feedBy(x[1])) : [CATALOG[name][n]], dir = addDir(name).id;
    const added = list.map(x => addFeed(x[1], name, x[0], dir)).filter(Boolean), open = $$('details[open][data-cat]').map(x => x.dataset.cat);
    render(); $$('details[data-cat]').forEach(x => x.open = open.includes(x.dataset.cat)); toast('Добавлено: ' + added.map(f => f.title).join(', ')); return refresh(added);
  }
  if (d.bulk) {
    const list = feeds.filter(f => picked.has(f.url)); if (!list.length) return;
    if (d.bulk === 'del') return deleteFeeds(list);
    if (d.bulk === 'pause') { const on = list.some(f => !f.paused) ? 1 : 0; list.forEach(f => f.paused = on); return feedsChanged(); }
    if (d.bulk === 'arch') { const on = list.some(f => !f.arch) ? 1 : 0; list.forEach(f => f.arch = on); picked.clear(); return feedsChanged(); }
    return editFeeds(list);
  }
  switch (d.act2) {
    case 'opmlout': download('moe_lenta.opml', buildOpml(), 'text/xml'); break;
    case 'edel': mine.entries.splice(t.closest('[data-e]').dataset.e, 1); save('mine', mine); render(); break;
    case 'xml': if (!mine.title || !safeUrl(mine.link)) toast('Заполните название и адрес сайта'); else download('feed.xml', buildRss(), 'application/rss+xml'); break;
    case 'tgtest': toast(await sendTg('Мое_лента: проверка связи') ? 'Отправлено' : 'Не получилось: проверьте токен и ID чата'); break;
    case 'help': { e.preventDefault(); tab = 'help'; page = 'settings'; render(); const el = $(t.getAttribute('href')); el.open = true; el.scrollIntoView(); break; }
    case 'skin': set.skin = d.id; saveSet(); theme(); render(); break;
    case 'ruledel': set.rules.splice(+d.n, 1); saveSet(); render(); reapply(); break;
    case 'topicdel': set.topics.splice(+d.n, 1); saveSet(); render(); break;
    case 'showhidden': page = 'feed'; V = {type: 'smart', id: 'all'}; drawFrame(); rows = shown = await DB.list({view: 'hidden', limit: 300}); ended = true; drawList(); $('#lhead h2').textContent = 'Скрытые записи'; break;
    case 'clean': { toast('Удалено статей: ' + await cleanAll()); render(); break; }
    case 'backup': if (window.MLApp) { download('Moe_lenta_' + stamp() + '.json', await exportJson(), 'application/json'); break; } download('Moe_lenta_' + stamp() + '.lenta', await packDb(), 'application/octet-stream'); break;
    case 'export': download('Moe_lenta_' + stamp() + '.json', await exportJson(), 'application/json'); break;
    case 'notesout': { const l = await DB.notes(); download('Moe_lenta_zametki.md', l.map(n => `## ${n.title}\n${n.link}\n\n${n.quote ? '> ' + n.quote.replace(/\n/g, '\n> ') + '\n\n' : ''}${n.text ? n.text + '\n' : ''}`).join('\n'), 'text/markdown'); break; }
  }
});
document.addEventListener('submit', async e => {
  const f = e.target; if (f.closest('dialog')) return;
  e.preventDefault();
  const v = Object.fromEntries(new FormData(f));
  if (f.id === 'find') return findSources($('#fq').value.trim(), $('#fkind').value);
  if (f.id === 'rule') { if (!Rules.split(v.words).length) return; set.rules.push({id: 'r' + Date.now().toString(36), on: true, field: v.field, words: v.words.trim(), where: v.where, act: v.act}); saveSet(); render(); return reapply(); }
  if (f.id === 'topic') { set.topics.push({id: 't' + Date.now().toString(36), name: v.name.trim(), words: v.words.trim()}); saveSet(); return render(); }
  if (f.id === 'add') {
    const btn = f.querySelector('button'), input = $('#url').value, dir = $('#adir').value;
    btn.disabled = true; btn.textContent = 'Ищу ленту…';
    try {
      const url = await resolve(input);
      const nf = addFeed(url, catOf({dir}), url.startsWith('https://news.google.com/rss/search') && !/^https?:/i.test(input.trim()) ? 'Поиск: ' + input.trim() : '', dir);
      if (nf) { await loadFeed(nf); save('feeds', feeds); recount(); toast(nf.error ? 'Добавлено, но не загрузилось: ' + nf.error : 'Подписка добавлена: ' + nf.title, {label: 'Открыть', run: () => go('feed', nf.url)}); }
    } catch (err) { toast('Не получилось: ' + err.message); }
    if (page === 'subs') render();
  }
  if (f.id === 'entry') { mine.entries.unshift({id: 'ml-' + Date.now(), title: $('#et').value.trim(), link: safeUrl($('#el').value), text: $('#ed').value.trim(), date: Date.now()}); save('mine', mine); render(); }
});
document.addEventListener('input', e => {
  const t = e.target, d = t.dataset;
  if (t.id === 'sq') { subsQ = t.value; drawSubs(); }
  if (t.type === 'range' && d.set) { set[d.set] = +t.value; t.previousElementSibling.textContent = String(+t.value).replace('.', ',') + d.unit; if (d.set !== 'zoom') theme(); }
});
document.addEventListener('change', async e => {
  const t = e.target, d = t.dataset;
  if (d.set) {
    const old = SET[d.set], v = typeof old === 'boolean' ? (t.type === 'checkbox' ? t.checked : t.value === 'true') : typeof old === 'number' ? +t.value : t.value.trim();
    set[d.set] = v; saveSet(); theme();
    if (['words', 'stop'].includes(d.set)) reapply();
    if (d.set === 'every') for (const f of feeds) if (f.every == null) f.next = 0;
    if (['view', 'images'].includes(d.set)) drawFrame();
    window.Win?.setting?.(d.set, v); window.syncNotify?.().catch(() => {});
    return;
  }
  if (d.mine) { mine[d.mine] = t.value.trim(); save('mine', mine); return; }
  if (d.rule) { set.rules[+d.rule].on = t.checked; saveSet(); return reapply(); }
  if (d.pick) { const l = d.pick === '*' ? subsList().map(f => f.url) : [d.pick]; for (const u of l) t.checked ? picked.add(u) : picked.delete(u); return drawSubs(); }
  if (t.id === 'sshow') { subsShow = t.value; picked.clear(); return drawSubs(); }
  if (t.id === 'speed') { $('#audio').playbackRate = $('#audio').defaultPlaybackRate = +t.value; return; }
  const file = t.files && t.files[0]; if (!file) return;
  try {
    if (t.id === 'opml') { const r = readOpml(decodeBytes(await file.arrayBuffer())); toast(`Добавлено подписок: ${r.n}` + (r.skip ? `, уже были: ${r.skip}` : '')); render(); refresh(); }
    if (t.id === 'xmlin') {
      const ch = readXml(await file.text())?.querySelector('channel');
      if (!ch) throw new Error('нет channel');
      mine = {title: first(ch, 'title'), link: first(ch, 'link'), desc: first(ch, 'description'), entries: kids(ch, 'item').map(i => ({id: first(i, 'guid') || String(Math.random()), title: first(i, 'title'), link: safeUrl(first(i, 'link')), text: first(i, 'description'), date: feedDate(first(i, 'pubdate')) || Date.now()}))};
      save('mine', mine); render();
    }
    if (t.id === 'restore' && await ask('Восстановить из файла?', 'Нынешние подписки и статьи заменятся тем, что в копии.', 'Восстановить')) await restoreFile(new Uint8Array(await file.arrayBuffer()));
  } catch (err) { toast('Не удалось прочитать файл: ' + err.message); }
  t.value = '';
});
