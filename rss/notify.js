'use strict';
/* Уведомления Android (с 1.2.0): простые (без сервера) и push через GitHub Actions. */
let ntf = load('notify', {mode: 'off'}), ntfStatus = '';
const REPO_SECRETS = 'https://github.com/Drakkkkon/maymani/settings/secrets/actions/new';
const REPO_RUN = 'https://github.com/Drakkkkon/maymani/actions/workflows/lenta-push.yml';
const b64u = buf => btoa(String.fromCharCode(...new Uint8Array(buf))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');

async function worker() {
  if (!('serviceWorker' in navigator) || !('Notification' in window)) throw new Error('этот браузер не умеет показывать уведомления');
  if (await Notification.requestPermission() !== 'granted') throw new Error('уведомления запрещены: разрешите их в настройках сайта в браузере');
  return navigator.serviceWorker.ready;
}
const watched = f => !f.paused && !f.arch && !set.nSkip.includes(f.url);
// Передаём фоновой части список лент и уже виденные записи.
async function syncNotify() {
  if (!('caches' in window)) return;
  const box = await caches.open('ml-notify');
  const old = await box.match('config').then(r => r ? r.json() : null);
  if (window.Win) return;
  const seen = await DB.seen({feeds: feeds.filter(f => !FeedLite.isGame(f.url) && !f.arch).map(f => f.url)});
  for (const f of feeds) {
    if (FeedLite.isGame(f.url)) { if (f.current) seen[f.url] = f.current; continue; }
    if (seen[f.url] || old?.seen?.[f.url]) seen[f.url] = [...new Set([...(seen[f.url] || []), ...(old?.seen?.[f.url] || [])])].slice(0, 150);
  }
  window.MLApp?.notifyConfig?.(JSON.stringify({on: ntf.mode === 'app', words: set.words, stop: set.stop, itad: set.itad, feeds: feeds.filter(watched).map(f => ({url: f.url, title: f.title || '', itad: f.itad || ''})), seen}));
  await box.put('config', new Response(JSON.stringify({mode: ntf.mode, words: set.words, stop: set.stop, itad: set.itad, feeds: feeds.filter(watched).map(f => ({url: f.url, title: f.title, itad: f.itad || ''})), seen})));
}
// Пока сайт открыт, но свёрнут, новые записи показываем сразу.
async function notifyFresh(fresh) {
  if (ntf.mode === 'simple' && document.hidden && Notification.permission === 'granted') {
    const reg = await navigator.serviceWorker.ready, list = fresh.filter(i => gameNews(i) || (!i.mute && !set.nSkip.includes(i.feed) && (!words().length || i.important)));
    // не больше трёх отдельных уведомлений, остальное одной строкой
    for (const i of list.slice(0, 3)) await reg.showNotification(srcName(i), {body: i.title, icon: 'icon-192.png', data: {url: i.link}, tag: i.link || i.title});
    if (list.length > 3) await reg.showNotification('Мое_лента', {body: 'И ещё новых записей: ' + (list.length - 3), icon: 'icon-192.png', tag: 'more'});
  }
  await syncNotify();
}
async function stopNotify() {
  const reg = await navigator.serviceWorker.ready;
  await reg.periodicSync?.unregister('ml-check').catch(() => {});
  await (await reg.pushManager?.getSubscription())?.unsubscribe();
  ntf = {mode: 'off'}; save('notify', ntf); await syncNotify(); ntfStatus = 'Уведомления выключены.';
}
async function startSimple() {
  const reg = await worker();
  await stopNotify();
  ntf = {mode: 'simple'}; save('notify', ntf); await syncNotify();
  try {
    await reg.periodicSync.register('ml-check', {minInterval: 60 * 60 * 1000});
    ntfStatus = 'Включено. Chrome сам решает, когда проверять ленты в фоне.';
  } catch {
    ntfStatus = 'Включено, но проверка в фоне пока недоступна. Установите сайт на главный экран через меню Chrome, откройте его оттуда и нажмите кнопку ещё раз.';
  }
  await reg.showNotification('Мое_лента', {body: 'Уведомления включены', icon: 'icon-192.png'});
}
async function startPush() {
  const reg = await worker();
  if (!reg.pushManager) throw new Error('этот браузер не поддерживает push');
  await stopNotify();
  const pair = await crypto.subtle.generateKey({name: 'ECDSA', namedCurve: 'P-256'}, true, ['sign', 'verify']);
  const pub = await crypto.subtle.exportKey('raw', pair.publicKey);
  const jwk = await crypto.subtle.exportKey('jwk', pair.privateKey);
  const sub = await reg.pushManager.subscribe({userVisibleOnly: true, applicationServerKey: pub});
  ntf = {mode: 'push', publicKey: b64u(pub), privateKey: jwk.d, sub: sub.toJSON()};
  save('notify', ntf); await syncNotify();
  ntfStatus = 'Телефон готов. Теперь скопируйте настройки и вставьте их в GitHub (инструкция ниже).';
}
const pushConfig = () => JSON.stringify({publicKey: ntf.publicKey, privateKey: ntf.privateKey, sub: ntf.sub, words: set.words, stop: set.stop, itad: set.itad, feeds: feeds.filter(watched).map(f => ({url: f.url, title: f.title || '', itad: f.itad || ''}))});

function updateBlock() {
  if (!window.MLApp) return '';
  const head = '<h3>Обновление приложения</h3>';
  if (!MLApp.updateStatus) return head + '<p class="meta">Эту версию обновите вручную: <a href="https://drakkkkon.github.io/maymani/lenta.html" target="_blank" rel="noopener">скачайте новый APK</a>. Дальше приложение будет обновляться само.</p>';
  const u = JSON.parse(MLApp.updateStatus());
  return head + `<div class="card"><div>Установлена версия <b>${esc(u.installed)}</b></div>
<div class="line">${u.available ? `<button class="main" data-upd="install">Обновить до ${esc(u.available)}</button>` : ''}<button data-upd="check">Проверить обновление</button></div>
<p class="meta" role="status">${esc(u.text)}</p></div>`;
}
window.mlUpdate = () => { if (page === 'settings') render(); };
document.addEventListener('click', e => {
  const act = e.target.closest('[data-upd]')?.dataset.upd; if (!act) return;
  if (act === 'check') { e.target.closest('.card').querySelector('[role=status]').textContent = 'Проверяю…'; MLApp.updateCheck(); }
  else MLApp.updateInstall();
});
function notifyBlock() {
  if (window.MLApp) return appNotifyBlock();
  const state = {off: 'выключены', simple: 'простые', push: 'push через GitHub'}[ntf.mode];
  return `<h3>Уведомления на телефоне</h3><div class="card"><div>Сейчас: <b>${state}</b></div>
<div class="line"><button data-ntf="simple">Включить простые</button><button data-ntf="push">Включить push</button>${ntf.mode === 'off' ? '' : '<button data-ntf="off">Выключить</button>'}</div>
${ntf.mode === 'push' ? `<div class="line"><button class="main" data-ntf="copy">Скопировать настройки для GitHub</button></div><p class="meta">После изменения подписок, «моих слов» или стоп-слов скопируйте и вставьте настройки заново.</p><textarea id="ntfcfg" rows="3" readonly hidden></textarea>` : ''}
<p class="meta" role="status">${esc(ntfStatus)}</p>
<p class="meta">Приходят новые записи; если заданы «мои слова», то только с ними.</p></div>
<details><summary>Простые уведомления: как работают</summary><p>Без сервера. Установите сайт на главный экран (меню Chrome → «Установить приложение» или «Добавить на главный экран»), откройте оттуда и нажмите «Включить простые». Как часто проверять ленты в фоне, решает Chrome: обычно не чаще раза в 12 часов.</p></details>
<details><summary>Push: настройка через GitHub, один раз</summary><ol><li>Нажмите «Включить push», затем «Скопировать настройки для GitHub».</li>
<li>Откройте <a href="${REPO_SECRETS}" target="_blank" rel="noopener">новый секрет в репозитории maymani</a> и войдите в GitHub.</li>
<li>В поле Name впишите <b>LENTA_PUSH</b>, в поле Secret вставьте скопированное, нажмите «Add secret».</li>
<li>Для проверки откройте <a href="${REPO_RUN}" target="_blank" rel="noopener">запуск Lenta push</a>, нажмите «Run workflow» и ещё раз «Run workflow». Через минуту-две придёт проверочное уведомление.</li></ol>
<p>Дальше ленты проверяются примерно раз в 30 минут, бывают задержки. Если секрет уже есть, обновите его через карандаш рядом с названием. Настройки никому не пересылайте. GitHub отключает расписание, если в репозитории 60 дней нет изменений. Push настраивается на одном устройстве.</p></details>`;
}
/* внутри приложения Android ленты проверяет само приложение */
function appNotifyBlock() {
  const head = '<h3>Уведомления на телефоне</h3>';
  if (!MLApp.notifyConfig) return head + '<p class="meta">Для уведомлений установите новое приложение: «Мое_Сайты» → «Мое_лента» → «Все версии и скачивание».</p>';
  const st = JSON.parse(MLApp.notifyStatus()), on = ntf.mode === 'app';
  return head + `<div class="card"><div>Сейчас: <b>${!on ? 'выключены' : st.allowed ? 'включены' : 'запрещены в настройках телефона'}</b></div>
<div class="line">${on ? '<button data-app="off">Выключить</button><button data-app="check">Проверить сейчас</button>' : '<button class="main" data-app="on">Включить</button>'}<button data-app="settings">Настройки телефона</button></div>
<p class="meta" role="status">${esc(ntfStatus || (st.last ? 'Последняя проверка ' + st.last : ''))}</p>
<p class="meta">Приходят новые записи; если заданы «мои слова», то только с ними. Записи со стоп-словами не приходят.</p></div>
<details><summary>Если уведомления не приходят</summary><p>Приложение проверяет ленты примерно раз в 30 минут, но Android может откладывать это на часы. В настройках телефона для «Мое_лента» разрешите уведомления, а в разделе «Батарея» выберите «Без ограничений». На Xiaomi, Huawei и некоторых других включите ещё «Автозапуск».</p><p>Не пользуйтесь кнопкой «Остановить» в настройках приложения: после неё проверки не идут, пока вы не откроете приложение.</p></details>`;
}
window.mlAllowed = ok => {
  ntfStatus = ok ? 'Включено. Пробное уведомление отправлено.' : 'Телефон не разрешил уведомления. Нажмите «Настройки телефона» и включите их.';
  if (page === 'settings') render();
};
window.mlChecked = () => { ntfStatus = 'Проверено ' + JSON.parse(MLApp.notifyStatus()).last; if (page === 'settings') render(); };
document.addEventListener('click', async e => {
  const act = e.target.closest('[data-app]')?.dataset.app; if (!act) return;
  if (act === 'settings') return MLApp.notifySettings();
  if (act === 'check') { ntfStatus = 'Проверяю ленты…'; render(); await syncNotify(); return MLApp.notifyCheck(); }
  ntf = {mode: act === 'on' ? 'app' : 'off'}; save('notify', ntf); ntfStatus = act === 'on' ? '' : 'Уведомления выключены.';
  await syncNotify();
  if (act === 'on') { MLApp.notifyAllow(); MLApp.notifyCheck(); }
  render();
});
document.addEventListener('click', async e => {
  const act = e.target.closest('[data-ntf]')?.dataset.ntf; if (!act) return;
  if (act === 'copy') {
    try { await navigator.clipboard.writeText(pushConfig()); toast('Скопировано'); }
    catch { const t = $('#ntfcfg'); t.hidden = false; t.value = pushConfig(); t.select(); toast('Скопируйте текст из поля вручную'); }
    return;
  }
  try { await {simple: startSimple, push: startPush, off: stopNotify}[act](); }
  catch (err) { ntfStatus = 'Не получилось: ' + err.message; }
  if (page === 'settings') render();
});
