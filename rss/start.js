'use strict';
/* Запуск: база, перенос из 1.x, расписание, ежедневная копия и очистка, работа в одной вкладке. */
const dupsHtml = it => { const l = dups.get(it); return l?.length ? `<details class="dups"><summary>Об этом пишут ещё: ${l.length}</summary><ul>${l.map(d => `<li><a href="${esc(d.link)}" target="_blank" rel="noopener noreferrer">${esc(d.title)}</a> <span class="meta">${esc(srcName(d))}, ${timeOf(d.date)}</span></li>`).join('')}</ul></details>` : ''; };
for (const [id, icon] of [['menu', 'menu'], ['refresh', 'refresh'], ['gear', 'settings'], ['sicon', 'search'], ['pclose', 'close']]) $('#' + id).innerHTML = ic(icon);

async function afterRefresh(fresh, failed, opts) {
  drawSide(); await recount(true); drawSubs();
  const shownNow = fresh.filter(f => !feedBy(f.feed)?.arch);
  if (page === 'feed') {
    // не дёргаем список, если человек уже листает или читает
    if ($('#main').scrollTop < 40 && !reading && !query) await loadList();
    else if (shownNow.length) toast('Новых записей: ' + shownNow.length, {label: 'Показать', run: () => loadList()});
  }
  if (!opts.auto && failed) toast('Не загрузились ленты: ' + failed, {label: 'Какие', run: () => { subsShow = 'bad'; openPage('subs'); }});
  else if (!opts.auto && page === 'feed' && !query) toast(shownNow.length ? 'Новых записей: ' + shownNow.length : 'Новых записей нет');
  if (set.tgOn) for (const i of fresh.filter(i => gameNews(i) || !words().length || i.important).slice(0, 10)) await sendTg(i.title + '\n' + i.link);
  if (window.Win) Win.notifyFresh(fresh); else await notifyFresh(fresh).catch(() => {});
  if (fresh.length) syncTouch();
}

async function cleanAll() {
  let n = 0;
  for (;;) { const r = await DB.cleanup({days: +set.keep}); n += r.removed; if (!r.more) break; await new Promise(ok => setTimeout(ok, 400)); }
  if (n) recount();
  return n;
}
// Раз в сутки: копия базы, затем очистка старого. Копия делается первой, чтобы очистку можно было отменить.
async function daily() {
  const today = new Date().toDateString();
  if (load('daily', '') === today || busy) return;
  save('daily', today);
  try {
    await DB.kvSet({k: 'pack', v: {feeds, dirs, mine, set: publicSet(), version: VERSION}});
    await DB.backup();
    if (window.Win) await Win.copy(await DB.dump());
    await cleanAll();
  } catch (e) { console.warn('daily', e); }
}
let lastDay = dayStart();
async function tick() {
  if (!navigator.onLine && !window.Win) return;
  if (dayStart() !== lastDay) { lastDay = dayStart(); recount(); if (page === 'feed' && V.id === 'today') loadList(); }
  const list = due();
  if (list.length && !busy) await refresh(list, {auto: 1});
  window.Win?.daily();
  await daily();
}
const nextCheck = () => Math.min(...feeds.filter(f => !f.paused && !f.arch && everyOf(f)).map(f => f.next || 0), Date.now() + 6 * 3600000);

/* База открыта только в одной вкладке. Новая вкладка забирает её себе, прежняя предлагает вернуться. */
const chan = 'BroadcastChannel' in window ? new BroadcastChannel('moe-lenta') : null;
let mineTab = false;
async function openDb() {
  chan?.postMessage('take');
  for (let i = 0; ; i++) {
    try { return await DB.open(); }
    catch (e) { if (!/busy/.test(e.message) || i > 12) throw e; DB.stop(); await new Promise(r => setTimeout(r, 300)); chan?.postMessage('take'); }
  }
}
if (chan) chan.onmessage = async e => {
  if (e.data !== 'take' || !mineTab) return;
  mineTab = false; clearInterval(ticker);
  await DB.call('close').catch(() => {}); DB.stop();
  document.body.innerHTML = '<div class="empty" style="grid-area:main"><h2>«Мое_лента» открыта в другой вкладке</h2><p>Читать можно в одной вкладке сразу, чтобы записи не перепутались.</p><button class="main">Продолжить здесь</button></div>';
  $('button').onclick = () => location.reload();
};
let ticker;
(async () => {
  theme(); drawFrame();
  $('#main').innerHTML = '<div class="empty"><p>Открываю…</p></div>';
  try {
    const st = await openDb(); mineTab = true;
    DB.onfix = r => toast(r === 'copy' ? 'База была повреждена и восстановлена из копии.' : 'База была повреждена. Подписки целы, статьи загрузятся заново.');
    if (st.recovered) { DB.onfix(st.recovered); if (st.recovered === 'empty') for (const f of feeds) { f.loaded = false; f.etag = f.lastmod = ''; } }
    const moved = await migrate();
    if (moved) toast(`Перенесено из прежней версии: ${plural(moved, 'запись', 'записи', 'записей')}`);
  } catch (e) {
    $('#main').innerHTML = `<div class="empty"><h2>Не получилось открыть базу статей</h2><p>${esc(e.message)}</p><p>Подписки и настройки на месте.</p><button class="main">Повторить</button></div>`;
    $('#main button').onclick = () => location.reload();
    window.Win?.ready(e.message); return;
  }
  await window.Win?.start?.();
  drawSide(); await recount(true); render();
  window.Win?.ready();
  startSync().catch(e => console.warn('sync', e));
  matchMedia('(prefers-color-scheme: dark)').addEventListener('change', theme);
  addEventListener('online', () => { for (const f of feeds) if (f.error) f.next = 0; tick(); });
  document.addEventListener('visibilitychange', () => { if (document.hidden) savePos(); else tick(); });
  addEventListener('pagehide', savePos);
  if (!window.Win) { if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(() => {}); navigator.storage?.persist?.(); syncNotify().catch(() => {}); }
  ticker = setInterval(tick, 60000);
  setTimeout(tick, 1500);
})();
