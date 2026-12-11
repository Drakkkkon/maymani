'use strict';
const $ = (s) => document.querySelector(s);
const SITE = 'https://drakkkkon.github.io/maymani/';
const SHORT = { money: 'Учёт доходов и расходов', ilife: 'Идеи, дела, кино, музыка, фото', polka: 'Книжные полки и стеллажи', topsecret: 'Читалка и библиотека комиксов', cows: 'Кликер про коров и молоко', grabber: 'Фото со страниц в ZIP', gorod: 'Градостроитель с домами и дорогами', memy: 'Шаблон, текст и JPEG', lenta: 'Все RSS-подписки в одной ленте', anubis: 'Египетский пиксельный кликер', podpiski: 'Учёт ежемесячных подписок' };
const PNG = ['hub', 'money', 'ilife', 'polka', 'topsecret', 'cows', 'grabber', 'gorod', 'memy', 'lenta', 'anubis', 'podpiski', 'limity', 'novelly', 'oldbook', 'nakleyki'];
const ICON = {
  home: '<path d="M4 11l8-7 8 7v9h-5v-6H9v6H4z"/>', apk: '<rect x="7" y="3" width="10" height="18" rx="2"/><path d="M11 18h2"/>',
  web: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/>', win: '<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M8 21h8M12 17v4"/>',
  set: '<circle cx="12" cy="12" r="3"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M18.4 5.6l-2.1 2.1M7.7 16.3l-2.1 2.1"/>',
  dl: '<path d="M12 4v11M7 11l5 5 5-5M5 20h14"/>'
};
const svg = (n) => '<svg viewBox="0 0 24 24" aria-hidden="true">' + ICON[n] + '</svg>';
const PAGES = [['home', 'Главная'], ['apk', 'APK'], ['web', 'Сайты'], ['win', 'Windows'], ['set', 'Настройки']];
const SECTIONS = {
  apk: { title: 'APK', sub: 'Приложения для Android', has: (v) => v.kind === 'apk' || !!v.apk, show: (v) => (v.apk ? Object.assign({}, v, v.apk) : v) },
  web: { title: 'Сайты', sub: 'Все версии веб-сайтов', has: (v) => v.kind === 'web' },
  win: { title: 'Windows', sub: 'Программы для компьютера и прочие архивы', has: (v) => v.kind !== 'web' && v.kind !== 'apk' && !v.apk }
};
let data = null, state = {}, page = 'home', site = null;
const downloads = new Map(), openGroups = new Set(), openItems = new Set();

const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const plural = (n) => { const m = n % 100, k = n % 10; return n + ' ' + (m > 10 && m < 15 ? 'версий' : k === 1 ? 'версия' : k > 1 && k < 5 ? 'версии' : 'версий'); };
const date = (iso) => (iso ? new Date(iso + 'T12:00:00').toLocaleDateString('ru-RU', { day: 'numeric', month: 'long', year: 'numeric' }) : '');
const size = (n) => (!n ? '' : n >= 1048576 ? (n / 1048576).toFixed(1).replace('.', ',') + ' МБ' : Math.max(1, Math.round(n / 1024)) + ' КБ');
const icon = (p) => (PNG.includes(p.id) ? '../assets/icons/' + p.id + '.png' : SITE + p.icon);
const query = () => $('#q').value.trim().toLowerCase();

function nav() {
  $('#nav').innerHTML = PAGES.map(([id, t]) => '<button type="button" data-page="' + id + '"' + (id === page ? ' aria-current="page"' : '') + '>' + svg(id) + '<span>' + t + '</span></button>').join('');
}
const head = (t, s) => '<h1>' + t + '</h1><p class="sub">' + s + '</p>';
const banner = () => (state.update && state.update.state === 'ready'
  ? '<div class="card row banner"><div class="t">' + esc(state.update.text) + '<small>Программа перезапустится за несколько секунд</small></div><button type="button" class="btn primary" data-act="update">Перезапустить и обновить</button></div>' : '');

function home() {
  const q = query();
  const list = data.programs.filter((p) => p.site && (!q || (p.name + ' ' + (p.siteBlurb || '') + ' ' + (SHORT[p.id] || '')).toLowerCase().includes(q)));
  return head('Мои сайты', 'Нажмите на карточку — сайт откроется прямо в программе') + '<div class="tiles">' + list.map((p) => {
    const v = p.versions[0] || {};
    return '<button type="button" class="card tile" data-open="' + esc(p.id) + '"><span class="top"><span class="ico"><img src="' + esc(icon(p)) + '" alt=""></span><span class="vb">' + esc(v.v === '—' ? '' : 'v' + v.v) + '</span></span><b>' + esc(p.name) + '</b><span class="d">' + esc(SHORT[p.id] || p.siteBlurb || '') + '</span><span class="go">Открыть сайт ›</span></button>';
  }).join('') + '</div>' + (list.length ? '' : '<p class="sub">Среди сайтов ничего не найдено. Версии ищутся в разделах APK, Сайты и Windows.</p>');
}
const shots = (v) => (v.shots && v.shots.length ? '<div class="shots">' + v.shots.slice(0, 4).map((s) => '<button type="button" class="shot card" title="' + esc(s.cap) + '" data-url="' + esc(SITE + s.src) + '"><img src="' + esc(SITE + s.src) + '" alt="' + esc(s.cap) + '" loading="lazy"></button>').join('') + '</div>' : '');
function fileCell(v) {
  if (v.private) return '<button type="button" class="btn" data-url="' + esc(data.driveFolder.url) + '">Открыть на Диске</button>';
  if (!v.file || v.missing || !v.path) return '<span>Нет архива</span>';
  const d = downloads.get(v.path);
  if (d && d.state === 'run') return '<button type="button" class="btn" disabled>' + Math.round(d.done * 100) + '%</button><span>Скачиваю…</span>';
  if (d && d.state === 'ok') return '<button type="button" class="btn" data-reveal="' + esc(v.path) + '">Показать в папке</button><span>Скачано</span>';
  const err = d && d.state === 'bad' ? 'Файл повреждён, удалён' : d && d.state === 'fail' ? 'Не скачалось' : size(v.size);
  return '<button type="button" class="btn primary" data-dl="' + esc(v.path) + '">' + svg('dl') + 'Скачать</button><span>' + esc(err) + '</span>';
}
function section(id) {
  const S = SECTIONS[id], q = query();
  const groups = data.programs.map((p) => {
    const all = p.versions.filter(S.has).sort((a, b) => String(b.date || '').localeCompare(String(a.date || '')));
    const list = all.map((v) => (S.show ? S.show(v) : v)).filter((v) => !q || (p.name + ' ' + v.v + ' ' + (v.name || '') + ' ' + (v.items || []).join(' ')).toLowerCase().includes(q));
    if (!list.length) return '';
    const key = id + ':' + p.id;
    const open = q || openGroups.has(key);
    const rows = !open ? '' : list.map((v, i) => {
      const k = key + ':' + i + ':' + v.v, items = v.items || [], full = openItems.has(k);
      return '<div class="ver"><div class="t"><b>' + esc(v.v && v.v !== '—' ? v.v : v.name || 'Без номера') + '</b>' + esc([date(v.date), v.time].filter(Boolean).join(', ')) +
        '<ul>' + (full ? items : items.slice(0, 1)).map((t) => '<li>' + esc(t) + '</li>').join('') + '</ul>' +
        (items.length > 1 ? '<button type="button" class="more" data-more="' + esc(k) + '">' + (full ? 'Свернуть' : 'Ещё ' + (items.length - 1)) + '</button>' : '') +
        shots(v) + '</div><div class="dl">' + fileCell(v) + '</div></div>';
    }).join('');
    return '<details class="card" data-group="' + esc(key) + '"' + (open ? ' open' : '') + '><summary><img src="' + esc(icon(p)) + '" alt=""><b>' + esc(p.name) + '</b><span>' + plural(list.length) + '</span></summary>' + rows + '</details>';
  }).join('');
  return head(S.title, S.sub) + (groups || '<p class="sub">Ничего не найдено.</p>');
}
const row = (t, s, control) => '<div class="card row"><div class="t">' + t + '<small>' + s + '</small></div>' + control + '</div>';
const toggle = (key, t, s, off) => row(t, s, '<span>' + (state[key] && !off ? 'Вкл.' : 'Откл.') + '</span><button type="button" class="sw" role="switch" aria-label="' + t + '" aria-checked="' + !!(state[key] && !off) + '" data-toggle="' + key + '"' + (off ? ' disabled' : '') + '></button>');
const button = (act, t) => '<button type="button" class="btn" data-act="' + act + '">' + t + '</button>';
function settings() {
  const opt = (v, t) => '<option value="' + v + '"' + (state.theme === v ? ' selected' : '') + '>' + t + '</option>';
  const u = state.update || {};
  return head('Настройки', '') + '<h2>Внешний вид</h2>' +
    row('Тема', 'Как в Windows, светлая или тёмная', '<select id="theme" aria-label="Тема">' + opt('system', 'Как в Windows') + opt('light', 'Светлая') + opt('dark', 'Тёмная') + '</select>') +
    toggle('mica', 'Эффект Mica', state.canMica ? 'Фон окна подкрашивается под обои' : 'Работает только в Windows 11 версии 22H2 и новее', !state.canMica) +
    '<h2>Уведомления и запуск</h2>' +
    toggle('notify', 'Сообщать о новых версиях', 'Уведомления Windows, проверка раз в час') +
    row('Проверка', 'Данные сайта: ' + esc(state.dataStamp || '—'), button('refresh', 'Проверить сейчас') + button('test', 'Пробное уведомление')) +
    toggle('auto', 'Запускать вместе с Windows', 'Тихо, значком возле часов') +
    toggle('tray', 'При закрытии сворачивать в трей', 'Чтобы уведомления продолжали приходить') +
    '<h2>Обновление программы</h2>' +
    row('Мое_Сайты для Windows ' + esc(state.version), esc(u.text || 'Новая версия скачивается и ставится сама'), '<button type="button" class="btn" data-act="update"' + (u.state === 'busy' ? ' disabled' : '') + '>' + (u.state === 'ready' ? 'Перезапустить и обновить' : 'Проверить') + '</button>');
}

/* сайт внутри окна: сама страница — отдельный слой поверх #sitearea */
function placeSite() {
  if (!site) { ms.call('site-bounds', null); return; }
  const r = $('#sitearea').getBoundingClientRect();
  ms.call('site-bounds', { x: r.x, y: r.y, width: r.width, height: r.height });
}
function render() {
  if (!data) { $('#page').innerHTML = head('Нет данных', 'Проверьте интернет и перезапустите программу'); return; }
  document.body.classList.toggle('mica', !!(state.canMica && state.mica));
  nav();
  $('#page').hidden = !!site;
  $('#sitebar').hidden = $('#sitearea').hidden = !site;
  if (site) return;
  const top = $('#page').scrollTop;
  $('#page').innerHTML = banner() + (page === 'home' ? home() : page === 'set' ? settings() : section(page));
  $('#page').scrollTop = top;
}
function go(id) { page = id; site = null; $('#q').value = ''; placeSite(); render(); $('#page').scrollTop = 0; }
async function openSite(id) {
  const p = data.programs.find((x) => x.id === id);
  if (!p) return;
  if (!p.site) { ms.call('external', SITE + p.page); return; }
  site = p;
  $('#sitename').textContent = p.name;
  render();
  await ms.call('site-open', p.site);
  placeSite();
}

document.addEventListener('click', (e) => {
  const b = e.target.closest('button, summary');
  if (!b) return;
  const d = b.dataset;
  if (b.tagName === 'SUMMARY') {
    e.preventDefault();
    const k = b.parentElement.dataset.group;
    if (openGroups.has(k)) openGroups.delete(k); else openGroups.add(k);
    render();
  } else if (d.page) go(d.page);
  else if (d.open) openSite(d.open);
  else if (d.dl) ms.call('download', d.dl);
  else if (d.reveal) ms.call('reveal', d.reveal);
  else if (d.url) ms.call('external', d.url);
  else if (d.more) { if (openItems.has(d.more)) openItems.delete(d.more); else openItems.add(d.more); render(); }
  else if (d.toggle) ms.call('set', d.toggle, b.getAttribute('aria-checked') !== 'true');
  else if (d.act) ms.call(d.act);
  else if (d.site === 'close') go('home');
  else if (d.site) ms.call('site-nav', d.site);
});
document.addEventListener('change', (e) => { if (e.target.id === 'theme') ms.call('set', 'theme', e.target.value); });
$('#q').addEventListener('input', () => {
  if (site) { site = null; placeSite(); }
  if (page === 'set') page = 'home';
  render();
});
window.addEventListener('resize', () => { if (site) placeSite(); });

ms.on('state', (s) => { state = s; if (!site) render(); else document.body.classList.toggle('mica', !!(s.canMica && s.mica)); });
ms.on('data', (d) => { data = d; render(); });
ms.on('download', (d) => { downloads.set(d.rel, d); render(); });
ms.on('goto', (id) => openSite(id));
ms.on('site', (s) => {
  $('#siteinfo').textContent = s.error ? 'Сайт не открылся — проверьте интернет и нажмите ⟳' : s.loading ? 'Загружаю…' : '';
  document.querySelector('[data-site="back"]').disabled = !s.back;
});
ms.call('init').then((r) => { data = r.data; state = r.state; r.downloads.forEach((d) => downloads.set(d.rel, d)); render(); });
