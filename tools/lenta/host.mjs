// Замена программы для Windows в обычном Chrome: те же команды моста, что в rss/windows. Нужна для проверок без Windows.
import fs from 'node:fs'; import path from 'node:path'; import {fileURLToPath} from 'node:url';
const RSS = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../rss');
const T = {html: 'text/html; charset=utf-8', js: 'text/javascript', mjs: 'text/javascript', css: 'text/css', wasm: 'application/wasm', svg: 'image/svg+xml', png: 'image/png'};
export async function attach(ctx, page, opt = {}) {
  const h = {log: [], toasts: [], copies: {}, saved: {}, sync: [], ai: opt.ai || null, syncDir: '', offline: false, prev: ''};
  await ctx.route(/^https:\/\/(pic\.)?lenta\.example\//, async rt => {
    const u = new URL(rt.request().url());
    if (u.hostname.startsWith('pic.')) { const t = u.searchParams.get('u'); try { if (h.offline || !/127\.0\.0\.1/.test(t)) throw 0; const r = await fetch(t); return rt.fulfill({status: r.status, contentType: r.headers.get('content-type'), body: Buffer.from(await r.arrayBuffer())}); } catch { return rt.fulfill({status: 404, body: ''}); } }
    const f = path.join(RSS, u.pathname === '/' ? 'index.html' : u.pathname);
    fs.existsSync(f) ? rt.fulfill({contentType: T[f.split('.').pop()] || 'application/octet-stream', body: fs.readFileSync(f)}) : rt.fulfill({status: 404, body: ''});
  });
  const ops = {
    async fetch(a) {
      if (h.offline) throw new Error('нет связи с сайтом');
      let url = a.url, perm = true, hops = 0;
      for (;;) {
        if (!/^http:\/\/127\.0\.0\.1:|^https:\/\/drakkkkon/.test(url)) throw new Error('адрес из домашней сети закрыт');
        const r = await fetch(url, {redirect: 'manual', signal: AbortSignal.timeout(a.ms || 15000), headers: {...(a.etag ? {'if-none-match': a.etag} : {})}}).catch(e => { throw new Error(/time/i.test(e.name + e.message) ? 'сайт не ответил вовремя' : 'нет связи с сайтом'); });
        if ([301, 302, 303, 307, 308].includes(r.status)) { if (++hops > 6) throw new Error('сайт переадресует по кругу'); if (![301, 308].includes(r.status)) perm = false; url = new URL(r.headers.get('location'), url).href; continue; }
        const b = Buffer.from(await r.arrayBuffer()); if (b.length > 12e6) throw new Error('файл слишком большой');
        return {status: r.status, url, moved: hops > 0 && perm, etag: r.headers.get('etag') || '', lastmod: '', type: r.headers.get('content-type') || '', retry: +r.headers.get('retry-after') || 0, data: b.toString('base64'), wire: b.length};
      }
    },
    info: () => ({version: '2.0.0', autostart: false, prev: h.prev, syncDir: h.syncDir}), autostart: a => a.on, keep: a => a.urls.length,
    copy: a => { h.copies[a.tag || 'day'] = Buffer.from(a.data, 'base64'); }, copies: () => Object.entries(h.copies).map(([name, b]) => ({name, size: b.length})), readCopy: a => h.copies[a.name].toString('base64'),
    save: a => { h.saved[a.name] = Buffer.from(a.data, 'base64'); return a.name; }, pdf: a => { h.saved[a.name] = 'pdf'; return a.name; }, update: () => ({text: 'Установлена последняя версия.'}),
    syncPick: () => h.syncDir = 'D:\\Лента', syncOff: () => h.syncDir = '', syncRead: () => h.sync, syncWrite: a => { h.written = a.text; }, ai: a => h.ai(a)
  };
  await page.exposeFunction('__host', async s => {
    const m = JSON.parse(s); h.log.push(m.op); if (m.op === 'toast') h.toasts.push(m); if (m.op === 'sleep') h.until = m.until; if (m.op === 'open') (h.opened ??= []).push(m.url);
    if (!m.id) return null; try { return JSON.stringify({id: m.id, res: await ops[m.op](m) ?? null}); } catch (e) { return JSON.stringify({id: m.id, err: e.message}); }
  });
  await page.addInitScript(() => { const L = []; window.chrome = {...window.chrome, webview: {postMessage: s => window.__host(s).then(r => r && L.forEach(f => f({data: r}))), addEventListener: (t, f) => L.push(f)}}; window.__ev = o => L.forEach(f => f({data: JSON.stringify(o)})); });
  return h;
}
