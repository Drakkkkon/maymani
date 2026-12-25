// Передача базы между вкладками сайта: много раз подряд, с перезагрузками и под нагрузкой. node tabs_test.mjs [сколько раз]
import {createRequire} from 'node:module'; import {spawn} from 'node:child_process'; import {start} from './server.mjs';
const {chromium} = createRequire('/home/claude/work/package.json')('playwright-core'), N = +process.argv[2] || 40, S = await start(), home = S.url + '/rss/index.html';
const b = await chromium.launch({executablePath: '/usr/bin/google-chrome', args: ['--no-sandbox', '--no-proxy-server']}), c = await b.newContext({serviceWorkers: 'block'});
const ready = p => p.waitForFunction(() => (typeof ticker !== 'undefined' && !!ticker) || /Не получилось/.test(document.body.innerText), null, {timeout: 30000});
const look = p => p.evaluate(async () => { if (/Не получилось/.test(document.body.innerText)) return {err: document.body.innerText.slice(0, 200)}; return {n: await DB.count({view: 'all'}), st: DB.state.storage, rec: DB.state.recovered, notes: (await DB.exec({sql: 'SELECT count(*) n FROM notes'}))[0].n}; });
let p = await c.newPage(); await p.goto(home); await ready(p);
await p.evaluate(async B => { for (const f of feeds) f.paused = 1; for (let i = 0; i < 20; i++) addFeed(B + '/n/' + i, 'x', 'И' + i); await refresh(feeds.filter(f => !f.paused), {}); const a = await DB.exec({sql: 'SELECT id FROM articles LIMIT 1'}); await DB.note({n: {article: a[0].id, kind: 'note', quote: 'цитата', text: 'заметка'}}); }, S.url);
const base = await look(p); console.log('начало', JSON.stringify(base)); const load = process.env.LOAD ? Array.from({length: +process.env.LOAD}, () => spawn('sh', ['-c', 'while :; do :; done'])) : []; let bad = 0; const seen = {};
for (let k = 0; k < N; k++) {
  let q, how = ['вкладка', 'перезагрузка', 'две сразу', 'закрыть и открыть'][k % 4];
  try {
    if (how === 'перезагрузка') { await p.reload(); q = p; }
    else if (how === 'закрыть и открыть') { p.close(); q = await c.newPage(); await q.goto(home); }
    else if (how === 'две сразу') { const x = await c.newPage(); q = await c.newPage(); await Promise.all([x.goto(home), q.goto(home)]); await Promise.race([ready(x), ready(q)]); await q.waitForTimeout(1500); await x.close(); await q.reload(); }
    else { q = await c.newPage(); await q.goto(home); }
    await ready(q); const r = await look(q); const good = !r.err && r.st === 'opfs' && r.n === base.n && r.notes === base.notes; if (!good) { bad++; const key = how + ' ' + JSON.stringify(r); seen[key] = (seen[key] || 0) + 1; }
  } catch (e) { bad++; const key = how + ' ' + e.message.slice(0, 160); seen[key] = (seen[key] || 0) + 1; q ||= await c.newPage(); }
  if (p !== q) await p.close().catch(() => {}); p = q;
}
load.forEach(x => x.kill()); await p.waitForTimeout(500); await p.reload(); await ready(p); console.log('конец', JSON.stringify(await look(p))); for (const [k, n] of Object.entries(seen)) console.log(n + '×', k);
console.log(`Передач ${N}, неудачных ${bad}`); await b.close(); process.exit(bad ? 1 : 0);
