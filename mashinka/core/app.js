'use strict';
/* Печатная машинка: общее ядро для Android и Windows. */
(function () {
var VERSION = '1.0.0', NAME = 'Печатная машинка';
var FS = 20, CW = 10.94, LH = 32, PAD = 72, STRIKE = '\u0336';
var $ = function (id) { return document.getElementById(id); };
var A = window.Android, wv = window.chrome && window.chrome.webview;
var WIN = !!wv || /[?&]p=win/.test(location.search);

/* ---------- связь с оболочкой ---------- */
function post(o) { if (wv) wv.postMessage(JSON.stringify(o)); else if (window.__post) window.__post(o); }
var host = {
  load: function () { try { return A ? A.load() : wv ? (window.__saved || '') : (localStorage.getItem('mashinka') || ''); } catch (e) { return ''; } },
  save: function (s) { try { if (A) A.save(s); else if (wv) post({ a: 'save', t: s }); else localStorage.setItem('mashinka', s); } catch (e) {} },
  copy: function (t) { if (A) A.copy(t); else post({ a: 'copy', t: t }); },
  paste: function () { if (A) insert(A.paste() || ''); else post({ a: 'paste' }); },
  out: function (name, t) { if (A) A.share(t); else post({ a: 'file', name: name, t: t }); },
  tick: function () { if (A) A.tick(); }
};

/* ---------- данные ---------- */
var seed = 7;
function rnd() { seed = (seed * 16807) % 2147483647; return seed & 63; }
function cells(str) { // «а» или «а» + знак забивки
  var r = [];
  Array.from(String(str).replace(/\r\n?/g, '\n').replace(/\t/g, '    ')).forEach(function (c) {
    if (c === STRIKE) { if (r.length) r[r.length - 1].s = 1; } else if (c === '\n' || c >= ' ') r.push({ c: c, s: 0, n: rnd() });
  });
  return r;
}
function raw(cs) { return cs.map(function (x) { return x.s ? x.c + STRIKE : x.c; }).join(''); }
function clean(t) { return Array.from(t).reduce(function (r, c) { if (c === STRIKE) r.pop(); else r.push(c); return r; }, []).join(''); }

var S = { v: 1, texts: [], folders: [], cur: 0, next: 1, car: false, snd: true, lang: 'ru' };
(function () {
  try {
    var o = JSON.parse(host.load());
    if (o && Array.isArray(o.texts)) for (var k in S) if (o[k] !== undefined) S[k] = o[k];
  } catch (e) {}
  S.texts = S.texts.filter(function (t) { return t && typeof t.t === 'string'; });
  S.texts.concat(S.folders).forEach(function (x) { if (x.id >= S.next) S.next = x.id + 1; });
  if (!byId(S.cur)) S.cur = S.texts.length ? S.texts[0].id : newText(0).id;
})();
function byId(id) { for (var i = 0; i < S.texts.length; i++) if (S.texts[i].id === id) return S.texts[i]; return null; }
function folder(id) { return S.folders.filter(function (f) { return f.id === id; })[0]; }
function newText(f) { var t = { id: S.next++, f: f, ts: Date.now(), t: '' }; S.texts.push(t); return t; }
var doc = cells(byId(S.cur).t), pos = doc.length, timer = 0;
function flush() {
  clearTimeout(timer); timer = 0;
  var t = byId(S.cur); if (t) t.t = raw(doc);
  host.save(JSON.stringify(S));
}
function later() { if (!timer) timer = setTimeout(flush, 500); }
function dirty() { var t = byId(S.cur); if (t) t.ts = Date.now(); later(); }
function open(id) {
  flush();
  S.texts = S.texts.filter(function (t) { return t.id === id || t.t.trim(); });
  S.cur = id; doc = cells(byId(id).t); pos = doc.length; rowsEl.textContent = ''; pool = {};
  relayout(); follow(false); flush();
}

/* ---------- звук ---------- */
var ctx = null, buf = {};
function audio() {
  if (ctx) { if (ctx.state === 'suspended') ctx.resume(); return; }
  var C = window.AudioContext || window.webkitAudioContext; if (!C || !window.SOUNDS) return;
  ctx = new C({ latencyHint: 'interactive' });
  Object.keys(window.SOUNDS).forEach(function (k) {
    ctx.decodeAudioData(Uint8Array.from(atob(window.SOUNDS[k]), function (c) { return c.charCodeAt(0); }).buffer, function (b) { buf[k] = b; }, function () {});
  });
}
function play(k, v) {
  if (!S.snd) return; audio(); if (!ctx || !buf[k]) return;
  var s = ctx.createBufferSource(), g = ctx.createGain();
  s.buffer = buf[k]; s.playbackRate.value = k === 'key' ? 0.94 + Math.random() * 0.12 : 1; g.gain.value = v || 0.8;
  s.connect(g); g.connect(ctx.destination); s.start();
}

/* ---------- раскладка текста ---------- */
var W = 0, H = 0, cols = 29, left = 36, kbH = 0, limit = 0, line = 0, sc = 0, rows = [], pool = {}, tile = 0;
var sheet = $('sheet'), paper = $('paper'), textEl = $('text'), rowsEl = $('rows'), caret = $('caret'), car = $('car'), hit = $('hit'), rib = $('rib'), guide = $('guide'), kb = $('kb'), inp = $('inp'), layer = $('layer');
function layout() {
  rows = []; var s = 0, sp = -1;
  for (var i = 0; i < doc.length; i++) {
    var c = doc[i].c;
    if (c === '\n') { rows.push([s, i]); s = i + 1; sp = -1; continue; }
    if (c === ' ') { sp = i; continue; }
    if (i - s >= cols) { var b = sp >= s ? sp + 1 : i; rows.push([s, b]); s = b; }
  }
  rows.push([s, doc.length]);
}
function rowOf(p) { // строка, где стоит каретка
  var a = 0, b = rows.length - 1;
  while (a < b) { var m = (a + b + 1) >> 1; if (rows[m][0] <= p) a = m; else b = m - 1; }
  return a;
}
function esc(c) { return c === '&' ? '&amp;' : c === '<' ? '&lt;' : c; }
function draw() {
  var from = Math.max(0, Math.floor((sc - PAD) / LH) - 5), to = Math.min(rows.length - 1, Math.ceil((sc - PAD + H) / LH) + 5), keep = {};
  for (var r = from; r <= to; r++) {
    var sig = '', html = '';
    for (var i = rows[r][0]; i < rows[r][1]; i++) sig += doc[i].c + doc[i].s + doc[i].n + ',';
    var p = pool[r];
    if (!p || p.sig !== sig) {
      for (i = rows[r][0]; i < rows[r][1]; i++) {
        var x = doc[i];
        html += x.c === ' ' && !x.s ? ' ' : '<span style="top:' + (((x.n >> 3) - 3.5) * 0.3).toFixed(1) + 'px;color:rgba(35,33,31,' + (0.72 + (x.n & 7) * 0.04).toFixed(2) + ')">' + esc(x.c) + (x.s ? '<i>х</i>' : '') + '</span>';
      }
      if (!p) { p = { el: document.createElement('div') }; p.el.className = 'r'; p.el.style.top = r * LH + 'px'; rowsEl.appendChild(p.el); }
      p.el.innerHTML = html; p.sig = sig;
    }
    keep[r] = p;
  }
  for (var k in pool) if (!keep[k]) rowsEl.removeChild(pool[k].el);
  pool = keep;
}
function place(anim) {
  var r = rowOf(pos), col = Math.min(pos - rows[r][0], cols);
  document.body.classList.toggle('anim', !!anim);
  textEl.style.transform = 'translate3d(' + left + 'px,' + (PAD - sc) + 'px,0)';
  var o = ((sc % tile) + tile) % tile;
  if (paper.big) paper.style.transform = 'translate3d(0,' + -o + 'px,0)'; else paper.style.backgroundPosition = '0 ' + -o + 'px';
  caret.hidden = S.car; caret.style.transform = 'translate(' + col * CW + 'px,' + (r * LH + 26) + 'px)'; caret.style.width = CW + 'px';
  guide.style.transform = 'translate3d(' + (left + col * CW + CW / 2 - 59) + 'px,0,0)';
}
function range() { return S.car ? [PAD - line, PAD + (rows.length - 1) * LH - line] : [0, Math.max(0, PAD + rows.length * LH - limit)]; }
function follow(anim) {
  var y = PAD + rowOf(pos) * LH, old = sc;
  if (S.car) sc = y - line; else { if (y + LH - sc > limit) sc = y + LH - limit; if (y - sc < 24) sc = Math.max(0, y - PAD); var q = range(); sc = Math.min(sc, Math.max(q[1], 0)); }
  if (Math.floor(old / tile) !== Math.floor(sc / tile)) anim = false;
  draw(); place(anim);
}
function relayout() { layout(); draw(); }
function resize() {
  W = window.innerWidth; H = window.innerHeight; stopFling();
  if (WIN) { cols = Math.max(12, Math.min(72, Math.floor((W - 104) / CW))); left = Math.round(Math.max(28, Math.min((W - cols * CW) / 2, W - 76 - cols * CW))); kbH = 0; }
  else { var m = W < 340 ? 18 : W < 700 ? 30 : 60; cols = Math.max(12, Math.min(72, Math.floor((W - 2 * m) / CW))); left = Math.round((W - cols * CW) / 2); sizeKeys(); }
  var bar = H - kbH - 60; car.style.top = bar + 'px'; car.hidden = !S.car; line = bar - 60; limit = H - kbH - (WIN ? 28 : 10);
  tile = Math.max(1, Math.round((W > 1100 ? 1100 : W) * 1656 / 1100)); paper.big = W <= 900;
  paper.style.backgroundSize = (W > 1100 ? 1100 : W) + 'px ' + tile + 'px'; paper.style.height = (paper.big ? H + tile : H) + 'px';
  if (paper.big) paper.style.backgroundPosition = '0 0'; else paper.style.transform = 'none';
  rowsEl.textContent = ''; pool = {}; relayout(); follow(false); render();
}

/* ---------- печать ---------- */
var ribX = 0, still = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
function strike() {
  if (!S.car) return; ribX = (ribX - 3) % 54; rib.style.backgroundPosition = ribX + 'px 0';
  if (!still && hit.animate) hit.animate([{ transform: 'translateY(0)' }, { transform: 'translateY(-33px)', offset: 0.4 }, { transform: 'translateY(0)' }], { duration: 110, easing: 'ease-out' });
}
function jolt() { if (S.car && !still && car.animate) car.animate([{ transform: 'translateX(0)' }, { transform: 'translateX(-3px)' }, { transform: 'translateX(2px)' }, { transform: 'translateX(0)' }], { duration: 130, delay: 360 }); }
function insert(str, quiet) {
  if (ask) { ask.name = (ask.name + str.replace(/\n/g, '')).slice(0, 40); play('key'); return render(); }
  var add = cells(str); if (!add.length) return;
  var before = rowOf(pos);
  doc.splice.apply(doc, [pos, 0].concat(add.slice(0, 50000))); pos += Math.min(add.length, 50000);
  layout(); var r = rowOf(pos), nl = r !== before, one = add.length === 1;
  if (!quiet) {
    if (one && str === '\n') play('ret'); else if (one && str === ' ') play('space'); else { play('key'); strike(); }
    if (one && str !== '\n' && pos - rows[r][0] === cols - 5) play('bell', 1);
  }
  guide.className = nl ? 'ret' : ''; if (nl) jolt();
  follow(nl); dirty();
}
function back(word) {
  if (ask) { ask.name = Array.from(ask.name).slice(0, -1).join(''); play('key'); return render(); }
  if (S.car) { // настоящая машинка не стирает, а забивает
    var i = pos - 1; while (i >= 0 && (doc[i].s || doc[i].c === ' ' || doc[i].c === '\n')) i--;
    if (i < 0) return; doc[i].s = 1; play('key'); strike(); draw(); dirty(); return;
  }
  if (!pos) return; var n = 1;
  if (word) { while (n < pos && /\s/.test(doc[pos - n].c)) n++; while (n < pos && !/\s/.test(doc[pos - n - 1].c)) n++; }
  doc.splice(pos - n, n); pos -= n; play('key', 0.5); layout(); follow(false); dirty();
}
function del() { if (S.car || pos >= doc.length) return; doc.splice(pos, 1); layout(); follow(false); dirty(); }
function go(p) { pos = Math.max(0, Math.min(doc.length, p)); guide.className = ''; follow(true); }
function vert(d) { var r = rowOf(pos), c = pos - rows[r][0], q = Math.max(0, Math.min(rows.length - 1, r + d)); if (q !== r) go(at(q, c)); }
function at(r, c) { var e = rows[r][1]; if (r < rows.length - 1 && e === rows[r + 1][0] && e > rows[r][0]) e--; return Math.min(e, rows[r][0] + Math.max(0, c)); }

/* ---------- лист: прокрутка и касания ---------- */
var drag = null, fling = 0;
function stopFling() { cancelAnimationFrame(fling); fling = 0; }
function scrollTo(v) { var q = range(), n = Math.max(q[0], Math.min(q[1], v)), moved = n !== sc; sc = n; draw(); place(false); return moved; }
sheet.addEventListener('pointerdown', function (e) {
  if (WIN) { e.preventDefault(); inp.focus(); } audio(); stopFling(); if (e.button) return;
  drag = { y: e.clientY, x: e.clientX, sc: sc, v: 0, t: e.timeStamp, ly: e.clientY, move: false, long: 0 };
  try { sheet.setPointerCapture(e.pointerId); } catch (x) {}
  if (e.pointerType !== 'mouse') drag.long = setTimeout(function () { if (drag && !drag.move) { drag = null; host.tick(); sheetMenu(); } }, 550);
});
sheet.addEventListener('pointermove', function (e) {
  if (!drag) return; var d = drag.y - e.clientY;
  if (!drag.move && Math.abs(d) > 8 && e.pointerType !== 'mouse') { drag.move = true; clearTimeout(drag.long); }
  if (!drag.move) return; var dt = Math.max(1, e.timeStamp - drag.t); drag.v = 0.7 * drag.v + 0.3 * (drag.ly - e.clientY) / dt; drag.ly = e.clientY; drag.t = e.timeStamp; scrollTo(drag.sc + d);
});
sheet.addEventListener('pointerup', function (e) {
  if (!drag) return; var g = drag; drag = null; clearTimeout(g.long);
  if (g.move) { var v = e.timeStamp - g.t > 60 ? 0 : g.v * 16; (function step() { v *= 0.95; if (Math.abs(v) > 0.3 && scrollTo(sc + v)) fling = requestAnimationFrame(step); })(); return; }
  var r = Math.floor((e.clientY - PAD + sc) / LH);
  go(r >= rows.length ? doc.length : r < 0 ? 0 : at(r, Math.round((e.clientX - left) / CW)));
});
sheet.addEventListener('pointercancel', function () { if (drag) clearTimeout(drag.long); drag = null; });
sheet.addEventListener('wheel', function (e) { scrollTo(sc + e.deltaY * (e.deltaMode ? 32 : 1)); }, { passive: true });
sheet.addEventListener('contextmenu', function (e) { e.preventDefault(); if (WIN) sheetMenu(); });
function sheetMenu() { ui = { menu: false, card: true }; render(); }

/* ---------- клавиатура Android ---------- */
var svg = function (p, s) { return '<svg aria-hidden="true" width="' + (s || 19) + '" height="' + (s || 19) + '" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">' + p + '</svg>'; };
var I = {
  menu: svg('<path d="M5 2.500h7l3.500 3.500v11.500H5zM7.500 9h5.500M7.500 12h5.500M7.500 15h3"/>'), car: svg('<path d="M2 12.500h16v3.500H2zM7 12.500V8h6v4.500M8.500 8V4M11.500 8V4"/>'),
  shift: svg('<path d="M10 3l6.500 7H13v6H7v-6H3.500z"/>'), back: svg('<path d="M17 10H4M8.500 5L3.500 10l5 5"/>'), ret: svg('<path d="M16.500 4v7H4M8 6.500L3.500 11 8 15.500"/>'),
  min: svg('<path d="M4 14h12"/>', 13), max: svg('<path d="M4.500 4.500h11v11h-11z"/>', 13), close: svg('<path d="M5 5l10 10M15 5L5 15"/>', 13),
  chev: svg('<path d="M7 4l6 6-6 6"/>', 15), ok: svg('<path d="M4 10.500l4 4 8-9"/>', 18)
};
var KEYS = { ru: ['йцукенгшщзхъ', 'фывапролджэ', 'ячсмитьбю'], en: ['qwertyuiop', 'asdfghjkl', 'zxcvbnm'], num: ['1234567890', '-—:;()«»"№', '!?…\'%+=/@'] };
var pageK = null, shift = 0, shiftT = 0;
function sizeKeys() { var h = Math.max(38, Math.min(58, Math.round(H * 0.062))); kb.rowH = h; kbH = h * 4 + 34; kb.style.height = kbH + 'px'; Array.prototype.forEach.call(kb.querySelectorAll('.k'), function (k) { k.style.height = h + 'px'; }); }
function k(act, cls, label, name) { return '<div class="k ' + cls + '" data-k="' + act + '" role="button" aria-label="' + (name || label) + '"><span><b>' + label + '</b></span></div>'; }
function buildKeys() {
  if (WIN) return; var K = KEYS[pageK || S.lang], up = shift > 0 && !pageK, gap = '<div class="k gap"></div>';
  var L = function (s) { return Array.from(s).map(function (c) { var d = up ? c.toUpperCase() : c; return '<div class="k" data-c="' + d.replace('"', '&quot;') + '" role="button"><span><b>' + d + '</b></span>' + (c === 'е' ? '<i class="alt">ё</i>' : '') + '</div>'; }).join(''); };
  var g2 = K[1].length < K[0].length ? gap : '';
  kb.innerHTML = '<div id="kbin"><div class="kr">' + L(K[0]) + '</div><div class="kr">' + g2 + L(K[1]) + g2 + '</div><div class="kr">' +
    k('shift', 'f13 w' + (shift ? ' on' : '') + (shift > 1 ? ' lock' : ''), I.shift, 'Заглавные') + L(K[2]) + k('back', 'f13 w', I.back, 'Стереть') + '</div><div class="kr">' +
    k('menu', '', I.menu, 'Меню') + k('car', S.car ? 'on' : '', I.car, 'Каретка') + k('num', '', '<small>' + (pageK ? 'абв' : '123') + '</small>', 'Цифры и знаки') + k('lang', '', '<small>' + (S.lang === 'ru' ? 'рус' : 'eng') + '</small>', 'Язык') +
    '<div class="k" data-c="," role="button"><span><b>,</b></span></div>' + k('space', 'sp', '', 'Пробел') + '<div class="k" data-c="." role="button"><span><b>.</b></span></div>' + k('enter', 'f13 w', I.ret, 'Новая строка') + '</div></div>';
  sizeKeys();
}
var touches = {};
kb.addEventListener('pointerdown', function (e) {
  e.preventDefault(); audio(); var el = e.target.closest('.k'); if (!el) return;
  if (kb.hasPointerCapture && el.releasePointerCapture) try { el.releasePointerCapture(e.pointerId); } catch (x) {}
  host.tick(); el.classList.remove('up'); el.classList.add('down'); var t = touches[e.pointerId] = { el: el, a: 0, b: 0 }, c = el.dataset.c, a = el.dataset.k;
  if (c) {
    insert(c); var p = pos;
    if (/[еЕ]/.test(c)) t.a = setTimeout(function () { var yo = c === 'е' ? 'ё' : 'Ё'; host.tick(); if (ask) { ask.name = ask.name.slice(0, -1) + yo; render(); } else if (pos === p && doc[p - 1]) { doc[p - 1].c = yo; draw(); dirty(); } }, 380);
    if (shift === 1) { shift = 0; soon(); }
  } else if (a === 'back') { back(); t.a = setTimeout(function () { t.b = setInterval(function () { back(); }, S.car ? 130 : 55); }, 420); }
  else if (a === 'space') insert(' ');
  else if (a === 'enter') { if (ask) act('make'); else insert('\n'); }
  else if (a === 'shift') { var n = e.timeStamp; shift = shift === 1 && n - shiftT < 350 ? 2 : shift ? 0 : 1; shiftT = n; play('space', 0.4); soon(); }
  else if (a === 'num') { pageK = pageK ? null : 'num'; play('space', 0.4); soon(); }
  else if (a === 'lang') { S.lang = S.lang === 'ru' ? 'en' : 'ru'; pageK = null; play('space', 0.4); later(); soon(); }
  else if (!ask) act(a);
});
function soon() { setTimeout(buildKeys, 45); }
function lift(e) { var t = touches[e.pointerId]; if (!t) return; delete touches[e.pointerId]; clearTimeout(t.a); clearInterval(t.b); t.el.classList.remove('down'); t.el.classList.add('up'); setTimeout(function () { t.el.classList.remove('up'); }, 55); }
window.addEventListener('pointerup', lift); window.addEventListener('pointercancel', lift);
kb.addEventListener('contextmenu', function (e) { e.preventDefault(); });

/* ---------- меню ---------- */
var ui = { menu: false }, ask = null;
var MON = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня', 'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря'];
function when(ts) {
  var d = new Date(ts), n = new Date(), day = function (x) { return new Date(x.getFullYear(), x.getMonth(), x.getDate()).getTime(); }, k = Math.round((day(n) - day(d)) / 864e5);
  var hm = d.getHours() + ':' + ('0' + d.getMinutes()).slice(-2);
  return k === 0 ? 'Сегодня, ' + hm : k === 1 ? 'Вчера, ' + hm : d.getDate() + ' ' + MON[d.getMonth()] + (d.getFullYear() === n.getFullYear() ? '' : ' ' + d.getFullYear());
}
function title(t) { var s = clean(t.t).split('\n').map(function (x) { return x.trim(); }).filter(Boolean)[0]; return s ? s.slice(0, 80) : 'Чистый лист'; }
function h(s) { return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;'); }
function btn(a, id, label, cls) { return '<button class="b ' + (cls || '') + '" data-a="' + a + '" data-id="' + (id || '') + '">' + label + '</button>'; }
function toggle(n, label) { var on = S[n]; return '<div class="row"><span class="t">' + label + '</span><span class="st' + (on ? ' on' : '') + '">' + (on ? 'вкл' : 'выкл') + '</span><button class="tog' + (on ? ' on' : '') + (ui.go === n ? ' go' : '') + '" role="switch" aria-checked="' + on + '" aria-label="' + label + '" data-a="' + n + '"><i></i></button></div>'; }
function textRow(t) {
  var m = '<span class="t"><div>' + h(title(t)) + '</div><small>' + when(t.ts) + '</small></span>';
  if (!ui.edit) return '<button class="row" data-a="open" data-id="' + t.id + '">' + m + (t.id === S.cur ? '<span class="red-ink">' + I.ok + '</span>' : '') + '</button>';
  return '<div class="row"><button class="minus" aria-label="Удалить" data-a="minus" data-id="' + t.id + '"></button>' + m + (ui.del === t.id ? btn('kill', t.id, 'Удалить', 'red') : btn('more', t.id, 'Ещё')) + '</div>';
}
function folderRow(f) {
  var n = S.texts.filter(function (t) { return t.f === f.id; }).length, m = '<img src="img/folder.png" alt=""><span class="t"><div>' + h(f.name) + '</div></span>';
  if (!ui.edit) return '<button class="row" data-a="folder" data-id="' + f.id + '">' + m + '<span class="n">' + n + '</span><span class="n">' + I.chev + '</span></button>';
  return '<div class="row"><button class="minus" aria-label="Удалить папку" data-a="minus" data-id="' + f.id + '"></button>' + m + (ui.del === f.id ? btn('killf', f.id, 'Удалить', 'red') : btn('ren', f.id, 'Имя')) + '</div>';
}
function render() {
  var out = '', old = layer.querySelector('.list'), top = old ? old.scrollTop : 0, was = layer.dataset.k;
  if (ui.menu) {
    var f = ui.folder && folder(ui.folder); if (!f) ui.folder = 0;
    var key = WIN ? document.querySelector('[data-w=menu]') : kb.querySelector('[data-k=menu]'), r = key.getBoundingClientRect(), tip = r.top - 5;
    var ph = Math.min(596, tip - 12 - (WIN ? 52 : 8)), pw = Math.min(342, W - 12), px = Math.max(6, Math.min(r.left + r.width / 2 - 30, W - pw - 6));
    var list = S.texts.filter(function (t) { return t.f === ui.folder && (t.t.trim() || t.id === S.cur); }).sort(function (a, b) { return b.ts - a.ts; });
    out += '<button class="shade" data-a="hide" aria-label="Закрыть меню"></button><div class="pop" role="dialog" aria-label="Меню" style="left:' + px + 'px;top:' + (tip - 12 - ph) + 'px;width:' + pw + 'px;height:' + ph + 'px;transform-origin:' + (r.left + r.width / 2 - px) + 'px 100%"><div class="arrow" style="left:' + (r.left + r.width / 2 - px) + 'px"></div><div class="box"><div class="in">' +
      '<div class="head"><span class="side">' + (f ? btn('root', 0, '‹ Меню') : btn('edit', 0, ui.edit ? 'Готово' : 'Править')) + '</span><h1>' + (f ? h(f.name) : 'Меню') + '</h1><span class="side r2">' + (f && !ui.edit ? btn('edit', 0, 'Править') : btn('fresh', 0, 'Новый')) + '</span></div>' +
      '<div class="list"><h2>Тексты</h2><div class="card">' + (list.map(textRow).join('') || '<div class="row none">Здесь пока нет текстов</div>') + (f ? '<button class="row mid red-ink" data-a="fresh">Новый текст в этой папке</button>' : '') + '</div>';
    if (!f) out += '<h2>Папки</h2><div class="card">' + S.folders.map(folderRow).join('') + '<button class="row mid red-ink" data-a="newf">Новая папка</button></div><h2>Настройки</h2><div class="card">' + toggle('car', 'Каретка') + toggle('snd', 'Звук') + '</div>';
    out += '</div><div class="foot"><img src="img/icon.jpg" alt=""><span>' + NAME + ' ' + VERSION + '</span></div>';
    if (ui.more) {
      var mt = byId(ui.more); out += '<div class="sheet"><div><p>' + h(title(mt)) + '</p>';
      if (ui.move) { if (mt.f) out += btn('to', 0, 'Без папки', 'big'); S.folders.forEach(function (x) { if (x.id !== mt.f) out += btn('to', x.id, h(x.name), 'big'); }); out += btn('newf', ui.more, 'Новая папка', 'big'); }
      else out += btn('move', 0, 'Переложить в папку', 'big') + btn('copy', ui.more, 'Скопировать текст', 'big') + btn('out', ui.more, WIN ? 'Сохранить в файл' : 'Поделиться', 'big');
      out += btn('less', 0, 'Отмена', 'big red') + '</div></div>';
    }
    out += '</div></div></div>';
  }
  if (ui.card) out += '<button class="shade dark" data-a="hide" aria-label="Закрыть"></button><div class="dlg card" style="top:' + Math.max(20, (H - kbH) / 2 - 130) + 'px"><h3>Этот лист</h3><div class="col">' + btn('copy', S.cur, 'Скопировать текст', 'big') + btn('paste', 0, 'Вставить', 'big') + btn('hide', 0, 'Отмена', 'big red') + '</div></div>';
  if (ask) out += '<div class="shade dark"></div><div class="dlg card" role="dialog" aria-label="Папка" style="top:' + Math.max(12, Math.min(150, (H - kbH - 200) / 2)) + 'px"><h3>' + (ask.id ? 'Имя папки' : 'Новая папка') + '</h3>' + (WIN ? '<input class="name" id="fname" maxlength="40" aria-label="Название папки" value="' + h(ask.name) + '">' : '<div class="name">' + h(ask.name) + '</div>') + '<div class="two">' + btn('noask', 0, 'Отмена', 'big') + btn('make', 0, ask.id ? 'Сохранить' : 'Создать', 'big red') + '</div></div>';
  var keyNow = (ui.menu ? 'm' : '') + (ui.card ? 'c' : '') + (ask ? 'a' : ''); layer.innerHTML = out; layer.dataset.k = keyNow; ui.go = '';
  if (was === keyNow || (was && keyNow.indexOf(was) === 0)) Array.prototype.forEach.call(layer.querySelectorAll('.pop' + (was === keyNow ? ',.dlg' : '')), function (x) { x.style.animation = 'none'; });
  var l = layer.querySelector('.list'); if (l) l.scrollTop = ui.top ? 0 : top; ui.top = 0;
  kb.style.zIndex = ask ? 4 : 2; document.body.dataset.ui = keyNow;
  if (WIN) { var n = $('fname'); if (n) { n.focus(); n.setSelectionRange(99, 99); } else inp.focus(); }
}
function setCar(v) { S.car = v; car.hidden = !v; guide.className = ''; if (v) play('ret', 0.5); follow(false); if (WIN) document.querySelector('[data-w=car]').classList.toggle('on', v); buildKeys(); later(); }
function act(a, id) {
  id = +id || 0;
  switch (a) {
    case 'menu': flush(); ui = ui.menu ? {} : { menu: true, top: 1 }; break;
    case 'hide': ui = {}; break;
    case 'root': ui = { menu: true, top: 1 }; break;
    case 'folder': ui = { menu: true, folder: id, top: 1 }; break;
    case 'edit': ui.edit = !ui.edit; ui.del = 0; break;
    case 'open': ui = {}; open(id); break;
    case 'fresh': var fo = ui.folder || 0; ui = {}; flush(); open(newText(fo).id); play('ret'); break;
    case 'minus': ui.del = ui.del === id ? 0 : id; break;
    case 'kill': S.texts = S.texts.filter(function (t) { return t.id !== id; }); ui.del = 0; if (id === S.cur) { var nx = S.texts.slice().sort(function (x, y) { return y.ts - x.ts; })[0] || newText(0); S.cur = nx.id; doc = cells(nx.t); pos = doc.length; rowsEl.textContent = ''; pool = {}; layout(); follow(false); } flush(); break;
    case 'killf': S.texts.forEach(function (t) { if (t.f === id) t.f = 0; }); S.folders = S.folders.filter(function (f) { return f.id !== id; }); ui.del = 0; flush(); break;
    case 'more': ui.more = id; ui.move = false; break;
    case 'less': ui.more = 0; break;
    case 'move': ui.move = true; break;
    case 'to': byId(ui.more).f = id; ui.more = 0; flush(); break;
    case 'copy': flush(); host.copy(clean(byId(id).t)); ui.more = 0; ui.card = false; break;
    case 'out': flush(); host.out(title(byId(id)), clean(byId(id).t)); ui.more = 0; break;
    case 'paste': ui = {}; host.paste(); break;
    case 'newf': ask = { id: 0, name: '', move: ui.more || 0 }; ui.more = 0; break;
    case 'ren': ask = { id: id, name: folder(id).name }; break;
    case 'noask': ask = null; break;
    case 'make': var nm = ask.name.trim(); if (!nm) return; if (ask.id) folder(ask.id).name = nm; else { var nf = { id: S.next++, name: nm }; S.folders.push(nf); if (ask.move) byId(ask.move).f = nf.id; } ask = null; flush(); break;
    case 'car': ui.go = 'car'; setCar(!S.car); break;
    case 'snd': ui.go = 'snd'; S.snd = !S.snd; if (S.snd) play('key'); later(); break;
  }
  render();
}
var pressed = false; // касание должно начаться в самом меню, иначе это «хвост» нажатия, которое меню открыло
window.addEventListener('pointerdown', function (e) { pressed = layer.contains(e.target); }, true);
layer.addEventListener('click', function (e) { if (!pressed) return; var b = e.target.closest('[data-a]'); if (!b) return; audio(); if (/^(b|tog)/.test(b.className)) play('space', 0.4); act(b.dataset.a, b.dataset.id); });
layer.addEventListener('input', function (e) { if (e.target.id === 'fname' && ask) ask.name = e.target.value; });
/* кнопка «Назад» на телефоне: true — обработали сами */
window.goBack = function () { if (ask) act('noask'); else if (ui.more) act('less'); else if (ui.folder) act('root'); else if (ui.menu || ui.card) act('hide'); else return false; return true; };
window.flushNow = flush;

/* ---------- клавиатура компьютера ---------- */
function onKey(e) {
  audio(); var c = e.ctrlKey || e.metaKey, kk = e.key;
  if (e.target.id === 'fname') { if (kk === 'Enter') { e.preventDefault(); act('make'); } if (kk === 'Escape') act('noask'); return; }
  if (kk === 'Escape') { window.goBack(); return; }
  if (ask && WIN) return;
  if (c && !e.altKey) {
    if (e.code === 'KeyC') { e.preventDefault(); host.copy(clean(raw(doc))); }
    else if (e.code === 'KeyN') { e.preventDefault(); act('fresh'); }
    else if (e.code === 'KeyS') { e.preventDefault(); act('out', S.cur); }
    else if (kk === 'Home') go(0); else if (kk === 'End') go(doc.length); else if (kk === 'Backspace') { e.preventDefault(); back(true); }
    return;
  }
  var r = rowOf(pos), m = { Backspace: function () { back(); }, Delete: del, Enter: function () { insert('\n'); }, Tab: function () { insert('    '); }, ArrowLeft: function () { go(pos - 1); }, ArrowRight: function () { go(pos + 1); }, ArrowUp: function () { vert(-1); }, ArrowDown: function () { vert(1); },
    Home: function () { go(rows[r][0]); }, End: function () { go(at(r, 1e6)); }, PageUp: function () { vert(-12); }, PageDown: function () { vert(12); } }[kk];
  if (m) { e.preventDefault(); if (ui.menu || ui.card) act('hide'); m(); }
  else if (!WIN && kk.length === 1 && !e.altKey) { e.preventDefault(); insert(kk); }
}
document.addEventListener('keydown', onKey);
if (WIN) {
  inp.hidden = false; $('winkeys').hidden = false; document.body.classList.add('win');
  Array.prototype.forEach.call(document.querySelectorAll('[data-w]'), function (b) { b.innerHTML = '<span><b>' + I[b.dataset.w] + '</b></span>'; b.classList.add('w'); });
  $('winkeys').addEventListener('pointerdown', function (e) {
    var b = e.target.closest('[data-w]'); e.preventDefault(); audio();
    if (b) { b.classList.add('down'); var un = function () { b.classList.remove('down'); window.removeEventListener('pointerup', un); }; window.addEventListener('pointerup', un); }
    else if (!e.button) post({ a: e.target.id === 'topedge' ? 'top' : 'drag' });
  });
  $('winkeys').addEventListener('click', function (e) { var b = e.target.closest('[data-w]'); if (!b) return; var w = b.dataset.w; play('key'); if (w === 'car' || w === 'menu') act(w); else { flush(); post({ a: w }); } });
  $('grab').addEventListener('dblclick', function () { post({ a: 'max' }); });
  $('winkeys').addEventListener('wheel', function (e) { scrollTo(sc + e.deltaY); }, { passive: true });
  inp.addEventListener('beforeinput', function (e) {
    if (e.isComposing || e.inputType === 'insertCompositionText') return; e.preventDefault();
    var d = e.data || (e.dataTransfer && e.dataTransfer.getData('text/plain')); if (!d) return; if (ui.menu || ui.card) act('hide'); insert(d);
  });
  inp.addEventListener('compositionend', function (e) { inp.value = ''; if (e.data) insert(e.data); });
  window.addEventListener('focus', function () { if (!ask) inp.focus(); });
  window.fromHost = function (o) { if (o.a === 'paste') insert(o.t || ''); if (o.a === 'max') { document.body.classList.toggle('max', !!o.v); } };
  if (wv) wv.addEventListener('message', function (e) { window.fromHost(typeof e.data === 'string' ? JSON.parse(e.data) : e.data); });
} else kb.hidden = false;
window.addEventListener('pagehide', flush); document.addEventListener('visibilitychange', function () { if (document.hidden) flush(); });
window.addEventListener('resize', resize);
window.__app = { insert: insert, back: back, act: act, state: S, doc: function () { return raw(doc); }, rows: function () { return rows.length; }, pos: function () { return pos; }, go: go };
if (WIN) document.querySelector('[data-w=car]').classList.toggle('on', S.car);
buildKeys(); resize();
/* картинки меню и нажатых клавиш держим наготове, чтобы они не мигали при первом показе */
window.__pre = 'wood.jpg frame.jpg leather.jpg toggle.png wide.png red.png folder.png icon.jpg key_down.png key_mid.png space_down.png bar.jpg guide.png ribbon.jpg'.split(' ').map(function (n) { var i = new Image(); i.src = 'img/' + n; if (i.decode) i.decode().catch(function () {}); return i; });
if (document.fonts && document.fonts.load) document.fonts.load('20px Mashinka').then(function () { document.body.classList.add('ready'); });
})();
