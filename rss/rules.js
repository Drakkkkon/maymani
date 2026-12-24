/* Общее для страницы и базы данных: текст из HTML, слова, правила ленты. Без DOM. */
(function (root) {
  'use strict';
  const ent = {amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ', laquo: '«', raquo: '»', mdash: '—', ndash: '–', hellip: '…', rsquo: '’', lsquo: '‘', ldquo: '“', rdquo: '”', bull: '•', copy: '©'};
  const decode = s => String(s || '').replace(/&(#x[0-9a-f]+|#\d+|\w+);/gi, (m, c) => {
    if (c[0] !== '#') return ent[c.toLowerCase()] ?? m;
    const n = c[1].toLowerCase() === 'x' ? parseInt(c.slice(2), 16) : +c.slice(1);
    return n > 0 && n <= 0x10ffff && !(n >= 0xd800 && n <= 0xdfff) ? String.fromCodePoint(n) : '';
  });
  const text = html => decode(String(html || '').replace(/<(script|style|template|noscript)\b[\s\S]*?<\/\1\s*>/gi, ' ').replace(/<!--[\s\S]*?-->/g, ' ').replace(/<[^>]*>/g, ' ')).replace(/\s+/g, ' ').trim();
  const norm = s => String(s || '').toLowerCase().replace(/ё/g, 'е');
  const split = words => norm(words).split(/[,\n]/).map(w => w.trim()).filter(Boolean);
  // «слово» ищется как часть текста, «=слово» только целиком
  const cache = new Map();
  const whole = w => { if (!cache.has(w)) { if (cache.size > 500) cache.clear(); cache.set(w, new RegExp('(?<![\\p{L}\\p{N}])' + w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '(?![\\p{L}\\p{N}])', 'u')); } return cache.get(w); };
  const has = (hay, words) => words.some(w => w[0] === '=' && w.length > 1 ? whole(w.slice(1)).test(hay) : hay.includes(w));

  /* rules: [{on, field: any|title|text|source|author, words, where: '*'|'dir:ID'|адрес ленты, act: hide|important|read|later|fav|mute}]
     item: {title, text, author, feed}; feed: {title, dirs: [id папок до корня]} */
  function apply(item, feed, opts) {
    const out = {hidden: 0, important: 0, read: 0, later: 0, fav: 0, mute: 0};
    const title = norm(item.title), body = norm(item.text), src = norm(feed.title), author = norm(item.author), all = title + ' ' + body;
    if (opts.stop && opts.stop.length && has(all, opts.stop)) out.hidden = 1;
    if (opts.words && opts.words.length && has(all, opts.words)) out.important = 1;
    for (const r of opts.rules || []) {
      if (!r.on || !r.list.length) continue;
      if (r.where && r.where !== '*' && !(r.where.startsWith('dir:') ? (feed.dirs || []).includes(r.where.slice(4)) : r.where === item.feed)) continue;
      if (has({title, text: body, source: src, author}[r.field] ?? all, r.list)) out[{hide: 'hidden'}[r.act] || r.act] = 1;
    }
    return out;
  }
  const compile = set => ({stop: split(set.stop), words: split(set.words), rules: (set.rules || []).map(r => ({...r, list: split(r.words)}))});

  // Запрос для полнотекстового поиска: каждое слово ищется с любым окончанием, "фраза" в кавычках — точно.
  function ftsQuery(q) {
    const out = [];
    for (const m of norm(q).matchAll(/"([^"]+)"|(-?[\p{L}\p{N}]+)/gu)) {
      if (m[1]) { const p = m[1].match(/[\p{L}\p{N}]+/gu); if (p) out.push('"' + p.join(' ') + '"'); continue; }
      const not = m[2][0] === '-', w = m[2].replace('-', '');
      if (!w) continue;
      const cut = /^[а-яәіңғүұқөһ]+$/.test(w) ? (w.length > 6 ? 2 : w.length > 4 ? 1 : 0) : w.length > 5 && /s$/.test(w) ? 1 : 0;
      out.push({not, w: '"' + w.slice(0, w.length - cut) + '"*'});
    }
    const yes = out.filter(x => !x.not).map(x => x.w || x), no = out.filter(x => x.not).map(x => x.w);
    if (!yes.length) return '';
    return '(' + yes.join(' AND ') + ')' + no.map(n => ' NOT ' + n).join('');
  }
  const hash = s => { let a = 5381, b = 52711; for (let i = 0; i < s.length; i++) { const c = s.charCodeAt(i); a = (a * 33 ^ c) | 0; b = (b * 31 + c) | 0; } return (a >>> 0).toString(36) + (b >>> 0).toString(36).slice(-3); };
  const api = {hash, decode, text, norm, split, has, apply, compile, ftsQuery};
  if (typeof module === 'object' && module.exports) module.exports = api; else root.Rules = api;
})(globalThis);
