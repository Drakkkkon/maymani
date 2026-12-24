'use strict';
/* Ядро «Мое_лента» 2: настройки, база, загрузка и разбор лент, обновление по расписанию. */
const VERSION = '2.0.0';
const $ = (s, el = document) => el.querySelector(s), $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const gnews = q => 'https://news.google.com/rss/search?q=' + encodeURIComponent(q) + '&hl=ru&gl=KZ&ceid=KZ:ru';
const gh = r => 'https://api.github.com/repos/' + r + '/releases?per_page=20';
const DAY = 86400000;
const CATS = ['Новости','Блоги','YouTube','Подкасты','Программы','Комиксы','Скидки','Бизнес','Мои сайты','Игры','Другое'];

/* ---------- настройки ---------- */
function load(k, d) { try { return JSON.parse(localStorage.getItem('ml_' + k)) ?? d; } catch { return d; } }
function save(k, v) {
  if (['feeds', 'set', 'mine', 'dirs'].includes(k)) window.MMAccount?.changed();
  try { localStorage.setItem('ml_' + k, JSON.stringify(v)); return true; } catch { toast('Память браузера заполнена'); return false; }
}
const SET = {theme: 'auto', skin: 'fluent', glass: 'solid', view: '', every: 30, words: '', stop: '', rules: [], topics: [], sort: 'new', unreadOnly: false,
  font: 1, face: 'sans', lead: 1.6, width: 700, zoom: 1, dedup: true, swipe: true, images: true, autofull: false,
  keep: 90, cacheMb: 300, side: true, listWidth: 400,
  nMode: 'digest', nEvery: 30, nQuiet: true, nFrom: '22:00', nTo: '08:00', nDaily: '', nSkip: [],
  tray: true, top: false, opacity: 100, lan: false,
  aiOn: false, aiKind: 'ollama', aiUrl: 'http://127.0.0.1:11434', aiModel: 'qwen3.5:4b', aiCtx: 4096, aiUnload: true,
  proxy: '', itad: '', tgToken: '', tgChat: '', tgOn: false};
let set = Object.assign({}, SET, load('set', {}));
if (load('set', null) && !('skin' in load('set', {}))) set.skin = 'fluent';
let feeds = load('feeds', []), dirs = load('dirs', null), mine = load('mine', {title:'',link:'',desc:'',entries:[]});
const saveSet = () => save('set', set);

/* ---------- мелочи ---------- */
let toastTimer;
function toast(t, act) {
  const el = $('#toast'); el.textContent = t; el.hidden = false;
  if (act) { const b = document.createElement('button'); b.textContent = act.label; b.onclick = () => { el.hidden = true; act.run(); }; el.append(b); }
  clearTimeout(toastTimer); toastTimer = setTimeout(() => el.hidden = true, act ? 7000 : 4000);
}
function safeUrl(u, base) { try { const s = String(u || '').trim(); if (!s) return ''; const x = new URL(s, base); return /^https?:$/.test(x.protocol) && !x.username && !x.password ? x.href : ''; } catch { return ''; } }
// сайту браузер не покажет картинку по http, программа для Windows загружает её сама
const https = u => window.Win ? u : u.replace(/^http:/, 'https:');
const hostOf = u => { try { return new URL(u).hostname || 'Мои сайты'; } catch { return ''; } };
const hash = s => { let h = 5381; for (let i = 0; i < s.length; i++) h = ((h << 5) + h + s.charCodeAt(i)) | 0; return (h >>> 0).toString(36); };
const plural = (n, a, b, c) => n + ' ' + (n % 10 === 1 && n % 100 !== 11 ? a : n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 12 || n % 100 > 14) ? b : c);
const dayStart = (d = new Date()) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
const words = () => Rules.split(set.words);
const isHit = it => it.important;

/* ---------- база ---------- */
const DB = (() => {
  let w, n = 0, wait = new Map(), state = {storage: 'none', recovered: ''};
  const boot = () => {
    w = new Worker('db-worker.js', {type: 'module'});
    w.onmessage = e => { const p = wait.get(e.data.id); if (!p) return; wait.delete(e.data.id); 'err' in e.data ? p.no(new Error(e.data.err)) : p.ok(e.data.res); };
    w.onerror = e => { for (const p of wait.values()) p.no(new Error('база данных не запустилась' + (e.message ? ': ' + e.message : ''))); wait.clear(); };
  };
  const call = (op, args) => new Promise((ok, no) => { if (!w) boot(); wait.set(++n, {ok, no}); w.postMessage({id: n, op, args}); });
  let fixing = null;
  // если файл базы испорчен, один раз пробуем восстановить его из копии и повторить запрос
  const safe = async (op, args) => {
    try { return await call(op, args); }
    catch (e) {
      if (!/malformed|corrupt|not a database|disk I\/O/i.test(e.message)) throw e;
      fixing ??= (async () => { w.terminate(); w = null; await new Promise(r => setTimeout(r, 300)); state = await call('open', {check: true}); DB.onfix?.(state.recovered); })().finally(() => setTimeout(() => fixing = null, 5000));
      await fixing;
      return call(op, args);
    }
  };
  const api = {get state() { return state; }, async open(o) { state = await call('open', o); return state; }, call: safe, stop() { w?.terminate(); w = null; }};
  return new Proxy(api, {get: (t, k) => k in t ? t[k] : args => safe(k, args), set: (t, k, v) => (t[k] = v, true)});
})();

/* ---------- папки ---------- */
const dirById = id => dirs.find(d => d.id === id);
const kidsOf = id => dirs.filter(d => (d.parent || '') === (id || '')).sort((a, b) => (a.n ?? 0) - (b.n ?? 0) || a.name.localeCompare(b.name));
function dirPath(id) { const out = []; for (let d = dirById(id), i = 0; d && i < 20; d = dirById(d.parent), i++) out.push(d); return out; }
function dirTree(id) { const out = [id]; for (const d of dirs) if (d.parent === id) out.push(...dirTree(d.id)); return out; }
const feedsIn = id => { const t = new Set(dirTree(id)); return feeds.filter(f => t.has(f.dir)); };
function addDir(name, parent = '') {
  name = name.trim().slice(0, 60); if (!name) return null;
  const same = dirs.find(d => (d.parent || '') === parent && d.name.toLowerCase() === name.toLowerCase()); if (same) return same;
  const d = {id: 'd' + hash(parent + '/' + name + (dirs.some(x => x.id === 'd' + hash(parent + '/' + name)) ? Date.now() : '')), name, parent, n: dirs.length, open: true};
  dirs.push(d); save('dirs', dirs); return d;
}
function moveDir(id, parent) { if (id === parent || dirTree(id).includes(parent)) return false; dirById(id).parent = parent || ''; save('dirs', dirs); return true; }
// Раздел из версии 1.x становится папкой с тем же именем.
const dirForCat = cat => addDir(CATS.includes(cat) ? cat : 'Другое').id;
const catOf = f => { const names = dirPath(f.dir).map(d => d.name); return names.find(n => CATS.includes(n)) || 'Другое'; };
const feedInfo = f => ({title: f.title || '', dirs: dirPath(f.dir).map(d => d.id)});
const feedBy = url => feeds.find(f => f.url === url);
const isLive = f => !f.arch;

/* ---------- загрузка ---------- */
async function get(url, headers, ms = 15000) {
  if (window.Win) { const r = await Win.fetch(url, {ms}); if (r.status < 200 || r.status > 299) throw new Error('HTTP ' + r.status); return r.text; }
  const r = await fetch(url, {headers, signal: AbortSignal.timeout(ms)});
  if (!r.ok) throw new Error('HTTP ' + r.status);
  return decodeBytes(await r.arrayBuffer(), r.headers.get('content-type') || '');
}
// Кодировка: метка в начале файла, затем заголовок ответа, затем объявление внутри документа.
function decodeBytes(bytes, type = '') {
  const u = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  const tryAs = (name, fatal) => { try { return new TextDecoder(name, {fatal}).decode(u); } catch { return null; } };
  if (u[0] === 0xef && u[1] === 0xbb && u[2] === 0xbf) return tryAs('utf-8');
  if (u[0] === 0xff && u[1] === 0xfe) return tryAs('utf-16le');
  if (u[0] === 0xfe && u[1] === 0xff) return tryAs('utf-16be');
  const head = new TextDecoder('latin1').decode(u.subarray(0, 2048));
  const named = [(type.match(/charset=["']?([\w-]+)/i) || [])[1], (head.match(/<\?xml[^>]*encoding=["']([\w-]+)/i) || [])[1], (head.match(/<meta[^>]*charset=["']?([\w-]+)/i) || [])[1]].filter(Boolean);
  for (const n of [...new Set([...named, 'utf-8'])]) { const t = tryAs(n, true); if (t !== null) return t; }
  return tryAs('windows-1251', true) ?? tryAs(named[0] || 'utf-8') ?? tryAs('utf-8');
}
// r.jina.ai без ключа принимает не больше 20 запросов в минуту: лишние ждут своей очереди.
const jinaLog = [];
async function jina(url) {
  for (;;) {
    while (jinaLog.length && Date.now() - jinaLog[0] > 60000) jinaLog.shift();
    if (jinaLog.length < 20) break;
    await new Promise(ok => setTimeout(ok, 60000 - (Date.now() - jinaLog[0]) + 100));
  }
  jinaLog.push(Date.now());
  const text = await get('https://r.jina.ai/' + url, {'x-respond-with': 'html'}, 30000);
  // ответы JSON и простой текст приходят обёрнутыми в страницу с <pre>
  if (!/^\s*<html[\s>]/i.test(text) || !text.slice(0, 600).includes('<pre')) return text;
  return new DOMParser().parseFromString(text, 'text/html').querySelector('body > pre')?.textContent ?? text;
}
/* Возвращает {status, text, url, etag, lastmod, bytes, moved}. В программе для Windows запрос идёт напрямую
   и умеет «не изменилось» (ETag, Last-Modified). В браузере большинство сайтов чтение запрещают, поэтому пробуем посредников. */
async function pull(url, valid, cond = {}) {
  if (window.Win) {
    const r = await Win.fetch(url, {etag: cond.etag, lastmod: cond.lastmod});
    if (r.status === 304) return {...r, text: ''};
    if (r.status < 200 || r.status > 299) throw Object.assign(new Error(httpText(r.status)), {status: r.status, retry: r.retry});
    if (!valid(r.text)) throw new Error('по этому адресу не лента: сайт прислал другую страницу');
    return r;
  }
  const e = encodeURIComponent(url);
  const own = set.proxy ? [() => get(set.proxy.includes('{url}') ? set.proxy.replace('{url}', e) : set.proxy + e)] : [];
  const tries = url.startsWith('https://api.github.com/') ? [() => get(url)] : [...own, ...(url.startsWith('https:') || new URL(url).origin === location.origin ? [() => get(url)] : []), () => jina(url),
    () => get('https://api.allorigins.win/raw?url=' + e), () => get('https://api.codetabs.com/v1/proxy/?quest=' + e)];
  for (const t of tries) {
    try { const text = await t(); if (valid(text)) return {status: 200, text, url, bytes: text.length}; } catch { /* следующий способ */ }
  }
  throw new Error('не удалось загрузить');
}
const httpText = s => ({401: 'сайт требует вход', 403: 'сайт запретил доступ (403)', 404: 'ленты по этому адресу больше нет (404)', 410: 'лента закрыта (410)', 429: 'сайт просит обращаться реже (429)'}[s] || (s >= 500 ? 'сайт временно не работает (' + s + ')' : 'ошибка сайта ' + s));
const fetchText = async (url, valid) => (await pull(url, valid)).text;
const looksFeed = t => /<(rss|feed|rdf:RDF)[\s>]/i.test(t.slice(0, 5000)) || looksJsonFeed(t);
const looksJsonFeed = t => t.trimStart()[0] === '{' && /"version"\s*:\s*"https?:\\?\/\\?\/(www\.)?jsonfeed\.org/i.test(t.slice(0, 5000));

/* ---------- разбор лент ---------- */
const kids = (n, name) => [...n.children].filter(c => c.nodeName.toLowerCase() === name);
const first = (n, ...names) => { for (const nm of names) { const k = kids(n, nm.toLowerCase())[0]; if (k) return k.textContent.trim(); } return ''; };
const plain = h => Rules.text(h);
const MAX_ITEMS = 100;
// BBC кладёт в ленту крошечную картинку, а рядом по тому же адресу лежит нормальная
const bigger = u => u.replace(/^(https:\/\/ichef\.bbci\.co\.uk\/ace\/(?:standard|ws))\/\d+\//, '$1/800/');
function feedDate(s) {
  s = String(s || '').trim(); if (!s) return 0;
  let t = Date.parse(s);
  if (isNaN(t)) t = Date.parse(s.replace(/^[^\d]*,\s*/, '').replace(/(\d)([A-Z]{3,4})$/, '$1 $2'));
  if (isNaN(t)) {
    const m = s.match(/(\d{1,2})[.\/ ]([\p{L}]{3,}|\d{1,2})[.\/ ](\d{4})(?:[^\d]+(\d{1,2}):(\d{2}))?/u);
    const ru = ['янв','фев','мар','апр','ма','июн','июл','авг','сен','окт','ноя','дек'];
    if (m) { const mon = /\d/.test(m[2]) ? +m[2] - 1 : ru.findIndex(x => m[2].toLowerCase().startsWith(x)); if (mon >= 0 && mon < 12) t = new Date(+m[3], mon, +m[1], +m[4] || 12, +m[5] || 0).getTime(); }
  }
  return isNaN(t) || t < 0 ? 0 : t;
}
function readXml(text) {
  // объявления DOCTYPE и сущностей не нужны ни одной ленте и бывают ловушкой
  const strip = t => t.replace(/<!DOCTYPE(?:[^\[>]|\[[\s\S]*?\]\s*)*>/i, '').replace(/^[^<]+/, '');
  const parse = t => { const d = new DOMParser().parseFromString(t, 'text/xml'); return d.getElementsByTagName('parsererror').length ? null : d; };
  let t = strip(text);
  if (/<!ENTITY/i.test(t)) throw new Error('лента содержит опасные объявления');
  let doc = parse(t);
  if (!doc) {
    t = t.replace(/[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]/g, '').replace(/<!\[CDATA\[[\s\S]*?\]\]>|&(#\d+|#x[\da-f]+|\w+);|&/gi, (m, c) => m.length > 9 || m.startsWith('<!') ? m : c ? (/^(#|amp$|lt$|gt$|quot$|apos$)/.test(c) ? m : esc(Rules.decode(m) === m ? '&' + c + ';' : Rules.decode(m))) : '&amp;');
    doc = parse(t);
  }
  return doc;
}
function parseJsonFeed(text, url) {
  const j = JSON.parse(text);
  return {title: String(j.title || hostOf(url)), site: safeUrl(j.home_page_url), items: (j.items || []).slice(0, MAX_ITEMS).map(i => {
    const link = safeUrl(i.url || i.external_url, url), html = String(i.content_html || '') || esc(i.content_text || i.summary || '').replace(/\n/g, '<br>');
    const title = plain(i.title) || plain(html).slice(0, 90) || 'Без названия';
    return {id: String(i.id || link || title), link, title, author: String((i.authors || [])[0]?.name || i.author?.name || ''), date: feedDate(i.date_published || i.date_modified), html,
      img: https(safeUrl(i.image || i.banner_image, url)), audio: https(safeUrl((i.attachments || []).find(a => /^audio\//.test(a.mime_type || ''))?.url, url)), from: ''};
  })};
}
function parseFeed(text, url) {
  if (url.startsWith('https://api.github.com/')) {
    const list = JSON.parse(text), repo = url.split('/repos/')[1].split('/releases')[0];
    return {title: repo + ' — релизы', items: list.map(r => ({id: r.html_url, link: r.html_url, title: r.name || r.tag_name,
      date: Date.parse(r.published_at) || 0, html: esc(r.body || '').replace(/\n/g, '<br>'), img: '', audio: ''}))};
  }
  if (looksJsonFeed(text)) return parseJsonFeed(text, url);
  const doc = readXml(text.trim()), root = doc?.documentElement;
  if (!root || !/^(rss|feed|rdf:rdf)$/i.test(root.nodeName)) {
    // лента испорчена настолько, что разбор XML невозможен: достаём записи по одной
    if (/<(item|entry)[\s>]/i.test(text)) {
      const list = FeedLite.parse(text, url);
      if (list.length) return {title: hostOf(url), broken: true, items: list.map(i => ({id: i.id, link: safeUrl(i.link, url), title: i.title, date: feedDate(i.date), html: '<p>' + esc(i.text) + '</p>', img: '', audio: ''}))};
    }
    throw new Error('это не RSS-лента');
  }
  const channel = kids(root, 'channel')[0] || root;
  const nodes = [...doc.getElementsByTagName('item'), ...doc.getElementsByTagName('entry')];
  const siteLink = kids(channel, 'link').find(l => (l.getAttribute('rel') || 'alternate') === 'alternate');
  return {title: plain(first(channel, 'title')) || hostOf(url), site: safeUrl(siteLink && (siteLink.getAttribute('href') || siteLink.textContent), url), items: nodes.slice(0, MAX_ITEMS).map(n => {
    const links = kids(n, 'link');
    const alt = links.find(l => (l.getAttribute('rel') || 'alternate') === 'alternate') || links[0];
    const guid = kids(n, 'guid')[0];
    const link = safeUrl(alt && (alt.getAttribute('href') || alt.textContent), url) || (guid && guid.getAttribute('isPermaLink') !== 'false' ? /^https?:/.test(guid.textContent.trim()) ? safeUrl(guid.textContent) : '' : '');
    const group = kids(n, 'media:group')[0] || n;
    const body = nm => { const k = kids(n, nm)[0]; return k ? (k.getAttribute('type') === 'xhtml' ? k.innerHTML : k.textContent.trim()) : ''; };
    const html = body('content:encoded') || body('content') || body('description') || body('summary') || esc(first(group, 'media:description')).replace(/\n/g, '<br>');
    const enc = [...kids(n, 'enclosure'), ...links.filter(l => l.getAttribute('rel') === 'enclosure'), ...kids(group, 'media:content')];
    // сайт открыт по https, поэтому http-адреса картинок и звука браузер не покажет
    const src = x => https(bigger(safeUrl(x && (x.getAttribute('url') || x.getAttribute('href')), url)));
    const audio = src(enc.find(x => /^audio\//.test(x.getAttribute('type') || '')));
    const isImg = x => /^image/.test(x.getAttribute('type') || x.getAttribute('medium') || '') || /\.(jpe?g|png|webp|gif|avif)(\?|$)/i.test(x.getAttribute('url') || '');
    let img = src([...enc, ...kids(n, 'media:content')].find(isImg)) || src(kids(group, 'media:thumbnail')[0] || kids(n, 'media:thumbnail')[0]);
    if (!img && /<img/i.test(html)) { const m = html.match(/<img[^>]*\ssrc\s*=\s*["']([^"']+)["']/i); if (m) img = https(safeUrl(Rules.decode(m[1]), link || url)); }
    const from = safeUrl(kids(n, 'source')[0]?.getAttribute('url'));
    const title = plain(first(n, 'title')) || plain(html).slice(0, 90) || 'Без названия';
    const who = kids(n, 'author')[0];
    return {id: first(n, 'guid', 'id') || link || title, link, title, author: plain(first(n, 'dc:creator') || (who && first(who, 'name')) || (who && !who.children.length ? who.textContent : '')).slice(0, 100),
      date: feedDate(first(n, 'pubdate', 'published', 'issued', 'updated', 'modified', 'dc:date')), html, img, audio, from};
  })};
}

// Из обычной ссылки (сайт, канал YouTube, репозиторий GitHub, слова для поиска) получаем адрес ленты.
async function resolve(input) {
  let s = input.trim();
  if (!s) throw new Error('пустой адрес');
  s = s.replace(/^feed:(\/\/)?/i, m => /^feed:https?:/i.test(s) ? '' : 'https://');
  if (!/^https?:\/\//i.test(s)) {
    if (!/^[^\s]+\.[^\s]{2,}(\/\S*)?$/.test(s)) return gnews(s);
    s = 'https://' + s;
  }
  if (!safeUrl(s)) throw new Error('адрес с логином и паролем не подходит');
  const u = new URL(s);
  if (u.hostname === 'github.com') {
    const [o, r] = u.pathname.split('/').filter(Boolean);
    if (o && r && !/\.atom$/.test(u.pathname)) return gh(o + '/' + r.replace(/\.git$/, ''));
  }
  if (/(^|\.)reddit\.com$/.test(u.hostname) && /^\/r\/[^/]+\/?$/.test(u.pathname)) return 'https://www.reddit.com' + u.pathname.replace(/\/?$/, '/.rss');
  const isYT = /(^|\.)youtube\.com$/.test(u.hostname);
  if (isYT) {
    const c = u.pathname.match(/\/channel\/(UC[\w-]{22})/), list = u.searchParams.get('list');
    if (c) return 'https://www.youtube.com/feeds/videos.xml?channel_id=' + c[1];
    if (list && u.pathname === '/playlist') return 'https://www.youtube.com/feeds/videos.xml?playlist_id=' + encodeURIComponent(list);
    if (u.pathname.startsWith('/feeds/')) return u.href;
  }
  const page = await pull(u.href, t => t.length > 100), text = page.text, base = page.url || u.href;
  if (looksFeed(text)) return page.moved ? base : u.href;
  if (isYT) {
    const m = text.match(/feeds\/videos\.xml\?channel_id=(UC[\w-]{22})/) || text.match(/"externalId":"(UC[\w-]{22})"/);
    if (m) return 'https://www.youtube.com/feeds/videos.xml?channel_id=' + m[1];
    throw new Error('не нашёл канал YouTube');
  }
  const doc = new DOMParser().parseFromString(text, 'text/html');
  const found = [...doc.querySelectorAll('link[type="application/rss+xml"],link[type="application/atom+xml"],link[type="application/feed+json"]')]
    .map(l => ({url: safeUrl(l.getAttribute('href'), base), t: (l.getAttribute('title') || '') + l.getAttribute('href')})).filter(l => l.url)
    .sort((a, b) => /comment|коммент/i.test(a.t) - /comment|коммент/i.test(b.t));
  if (found.length) return found[0].url;
  // ссылка на ленту бывает обычной кнопкой в подвале; иначе пробуем привычные адреса
  const guess = [...doc.querySelectorAll('a[href]')].map(a => safeUrl(a.getAttribute('href'), base)).filter(h => /(\/(rss|feed|atom)(\/|\.xml|$))|\.rss$/i.test(h)).slice(0, 3);
  if (window.Win) guess.push(...['/feed/', '/rss', '/rss.xml', '/feed.xml', '/atom.xml', '/index.xml'].map(p => new URL(p, base).href));
  for (const g of [...new Set(guess)]) { try { await pull(g, looksFeed); return g; } catch { /* дальше */ } }
  throw new Error('на этой странице не нашлась RSS-лента. Можно подписаться на новости сайта через поиск: введите site:' + u.hostname);
}

/* ---------- обновление ---------- */
const RULES = () => Rules.compile(set);
const everyOf = f => f.every ?? set.every;
// После ошибок проверяем всё реже: до суток. Просьбу сайта «зайдите позже» уважаем.
function planNext(f, err) {
  const step = Math.max(15, everyOf(f) || 60) * 60000;
  f.next = Date.now() + (err ? Math.max(Math.min(step * 2 ** Math.min(f.fails, 6), DAY), (err.retry || 0) * 1000) : step);
}
async function loadFeed(f, opts = {}) {
  const now = Date.now();
  try {
    let data, res = {};
    if (f.url === HUB_FEED) data = await hubFeed();
    else if (FeedLite.isGame(f.url)) data = await gameFeed(f);
    else {
      res = await pull(f.url, f.url.startsWith('https://api.github.com/') ? t => t.trim().startsWith('[') : looksFeed, f.loaded && !opts.full ? f : {});
      if (res.status !== 304) data = parseFeed(res.text, res.url || f.url);
    }
    if (!feeds.includes(f)) return [];
    f.error = ''; f.fails = 0; f.ok = now; planNext(f);
    if (res.bytes) traffic.push([f.url, res.bytes]);
    if (!data) return [];
    // сайт навсегда переехал: запоминаем новый адрес вместе со всеми статьями
    if (res.moved && res.url !== f.url && safeUrl(res.url) && !feedBy(res.url)) { await DB.renameFeed({from: f.url, to: res.url}); f.old = f.url; f.url = res.url; }
    f.etag = res.etag || ''; f.lastmod = res.lastmod || '';
    if (data.site) f.site = data.site;
    f.broken = !!data.broken;
    const {fresh} = await DB.ingest({feed: f.url, info: feedInfo(f), items: data.items, first: !f.loaded, cutoff: set.keep ? now - set.keep * DAY : 0, opts: FeedLite.isGame(f.url) ? {} : RULES()});
    if (FeedLite.isGame(f.url)) await applyGame(f, data.items);
    f.loaded = true; f.title ||= data.title;
    return fresh;
  } catch (e) {
    f.error = e.message; f.fails = (f.fails || 0) + 1; f.errAt = now; planNext(f, e);
    return [];
  }
}
let traffic = [], busy = false, progress = null;
const offline = () => navigator.onLine === false;
async function refresh(list = feeds, opts = {}) {
  list = list.filter(f => !f.paused && !f.arch);
  if (busy || !list.length) return [];
  if (offline()) { if (!opts.auto) toast('Нет интернета. Показаны сохранённые статьи.'); return []; }
  busy = true; progress = {n: 0, all: list.length}; drawBusy();
  const queue = [...list], fresh = [], hosts = {};
  const next = () => { const i = queue.findIndex(f => (hosts[hostOf(f.url)] || 0) < 2); return i < 0 ? null : queue.splice(i, 1)[0]; };
  const worker = async () => {
    while (queue.length) {
      const f = next(); if (!f) { await new Promise(r => setTimeout(r, 60)); continue; }
      const h = hostOf(f.url); hosts[h] = (hosts[h] || 0) + 1;
      fresh.push(...await loadFeed(f, opts)); hosts[h]--;
      progress.n++; drawBusy();
    }
  };
  await Promise.all(Array.from({length: window.Win ? 6 : 4}, worker));
  save('feeds', feeds);
  if (traffic.length) { DB.traffic({list: traffic}).catch(() => {}); traffic = []; }
  busy = false; progress = null; drawBusy();
  const failed = list.filter(f => f.error).length;
  // если не ответил никто, дело в связи, а не в лентах
  if (failed === list.length && list.length > 2) { for (const f of list) { f.fails = Math.max(0, f.fails - 1); f.next = Date.now() + 5 * 60000; } }
  await afterRefresh(fresh, failed, opts);
  const waiting = feeds.filter(f => !f.loaded && !f.error && !f.paused && !f.arch);
  if (waiting.length && waiting.some(f => !list.includes(f))) await refresh(waiting, opts);
  return fresh;
}
const due = (now = Date.now()) => feeds.filter(f => !f.paused && !f.arch && everyOf(f) && (f.next || 0) <= now);
async function sendTg(text) {
  if (!set.tgToken || !set.tgChat) return false;
  try {
    const r = await fetch('https://api.telegram.org/bot' + set.tgToken + '/sendMessage', {method: 'POST', body: new URLSearchParams({chat_id: set.tgChat, text})});
    return r.ok;
  } catch { return false; }
}
function addFeed(url, category, title, dir) {
  if (feedBy(url)) { toast('Такая подписка уже есть'); return null; }
  const f = {url, title: title || '', dir: dir || dirForCat(category), cat: CATS.includes(category) ? category : 'Другое', added: Date.now()};
  feeds.push(f); save('feeds', feeds); return f;
}
async function removeFeeds(list) {
  feeds = feeds.filter(f => !list.includes(f)); save('feeds', feeds);
  for (const f of list) await DB.dropFeed({feed: f.url});
}

/* ---------- очистка HTML ---------- */
const OK = new Set('P BR A B STRONG I EM U S SUB SUP UL OL LI BLOCKQUOTE PRE CODE H2 H3 H4 H5 IMG FIGURE FIGCAPTION TABLE THEAD TBODY TR TD TH HR DIV SPAN DL DT DD'.split(' '));
const picUrl = (u, keep) => !u ? '' : window.Win ? Win.img(u, keep) : u;
function clean(html, base, keep) {
  const src = new DOMParser().parseFromString(html, 'text/html').body, out = document.implementation.createHTMLDocument('').createElement('div');
  (function walk(from, to, depth) {
    if (depth > 60) { to.append(from.textContent); return; }
    for (const n of from.childNodes) {
      if (n.nodeType === 3) { to.append(n.textContent); continue; }
      if (n.nodeType !== 1 || /^(SCRIPT|STYLE|IFRAME|OBJECT|EMBED|TEMPLATE|NOSCRIPT|SVG|MATH|FORM|BUTTON|INPUT|TEXTAREA|SELECT|LINK|META|BASE)$/i.test(n.tagName)) continue;
      const tag = n.tagName === 'H1' ? 'H2' : n.tagName;
      if (!OK.has(tag)) { walk(n, to, depth + 1); continue; }
      const el = to.ownerDocument.createElement(tag);
      if (tag === 'A') { const h = safeUrl(n.getAttribute('href'), base); if (h) { el.setAttribute('href', h); el.setAttribute('target', '_blank'); el.setAttribute('rel', 'noopener noreferrer'); } }
      if (tag === 'IMG') {
        const s = safeUrl(n.getAttribute('src') || n.getAttribute('data-src'), base);
        if (!s || +n.getAttribute('width') === 1 || +n.getAttribute('height') === 1) continue;
        el.setAttribute('src', picUrl(https(s), keep)); el.setAttribute('data-u', https(s)); el.setAttribute('alt', n.getAttribute('alt') || ''); if (n.getAttribute('title')) el.setAttribute('title', n.getAttribute('title'));
        el.setAttribute('loading', 'lazy'); el.setAttribute('referrerpolicy', 'no-referrer');
      }
      walk(n, el, depth + 1);
      if (/^(P|DIV|SPAN)$/.test(tag) && !el.childNodes.length) continue;
      to.append(el);
    }
  })(src, out, 0);
  return out.innerHTML;
}

/* ---------- файлы ---------- */
function download(name, data, type) {
  if (window.Win) return Win.save(name, data);
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([data], {type})); a.download = name; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
const xml = s => esc(String(s).replace(/[\x00-\x08\x0b\x0c\x0e-\x1f]/g, ''));
function buildRss() {
  return `<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0">\n<channel>\n<title>${xml(mine.title)}</title>\n<link>${xml(mine.link)}</link>\n<description>${xml(mine.desc || mine.title)}</description>\n` +
    mine.entries.map(e => `<item>\n<title>${xml(e.title)}</title>\n${e.link ? `<link>${xml(e.link)}</link>\n` : ''}<guid isPermaLink="false">${xml(e.id)}</guid>\n<pubDate>${new Date(e.date).toUTCString()}</pubDate>\n<description>${xml(e.text)}</description>\n</item>\n`).join('') + '</channel>\n</rss>\n';
}
function buildOpml() {
  const line = f => `<outline type="rss" text="${xml(f.title || f.url)}" title="${xml(f.title || f.url)}" category="${xml(catOf(f))}" xmlUrl="${xml(f.url)}"${f.site ? ` htmlUrl="${xml(f.site)}"` : ''}/>\n`;
  const own = id => feeds.filter(f => !isSpecial(f.url) && (f.dir || '') === id).map(line).join('');
  const walk = id => kidsOf(id).map(d => { const inner = walk(d.id) + own(d.id); return inner && `<outline text="${xml(d.name)}" title="${xml(d.name)}">\n${inner}</outline>\n`; }).join('');
  return '<?xml version="1.0" encoding="UTF-8"?>\n<opml version="2.0"><head><title>Мое_лента</title><dateCreated>' + new Date().toUTCString() + '</dateCreated></head><body>\n' + walk('') + own('') + '</body></opml>\n';
}
// Папки из чужого OPML сохраняются вместе с вложенностью.
function readOpml(text) {
  const doc = readXml(text), body = doc?.getElementsByTagName('body')[0];
  if (!body) throw new Error('это не файл OPML');
  let n = 0, skip = 0;
  (function walk(node, dir) {
    for (const o of node.children) {
      if (o.nodeName.toLowerCase() !== 'outline') continue;
      const attr = k => [...o.attributes].find(a => a.name.toLowerCase() === k)?.value || '';
      const u = safeUrl(attr('xmlurl')), name = attr('title') || attr('text');
      if (u) { if (feedBy(u)) { skip++; continue; } const f = addFeed(u, attr('category').split(/[,/]/).filter(Boolean)[0], name, dir); if (f) { f.site = safeUrl(attr('htmlurl')); n++; } }
      else if (name && !attr('xmlurl')) { const d = addDir(name, dir); walk(o, d?.id || dir); }
    }
  })(body, '');
  save('feeds', feeds);
  return {n, skip};
}

/* ---------- переход с 1.x ---------- */
// Подписки, избранное и прочитанное из 1.x лежали в localStorage. Переносим один раз, исходные данные подписок не меняем.
async function migrate() {
  if (!dirs) {
    dirs = [];
    for (const c of CATS) if (feeds.some(f => (CATS.includes(f.cat) ? f.cat : 'Другое') === c)) addDir(c);
  }
  for (const f of feeds) if (!f.dir || !dirById(f.dir)) f.dir = dirForCat(f.cat);
  save('dirs', dirs);
  if (load('moved2', false)) return 0;
  const old = load('items', []);
  const by = {};
  for (const i of old) (by[i.feed] ??= []).push(i);
  let n = 0;
  for (const [feed, list] of Object.entries(by)) {
    for (const i of list) for (const k of ['img', 'audio']) if (i[k] && i[k] === i.feed) i[k] = '';
    await DB.ingest({feed, first: true, opts: {}, items: list.map(i => ({id: String(i.id), link: safeUrl(i.link), title: String(i.title), date: +i.date || 0, html: String(i.html || ''), img: safeUrl(i.img), audio: safeUrl(i.audio), from: i.from || '', read: i.read, fav: i.fav}))});
    n += list.length;
  }
  save('feeds', feeds); save('moved2', Date.now());
  try { localStorage.setItem('ml_items', JSON.stringify(old.filter(i => i.fav))); } catch { /* не страшно */ }
  return n;
}
