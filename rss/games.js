'use strict';
/* Игры (с 1.5.0): отслеживание игр в Steam и Epic Games, бесплатные раздачи Epic. */
const isSpecial = u => u === HUB_FEED || FeedLite.isGame(u);
const gameNews = i => FeedLite.isGame(i.feed) && !i.id.endsWith('none');
const gameName = url => decodeURIComponent(url.slice('game:epic:'.length));
const gameLabel = url => url === 'epic:free' ? 'Бесплатные игры Epic Games' : url.startsWith('game:steam:') ? 'Игра в Steam, номер ' + url.slice(11) : 'Игра в Epic Games';

async function itadId(title) {
  // ключ отправляем только самому IsThereAnyDeal, без посредников
  let list;
  try { list = JSON.parse(await get('https://api.isthereanydeal.com/games/search/v1?results=10&title=' + encodeURIComponent(title) + '&key=' + encodeURIComponent(set.itad))); }
  catch { throw new Error('IsThereAnyDeal не ответил: проверьте ключ в «Настройках»'); }
  const same = s => s.toLowerCase().replace(/[^\p{L}\p{N}]+/gu, '');
  const game = list.find(g => same(g.title) === same(title)) || list.find(g => g.type === 'game') || list[0];
  if (!game) throw new Error('IsThereAnyDeal не знает такую игру');
  return game.id;
}
let epicFree = null; // последний ответ Epic о раздачах, для страницы «Игры»
async function gameFeed(f) {
  if (f.url.startsWith('game:epic:') && set.itad && (!f.itad || f.itadKey !== set.itad)) { f.itad = await itadId(gameName(f.url)); f.itadKey = set.itad; }
  const req = FeedLite.request(f.url, {key: set.itad, id: f.itad});
  let body;
  if (req.post) {
    const r = await fetch(req.url, {method: 'POST', headers: {'content-type': 'application/json'}, body: req.post, signal: AbortSignal.timeout(15000)});
    if (!r.ok) throw new Error('IsThereAnyDeal: ошибка ' + r.status);
    body = await r.text();
  } else {
    body = await fetchText(req.url, t => t.trim().startsWith('{'));
    if (req.url === FeedLite.EPIC_FREE) epicFree = body;
  }
  const list = FeedLite.parse(body, f.url).map(i => ({id: i.id, link: i.link, title: i.title, date: 0, html: '<p>' + esc(i.text) + '</p>', img: safeUrl(i.img), audio: ''}));
  return {title: gameLabel(f.url), items: list};
}
// У игры показываем только нынешнее состояние: прежние цены из ленты убираем, избранное остаётся.
function applyGame(f, list) {
  const ids = new Set(list.map(i => i.id));
  items = items.filter(i => i.feed !== f.url || i.fav || ids.has(i.id));
  f.current = [...ids];
  f.state = list[0] ? {title: list[0].title, html: list[0].html, link: list[0].link, img: list[0].img} : null;
}

async function loadEpicFree() {
  if (epicFree !== null) return;
  epicFree = '';
  try { epicFree = await fetchText(FeedLite.EPIC_FREE, t => t.trim().startsWith('{')); }
  catch { epicFree = 'error'; }
  if (page === 'games') render();
}
function freeBlock() {
  const follow = feeds.some(f => f.url === 'epic:free');
  let h = '<h2>Бесплатные игры Epic Games</h2>' + (follow ? '<p class="meta">Новые раздачи приходят в «Ленту» (раздел «Игры») и в уведомления, если они включены.</p>' : '<button class="main" data-game="followfree">Следить за раздачами</button>');
  if (!epicFree) { loadEpicFree(); return h + '<p class="meta">Загружаю раздачи…</p>'; }
  let list;
  try { list = FeedLite.epicList(epicFree); }
  catch { return h + '<p class="err">Не получилось загрузить раздачи.</p><button data-game="reload">Повторить</button>'; }
  const now = list.filter(g => g.now === 'free'), soon = list.filter(g => g.now !== 'free' && g.nextFree).sort((a, b) => a.next.localeCompare(b.next));
  const card = (g, note) => `<div class="card">${safeUrl(g.img) ? `<img class="gimg" src="${esc(g.img)}" alt="" loading="lazy" referrerpolicy="no-referrer">` : ''}<b>${esc(g.mystery ? 'Секретная игра' : g.title)}</b><div class="meta">${note}</div><div class="row acts"><a class="btn" href="${esc(g.link)}" target="_blank" rel="noopener noreferrer">Открыть в Epic ↗</a></div></div>`;
  h += now.map(g => card(g, 'Бесплатно сейчас, забрать до ' + FeedLite.when(g.end))).join('') || '<p class="meta">Прямо сейчас бесплатных игр нет.</p>';
  h += soon.slice(0, 3).map(g => card(g, 'Будет бесплатно с ' + FeedLite.when(g.next))).join('');
  return h + '<p class="meta">Время по Казахстану. Обычно раздача меняется раз в неделю, а во время праздничной распродажи каждый день.</p>';
}

let gameFound = {q: '', list: [], busy: false, note: ''};
async function findGames(q) {
  const mine_ = gameFound = {q, list: [], busy: true, note: ''};
  render();
  // можно вставить и ссылку на страницу игры
  const steam = q.match(/store\.steampowered\.com\/app\/(\d+)/), epic = q.match(/store\.epicgames\.com\/(?:[\w-]+\/)?(?:p|bundles)\/([\w-]+)/);
  if (steam) mine_.list = [{id: steam[1], name: ''}];
  else if (epic) mine_.q = epic[1].replace(/-[0-9a-f]{6}$/, '').replace(/-/g, ' ');
  else {
    try {
      const d = JSON.parse(await fetchText('https://store.steampowered.com/api/storesearch/?cc=kz&l=russian&term=' + encodeURIComponent(q), t => t.trim().startsWith('{')));
      mine_.list = (d.items || []).slice(0, 8).map(g => ({id: String(g.id), name: g.name, img: g.tiny_image, price: g.price ? (g.price.final / 100).toLocaleString('ru-RU') + ' ' + (g.price.currency === 'KZT' ? '₸' : g.price.currency) : ''}));
    } catch { mine_.note = 'Поиск Steam сейчас не отвечает. Можно вставить ссылку на страницу игры.'; }
  }
  mine_.busy = false;
  if (page === 'games' && gameFound === mine_) render();
}
async function followGame(url, name, newsUrl) {
  const f = addFeed(url, 'Игры', name);
  if (!f) return;
  if (newsUrl && !feeds.some(x => x.url === newsUrl)) { const n = addFeed(newsUrl, 'Игры', 'Новости: ' + (name || 'игра')); if (n) await loadFeed(n); }
  render();
  await loadFeed(f);
  if (!name && f.state) f.title = f.state.title.replace(/^\S+ /, '').replace(/: .*$/, '');
  store();
  toast(f.error ? 'Добавлено, но не загрузилось: ' + f.error : 'Игра отслеживается');
  if (page === 'games') render();
}
function pageGames() {
  const tracked = feeds.filter(f => /^game:/.test(f.url));
  const has = url => feeds.some(f => f.url === url);
  let h = '<h2>Следить за игрой</h2><form id="gfind"><div class="row"><input id="gq" type="search" required aria-label="Название игры или ссылка" placeholder="Название или ссылка на игру" value="' + esc(gameFound.q) + '"><button class="main">Найти</button></div></form>' +
    '<label><input type="checkbox" id="gnews" checked style="width:auto"> вместе с новостями об игре</label>';
  if (gameFound.busy) h += '<p class="meta">Ищу…</p>';
  else if (gameFound.q) {
    if (gameFound.note) h += `<p class="err">${esc(gameFound.note)}</p>`;
    h += gameFound.list.map(g => `<div class="card"><b>${esc(g.name || 'Игра Steam № ' + g.id)}</b><div class="meta">${esc(g.price || '')}</div><div class="row acts">
${has('game:steam:' + g.id) ? '<button disabled>✓ Steam</button>' : `<button class="main" data-game="steam" data-id="${esc(g.id)}" data-name="${esc(g.name)}">Следить в Steam</button>`}
${g.name ? (has('game:epic:' + encodeURIComponent(g.name)) ? '<button disabled>✓ Epic</button>' : `<button data-game="epic" data-name="${esc(g.name)}">Следить в Epic</button>`) : ''}</div></div>`).join('');
    if (!/store\.steampowered/.test(gameFound.q)) h += `<div class="row"><button data-game="epic" data-name="${esc(gameFound.q)}">Следить в Epic за «${esc(gameFound.q)}»</button></div>`;
  }
  h += `<h2>Мои игры (${tracked.length})</h2>` + (tracked.map(f => {
    const s = f.state, steam = f.url.startsWith('game:steam:');
    return `<div class="card"><div class="meta">${steam ? 'Steam' : 'Epic Games'}</div><b>${esc(f.title || gameLabel(f.url))}</b>
${s ? `<div>${esc(s.title)}</div><div class="meta">${esc(plain(s.html))}</div>` : '<div class="meta">Нажмите ↻ вверху, чтобы проверить.</div>'}${f.error ? `<div class="err">Ошибка: ${esc(f.error)}</div>` : ''}
<div class="row acts">${s && safeUrl(s.link) ? `<a class="btn" href="${esc(s.link)}" target="_blank" rel="noopener noreferrer">Открыть ↗</a>` : ''}<button data-game="del" data-url="${esc(f.url)}">Не следить</button></div></div>`;
  }).join('') || '<p class="meta">Пока ни одной игры.</p>');
  if (tracked.some(f => f.url.startsWith('game:epic:')) && !set.itad) h += '<p class="meta">Для обычной цены игры в Epic нужен бесплатный ключ: <a href="#help-itad" data-game="help">инструкция</a>.</p>';
  return h + freeBlock();
}
document.addEventListener('submit', e => { if (e.target.id === 'gfind') findGames($('#gq').value.trim()); });
document.addEventListener('click', e => {
  const t = e.target.closest('[data-game]'); if (!t) return;
  const {game, id, name, url} = t.dataset, withNews = $('#gnews')?.checked;
  if (game === 'steam') return followGame('game:steam:' + id, name, withNews ? 'https://store.steampowered.com/feeds/news/app/' + id + '/?l=russian' : '');
  if (game === 'epic') return followGame('game:epic:' + encodeURIComponent(name), name, withNews ? gnews(name + ' игра') : '');
  if (game === 'followfree') { const f = addFeed('epic:free', 'Игры', 'Бесплатные игры Epic'); render(); if (f) loadFeed(f).then(() => { store(); render(); }); return; }
  if (game === 'reload') { epicFree = null; return render(); }
  if (game === 'del' && confirm('Перестать следить за игрой? Подписку на новости, если она есть, можно удалить в «Подписках».')) {
    feeds = feeds.filter(f => f.url !== url); items = items.filter(i => i.fav || i.feed !== url); cat = 'Все'; store(); return render();
  }
  if (game === 'help') { e.preventDefault(); page = 'settings'; render(); const el = $('#help-itad'); el.open = true; el.scrollIntoView(); }
});
// раздачи Epic включаем один раз; убранную подписку не возвращаем
addEventListener('DOMContentLoaded', () => {
  if (load('epicAdded', false)) return;
  const f = addFeed('epic:free', 'Игры', 'Бесплатные игры Epic');
  save('epicAdded', true);
  if (f) setTimeout(() => refresh([f]), 0);
});
