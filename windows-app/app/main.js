'use strict';
/* Мое_Сайты для Windows: окно в стиле Windows 11, сайты внутри, версии с сайта, уведомления, трей, автообновление. */
const { app, BrowserWindow, WebContentsView, ipcMain, shell, nativeTheme, Notification, Tray, Menu, net, session } = require('electron');
const fs = require('fs');
const path = require('path');
const os = require('os');
const crypto = require('crypto');
const { spawn } = require('child_process');

const SITE = 'https://drakkkkon.github.io/maymani/';
const FILES = 'https://github.com/Drakkkkon/maymani/raw/archives/';
const AUMID = 'kz.drakkkkon.moesayty';
const RUN_NAME = 'Moe_Sayty';
const isWin = process.platform === 'win32';
const canMica = isWin && Number(os.release().split('.')[2]) >= 22621;
const asset = (f) => path.join(__dirname, 'assets', f);

app.setAppUserModelId(AUMID);
app.setPath('userData', path.join(app.getPath('appData'), 'Moe_Sayty'));

let win = null, tray = null, view = null, viewShown = false, quitting = false;
let data = null, dataStamp = '', update = { state: 'idle', text: '' }, pending = null;
const downloads = new Map();

/* ---------- настройки ---------- */
const settingsFile = () => path.join(app.getPath('userData'), 'settings.json');
const cacheFile = () => path.join(app.getPath('userData'), 'data.js');
let settings = { theme: 'system', mica: true, notify: true, tray: true, seen: {} };
function load() { try { Object.assign(settings, JSON.parse(fs.readFileSync(settingsFile(), 'utf8'))); } catch (e) { /* первый запуск */ } }
function save() {
  try { fs.mkdirSync(app.getPath('userData'), { recursive: true }); fs.writeFileSync(settingsFile(), JSON.stringify(settings)); } catch (e) { console.error(e); }
}
const loginOpts = () => ({ path: process.execPath, args: ['--hidden'] });
const autostart = () => isWin && app.getLoginItemSettings(loginOpts()).openAtLogin;
function publicState() {
  return { theme: settings.theme, mica: settings.mica, canMica, notify: settings.notify, tray: settings.tray,
    auto: autostart(), version: app.getVersion(), update, dataStamp, dark: nativeTheme.shouldUseDarkColors };
}
const send = (ch, payload) => { if (win && !win.isDestroyed()) win.webContents.send(ch, payload); };
const sendState = () => send('state', publicState());

/* ---------- данные сайта ---------- */
function parse(text) {
  const start = text.indexOf('{', text.indexOf('window.HUB'));
  const d = JSON.parse(text.slice(start, text.lastIndexOf('}') + 1));
  if (!Array.isArray(d.programs)) throw new Error('нет списка программ');
  return d;
}
async function get(url) {
  const r = await net.fetch(url, { cache: 'no-store', signal: AbortSignal.timeout(30000) });
  if (!r.ok) throw new Error('HTTP ' + r.status);
  return r.text();
}
function loadLocal() {
  for (const f of [cacheFile(), asset('data.js')]) {
    try { data = parse(fs.readFileSync(f, 'utf8')); dataStamp = 'сохранённая копия'; return; } catch (e) { /* следующий */ }
  }
}
let refreshing = null;
function refresh() {
  if (!refreshing) refreshing = (async () => {
    try {
      const text = await get(SITE + 'js/data.js?t=' + Date.now());
      data = parse(text);
      fs.mkdirSync(app.getPath('userData'), { recursive: true });
      fs.writeFileSync(cacheFile(), text);
      dataStamp = 'обновлено в ' + new Date().toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' });
      announce();
      send('data', data);
      return true;
    } catch (e) {
      dataStamp = 'нет связи с сайтом';
      return false;
    } finally { refreshing = null; sendState(); }
  })();
  return refreshing;
}

/* ---------- уведомления ---------- */
function toast(title, body, icon, onClick) {
  if (!Notification.isSupported()) return;
  const n = new Notification({ title, body, icon: icon || asset('icon.png') });
  if (onClick) n.on('click', onClick);
  n.show();
}
function announce() {
  const first = !Object.keys(settings.seen).length, fresh = [];
  for (const p of data.programs) {
    if (p.id === 'hub') continue;
    const v = p.versions[0] || {};
    const key = [v.v, v.date, v.file].join('|');
    if (!first && settings.seen[p.id] !== key) fresh.push({ p, v });
    settings.seen[p.id] = key;
  }
  save();
  if (!settings.notify) return;
  for (const { p, v } of fresh.slice(0, 5)) {
    const png = asset('icons/' + p.id + '.png');
    toast('Новая версия ' + p.name, (v.v || '') + ' уже на сайте', fs.existsSync(png) ? png : null, () => { showWindow(); send('goto', p.id); });
  }
  if (fresh.length > 5) toast('Мое_Сайты', 'И ещё обновлений: ' + (fresh.length - 5), null, showWindow);
}

/* ---------- окно ---------- */
function applyLook() {
  if (!win) return;
  const mica = canMica && settings.mica, dark = nativeTheme.shouldUseDarkColors;
  if (isWin) {
    try {
      win.setBackgroundMaterial(mica ? 'mica' : 'none');
      win.setTitleBarOverlay({ color: '#00000000', symbolColor: dark ? '#ffffff' : '#1b1a1f', height: 47 });
    } catch (e) { console.error(e); }
  }
  win.setBackgroundColor(mica ? '#00000000' : dark ? '#202020' : '#f1eff5');
}
function createWindow(hidden) {
  const mica = canMica && settings.mica;
  win = new BrowserWindow({
    width: 1200, height: 780, minWidth: 900, minHeight: 600, show: false, title: 'Мое_Сайты', icon: asset(isWin ? 'icon.ico' : 'icon.png'),
    titleBarStyle: 'hidden', titleBarOverlay: isWin ? { color: '#00000000', symbolColor: nativeTheme.shouldUseDarkColors ? '#ffffff' : '#1b1a1f', height: 47 } : false,
    backgroundMaterial: mica ? 'mica' : 'none',
    backgroundColor: mica ? '#00000000' : nativeTheme.shouldUseDarkColors ? '#202020' : '#f1eff5',
    webPreferences: { preload: path.join(__dirname, 'preload.js'), contextIsolation: true, sandbox: true, nodeIntegration: false }
  });
  win.setMenu(null);
  win.loadFile(path.join(__dirname, 'ui', 'index.html'));
  win.webContents.setWindowOpenHandler(({ url }) => { external(url); return { action: 'deny' }; });
  win.webContents.on('will-navigate', (e) => e.preventDefault());
  let revealed = false;
  const reveal = () => { if (revealed || !win) return; revealed = true; applyLook(); if (!hidden) win.show(); };
  win.once('ready-to-show', reveal);
  // запасной путь: если Windows не прислала «готово к показу», окно всё равно появится
  setTimeout(reveal, 4000);
  win.on('close', (e) => { if (!quitting && settings.tray) { e.preventDefault(); win.hide(); } });
  win.on('closed', () => { win = null; view = null; viewShown = false; if (!settings.tray) app.quit(); });
}
function showWindow() {
  if (!win) createWindow(false);
  else { if (win.isMinimized()) win.restore(); win.show(); win.focus(); }
}
function external(url) { if (/^(https?|mailto):/i.test(url)) shell.openExternal(url); }

/* ---------- сайты внутри окна ---------- */
const OWN = (url) => { try { const u = new URL(url); return u.protocol === 'https:' && u.hostname === 'drakkkkon.github.io'; } catch (e) { return false; } };
const AUTH = (url) => { try { const u = new URL(url); return u.protocol === 'https:' && /(^|\.)(accounts\.google\.com|firebaseapp\.com)$/.test(u.hostname); } catch (e) { return false; } };
function siteStatus(extra) {
  if (!view) return;
  const wc = view.webContents;
  send('site', Object.assign({ url: wc.getURL(), loading: wc.isLoading(), back: wc.navigationHistory.canGoBack() }, extra));
}
function ensureView() {
  if (view) return view;
  view = new WebContentsView({ webPreferences: { partition: 'persist:sites', sandbox: true, contextIsolation: true, nodeIntegration: false } });
  view.setBackgroundColor('#ffffff');
  const wc = view.webContents;
  wc.setWindowOpenHandler(({ url }) => {
    if (AUTH(url) || url === 'about:blank') return { action: 'allow', overrideBrowserWindowOptions: { autoHideMenuBar: true, width: 520, height: 680 } };
    if (OWN(url)) wc.loadURL(url); else external(url);
    return { action: 'deny' };
  });
  wc.on('will-navigate', (e, url) => { if (!OWN(url) && !AUTH(url)) { e.preventDefault(); external(url); } });
  for (const ev of ['did-start-loading', 'did-stop-loading', 'did-navigate', 'did-navigate-in-page']) wc.on(ev, () => siteStatus());
  wc.on('did-fail-load', (e, code, desc, url, main) => { if (main && code !== -3) siteStatus({ error: true }); });
  return view;
}
function hideSite() { if (view && viewShown) { win.contentView.removeChildView(view); viewShown = false; } }

/* ---------- скачивание архивов ---------- */
function freePath(name) {
  const dir = app.getPath('downloads'), ext = path.extname(name), base = path.basename(name, ext);
  let p = path.join(dir, name), i = 1;
  while (fs.existsSync(p)) p = path.join(dir, base + ' (' + i++ + ')' + ext);
  return p;
}
function hashFile(file) {
  return new Promise((resolve, reject) => {
    const h = crypto.createHash('sha256');
    fs.createReadStream(file).on('data', (c) => h.update(c)).on('end', () => resolve(h.digest('hex'))).on('error', reject);
  });
}
function findFile(rel) {
  for (const p of data.programs) for (const v of p.versions) {
    for (const f of [v, v.apk]) if (f && f.path === rel) return f;
  }
  return null;
}
function startDownload(rel) {
  const f = data && findFile(rel);
  if (!f || downloads.has(rel)) return;
  const url = FILES + rel.split('/').map(encodeURIComponent).join('/');
  downloads.set(rel, { url, sha256: f.sha256, name: path.basename(rel), state: 'run', done: 0 });
  send('download', { rel, state: 'run', done: 0 });
  win.webContents.downloadURL(url);
}
function watchDownloads() {
  session.defaultSession.on('will-download', (e, item) => {
    const entry = [...downloads].find(([, d]) => d.state === 'run' && !d.item && item.getURLChain()[0] === d.url);
    if (!entry) { e.preventDefault(); return; }
    const [rel, d] = entry;
    d.item = item;
    d.file = freePath(d.name);
    item.setSavePath(d.file);
    item.on('updated', () => send('download', { rel, state: 'run', done: item.getTotalBytes() ? item.getReceivedBytes() / item.getTotalBytes() : 0 }));
    item.once('done', async (ev, state) => {
      let result = state === 'completed' ? 'ok' : 'fail';
      if (result === 'ok' && d.sha256 && (await hashFile(d.file).catch(() => '')) !== d.sha256) {
        result = 'bad';
        fs.rmSync(d.file, { force: true });
      }
      if (result === 'ok') { d.state = 'ok'; delete d.item; } else downloads.delete(rel);
      send('download', { rel, state: result });
    });
  });
}

/* ---------- обновление программы ---------- */
const newer = (a, b) => {
  const x = a.split('.').map(Number), y = b.split('.').map(Number);
  for (let i = 0; i < 3; i++) if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) > (y[i] || 0);
  return false;
};
function setUpdate(state, text) { update = { state, text }; sendState(); }
let updating = false;
async function checkUpdate() {
  if (updating || pending) return;
  updating = true;
  try {
    setUpdate('busy', 'Проверяю…');
    const info = JSON.parse(await get(SITE + 'updates/sayty_win.json?t=' + Date.now()));
    if (!/^\d+\.\d+\.\d+$/.test(info.version) || !newer(info.version, app.getVersion())) { setUpdate('idle', 'Установлена последняя версия.'); return; }
    if (!String(info.url).startsWith(FILES) && !String(info.url).startsWith('https://raw.githubusercontent.com/Drakkkkon/maymani/')) throw new Error('чужой адрес');
    setUpdate('busy', 'Скачиваю версию ' + info.version + '…');
    const r = await net.fetch(info.url, { cache: 'no-store' });
    if (!r.ok) throw new Error('HTTP ' + r.status);
    const buf = Buffer.from(await r.arrayBuffer());
    if (buf.length !== info.size || crypto.createHash('sha256').update(buf).digest('hex') !== info.sha256) throw new Error('файл не совпал');
    const file = path.join(app.getPath('temp'), 'Moe_Sayty_Setup_' + info.version + '.exe');
    fs.writeFileSync(file, buf);
    pending = { file, version: info.version };
    setUpdate('ready', 'Версия ' + info.version + ' скачана.');
    // окно закрыто в трей — ставим сразу, никого не прерывая
    if (!win || !win.isVisible()) install(true);
  } catch (e) {
    setUpdate('idle', 'Не получилось проверить обновление. Проверьте интернет и попробуйте ещё раз.');
  } finally { updating = false; }
}
function install(hidden) {
  if (!pending || !isWin) return;
  spawn(pending.file, ['/S', hidden ? '/RUNHIDDEN' : '/RUN'], { detached: true, stdio: 'ignore' })
    .on('error', () => { pending = null; setUpdate('idle', 'Не получилось запустить установщик.'); })
    .on('spawn', () => { quitting = true; app.quit(); })
    .unref();
}

/* ---------- связь с окном ---------- */
function handle(channel, fn) {
  ipcMain.handle(channel, (e, ...args) => (win && e.sender === win.webContents ? fn(...args) : null));
}
function ipc() {
  handle('init', () => ({ data, state: publicState(), downloads: [...downloads].map(([rel, d]) => ({ rel, state: d.state, done: 0 })) }));
  handle('set', (key, value) => {
    if (key === 'theme' && ['system', 'light', 'dark'].includes(value)) { settings.theme = value; nativeTheme.themeSource = value; }
    else if (['mica', 'notify', 'tray'].includes(key)) settings[key] = !!value;
    else if (key === 'auto' && isWin) app.setLoginItemSettings(Object.assign({ openAtLogin: !!value, name: RUN_NAME }, loginOpts()));
    save(); applyLook(); sendState();
  });
  handle('refresh', () => refresh());
  handle('test', () => toast('Мое_Сайты', 'Уведомления работают'));
  handle('update', () => (pending ? install(false) : checkUpdate()));
  handle('external', (url) => external(String(url)));
  handle('download', (rel) => startDownload(String(rel)));
  handle('reveal', (rel) => { const d = downloads.get(String(rel)); if (d && d.file) shell.showItemInFolder(d.file); });
  handle('site-open', (url) => {
    if (!OWN(url)) return external(String(url));
    const v = ensureView();
    if (v.webContents.getURL() !== url) { v.webContents.loadURL(url); v.webContents.once('did-finish-load', () => v.webContents.navigationHistory.clear()); }
    siteStatus();
  });
  handle('site-bounds', (b) => {
    if (!b || !view) return hideSite();
    if (!viewShown) { win.contentView.addChildView(view); viewShown = true; }
    view.setBounds({ x: Math.round(b.x), y: Math.round(b.y), width: Math.round(b.width), height: Math.round(b.height) });
  });
  handle('site-nav', (what) => {
    if (!view) return;
    const wc = view.webContents;
    if (what === 'back' && wc.navigationHistory.canGoBack()) wc.navigationHistory.goBack();
    else if (what === 'reload') wc.reload();
    else if (what === 'browser') external(wc.getURL());
  });
}

/* ---------- трей и запуск ---------- */
function createTray() {
  tray = new Tray(asset(isWin ? 'icon.ico' : 'tray.png'));
  tray.setToolTip('Мое_Сайты');
  tray.setContextMenu(Menu.buildFromTemplate([
    { label: 'Открыть Мое_Сайты', click: showWindow },
    { label: 'Проверить новые версии', click: () => { refresh(); checkUpdate(); } },
    { type: 'separator' },
    { label: 'Выход', click: () => { quitting = true; app.quit(); } }
  ]));
  tray.on('click', showWindow);
}
/* Без метки приложения на ярлыке Windows не показывает уведомления. */
function markShortcuts() {
  if (!isWin) return;
  for (const f of [path.join(app.getPath('appData'), 'Microsoft', 'Windows', 'Start Menu', 'Programs', 'Мое_Сайты.lnk'), path.join(app.getPath('desktop'), 'Мое_Сайты.lnk')]) {
    try { if (fs.existsSync(f)) shell.writeShortcutLink(f, 'update', { target: process.execPath, appUserModelId: AUMID }); } catch (e) { console.error(e); }
  }
}
if (!app.requestSingleInstanceLock()) app.quit();
else {
  app.on('second-instance', showWindow);
  app.on('before-quit', () => { quitting = true; });
  app.on('window-all-closed', () => { if (!settings.tray) app.quit(); });
  app.whenReady().then(() => {
    load();
    nativeTheme.themeSource = settings.theme;
    nativeTheme.on('updated', () => { applyLook(); sendState(); });
    const sites = session.fromPartition('persist:sites');
    const allowed = ['clipboard-sanitized-write', 'fullscreen', 'geolocation', 'notifications'];
    sites.setPermissionRequestHandler((wc, perm, cb, details) => cb(allowed.includes(perm) && OWN(details.requestingUrl)));
    sites.setPermissionCheckHandler((wc, perm, origin) => allowed.includes(perm) && OWN(origin));
    session.defaultSession.setPermissionRequestHandler((wc, perm, cb) => cb(false));
    loadLocal();
    ipc();
    watchDownloads();
    createWindow(process.argv.includes('--hidden'));
    createTray();
    markShortcuts();
    refresh();
    setTimeout(checkUpdate, 15000);
    setInterval(() => { refresh(); checkUpdate(); }, 60 * 60 * 1000);
  });
}
