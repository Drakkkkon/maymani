'use strict';
/* Мост к программе для Windows (rss/windows). В обычном браузере window.Win нет, и сайт работает сам. */
if (window.chrome?.webview?.postMessage && location.hostname === 'lenta.example') window.Win = (() => {
  let n = 0; const wait = new Map(), wv = chrome.webview;
  const call = (op, args = {}) => new Promise((ok, no) => { wait.set(++n, {ok, no}); wv.postMessage(JSON.stringify({id: n, op, ...args})); });
  const tell = (op, args = {}) => wv.postMessage(JSON.stringify({op, ...args}));
  const bytesOf = b64 => Uint8Array.from(atob(b64 || ''), c => c.charCodeAt(0));
  const b64Of = data => { const u = typeof data === 'string' ? new TextEncoder().encode(data) : data; let s = ''; for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000)); return btoa(s); };
  const info = {version: '', autostart: false, prev: '', update: null, syncDir: '', updText: ''};
  wv.addEventListener('message', e => {
    const m = typeof e.data === 'string' ? JSON.parse(e.data) : e.data;
    if (m.id) { const p = wait.get(m.id); wait.delete(m.id); if (p) 'err' in m ? p.no(new Error(m.err)) : p.ok(m.res); return; }
    if (m.ev === 'tick') tick().finally(() => sleepy());
    if (m.ev === 'refresh') refresh(feeds, {});
    if (m.ev === 'go') { if (m.view) go('smart', m.view); if (m.page) openPage(m.page); }
    if (m.ev === 'hidden') { hidden = true; savePos(); tick().finally(() => sleepy()); }
    if (m.ev === 'shown') { hidden = false; recount(); tick(); }
    if (m.ev === 'full') document.body.classList.toggle('fullread', m.on);
    if (m.ev === 'update') { info.update = m.info; info.updText = m.text || ''; if (page === 'settings' && tab === 'notify') render(); }
  });
  let hidden = false;
  // Окно спрятано: сообщаем, когда разбудить. До этого программа усыпляет страницу и почти не занимает память.
  const sleepy = () => { if (hidden && !busy && $('#audio').paused && !talk.list.length && !aiBusy()) tell('sleep', {until: Math.max(nextCheck(), Date.now() + 60000, nextNote())}); else if (hidden) setTimeout(sleepy, 5000); };

  /* ---------- уведомления ---------- */
  // переживают выгрузку страницы: иначе в тихие часы накопленное потерялось бы
  let held = [], lastNote = 0; const keepHeld = () => save('held', {held: held.slice(-60), lastNote});
  const minutes = s => { const [h, m] = String(s || '0:0').split(':'); return +h * 60 + +m || 0; };
  const quiet = (d = new Date()) => { if (!set.nQuiet) return false; const t = d.getHours() * 60 + d.getMinutes(), a = minutes(set.nFrom), b = minutes(set.nTo); return a === b ? false : a < b ? t >= a && t < b : t >= a || t < b; };
  const nextNote = () => held.length && !quiet() ? lastNote + set.nEvery * 60000 : 0;
  // Что показать сейчас: важное сразу, остальное одной сводкой не чаще заданного; в тихие часы всё копится.
  function plan(fresh, now = Date.now(), date = new Date(now)) {
    const starred = i => !!feedBy(i.feed)?.star;
    const ok = fresh.filter(i => !i.mute && !set.nSkip.includes(i.feed) && {off: false, digest: true, each: true, important: i.important || gameNews(i), star: i.important || gameNews(i) || starred(i)}[set.nMode]);
    held.push(...ok); held = held.slice(-500);
    if (set.nMode === 'off') { held = []; return []; }
    if (!held.length || quiet(date)) return [];
    const urgent = held.filter(i => i.important || gameNews(i)), out = [];
    for (const i of urgent.slice(0, 2)) out.push({title: srcName(i), text: i.title, url: i.link});
    if (urgent.length > 2) out.push({title: 'Важное: ещё ' + (urgent.length - 2), text: urgent.slice(2, 5).map(i => i.title).join('\n'), view: 'important'});
    held = held.filter(i => !urgent.includes(i));
    if (held.length && (now < lastNote || now - lastNote >= set.nEvery * 60000)) { // часы могли перевести назад
      if (set.nMode === 'each') for (const i of held.slice(0, 4)) out.push({title: srcName(i), text: i.title, url: i.link});
      const rest = set.nMode === 'each' ? held.slice(4) : held;
      if (rest.length === 1) out.push({title: srcName(rest[0]), text: rest[0].title, url: rest[0].link});
      else if (rest.length) out.push({title: plural(rest.length, 'новая запись', 'новые записи', 'новых записей'), text: rest.slice(0, 3).map(i => i.title).join('\n'), view: 'unread'});
      held = []; lastNote = now;
    }
    return out;
  }
  const show = list => { keepHeld(); for (const t of list) tell('toast', {title: t.title, text: t.text, url: safeUrl(t.url), view: t.view || '', page: t.page || ''}); };
  async function daily() {
    show(plan([]));
    if (!set.nDaily || quiet()) return;
    const now = new Date(), day = now.toDateString();
    if (now.getHours() * 60 + now.getMinutes() < minutes(set.nDaily) || load('noted', '') === day) return;
    save('noted', day);
    const n = await DB.count({view: 'unread', from: Date.now() - DAY, feeds: feeds.filter(isLive).map(f => f.url)});
    if (n) show([{title: 'Моя газета готова', text: 'За сутки непрочитанного: ' + n, page: 'paper'}]);
  }

  /* ---------- папка синхронизации ---------- */
  let syncing = false;
  async function syncDir() {
    if (!info.syncDir || syncing || busy) return; syncing = true;
    try {
      await syncCache();
      let state = snapshot();
      for (const text of await call('syncRead')) { try { const o = JSON.parse(text); if (o.app === 'lenta' && o.state) state = merge(state, o.state); } catch { /* файл ещё копируется */ } }
      if (stable(state) !== stable(load('sync', {}))) await applySnapshot(state);
      const out = JSON.stringify({app: 'lenta', state: load('sync', {})}), h = Rules.hash(out);
      if (load('syncHash', '') !== h) { await call('syncWrite', {text: out}); save('syncHash', h); }
    } catch (e) { console.warn('sync dir', e); }
    syncing = false;
  }

  const yes = (k, on, label, note = '') => `<label class="chk"><input type="checkbox" data-win="${k}" ${on ? 'checked' : ''}><span>${label}${note ? `<small>${note}</small>` : ''}</span></label>`;
  document.addEventListener('change', async e => {
    const k = e.target.dataset?.win; if (!k) return;
    try { info.autostart = await call('autostart', {on: e.target.checked}); } catch (err) { toast('Не получилось: ' + err.message); render(); }
  });
  document.addEventListener('click', async e => {
    const b = e.target.closest('[data-w]'); if (!b) return;
    const say = async f => { b.disabled = true; try { await f(); } catch (err) { toast('Не получилось: ' + err.message); } b.disabled = false; };
    switch (b.dataset.w) {
      case 'upd': return say(async () => { info.updText = 'Проверяю…'; render(); const r = await call('update'); info.update = r.info; info.updText = r.text; render(); });
      case 'install': return say(async () => { await DB.kvSet({k: 'pack', v: {feeds, dirs, mine, set: publicSet(), version: VERSION}}); await call('copy', {data: b64Of(await DB.dump()), tag: 'do-obnovleniya'}); await call('install'); });
      case 'rollback': if (await ask('Вернуть версию ' + info.prev + '?', 'Программа закроется и поставит прежнюю версию. Подписки и статьи останутся.', 'Вернуть')) return say(() => call('rollback')); break;
      case 'syncpick': return say(async () => { info.syncDir = await call('syncPick'); render(); await syncDir(); if (info.syncDir) toast('Синхронизация через папку включена'); });
      case 'syncoff': return say(async () => { info.syncDir = await call('syncOff'); render(); });
      case 'copy': { const d = $('#dlg'); d.close(); if (!await ask('Восстановить копию?', b.dataset.name + '. Нынешние подписки и статьи заменятся.', 'Восстановить')) return; return say(async () => restoreFile(bytesOf(await call('readCopy', {name: b.dataset.name})))); }
      case 'folder': return tell('folder');
    }
  });
  document.addEventListener('click', async e => {
    if (e.target.closest('[data-act2]')?.dataset.act2 !== 'autocopies') return;
    const l = await call('copies');
    dialog(`<h2>Автоматические копии</h2>${l.map(c => `<div class="line"><span class="grow">${esc(c.name)}<span class="meta"> ${(c.size / 1e6).toFixed(1).replace('.', ',')} МБ</span></span><button type="button" data-w="copy" data-name="${esc(c.name)}">Восстановить</button></div>`).join('') || '<p class="meta">Первая копия появится сегодня.</p>'}<div class="line end"><button type="button" data-w="folder">Открыть папку</button><button class="main" value="ok">Закрыть</button></div>`);
  });

  return {
    async fetch(url, o = {}) {
      const r = await call('fetch', {url, ms: o.ms || 20000, etag: o.etag || '', lastmod: o.lastmod || '', post: o.post || '', lan: !!set.lan});
      const bytes = bytesOf(r.data);
      return {status: r.status, url: r.url, moved: !!r.moved, etag: r.etag, lastmod: r.lastmod, retry: r.retry || 0, bytes: r.wire || bytes.length, text: decodeBytes(bytes, r.type)};
    },
    // отдельный адрес: запросы к нему перехватывает программа и отдаёт картинку с диска или с сайта
    img: (u, keep) => 'https://pic.lenta.example/?' + (keep ? 'k=1&' : '') + 'u=' + encodeURIComponent(u),
    keep: urls => call('keep', {urls}).catch(() => 0),
    open: url => tell('open', {url}), save: async (name, data) => { const r = await call('save', {name, data: b64Of(data)}); if (r) toast('Сохранено: ' + r); },
    copy: data => call('copy', {data: b64Of(data)}), fullscreen: on => tell('full', {on}), badge: c => tell('badge', {n: c}), look: o => tell('look', o),
    setting(k, v) { tell('set', {k, v: String(v)}); },
    ai: (path, body, ms) => call('ai', {url: set.aiUrl.replace(/\/+$/, '') + path, post: body ? JSON.stringify(body) : '', ms: ms || 300000}), aiStop: () => tell('aiStop'),
    pdf: async name => { const r = await call('pdf', {name}); if (r) toast('Сохранено: ' + r); }, print: () => tell('print'),
    plan, held: () => [held.length, lastNote], notifyFresh: fresh => show(plan(fresh)), daily: () => { daily().catch(() => {}); syncDir(); },
    async start() { ({held = [], lastNote = 0} = load('held', {})); Object.assign(info, await call('info')); for (const k of ['tray', 'top', 'opacity', 'cacheMb']) this.setting(k, set[k]); },
    ready: err => tell('ready', {err: err || ''}), info,
    settings: () => `<div class="card"><h3>Окно Windows</h3>${rng('opacity', 'Непрозрачность окна', 60, 100, 5, '%')}${chk('top', 'Поверх остальных окон')}${chk('tray', 'При закрытии сворачивать к часам', 'Ленты продолжают обновляться, приходят уведомления.')}${yes('autostart', info.autostart, 'Запускать вместе с Windows', 'Откроется сразу возле часов, без окна.')}</div>
<div class="card"><h3>Сеть</h3>${chk('lan', 'Разрешить ленты из домашней сети', 'Нужно только для своего FreshRSS, RSSHub или RSS-Bridge. Обычно выключено, чтобы чужая лента не могла обратиться к вашему роутеру.')}</div>`,
    notifySettings: () => `<div class="card"><h3>Уведомления Windows</h3>${sel('nMode', 'Присылать', [['digest', 'Одной сводкой обо всём новом'], ['important', 'Только важное и мои слова'], ['star', 'Важное и избранные источники'], ['each', 'Каждую статью отдельно'], ['off', 'Ничего']])}${sel('nEvery', 'Сводка не чаще', [[15, 'раза в 15 минут'], [30, 'раза в 30 минут'], [60, 'раза в час'], [180, 'раза в 3 часа'], [720, 'двух раз в день']])}<p class="meta">Важное приходит сразу. Отдельную подписку можно заглушить: меню подписки, «Настроить».</p></div>
<div class="card"><h3>Тихие часы</h3>${chk('nQuiet', 'Не беспокоить ночью', 'Уведомления накопятся и придут одной сводкой.')}<label>С<input type="time" data-set="nFrom" value="${esc(set.nFrom)}"></label><label>До<input type="time" data-set="nTo" value="${esc(set.nTo)}"></label></div>
<div class="card"><h3>Ежедневная сводка</h3><label>Напоминать о «Моей газете» в<input type="time" data-set="nDaily" value="${esc(set.nDaily)}"></label><p class="meta">Пустое время выключает напоминание.</p></div>
<div class="card"><h3>Обновление программы</h3><p>Установлена версия <b>${esc(info.version || VERSION)}</b></p><p class="meta" role="status">${esc(info.updText || 'Программа проверяет новую версию раз в сутки и ставит её только по вашей кнопке.')}</p>${info.update?.notes ? `<ul>${info.update.notes.map(x => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}<div class="line">${info.update ? `<button class="main" data-w="install">Обновить до ${esc(info.update.version)}</button>` : ''}<button data-w="upd">Проверить обновление</button>${info.prev ? `<button data-w="rollback">Вернуть ${esc(info.prev)}</button>` : ''}</div></div>`,
    syncSettings: () => `<div class="card"><h3>Синхронизация через папку</h3><p class="meta">Для нескольких компьютеров без аккаунта и сервера: выберите папку, которую уже синхронизирует OneDrive, Google Диск или Syncthing. Туда попадают подписки, папки, избранное, прочитанное, заметки и настройки. Токены и ключи не попадают.</p><p>${info.syncDir ? 'Папка: <b>' + esc(info.syncDir) + '</b>' : 'Выключена.'}</p><div class="line"><button data-w="syncpick">Выбрать папку</button>${info.syncDir ? '<button data-w="syncoff">Выключить</button>' : ''}</div></div>`
  };
})();
