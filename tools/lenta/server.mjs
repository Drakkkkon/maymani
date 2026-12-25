// Проверочный сервер: сайт rss/ и ленты всех видов, в том числе испорченные, медленные и вредоносные.
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path'; import {fileURLToPath} from 'node:url';
const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../');
const TYPES = {html: 'text/html; charset=utf-8', js: 'text/javascript', mjs: 'text/javascript', css: 'text/css', wasm: 'application/wasm', svg: 'image/svg+xml', png: 'image/png', webmanifest: 'application/manifest+json', json: 'application/json'};
const x = s => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;');
export const state = {files: {}, hits: {}, extra: {}, down: new Set(), now: Date.now(), window: 0};
const W = 'город река книга поезд музей космос спутник учёные экран память сеть рынок тенге школа театр архив озеро степь мост завод станция лаборатория читатель издательство робот телескоп маршрут погода урожай караван'.split(' ');
export function words(seed, n) { let h = seed * 2654435761 >>> 0, out = []; for (let i = 0; i < n; i++) { h = (h * 1103515245 + 12345) >>> 0; out.push(W[(h >>> 8) % W.length]); } return out.join(' '); }
const cap = s => s[0].toUpperCase() + s.slice(1);
export function item(feed, n) {
  const id = feed * 1000 + n, date = new Date(state.now - n * 3600000 * 2 - feed * 60000);
  return {id: 'id-' + id, title: cap(words(id + 7, 6)) + ' ' + id, link: `http://127.0.0.1:${state.port}/a/${id}`, date,
    html: `<p><img src="http://127.0.0.1:${state.port}/pic/${id}.svg" alt=""></p><p>${cap(words(id, 40))}.</p><p>${cap(words(id + 1, 60))}.</p>`};
}
const rss = (title, items) => `<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:dc="http://purl.org/dc/elements/1.1/"><channel><title>${x(title)}</title><link>http://127.0.0.1:${state.port}/</link><description>d</description>${items.map(i => `<item><title>${x(i.title)}</title><link>${x(i.link)}</link><guid isPermaLink="false">${x(i.id)}</guid><pubDate>${i.date.toUTCString()}</pubDate><dc:creator>Автор</dc:creator><description><![CDATA[${i.html}]]></description></item>`).join('')}</channel></rss>`;
const cp1251 = s => Buffer.from([...s].map(c => { const n = c.codePointAt(0); return n < 128 ? n : n >= 0x410 && n <= 0x44f ? n - 0x350 : n === 0x451 ? 0xb8 : n === 0x401 ? 0xa8 : 63; }));
const FEEDS = {
  rss2: () => ['application/rss+xml', rss('Лента RSS 2.0', [0, 1, 2, 3].map(n => item(1, n)))],
  rss1: () => ['application/xml', `<?xml version="1.0"?><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#" xmlns="http://purl.org/rss/1.0/" xmlns:dc="http://purl.org/dc/elements/1.1/"><channel rdf:about="http://x/"><title>Лента RSS 1.0</title><link>http://x.test/</link></channel><item rdf:about="http://x.test/1"><title>Запись RDF</title><link>http://x.test/1</link><dc:date>2026-12-20T10:00:00+05:00</dc:date><description>Текст</description></item></rdf:RDF>`],
  rss091: () => ['text/xml', `<?xml version="1.0"?><!DOCTYPE rss PUBLIC "-//Netscape Communications//DTD RSS 0.91//EN" "http://my.netscape.com/publish/formats/rss-0.91.dtd"><rss version="0.91"><channel><title>Лента RSS 0.91</title><link>http://x.test/</link><item><title>Старый формат</title><link>http://x.test/old</link><description>Привет</description></item></channel></rss>`],
  atom: () => ['application/atom+xml', `<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"><title type="html">Лента &amp;laquo;Atom&amp;raquo;</title><link rel="self" href="x"/><link href="http://x.test/"/><entry><id>tag:1</id><title>Запись Atom</title><link rel="alternate" href="/rel/1"/><updated>2026-12-21T08:00:00Z</updated><author><name>Анна</name></author><content type="xhtml"><div xmlns="http://www.w3.org/1999/xhtml"><p>Внутри <b>xhtml</b></p></div></content></entry></feed>`],
  json: () => ['application/feed+json', JSON.stringify({version: 'https://jsonfeed.org/version/1.1', title: 'Лента JSON', home_page_url: 'http://x.test/', items: [{id: '1', url: 'http://x.test/j1', title: 'Запись JSON', content_html: '<p>Текст JSON</p>', date_published: '2026-12-22T09:00:00+05:00', authors: [{name: 'Иван'}]}]})],
  cp1251: () => ['text/xml', cp1251('<?xml version="1.0" encoding="windows-1251"?><rss version="2.0"><channel><title>Лента в кодировке 1251</title><item><title>Ёжик и съезд</title><link>http://x.test/c</link><description>Кириллица</description></item></channel></rss>')],
  utf16: () => ['text/xml', Buffer.concat([Buffer.from([0xff, 0xfe]), Buffer.from('<?xml version="1.0" encoding="utf-16"?><rss version="2.0"><channel><title>Лента UTF-16</title><item><title>Шестнадцать</title><link>http://x.test/u</link></item></channel></rss>', 'utf16le')])],
  liar: () => ['text/xml; charset=utf-8', cp1251('<?xml version="1.0"?><rss version="2.0"><channel><title>Неверно указана кодировка</title><item><title>Проверка</title><link>http://x.test/l</link></item></channel></rss>')],
  broken: () => ['text/xml', '<rss version="2.0"><channel><title>Испорченная & лента</title><item><title>Раз &nbsp; два & три</title><link>http://x.test/b1?a=1&b=2</link><description>текст <br> без закрытия</description></item><item><title>Вторая</title><link>http://x.test/b2</link></item>'],
  dupes: () => ['text/xml', rss('Повторы', [item(9, 0), item(9, 0), {...item(9, 0), id: 'другой номер'}, item(9, 1)])],
  xss: () => ['text/xml', rss('Вредная <script>window.PWN=1</script>', [{id: 'x', title: '<img src=x onerror="window.PWN=2">Заголовок', link: 'javascript:window.PWN=3', date: new Date(state.now), html: '<script>window.PWN=4</script><img src="x" onerror="window.PWN=5"><a href="javascript:window.PWN=6">ссылка</a><iframe src="http://evil.test"></iframe><svg onload="window.PWN=7"></svg><p onclick="window.PWN=8" style="position:fixed;inset:0">Обычный текст</p><form action="http://evil.test"><input name=p></form><math><mtext><table><mglyph><style><img src=x onerror=window.PWN=9></style></mglyph></table></mtext></math>'}])],
  xxe: () => ['text/xml', `<?xml version="1.0"?><!DOCTYPE r [<!ENTITY a "секрет"><!ENTITY f SYSTEM "file:///etc/passwd">]><rss version="2.0"><channel><title>XXE</title><item><title>т &f; &a;</title><link>http://x.test/xxe</link></item></channel></rss>`],
  bomb: () => ['text/xml', `<?xml version="1.0"?><!DOCTYPE l [<!ENTITY a "aaaaaaaaaa">${'bcdefghij'.split('').map((c, i) => `<!ENTITY ${c} "${('&' + 'abcdefghi'[i] + ';').repeat(10)}">`).join('')}]><rss version="2.0"><channel><title>&j;</title><item><title>&j;</title><link>http://x.test/bomb</link></item></channel></rss>`],
  html: () => ['text/html', '<!doctype html><html><head><title>не лента</title></head><body>' + 'просто страница '.repeat(20) + '</body></html>'],
  noid: () => ['text/xml', '<rss version="2.0"><channel><title>Без номеров</title><item><description>&lt;b&gt;Только&lt;/b&gt; описание без заголовка</description><pubDate>21 дек 2026 10:00</pubDate></item></channel></rss>']
};
export function start(port = 0) {
  const srv = http.createServer((q, r) => {
    const u = new URL(q.url, 'http://x'), p = decodeURIComponent(u.pathname);
    state.hits[p] = (state.hits[p] || 0) + 1;
    const send = (code, type, body, head = {}) => { r.writeHead(code, {'content-type': type, 'access-control-allow-origin': '*', ...head}); r.end(body); };
    let m; if (state.files[p]) return send(200, 'application/octet-stream', state.files[p]);
    if ((m = p.match(/^\/f\/(\w+)$/)) && FEEDS[m[1]]) { const [t, b] = FEEDS[m[1]](); return send(200, t, b); }
    if ((m = p.match(/^\/n\/(\d+)$/))) { // лента номер N: ETag, новые записи по команде
      const n = +m[1]; if (state.down.has(n)) return send(503, 'text/plain', 'down');
      const add = state.extra[n] || 0, tag = `"v${n}-${add}"`; if (q.headers['if-none-match'] === tag) return send(304, 'text/xml', '');
      const list = Array.from({length: 20}, (_, k) => item(n + 100, k)); for (let k = state.window ? Math.max(0, add - state.window) : 0; k < add; k++) list.unshift({id: `new-${n}-${k}`, title: cap(words(n * 77 + k, 5)) + ` новость ${n}-${k}`, link: `http://127.0.0.1:${state.port}/new/${n}/${k}`, date: new Date(), html: '<p>Свежая запись про ' + words(k, 12) + '</p>'});
      if (state.window) list.length = Math.min(list.length, state.window); // настоящие сайты отдают только последние записи
      return send(200, 'application/rss+xml', rss('Источник ' + n, list), {etag: tag});
    }
    if (p === '/moved') return send(301, 'text/plain', '', {location: '/n/50'}); if (p === '/temp') return send(302, 'text/plain', '', {location: '/n/51'});
    if (p === '/loop') return send(302, 'text/plain', '', {location: '/loop'}); if (p === '/ssrf') return send(302, 'text/plain', '', {location: 'http://169.254.169.254/latest/meta-data'});
    if (p === '/gone') return send(410, 'text/plain', ''); if (p === '/limit') return send(429, 'text/plain', '', {'retry-after': '7200'});
    if (p === '/slow') return setTimeout(() => send(200, ...FEEDS.rss2()), 3000); if (p === '/hang') return;
    if (p === '/huge') { r.writeHead(200, {'content-type': 'text/xml'}); const c = Buffer.alloc(1 << 20, 97); let k = 0; const w = () => { while (k++ < 40) if (!r.write(c)) return r.once('drain', w); r.end(); }; r.on('error', () => {}); return w(); }
    if (p === '/site') return send(200, 'text/html', `<html><head><title>Сайт</title><link rel="alternate" type="application/rss+xml" title="Комментарии" href="/f/dupes"><link rel="alternate" type="application/rss+xml" title="Новости" href="/f/rss2"></head><body>${'текст '.repeat(40)}</body></html>`);
    if ((m = p.match(/^\/a\/(\d+)$/))) { const id = +m[1]; return send(200, 'text/html; charset=utf-8', `<!doctype html><html><head><title>t</title><meta property="og:image" content="/pic/${id}.svg"></head><body><nav>Меню Реклама</nav><div class="ads">РЕКЛАМА КУПИТЕ</div><article><h1>${words(id + 7, 6)}</h1>${Array.from({length: 9}, (_, k) => `<p>Абзац ${k + 1}. ${cap(words(id * 3 + k, 45))}, и об этом подробно рассказали участники.</p>`).join('')}<p><img src="/pic/${id}.svg"> <a href="/a/2">ссылка</a></p><script>window.PWN=10</script></article><footer>Подвал</footer></body></html>`); }
    if ((m = p.match(/^\/pic\/(\d+)\.svg$/))) { const h = m[1] * 47 % 360; return send(200, 'image/svg+xml', `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="675"><defs><linearGradient id="g" x2="1" y2="1"><stop stop-color="hsl(${h} 45% 70%)"/><stop offset="1" stop-color="hsl(${(h + 50) % 360} 50% 35%)"/></linearGradient></defs><rect width="1200" height="675" fill="url(#g)"/><circle cx="${300 + h}" cy="220" r="90" fill="hsl(${h} 60% 88%)"/><path d="M0 560 Q300 ${380 + h / 4} 620 520 T1200 440 V675 H0Z" fill="hsl(${h} 35% 22%)"/></svg>`); }
    const file = path.join(ROOT, p.endsWith('/') ? p + 'index.html' : p);
    if (!file.startsWith(ROOT) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) return send(404, 'text/plain', 'нет');
    send(200, TYPES[file.split('.').pop()] || 'application/octet-stream', fs.readFileSync(file));
  });
  return new Promise(ok => srv.listen(port, '127.0.0.1', () => { state.port = srv.address().port; ok({srv, port: state.port, url: 'http://127.0.0.1:' + state.port}); }));
}
if (process.argv[1] === fileURLToPath(import.meta.url)) start(+process.argv[2] || 8123).then(s => console.log(s.url));
