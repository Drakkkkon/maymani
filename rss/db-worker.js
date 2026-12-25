/* База статей: SQLite (WebAssembly) в отдельном потоке. Файл лежит в закрытом хранилище браузера (OPFS). */
import init from './vendor/sqlite3.mjs';
import './rules.js';
const Rules = globalThis.Rules;
const FILE = '/lenta.db', SCHEMA = 1;
let sqlite3, pool, db, storage = 'none', memTimer = 0;

const SQL = `
CREATE TABLE IF NOT EXISTS articles(
  id INTEGER PRIMARY KEY, feed TEXT NOT NULL, gid TEXT NOT NULL, link TEXT NOT NULL DEFAULT '', title TEXT NOT NULL,
  author TEXT NOT NULL DEFAULT '', date INTEGER NOT NULL, added INTEGER NOT NULL, excerpt TEXT NOT NULL DEFAULT '',
  img TEXT NOT NULL DEFAULT '', og TEXT, audio TEXT NOT NULL DEFAULT '', src TEXT NOT NULL DEFAULT '',
  read INTEGER NOT NULL DEFAULT 0, readat INTEGER NOT NULL DEFAULT 0, fav INTEGER NOT NULL DEFAULT 0, later INTEGER NOT NULL DEFAULT 0,
  important INTEGER NOT NULL DEFAULT 0, hidden INTEGER NOT NULL DEFAULT 0, saved INTEGER NOT NULL DEFAULT 0, archived INTEGER NOT NULL DEFAULT 0,
  noted INTEGER NOT NULL DEFAULT 0, pos REAL NOT NULL DEFAULT 0, UNIQUE(feed, gid));
CREATE INDEX IF NOT EXISTS a_date ON articles(date DESC, id DESC) WHERE hidden=0;
CREATE INDEX IF NOT EXISTS a_feed ON articles(feed, date DESC, id DESC);
CREATE INDEX IF NOT EXISTS a_unread ON articles(feed, date) WHERE read=0 AND hidden=0 AND archived=0;
CREATE INDEX IF NOT EXISTS a_unread_date ON articles(date DESC, id DESC) WHERE read=0 AND hidden=0 AND archived=0;
CREATE INDEX IF NOT EXISTS a_fav ON articles(date DESC) WHERE fav=1;
CREATE INDEX IF NOT EXISTS a_later ON articles(date DESC) WHERE later=1;
CREATE INDEX IF NOT EXISTS a_imp ON articles(date DESC) WHERE important=1;
CREATE INDEX IF NOT EXISTS a_arch ON articles(date DESC) WHERE archived=1;
CREATE INDEX IF NOT EXISTS a_link ON articles(link);
CREATE TABLE IF NOT EXISTS bodies(id INTEGER PRIMARY KEY, html TEXT NOT NULL DEFAULT '', full TEXT);
CREATE VIRTUAL TABLE IF NOT EXISTS fts USING fts5(title, body, content='', contentless_delete=1, tokenize="unicode61 remove_diacritics 0");
CREATE TABLE IF NOT EXISTS notes(id TEXT PRIMARY KEY, article INTEGER NOT NULL, kind TEXT NOT NULL, quote TEXT NOT NULL DEFAULT '', nth INTEGER NOT NULL DEFAULT 0,
  text TEXT NOT NULL DEFAULT '', color TEXT NOT NULL DEFAULT '', created INTEGER NOT NULL, updated INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS n_article ON notes(article);
CREATE TABLE IF NOT EXISTS ai(key TEXT PRIMARY KEY, article INTEGER, kind TEXT, model TEXT, result TEXT, created INTEGER);
CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS checks(feed TEXT, day TEXT, bytes INTEGER, n INTEGER, PRIMARY KEY(feed, day));`;

/* ---------- запасное хранилище для старых браузеров: снимок базы в IndexedDB ---------- */
const idb = () => new Promise((ok, no) => { const r = indexedDB.open('lenta-db', 1); r.onupgradeneeded = () => r.result.createObjectStore('f'); r.onsuccess = () => ok(r.result); r.onerror = () => no(r.error); });
const idbDo = async (mode, fn) => { const d = await idb(); try { return await new Promise((ok, no) => { const t = d.transaction('f', mode), q = fn(t.objectStore('f')); t.oncomplete = () => ok(q.result); t.onerror = () => no(t.error); }); } finally { d.close(); } };
const touch = () => { if (storage === 'idb' && !memTimer) memTimer = setTimeout(() => { memTimer = 0; idbDo('readwrite', s => s.put(dump(), 'db')).catch(() => {}); }, 1500); };

const all = (sql, bind) => db.exec({sql, bind: bind?.length ? bind : undefined, rowMode: 'object', returnValue: 'resultRows'});
const one = (sql, bind) => all(sql, bind)[0];
const run = (sql, bind) => { db.exec({sql, bind: bind?.length ? bind : undefined}); return db.changes(); };
const tx = fn => db.transaction(fn);
// Копия всегда в обычном режиме журнала: иначе её не открыть из памяти и другими программами
const dump = () => { const b = sqlite3.capi.sqlite3_js_db_export(db.pointer); b[18] = b[19] = 1; return b; };

function openMemory(bytes) {
  const d = new sqlite3.oo1.DB(':memory:', 'c');
  if (bytes) {
    const p = sqlite3.wasm.allocFromTypedArray(bytes);
    const rc = sqlite3.capi.sqlite3_deserialize(d.pointer, 'main', p, bytes.length, bytes.length, sqlite3.capi.SQLITE_DESERIALIZE_FREEONCLOSE | sqlite3.capi.SQLITE_DESERIALIZE_RESIZEABLE);
    d.checkRc(rc);
  }
  return d;
}
// WAL без общей памяти требует исключительного доступа ещё до первого чтения
const openFile = () => { const d = new pool.OpfsSAHPoolDb(FILE); d.exec('PRAGMA locking_mode=EXCLUSIVE'); return d; };
const drop = () => { for (const x of ['', '-wal', '-shm', '-journal']) pool.unlink(FILE + x); };
const healthy = d => { try { return d.selectValue('PRAGMA quick_check(1)') === 'ok'; } catch { return false; } };
function prepare() {
  // WAL пишет на диск реже и не портит базу при внезапном выключении; освобождённое место возвращаем понемногу
  if (!db.selectValue('PRAGMA page_count')) db.exec('PRAGMA auto_vacuum=INCREMENTAL');
  if (pool) db.exec('PRAGMA journal_mode=WAL; PRAGMA wal_autocheckpoint=2000; PRAGMA journal_size_limit=8000000;');
  db.exec('PRAGMA synchronous=NORMAL; PRAGMA temp_store=MEMORY; PRAGMA cache_size=-12000; PRAGMA foreign_keys=OFF;');
  db.exec(SQL);
  const v = db.selectValue('PRAGMA user_version');
  if (v > SCHEMA) throw new Error('база создана более новой версией программы');
  if (v < SCHEMA) db.exec('PRAGMA user_version=' + SCHEMA);
}

// Берём до 4000 последних совпадений: на большой базе частое слово иначе ищется секундами.
const FOUND = 'SELECT rowid FROM (SELECT rowid FROM fts WHERE fts MATCH ? ORDER BY rowid DESC LIMIT 4000)';
/* Базу держит только один поток. Если файлы ещё заняты прежней вкладкой, SQLite при неудачном открытии удаляет папку
   вместе с базой, поэтому: замок до открытия, preserveOnInitFailure и запрет удалять папку базы вообще. */
if (self.FileSystemDirectoryHandle) {
  const del = FileSystemDirectoryHandle.prototype.removeEntry;
  FileSystemDirectoryHandle.prototype.removeEntry = function (name, o) { return o?.recursive ? Promise.reject(new Error('папка базы не удаляется')) : del.call(this, name, o); };
}
let owned = !navigator.locks;
const own = () => owned || new Promise((ok, no) => navigator.locks.request('moe-lenta-db', {ifAvailable: true}, l => { if (!l) return no(new Error('busy')); owned = true; ok(); return new Promise(() => {}); }).catch(no));
const exists = async () => { try { await (await navigator.storage.getDirectory()).getDirectoryHandle('.lenta'); return true; } catch { return false; } };
const ops = {
  async open({memory, check} = {}) {
    if (db) return {storage, recovered: ''};
    sqlite3 ??= await init({print() {}, printErr() {}});
    let recovered = '';
    if (!memory) {
      try {
        await own();
        pool ??= await sqlite3.installOpfsSAHPoolVfs({name: 'lenta-pool', directory: '.lenta', initialCapacity: 12, preserveOnInitFailure: true});
        if (pool.isPaused?.()) await pool.unpauseVfs();
        storage = 'opfs';
      } catch (e) {
        pool = null;
        // база уже есть, но сейчас не открылась: пробуем ещё, а не показываем пустую ленту
        if (e?.message === 'busy' || /Access Handle|NoModificationAllowed|createSyncAccessHandle/i.test(String(e?.name) + e?.message) || await exists()) throw new Error('busy');
      }
    }
    if (pool) {
      db = openFile();
      // полная проверка идёт раз в неделю или после ошибки: на большой базе она занимает секунды
      const alive = check ? healthy(db) : (() => { try { return !db.selectValue("SELECT count(*) FROM sqlite_master WHERE name='articles'") || db.selectValue('SELECT max(id) FROM articles') !== undefined; } catch { return false; } })();
      if (!alive) recovered = await ops.repair();
    } else if (memory) { storage = 'memory'; db = openMemory(); }
    else {
      storage = 'idb';
      const bytes = await idbDo('readonly', s => s.get('db')).catch(() => null);
      try { db = openMemory(bytes); if (!healthy(db)) throw 0; } catch { db = openMemory(); if (bytes) recovered = 'empty'; }
    }
    try { prepare(); } catch (e) { if (/более новой/.test(e.message)) throw e; recovered = await ops.repair(); prepare(); }
    return {storage, recovered};
  },
  // Повреждённую базу откладываем и берём последнюю целую копию.
  async repair() {
    try { db.close(); } catch { /* уже закрыта */ }
    try { await pool.importDb('/damaged.db', await pool.exportFile(FILE)); } catch { /* не прочиталась */ }
    drop();
    for (const name of ['/copy1.db', '/copy2.db']) {
      if (!pool.getFileNames().includes(name)) continue;
      try {
        await pool.importDb(FILE, await pool.exportFile(name));
        db = openFile();
        if (healthy(db)) return 'copy';
        db.close();
      } catch { try { db.close(); } catch { /* не открылась */ } }
      drop();
    }
    db = openFile();
    return 'empty';
  },
  async backup() {
    const bytes = dump();
    if (pool) {
      if (pool.getFileNames().includes('/copy1.db')) await pool.importDb('/copy2.db', await pool.exportFile('/copy1.db'));
      await pool.importDb('/copy1.db', bytes);
    }
    return bytes.length;
  },
  dump() { return dump(); },
  verify() { return healthy(db); },
  async restore({bytes}) {
    const probe = openMemory(bytes);
    const ok = healthy(probe) && probe.selectValue("SELECT count(*) FROM sqlite_master WHERE name='articles'") === 1 && probe.selectValue('PRAGMA user_version') <= SCHEMA;
    probe.close();
    if (!ok) throw new Error('файл повреждён или это не база «Мое_лента»');
    db.close();
    if (pool) { drop(); await pool.importDb(FILE, bytes); db = openFile(); } else db = openMemory(bytes);
    prepare(); touch();
    return true;
  },
  // для проверки восстановления: портит файл базы
  async damage() { db.exec('PRAGMA wal_checkpoint(TRUNCATE)'); const b = await pool.exportFile(FILE); b.fill(0xee, 4096, Math.min(b.length, 60000)); db.close(); db = null; await pool.importDb(FILE, b); },
  async close() {
    if (!db) return;
    if (storage === 'idb') await idbDo('readwrite', s => s.put(dump(), 'db'));
    db.close(); db = null; pool?.pauseVfs?.();
  },
  exec({sql, bind}) { return all(sql, bind); },

  /* ---------- записи ---------- */
  ingest({feed, info, items, first, cutoff, opts, now = Date.now(), quiet}) {
    const fresh = [];
    let updated = 0;
    tx(() => {
      const find = db.prepare('SELECT a.id, a.title, a.date, a.img, a.audio, a.link, length(b.html) n FROM articles a LEFT JOIN bodies b ON b.id=a.id WHERE a.feed=? AND a.gid=?');
      const same = db.prepare("SELECT id FROM articles WHERE feed=? AND link=? AND link<>'' AND title=? LIMIT 1");
      const add = db.prepare('INSERT INTO articles(feed,gid,link,title,author,date,added,excerpt,img,audio,src,read,fav,later,important,hidden) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?) RETURNING id');
      try {
        for (const n of items) {
          find.bind([feed, n.id]);
          const old = find.step() ? find.get({}) : null; find.reset();
          const html = String(n.html || '').slice(0, 400000);
          if (old) {
            if (old.title !== n.title || Math.abs(old.n - html.length) > 40 || old.img !== n.img || old.link !== n.link) {
              const t = Rules.text(html);
              run('UPDATE articles SET title=?, link=?, img=?, audio=?, excerpt=? WHERE id=?', [n.title, n.link, n.img || '', n.audio || '', t.slice(0, 320), old.id]);
              run('INSERT INTO bodies(id,html) VALUES(?,?) ON CONFLICT(id) DO UPDATE SET html=excluded.html', [old.id, html]);
              run('INSERT OR REPLACE INTO fts(rowid,title,body) VALUES(?,?,?)', [old.id, Rules.norm(n.title), Rules.norm(t).slice(0, 20000)]);
              updated++;
            }
            continue;
          }
          // сайт сменил внутренний номер записи, а ссылка и заголовок прежние: это не новая статья
          same.bind([feed, n.link, n.title]);
          const dup = same.step() ? same.get(0) : 0; same.reset();
          if (dup) { run('UPDATE OR IGNORE articles SET gid=? WHERE id=?', [n.id, dup]); continue; }
          const date = Math.min(n.date || now, now + 60000);
          if (cutoff && date < cutoff && !first && !n.fav) continue;
          const t = Rules.text(html), f = Rules.apply({title: n.title, text: t, author: n.author, feed}, info || {}, opts || {});
          add.bind([feed, n.id, n.link || '', n.title, n.author || '', date, now, t.slice(0, 320), n.img || '', n.audio || '', n.from || '', n.read || f.read ? 1 : 0, n.fav || f.fav ? 1 : 0, f.later, f.important, f.hidden]);
          add.step(); const id = add.get(0); add.reset();
          run('INSERT INTO bodies(id,html) VALUES(?,?)', [id, html]);
          run('INSERT INTO fts(rowid,title,body) VALUES(?,?,?)', [id, Rules.norm(n.title), Rules.norm(t).slice(0, 20000)]);
          if (!first && !quiet && !f.hidden && !f.read) fresh.push({id, feed, gid: n.id, title: n.title, link: n.link || '', excerpt: t.slice(0, 320), important: f.important, mute: f.mute, date, img: n.img || ''});
        }
      } finally { find.finalize(); same.finalize(); add.finalize(); }
    });
    touch();
    return {fresh, updated};
  },
  // Условия для разделов. feeds — какие ленты видны, null — все.
  where(p) {
    const {view, feeds, unread, q, from, to, day} = p;
    const w = [], b = [];
    if (view !== 'archive' && view !== 'hidden') w.push('hidden=0');
    if (view === 'hidden') w.push('hidden=1');
    if (view === 'archive') w.push('archived=1'); else if (!['fav', 'later', 'search', 'notes'].includes(view)) w.push('archived=0');
    if (view === 'fav') w.push('fav=1');
    if (view === 'later') w.push('later=1');
    if (view === 'important') w.push('important=1');
    if (view === 'notes') w.push('noted=1');
    if (view === 'today') { w.push('date>=?'); b.push(day); }
    if (unread || view === 'unread') w.push('read=0');
    if (from) { w.push('date>=?'); b.push(from); }
    if (to) { w.push('date<?'); b.push(to); }
    if (feeds) { w.push((feeds.length > 3 ? '+' : '') + 'feed IN (' + feeds.map(() => '?').join() + ')'); b.push(...feeds); }
    if (p.match) { w.push('id IN (' + FOUND + ')'); b.push(p.match); }
    if (q) { const m = Rules.ftsQuery(q); if (!m) w.push('0'); else { w.push('id IN (' + FOUND + ')'); b.push(m); } }
    return [w.join(' AND ') || '1', b];
  },
  list(p) {
    const [w, b] = ops.where(p);
    const order = {old: 'date, id', source: 'feed, date DESC, id DESC', important: 'important DESC, date DESC, id DESC', unread: 'read, date DESC, id DESC'}[p.sort] || 'date DESC, id DESC';
    let extra = '';
    if (!p.sort || p.sort === 'new') { if (p.after) { extra = ' AND (date,id)<(?,?)'; b.push(p.after.date, p.after.id); } }
    else if (p.offset) extra = '';
    const page = p.sort && p.sort !== 'new' ? ' OFFSET ' + (+p.offset || 0) : '';
    return all(`SELECT * FROM articles WHERE ${w}${extra} ORDER BY ${order} LIMIT ${+p.limit || 60}${page}`, b);
  },
  ids(p) { const [w, b] = ops.where(p); return all(`SELECT id FROM articles WHERE ${w} LIMIT ${+p.limit || 100000}`, b).map(r => r.id); },
  count(p) { const [w, b] = ops.where(p); return db.selectValue(`SELECT count(*) FROM articles WHERE ${w}`, b.length ? b : undefined); },
  get({id}) {
    const a = one('SELECT a.*, b.html, b.full FROM articles a LEFT JOIN bodies b ON b.id=a.id WHERE a.id=?', [id]);
    if (a) a.notes = all('SELECT * FROM notes WHERE article=? ORDER BY created', [id]);
    return a || null;
  },
  bodies({ids}) { return Object.fromEntries(all(`SELECT id, html, full FROM bodies WHERE id IN (${ids.map(Number).join()})`).map(r => [r.id, r.full || r.html])); },
  find({feed, gid, link}) { return one('SELECT * FROM articles WHERE (feed=? AND gid=?) OR (link<>\'\' AND link=?) LIMIT 1', [feed || '', gid || '', link || '']) || null; },
  mark({ids, set}) {
    const ok = ['read', 'fav', 'later', 'important', 'hidden', 'archived', 'pos', 'og', 'saved'], keys = Object.keys(set).filter(k => ok.includes(k));
    if (!ids.length || !keys.length) return 0;
    const extra = 'read' in set ? `, readat=${set.read ? Date.now() : 0}` : '';
    let n = 0;
    tx(() => { for (let i = 0; i < ids.length; i += 500) n += run(`UPDATE articles SET ${keys.map(k => k + '=?').join()}${extra} WHERE id IN (${ids.slice(i, i + 500).map(Number).join()})`, keys.map(k => set[k])); });
    touch(); return n;
  },
  markWhere({where, set}) { const ids = ops.ids({...where, limit: 200000}); return ops.mark({ids, set}); },
  full({id, html}) {
    run('UPDATE bodies SET full=? WHERE id=?', [html, id]);
    const a = one('SELECT title FROM articles WHERE id=?', [id]);
    if (a && html) run('INSERT OR REPLACE INTO fts(rowid,title,body) VALUES(?,?,?)', [id, Rules.norm(a.title), Rules.norm(Rules.text(html)).slice(0, 60000)]);
    touch();
  },
  counts({day}) {
    return {feeds: Object.fromEntries(all('SELECT feed, count(*) n FROM articles INDEXED BY a_unread WHERE read=0 AND hidden=0 AND archived=0 GROUP BY feed').map(r => [r.feed, r.n])),
      today: Object.fromEntries(all('SELECT feed, count(*) n FROM articles WHERE read=0 AND hidden=0 AND archived=0 AND date>=? GROUP BY feed', [day]).map(r => [r.feed, r.n])),
      important: db.selectValue('SELECT count(*) FROM articles WHERE important=1 AND read=0 AND hidden=0 AND archived=0'),
      fav: db.selectValue('SELECT count(*) FROM articles WHERE fav=1'), later: db.selectValue('SELECT count(*) FROM articles WHERE later=1'),
      archive: db.selectValue('SELECT count(*) FROM articles WHERE archived=1'), notes: db.selectValue('SELECT count(*) FROM notes')};
  },
  renameFeed({from, to}) { tx(() => { run('UPDATE OR IGNORE articles SET feed=? WHERE feed=?', [to, from]); }); touch(); },
  // Удаление подписки: личное (избранное, «позже», заметки, сохранённое) остаётся.
  dropFeed({feed}) { return ops.erase('feed=? AND fav=0 AND later=0 AND noted=0 AND saved=0 AND archived=0', [feed]); },
  keepOnly({feed, gids}) { return ops.erase(`feed=? AND fav=0 AND later=0 AND noted=0 AND saved=0 AND gid NOT IN (${gids.map(() => '?').join()})`, [feed, ...gids]); },
  erase(w, b) {
    let n = 0;
    tx(() => {
      const ids = all('SELECT id FROM articles WHERE ' + w, b).map(r => r.id);
      n = ids.length;
      for (let i = 0; i < ids.length; i += 500) {
        const s = ids.slice(i, i + 500).join();
        for (const t of ['articles WHERE id', 'bodies WHERE id', 'fts WHERE rowid', 'ai WHERE article']) run(`DELETE FROM ${t} IN (${s})`);
      }
    });
    touch(); return n;
  },
  // Автоматическая очистка: у каждой ленты всегда остаются 100 свежих записей, личное не трогаем.
  // За один раз удаляется не больше limit записей, чтобы программа не замирала.
  cleanup({days, now = Date.now(), limit = 500}) {
    if (!days) return {removed: 0};
    const removed = ops.erase(`date<? AND fav=0 AND later=0 AND noted=0 AND saved=0 AND archived=0 AND important=0
      AND id NOT IN (SELECT id FROM (SELECT id, row_number() OVER (PARTITION BY feed ORDER BY date DESC, id DESC) r FROM articles) WHERE r<=100) ORDER BY id LIMIT ${+limit}`, [now - days * 86400000]);
    run('DELETE FROM ai WHERE created<?', [now - 180 * 86400000]);
    run('DELETE FROM checks WHERE day<?', [new Date(now - 60 * 86400000).toISOString().slice(0, 10)]);
    if (removed) sqlite3.capi.sqlite3_exec(db.pointer, 'PRAGMA incremental_vacuum(4000)', 0, 0, 0);
    return {removed, more: removed >= limit};
  },
  reapply({opts, feeds}) {
    let changed = 0;
    tx(() => {
      const upd = db.prepare('UPDATE articles SET hidden=?, important=? WHERE id=?');
      for (const r of all('SELECT a.id, a.feed, a.title, a.author, a.hidden, a.important, b.html FROM articles a JOIN bodies b ON b.id=a.id WHERE a.archived=0 AND a.date>?', [Date.now() - 45 * 86400000])) {
        const f = Rules.apply({title: r.title, text: Rules.text(r.html), author: r.author, feed: r.feed}, feeds[r.feed] || {}, opts);
        if (f.hidden !== r.hidden || f.important !== r.important) { upd.bind([f.hidden, f.important, r.id]); upd.stepReset(); changed++; }
      }
      upd.finalize();
    });
    touch(); return changed;
  },

  /* ---------- заметки ---------- */
  note({n}) {
    run('INSERT INTO notes(id,article,kind,quote,nth,text,color,created,updated) VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET text=excluded.text, color=excluded.color, updated=excluded.updated',
      [n.id, n.article, n.kind, n.quote || '', n.nth || 0, n.text || '', n.color || '', n.created || Date.now(), n.updated || Date.now()]);
    run('UPDATE articles SET noted=1 WHERE id=?', [n.article]); touch();
  },
  unnote({id}) {
    const a = one('SELECT article FROM notes WHERE id=?', [id]); if (!a) return;
    run('DELETE FROM notes WHERE id=?', [id]);
    run('UPDATE articles SET noted=(SELECT count(*)>0 FROM notes WHERE article=?) WHERE id=?', [a.article, a.article]); touch();
  },
  notes() { return all('SELECT n.*, a.title, a.link, a.feed, a.gid, a.date FROM notes n JOIN articles a ON a.id=n.article ORDER BY n.created DESC LIMIT 2000'); },

  /* ---------- прочее ---------- */
  aiGet({key}) { return one('SELECT * FROM ai WHERE key=?', [key]) || null; },
  aiPut({key, article, kind, model, result}) { run('INSERT OR REPLACE INTO ai VALUES(?,?,?,?,?,?)', [key, article || null, kind, model, result, Date.now()]); touch(); },
  aiFor({article}) { return all('SELECT * FROM ai WHERE article=? ORDER BY created', [article]); },
  aiClear() { return run('DELETE FROM ai'); },
  kvGet({k}) { const r = one('SELECT v FROM kv WHERE k=?', [k]); return r ? JSON.parse(r.v) : null; },
  kvSet({k, v}) { run('INSERT OR REPLACE INTO kv VALUES(?,?)', [k, JSON.stringify(v)]); touch(); },
  traffic({list}) { const day = new Date().toISOString().slice(0, 10); tx(() => { for (const [feed, bytes] of list) run('INSERT INTO checks VALUES(?,?,?,1) ON CONFLICT(feed,day) DO UPDATE SET bytes=bytes+excluded.bytes, n=n+1', [feed, day, bytes]); }); touch(); },
  stats({now = Date.now()} = {}) {
    const week = now - 7 * 86400000, month = now - 30 * 86400000;
    return {feeds: all('SELECT feed, count(*) total, sum(date>?) week, sum(date>?) month, sum(read) read, sum(fav) fav, max(date) last FROM articles GROUP BY feed', [week, month]),
      traffic: all('SELECT feed, sum(bytes) bytes, sum(n) n FROM checks WHERE day>=? GROUP BY feed', [new Date(month).toISOString().slice(0, 10)]),
      days: all("SELECT date((date+18000000)/1000,'unixepoch') day, count(*) n, sum(read) read FROM articles WHERE date>? GROUP BY day ORDER BY day", [month])};
  },
  size() { return {bytes: db.selectValue('PRAGMA page_count') * db.selectValue('PRAGMA page_size'), articles: db.selectValue('SELECT count(*) FROM articles'), storage}; },
  seen({feeds, limit = 150}) { const out = {}; for (const f of feeds) { const l = all('SELECT gid FROM articles WHERE feed=? ORDER BY date DESC LIMIT ?', [f, limit]).map(r => r.gid); if (l.length) out[f] = l; } return out; },
  favs() { return all('SELECT a.*, b.html FROM articles a LEFT JOIN bodies b ON b.id=a.id WHERE a.fav=1 OR a.later=1 OR a.noted=1 ORDER BY a.date DESC LIMIT 3000'); },
  // Отметки «прочитано» с других устройств приходят короткими отпечатками записей.
  applyRead({marks, since}) {
    const ids = [];
    for (const r of all('SELECT id, feed, gid FROM articles WHERE read=0 AND date>?', [since])) if (marks[Rules.hash(r.feed + '|' + r.gid)]) ids.push(r.id);
    return ops.mark({ids, set: {read: 1}});
  },
  readSince({since}) { return all('SELECT feed, gid, readat FROM articles WHERE read=1 AND readat>? ORDER BY readat DESC LIMIT 4000', [since]); },
};

let line = Promise.resolve();
onmessage = e => {
  const {id, op, args} = e.data;
  line = line.then(async () => {
    try {
      if (!db && !['open'].includes(op)) throw new Error('база закрыта');
      const res = await ops[op](args || {});
      postMessage({id, res}, res instanceof Uint8Array ? [res.buffer] : []);
    } catch (err) { postMessage({id, err: String(err?.message || err)}); }
  });
};
