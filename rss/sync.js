'use strict';
/* Общий аккаунт: подписки, папки, избранное, «позже», прочитанное, заметки, настройки.
   Для каждой записи храним время изменения; удаление — отметка d. Побеждает более поздняя правка.
   Записи версии 2 (x:, l:, n:, d:, set2, read) старая 1.5 не знает и помечает удалёнными, такие отметки пропускаем: свои помечены v2.
   Токен Telegram, ID чата, посредник и ключи в облако не отправляются. */
const stable = o => JSON.stringify(o, (k, v) => v && typeof v === 'object' && !Array.isArray(v) ? Object.fromEntries(Object.keys(v).sort().map(x => [x, v[x]])) : v);
const isNew = id => /^(x:|l:|n:|d:|set2$|read$)/.test(id);
const LOCAL_ONLY = ['tgToken', 'tgChat', 'tgOn', 'proxy', 'itad', 'aiUrl', 'aiOn', 'aiModel', 'aiKind', 'lan', 'view', 'zoom', 'side', 'listWidth', 'tray', 'top', 'opacity', 'cacheMb', 'nDaily'];
const OLD_SET = ['theme', 'words', 'every', 'stop', 'font', 'dedup', 'swipe'];
const DEFAULTS = {set: stable({theme: 'auto', words: '', every: 30}), mine: stable({title: '', link: '', desc: '', entries: []})};
const READ_DAYS = 30;
let store2 = {favs: [], notes: [], read: {}};
async function syncCache() {
  const [favs, notes, read] = await Promise.all([DB.favs(), DB.notes(), DB.readSince({since: Date.now() - READ_DAYS * DAY})]);
  store2 = {favs, notes, read: Object.fromEntries(read.map(r => [Rules.hash(r.feed + '|' + r.gid), Math.floor(r.readat / DAY)]))};
}
let touchTimer;
function syncTouch() { if (!window.MMAccount?.user()) return; clearTimeout(touchTimer); touchTimer = setTimeout(async () => { await syncCache(); MMAccount.changed(); }, 1200); }
const pack = i => ({feed: i.feed, id: i.gid, link: i.link, title: i.title, date: i.date, html: (i.html || '').slice(0, 1500), img: i.img, audio: i.audio});
function parts() {
  const out = {};
  for (const f of feeds) {
    out['f:' + f.url] = {title: f.title || '', cat: catOf(f)};
    const x = {dir: f.dir || ''}; for (const k of ['color', 'star', 'paused', 'arch', 'every', 'autofull']) if (f[k]) x[k] = f[k];
    out['x:' + f.url] = x;
  }
  for (const i of store2.favs) { if (i.fav) out['v:' + i.feed + '|' + i.gid] = pack(i); if (i.later) out['l:' + i.feed + '|' + i.gid] = pack(i); }
  for (const n of store2.notes) out['n:' + n.id] = {kind: n.kind, quote: n.quote, nth: n.nth, text: n.text, color: n.color, created: n.created, updated: n.updated, feed: n.feed, gid: n.gid, link: n.link, title: n.title, date: n.date};
  for (const d of dirs) out['d:' + d.id] = {name: d.name, parent: d.parent || '', color: d.color || '', n: d.n || 0};
  out.set = {theme: set.theme, words: set.words, every: set.every};
  // новые настройки добавляем, только если их меняли: иначе значения по умолчанию затрут облачные
  for (const k of ['stop', 'font', 'dedup', 'swipe']) if (set[k] !== SET[k]) out.set[k] = set[k];
  out.set2 = {}; for (const k of Object.keys(SET)) if (!LOCAL_ONLY.includes(k) && !OLD_SET.includes(k) && stable(set[k]) !== stable(SET[k])) out.set2[k] = set[k];
  out.mine = mine; out.read = store2.read;
  return out;
}
function snapshot() {
  const state = load('sync', {}), now = parts(), time = Date.now();
  for (const [id, v] of Object.entries(now)) {
    const old = state[id];
    if (old && !old.d && (id[0] === 'v' && id[1] === ':' || id.startsWith('l:') || stable(old.v) === stable(v))) continue;
    // нетронутые настройки нового устройства и стандартная подписка не должны затирать облачные
    const untouched = !old && (DEFAULTS[id] === stable(v) || (id === 'set2' && !Object.keys(v).length) || /^[fx]:(hub:sites|epic:free)$/.test(id));
    state[id] = {v, t: untouched ? 0 : time};
  }
  for (const id of Object.keys(state)) if (!(id in now) && !state[id].d) state[id] = {d: 1, t: time, v2: 1};
  for (const [id, e] of Object.entries(state)) if (e.d && time - e.t > 180 * DAY) delete state[id];
  save('sync', state);
  return state;
}
function merge(local, remote) {
  const out = {...local};
  for (const [id, r] of Object.entries(remote || {})) {
    if (!r || typeof r !== 'object' || (isNew(id) && r.d && !r.v2)) continue;
    if (id === 'read' && out[id]?.v && r.v) { const v = {...r.v, ...out[id].v}, min = Math.floor(Date.now() / DAY) - READ_DAYS; for (const k of Object.keys(v)) if (v[k] < min) delete v[k]; out[id] = {v, t: Math.max(r.t, out[id].t)}; continue; }
    if (!out[id] || r.t > out[id].t) out[id] = r;
  }
  return out;
}
async function applySnapshot(state) {
  const live = Object.entries(state).filter(([, e]) => !e.d && e.v), pre = p => new Map(live.filter(([id]) => id.startsWith(p)).map(([id, e]) => [id.slice(p.length), e.v]));
  const shut = new Set(dirs.filter(d => !d.open).map(d => d.id));
  dirs = normDirs([...pre('d:')].map(([id, d]) => ({...d, id}))).map(d => ({...d, open: !shut.has(d.id)}));
  for (const d of dirs) if (d.parent && !dirById(d.parent)) d.parent = '';
  const subs = pre('f:'), extra = pre('x:');
  const gone = feeds.filter(f => !subs.has(f.url));
  if (gone.length) await removeFeeds(gone);
  for (const [url, v] of subs) {
    if (!isSpecial(url) && !safeUrl(url)) continue;
    let f = feedBy(url); const x = extra.get(url);
    if (!f) feeds.push(f = {url, added: Date.now()});
    f.title = String(v.title || ''); f.cat = CATS.includes(v.cat) ? v.cat : 'Другое';
    if (x) { for (const k of ['star', 'paused', 'arch', 'autofull']) f[k] = x[k] ? 1 : 0; f.color = COLORS[x.color] ? x.color : ''; if (Number.isFinite(x.every)) f.every = x.every; else delete f.every; f.dir = dirById(x.dir) ? x.dir : ''; }
    if (!f.dir && !x) f.dir = dirForCat(f.cat);
  }
  for (const [p, flag] of [['v:', 'fav'], ['l:', 'later']]) {
    const want = pre(p), have = store2.favs.filter(i => i[flag]);
    const off = have.filter(i => !want.delete(i.feed + '|' + i.gid)).map(i => i.id);
    if (off.length) await DB.mark({ids: off, set: {[flag]: 0}});
    for (const v of want.values()) {
      let a = await DB.find({feed: String(v.feed), gid: String(v.id)});
      if (!a) { await DB.ingest({feed: String(v.feed), first: true, opts: {}, items: [{id: String(v.id), link: safeUrl(v.link), title: String(v.title), date: +v.date || 0, html: String(v.html || ''), img: safeUrl(v.img), audio: safeUrl(v.audio), read: 1}]}); a = await DB.find({feed: String(v.feed), gid: String(v.id)}); }
      if (a) await DB.mark({ids: [a.id], set: {[flag]: 1}});
    }
  }
  const notes = pre('n:'), mineNotes = new Map(store2.notes.map(n => [n.id, n]));
  for (const id of mineNotes.keys()) if (!notes.has(id) && state['n:' + id]?.d) await DB.unnote({id});
  for (const [id, n] of notes) if (!mineNotes.has(id) || (n.updated || 0) > mineNotes.get(id).updated) await putNote({...n, id});
  if (state.read?.v) await DB.applyRead({marks: state.read.v, since: Date.now() - READ_DAYS * DAY});
  const s = state.set?.v;
  if (s) Object.assign(set, {theme: String(s.theme), words: String(s.words), every: +s.every || 0, stop: String(s.stop || ''), font: +s.font || 1, dedup: s.dedup !== false, swipe: s.swipe !== false});
  const s2 = state.set2?.v;
  if (s2) for (const k of Object.keys(SET)) if (!LOCAL_ONLY.includes(k) && !OLD_SET.includes(k)) set[k] = k in s2 && typeof s2[k] === typeof SET[k] ? s2[k] : SET[k];
  if (Array.isArray(state.mine?.v?.entries)) mine = state.mine.v;
  save('sync', state); save('feeds', feeds); save('dirs', dirs); saveSet(); save('mine', mine); theme();
  await syncCache();
  if (!reading && !$('#dlg').open && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName)) render();
  recount();
  const waiting = feeds.filter(f => !f.loaded);
  if (waiting.length) refresh(waiting, {auto: 1});
}
async function startSync() {
  if (!window.MMAccount) return;
  await syncCache();
  MMAccount.setup({app: 'lenta', title: 'Мое_лента', toast, note: 'Токены, ключи и адрес посредника остаются только на этом устройстве.',
    snapshot: {get: snapshot, merge, apply: applySnapshot, key: stable}});
  if (page === 'settings') MMAccount.mount('#account');
}
const noteGone = () => syncTouch();
