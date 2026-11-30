/* Анубис 1.1.0 — пиксельный кликер-градострой */
(function () {
'use strict';
var VERSION = '1.1.0', CODE = 10100, KEY = 'anubis.save', MAX_LVL = 100, OFFLINE_CAP = 3600;
var D = window.DATA, MAP = window.AFRICA;
var BUILD = D.BUILD, UNITS = D.UNITS, RAIDS = D.RAIDS, GODS = D.GODS, PYRS = D.PYRS, PHASES = D.PHASES;
var RES = { grain: 'Зерно', stone: 'Камень', gold: 'Золото', faith: 'Вера', pop: 'Люди' };
var CUR = ['grain', 'stone', 'gold', 'faith'];
var WORK = { grain: { name: 'Жатва', skill: 'Жнец', tap: 1 }, stone: { name: 'Тесать', skill: 'Каменотёс', tap: 0.6 }, gold: { name: 'Мыть золото', skill: 'Старатель', tap: 0.2 } };
var LAND = {}, BYID = {};
MAP.t.forEach(function (t) { LAND[t.id] = t; });
[BUILD, UNITS, RAIDS, GODS, PYRS].forEach(function (list) { BYID[list === BUILD ? 'b' : list === UNITS ? 'u' : list === RAIDS ? 'r' : list === GODS ? 'g' : 'p'] = list.reduce(function (o, x) { o[x.id] = x; return o; }, {}); });

/* ---------- состояние ---------- */
function fresh() {
  var lands = {}; lands[MAP.home] = 1;
  return { v: 2, res: { grain: 0, stone: 0, gold: 0, faith: 0 }, pop: 0, b: {}, u: {}, g: {}, xp: { grain: 0, stone: 0, gold: 0 },
    work: 'grain', pyrs: {}, job: null, lands: lands, dynasty: 1, raid: null, taps: 0, acts: 0, epoch: 0,
    log: ['Анубис привёл вас на берег Нила. Нажимайте на картинку, чтобы собрать первый урожай.'], t: Date.now() };
}
function isObj(x) { return !!x && typeof x === 'object'; }
/* приводит любое сохранение (в том числе 1.0.0 и из облака) к нынешнему виду */
function migrate(raw) {
  if (!isObj(raw) || !isObj(raw.res)) return null;
  var f = fresh(), old = !raw.v || raw.v < 2;
  for (var k in f) if (raw[k] === undefined) raw[k] = f[k];
  if (old) {
    if (raw.pyr) raw.pyrs = { djoser: Math.min(13, raw.pyr) };
    raw.acts = raw.taps || 0; delete raw.pyr; raw.v = 2;
    raw.raid = null; /* отряд, ушедший в старой версии, вернулся домой */
  }
  raw.lands[MAP.home] = 1;
  CUR.forEach(function (r) { if (!isFinite(raw.res[r])) raw.res[r] = 0; });
  return raw;
}
var S = fresh();
function load() {
  try { var m = migrate(JSON.parse(localStorage.getItem(KEY))); if (m) S = m; } catch (e) {}
}
var wiping = false;
function save() { if (wiping) return; S.t = Date.now(); try { localStorage.setItem(KEY, JSON.stringify(S)); } catch (e) {} }

/* ---------- формулы ---------- */
function n(o, id) { return o[id] || 0; }
/* вехи 25 / 50 / 100: каждая удваивает пользу */
function mile(l) { return l >= 100 ? 8 : l >= 50 ? 4 : l >= 25 ? 2 : 1; }
function goal(l) { return l < 25 ? 25 : l < 50 ? 50 : 100; }
function eff(o, id) { var l = n(o, id); return l * mile(l); }
function god(id) { return eff(S.g, id); }
function tierTotal(p) { return p.tiers.reduce(function (a, b) { return a + b; }, 0); }
function built(id) { return n(S.pyrs, id); }
function complete(id) { return built(id) >= tierTotal(BYID.p[id]); }
function pyrBonus(key) {
  return PYRS.reduce(function (a, p) { return a + (p.bonus[key] || 0) * built(p.id) + (complete(p.id) ? p.done[key] || 0 : 0); }, 0);
}
function allTiers() { return PYRS.reduce(function (a, p) { return a + built(p.id); }, 0); }
function landCount() { return Object.keys(S.lands).length - 1; }
function skillLvl(r) { return Math.floor(Math.pow(S.xp[r] / 25, 1 / 1.6)); }
function skillXp(l) { return Math.ceil(25 * Math.pow(l, 1.6)); }
function globalMult() { return (1 + pyrBonus('all') + 0.01 * landCount()) * (1 + 0.5 * (S.dynasty - 1)) * (1 + 0.1 * god('amun')); }
function tribute(t) {
  var r = ['grain', 'stone', 'gold'][+t.id.slice(1) % 3], base = { grain: 0.8, stone: 0.5, gold: 0.25 }[r];
  return { r: r, v: base * t.dist * t.dist };
}
function rate(r) {
  var v = 0;
  BUILD.forEach(function (b) { if (b.out && b.out[r]) v += b.out[r] * eff(S.b, b.id); });
  v *= 1 + 0.1 * god('ra');
  var tr = 0;
  Object.keys(S.lands).forEach(function (id) { if (id !== MAP.home && LAND[id]) { var x = tribute(LAND[id]); if (x.r === r) tr += x.v; } });
  v += tr * (1 + 0.15 * god('sobek'));
  v *= globalMult() * (1 + 0.001 * S.pop) * (1 + pyrBonus(r));
  if (S.xp[r] !== undefined) v *= 1 + 0.1 * skillLvl(r);
  if (r === 'grain') v *= (1 + 0.05 * eff(S.b, 'granary')) * (1 + 0.2 * god('hapi'));
  if (r === 'stone') v *= 1 + 0.2 * god('khnum');
  if (r === 'gold') v = v * (1 + 0.2 * god('hathor')) + 0.01 * S.pop * globalMult();
  if (r === 'faith') v *= 1 + 0.2 * god('isis');
  return v;
}
function tapValue(r) {
  return (WORK[r].tap * (1 + 0.1 * skillLvl(r)) * globalMult() + 0.1 * rate(r)) * (1 + 0.5 * god('anubis')) * (1 + pyrBonus('tap'));
}
function popCap() { return 4 * eff(S.b, 'house'); }
function army() { return UNITS.reduce(function (a, u) { return a + n(S.u, u.id); }, 0); }
function power() {
  var p = UNITS.reduce(function (a, u) { return a + u.power * eff(S.u, u.id); }, 0);
  return Math.floor(p * (1 + 0.03 * eff(S.b, 'barracks')) * (1 + 0.2 * god('horus')) * (1 + 0.15 * god('montu')) * (1 + pyrBonus('army')));
}
function scale(cost, k) { var o = {}; for (var r in cost) o[r] = Math.ceil(cost[r] * k); return o; }
function buildCost(b) { return scale(b.cost, Math.pow(1.19, n(S.b, b.id)) * Math.max(0.5, Math.pow(0.98, n(S.g, 'ptah')))); }
function unitCost(u) { return scale(u.cost, Math.pow(1.13, n(S.u, u.id))); }
function godCost(g) { return { faith: Math.ceil(g.base * Math.pow(1.22, n(S.g, g.id))) }; }
function can(c) { for (var r in c) if (S.res[r] < c[r]) return false; return true; }
function pay(c) { for (var r in c) S.res[r] -= c[r]; }
function weaker(u) { return UNITS.filter(function (x) { return x.power < u.power && n(S.u, x.id) > 0; })[0]; }
function full() { return army() >= Math.floor(S.pop); }
function unitLock(u) {
  if (n(S.b, 'barracks') < u.need) return 'Нужны казармы ур. ' + u.need;
  if (u.id === 'elephant' && landCount() < 6) return 'Сначала захватите 6 земель';
  return '';
}
function godLock(g) {
  var q = g.need; if (!q || n(S.g, g.id)) return '';
  if (q.pyr && allTiers() < q.pyr) return 'Нужно ярусов пирамид: ' + q.pyr;
  if (q.lands && landCount() < q.lands) return 'Нужно захватить земель: ' + q.lands;
  if (q.p && !complete(q.p)) return 'Нужно достроить: ' + BYID.p[q.p].name;
  return '';
}
/* пирамиды */
function phaseOf(p, t) { for (var i = 0; i < p.tiers.length; i++) { if (t < p.tiers[i]) return { i: i, k: t }; t -= p.tiers[i]; } return null; }
function tierCost(p) {
  var idx = PYRS.indexOf(p), t = built(p.id), ph = phaseOf(p, t); if (!ph) return null;
  var base = 300 * Math.pow(14, idx) * Math.pow(1.3, t) * Math.max(0.5, Math.pow(0.985, n(S.g, 'maat')));
  return scale(PHASES[ph.i].mix, base);
}
function tierTime(p) { var ph = phaseOf(p, built(p.id)); return 20 * Math.pow(PYRS.indexOf(p) + 1, 3) * (ph.i + 1); }
/* что мешает класть следующий ярус */
function tierLocks(p) {
  var idx = PYRS.indexOf(p), ph = phaseOf(p, built(p.id)), out = [];
  if (!ph) return out;
  if (idx && !complete(PYRS[idx - 1].id)) return ['Сначала достройте: ' + PYRS[idx - 1].name];
  var bid = PHASES[ph.i].req, need = [Math.max(1, p.req[0] || 1), Math.max(1, p.req[1] || 1), Math.max(1, p.req[2] || 1), Math.max(1, p.req[2] || 2)][ph.i];
  if (n(S.b, bid) < need) out.push(BYID.b[bid].name + ' ур. ' + need);
  var workers = 4 * (idx + 1) * (ph.i + 1);
  if (S.pop < workers) out.push('жителей ' + workers);
  if (ph.i >= 2 && landCount() < p.lands) out.push('земель ' + p.lands);
  return out;
}
/* войско */
function landPower(t) { return Math.round(8 * Math.pow(1.17, landCount()) * Math.pow(1.6, t.dist - 1)); }
function landTime(t) { return 30 + 15 * t.dist + 6 * landCount(); }
function attackable(t) { return !S.lands[t.id] && t.nb.some(function (id) { return S.lands[id]; }); }
function chance(need) { return Math.min(95, Math.round(70 * power() / need)); }
function marchTime(s) { return Math.round(s * Math.max(0.4, Math.pow(0.98, n(S.g, 'sekhmet')))); }
function lootMult() { return globalMult() * (1 + 0.2 * god('set')); }

/* ---------- звук ---------- */
var AUDIO = { sfx: true, music: true }, started = false, track = null, trackNo = 1, pool = {};
try { var a0 = JSON.parse(localStorage.getItem('anubis.audio')); if (a0) AUDIO = a0; } catch (e) {}
function play(name) {
  if (!AUDIO.sfx || !started) return;
  try {
    var list = pool[name] || (pool[name] = []);
    var a = list.filter(function (x) { return x.paused || x.ended; })[0];
    if (!a) { if (list.length >= 4) return; a = new Audio('audio/' + name + '.ogg'); a.volume = name === 'tap' ? 0.35 : 0.55; list.push(a); }
    a.currentTime = 0; var p = a.play(); if (p) p.catch(function () {});
  } catch (e) {}
}
function music() {
  if (!AUDIO.music || !started || document.hidden) { if (track) track.pause(); return; }
  if (!track) {
    track = new Audio('audio/music' + trackNo + '.ogg'); track.volume = 0.25;
    track.addEventListener('ended', function () { trackNo = 3 - trackNo; track.src = 'audio/music' + trackNo + '.ogg'; music(); });
  }
  if (track.paused) { var p = track.play(); if (p) p.catch(function () {}); }
}
function unlockAudio() { if (!started) { started = true; } music(); }

/* ---------- действия ---------- */
function say(text) { S.log.unshift(text); S.log.length = Math.min(S.log.length, 40); }
function tap() {
  var r = S.work, v = tapValue(r), before = skillLvl(r);
  S.res[r] += v; S.xp[r] += 1 + 0.25 * god('thoth'); S.taps++; S.acts++;
  if (skillLvl(r) > before) { say(WORK[r].skill + ' достиг уровня ' + skillLvl(r) + '.'); play('level'); }
  return v;
}
function tick(dt, k) {
  CUR.forEach(function (r) { S.res[r] += rate(r) * dt * (k || 1); });
  var cap = popCap();
  if (S.pop < cap) S.pop = Math.min(cap, S.pop + dt * 0.2 * (1 + 0.5 * god('bastet')) * (1 + cap / 200));
  if (S.job && Date.now() >= S.job.end) finishJob();
  if (S.raid && Date.now() >= S.raid.end) finishRaid();
}
function finishJob() {
  var p = BYID.p[S.job.id]; S.job = null;
  if (!p || complete(p.id)) return;
  S.pyrs[p.id] = built(p.id) + 1;
  say(p.name + ': готов ярус ' + built(p.id) + ' из ' + tierTotal(p) + '.'); play('level');
  if (complete(p.id)) { say(p.name + ' достроена!'); modal(p.name + ' достроена', 'Награда навсегда в этой династии: ' + p.doneText + '.', [['Славно', null]]); }
}
function lose(share) {
  var lost = 0;
  UNITS.forEach(function (u) { var l = Math.floor(n(S.u, u.id) * share); S.u[u.id] = n(S.u, u.id) - l; lost += l; });
  return lost;
}
function finishRaid() {
  var job = S.raid; S.raid = null;
  var land = job.type === 'land' ? LAND[job.id] : null, raid = land ? null : BYID.r[job.id];
  if (!land && !raid) return;
  var name = land ? land.n : raid.name;
  if (Math.random() * 100 < job.chance) {
    var got = [], loot = land ? { gold: 40 * land.dist * land.dist, grain: 120 * land.dist * land.dist, faith: 10 * land.dist } : raid.loot;
    for (var r in loot) { var v = Math.round(loot[r] * lootMult()); S.res[r] += v; got.push(RES[r].toLowerCase() + ' ' + fmt(v)); }
    if (land) {
      S.lands[land.id] = 1; say(land.n + ' теперь ваша. Добыча: ' + got.join(', ') + '.');
      if (landCount() === MAP.t.length - 1) modal('Вся Африка ваша', 'От Нила до Южного мыса все земли платят вам дань.', [['Я — фараон', null]]);
    } else say('Победа: ' + name + '. Добыча: ' + got.join(', ') + '.');
    play('win');
  } else {
    say('Поражение: ' + name + '. Потеряно воинов: ' + lose(0.25) + '.'); play('error');
  }
}
/* доход без игрока: не больше часа */
function catchUp() {
  var away = (Date.now() - S.t) / 1000;
  if (!(away > 60)) return;
  var dt = Math.min(away, OFFLINE_CAP), k = 1 + 0.1 * god('osiris'), before = {};
  CUR.forEach(function (r) { before[r] = S.res[r]; });
  for (var i = 0; i < 100; i++) tick(dt / 100, k);
  var got = [];
  CUR.forEach(function (r) { var d = S.res[r] - before[r]; if (d >= 1) got.push('<span class="got"><img src="img/' + r + '.png" alt=""> ' + RES[r] + ': +' + fmt(d) + '</span>'); });
  S.t = Date.now();
  if (got.length) modal('Пока вас не было', 'Прошло: ' + span(away) + '. Засчитано: ' + span(dt) + (away > OFFLINE_CAP ? ' (больше часа город не копит)' : '') + '.<br>' + got.join(''), [['Забрать', function () { play('buy'); }]], 'away');
}
function span(s) { var m = Math.floor(s / 60); return m >= 60 ? (m >= 1440 ? Math.floor(m / 1440) + ' дн' : Math.floor(m / 60) + ' ч ' + m % 60 + ' мин') : m + ' мин'; }

/* ---------- сцена ---------- */
var cv, cx, frame = 0, shake = 0, IMG = {}, PAT = {};
var SPRITES = ['sand1', 'sand2', 'sand5', 'water1', 'water2', 'brick', 'brick2', 'palm', 'palm2', 'column', 'anubis', 'worker', 'woman', 'spear', 'bow', 'chariot', 'elephant', 'sphinx', 'coins', 'farm', 'stone', 'granary', 'barracks', 'altar', 'jackal'];
function loadSprites() { SPRITES.forEach(function (id) { var i = new Image(); i.src = 'img/' + id + '.png'; IMG[id] = i; }); }
function pic(id, x, y, s) { var i = IMG[id]; if (i && i.complete && i.naturalWidth) cx.drawImage(i, Math.round(x), Math.round(y), s || 32, s || 32); }
function R(x, y, w, h, c) { cx.fillStyle = c; cx.fillRect(Math.round(x), Math.round(y), w, h); }
function pat(id) { var i = IMG[id]; if (!PAT[id] && i.complete && i.naturalWidth) PAT[id] = cx.createPattern(i, 'repeat'); return PAT[id] || '#d9b36a'; }
function pyramid(mx, base, h, part, i) {
  var y, w, done = Math.round(h * part), fill = pat('brick');
  for (y = 0; y < h; y += 4) { w = h - y; R(mx - w, base - y, 2, 2, '#8a642f'); R(mx + w - 2, base - y, 2, 2, '#8a642f'); }
  if (!done) return;
  cx.save(); cx.beginPath(); cx.moveTo(mx - h, base); cx.lineTo(mx - h + done, base - done); cx.lineTo(mx + h - done, base - done); cx.lineTo(mx + h, base); cx.closePath(); cx.clip();
  cx.fillStyle = fill; cx.fillRect(mx - h, base - h, h * 2, h);
  if (i === 2) { cx.fillStyle = '#b0402855'; cx.fillRect(mx - h, base - h, h * 2, h); }
  cx.fillStyle = '#00000038'; cx.fillRect(mx, base - h, h, h);
  for (y = 5; y < done; y += 5) R(mx - h, base - y, h * 2, 1, '#00000030');
  cx.restore();
  if (part >= 1) { cx.fillStyle = '#ffd04a'; cx.beginPath(); cx.moveTo(mx - 7, base - h + 7); cx.lineTo(mx, base - h); cx.lineTo(mx + 7, base - h + 7); cx.fill(); }
}
var SPOTS = [[44, 98, 40], [108, 94, 30], [250, 94, 36], [180, 100, 62], [300, 100, 40], [340, 96, 24]];
function draw() {
  if (!cx) return;
  frame++;
  var W = 360, H = 224, i, x, y, c;
  var day = (Math.sin(frame / 600) + 1) / 2;
  var g = cx.createLinearGradient(0, 0, 0, 100);
  g.addColorStop(0, day > 0.2 ? '#4f9fd6' : '#232c58'); g.addColorStop(1, day > 0.2 ? '#f4dca0' : '#c9704f');
  cx.fillStyle = g; cx.fillRect(0, 0, W, 100);
  R(304, 14, 20, 24, '#ffe08a'); R(300, 18, 28, 16, '#ffe08a');
  R((frame / 4) % 440 - 60, 22, 34, 5, '#ffffff77'); R((frame / 4) % 440 - 52, 18, 18, 4, '#ffffff77');
  [0, 1, 2, 5, 4, 3].forEach(function (k) { var p = PYRS[k], s = SPOTS[k]; if (built(p.id) || !k || complete(PYRS[k - 1].id)) pyramid(s[0], s[1], s[2], built(p.id) / tierTotal(p), k); });
  var sand = ['sand1', 'sand2', 'sand1', 'sand5'];
  for (y = 100; y < H; y += 32) for (x = 0; x < W; x += 32) pic(sand[(x / 32 * 3 + y) % 4 | 0], x, y);
  if (complete('khefren')) pic('sphinx', 270, 82, 48);
  /* храм */
  c = Math.min(n(S.b, 'temple'), 4);
  if (c) { for (i = 0; i <= c; i++) pic('column', 244 + i * 16, 108); R(250, 106, c * 16 + 20, 5, '#c28b2c'); R(250, 111, c * 16 + 20, 2, '#2455a4'); if (n(S.b, 'temple') > 9) pic('altar', 252 + c * 6, 112, 24); }
  /* дома */
  c = Math.min(Math.ceil(n(S.b, 'house') / 2), 8);
  for (i = 0; i < c; i++) { x = 8 + (i % 4) * 28 + (i > 3 ? 12 : 0); y = 106 + (i > 3 ? 24 : 0); cx.fillStyle = pat('brick2'); cx.fillRect(x, y, 22, 18); R(x - 2, y - 3, 26, 4, '#7a4a24'); R(x + 8, y + 8, 7, 10, '#3a2210'); R(x + 3, y + 4, 4, 4, '#2455a4'); }
  c = Math.min(Math.ceil(n(S.b, 'granary') / 4), 3);
  for (i = 0; i < c; i++) { x = 128 + i * 20; R(x, 118, 18, 20, '#c9904c'); R(x + 3, 112, 12, 6, '#c9904c'); R(x + 6, 128, 6, 10, '#3a2210'); }
  c = Math.min(Math.ceil(n(S.b, 'market') / 5), 3);
  for (i = 0; i < c; i++) { x = 200 + i * 34; for (var k = 0; k < 6; k++) R(x + k * 5, 136, 5, 7, k % 2 ? '#f6efd9' : '#a63a28'); R(x, 143, 2, 14, '#4d2d14'); R(x + 28, 143, 2, 14, '#4d2d14'); pic('coins', x + 4, 138, 22); R(x, 154, 30, 5, '#7a4a24'); }
  if (n(S.b, 'barracks')) { cx.fillStyle = pat('brick2'); cx.fillRect(300, 138, 56, 22); for (i = 0; i < 6; i++) cx.fillRect(300 + i * 10, 132, 6, 7); R(322, 146, 12, 14, '#3a2210'); pic('barracks', 346, 150, 24); }
  c = Math.min(Math.ceil(n(S.b, 'quarry') / 4), 5);
  for (i = 0; i < c; i++) pic('stone', 300 + (i % 3) * 18, 170 - (i > 2 ? 10 : 0), 24);
  c = Math.min(n(S.b, 'farm'), 14);
  for (i = 0; i < c; i++) { x = 6 + (i % 7) * 18; y = 168 + (i > 6 ? 14 : 0); R(x, y + 10, 16, 4, '#6b3f1c'); for (var j = 0; j < 4; j++) { var sway = (frame / 12 + i + j) % 2 < 1 ? 0 : 1; R(x + 2 + j * 4 + sway, y + 1, 2, 4, '#ffe08a'); R(x + 2 + j * 4, y + 5, 2, 5, '#3f7d35'); } }
  /* Нил */
  var off = (frame / 2) % 32;
  for (x = -32; x < W; x += 32) pic((frame >> 4) % 2 ? 'water1' : 'water2', x + off, 194);
  var bx = (frame / 3) % 440 - 50; R(bx, 208, 36, 5, '#7a4a24'); R(bx + 4, 213, 28, 3, '#4d2d14'); R(bx + 16, 186, 2, 22, '#4d2d14'); R(bx + 18, 188, 14, 14, '#f6efd9');
  pic('palm', 112, 168, 40); pic('palm2', 244, 166, 40); pic('palm', -8, 88, 36);
  /* жители и войско */
  var folk = Math.min(Math.floor(S.pop), 14);
  for (i = 0; i < folk; i++) {
    var sp = 300, t = (frame / (2 + i % 3) + i * 73) % (sp * 2), px = 20 + (t < sp ? t : sp * 2 - t);
    pic(i % 3 === 2 ? 'woman' : 'worker', px, 142 + (i % 3) * 8 + (((frame >> 3) + i) % 2), 24);
  }
  var guards = ['spear', 'bow', 'chariot'], gx = 292;
  guards.forEach(function (id) { for (var q = 0; q < Math.min(Math.ceil(n(S.u, id) / 8), 3); q++) { pic(id, gx, 158, 24); gx -= 14; } });
  if (n(S.u, 'elephant')) pic('elephant', 236, 156, 40);
  var sy = shake > 0 ? 2 : 0; if (shake > 0) shake--;
  R(150, 172, 60, 12, '#b9741f'); R(156, 166, 48, 6, '#f0d08a');
  pic('anubis', 148, 104 + sy, 64);
}

/* ---------- интерфейс ---------- */
var tab = 'city', picked = null;
function $(s) { return document.querySelector(s); }
function fmt(v) {
  var u = ['', 'к', 'М', 'Б', 'Т', 'Кв'], i = 0;
  while (v >= 1000 && i < u.length - 1) { v /= 1000; i++; }
  var d = i ? (v < 10 ? 2 : v < 100 ? 1 : 0) : (v < 10 && v % 1 ? 1 : 0);
  var m = Math.pow(10, d);
  return String(Math.floor(v * m + 1e-6) / m).replace('.', ',') + u[i];
}
function img(id) { return '<img src="img/' + id + '.png" alt="">'; }
function clock(s) { s = Math.ceil(Math.max(0, s)); return Math.floor(s / 60) + ':' + ('0' + s % 60).slice(-2); }
function costHtml(c) {
  var s = '<div class="cost">';
  for (var r in c) s += '<span class="' + (S.res[r] < c[r] ? 'no' : '') + '" title="' + RES[r] + '">' + img(r) + fmt(c[r]) + '</span>';
  return s + '</div>';
}
function bar(part, label) { return '<div class="bar"><i style="width:' + Math.max(0, Math.min(100, part * 100)).toFixed(1) + '%"></i>' + (label ? '<em>' + label + '</em>' : '') + '</div>'; }
/* полоска уровня до вехи 25, 50 и 100 */
function levelBar(l) {
  var g = goal(l), from = g === 25 ? 0 : g === 50 ? 25 : 50;
  return bar((l - from) / (g - from), l >= MAX_LVL ? 'ур. 100 · максимум (×8)' : 'ур. ' + l + ' / ' + g + ' → ×' + mile(g));
}
function card(icon, title, desc, cost, act, id, label, off) {
  return '<div class="card">' + img(icon) + '<div><h3>' + title + '</h3><p>' + desc + '</p>' + (cost ? costHtml(cost) : '') + '</div>' +
    (act ? '<button data-act="' + act + '" data-id="' + id + '"' + (off ? ' disabled' : '') + '>' + label + '</button>' : '<span></span>') + '</div>';
}
function marching() {
  if (!S.raid) return '';
  var name = S.raid.type === 'land' ? LAND[S.raid.id].n : BYID.r[S.raid.id].name, left = (S.raid.end - Date.now()) / 1000;
  return '<div class="march">Отряд идёт: ' + name + ' · ' + clock(left) + bar(1 - left / S.raid.dur) + '</div>';
}
var VIEWS = {
  city: function () {
    return BUILD.map(function (b) {
      var k = n(S.b, b.id), max = k >= MAX_LVL, c = max ? null : buildCost(b);
      return card(b.id, b.name, b.desc + levelBar(k), c, max ? null : 'build', b.id, k ? 'Улучшить' : 'Строить', !max && !can(c));
    }).join('') + '<p class="note">На 25, 50 и 100 уровне польза удваивается.</p>';
  },
  pyr: function () {
    var s = '';
    for (var i = 0; i < PYRS.length; i++) {
      var p = PYRS[i], t = built(p.id), total = tierTotal(p), ph = phaseOf(p, t);
      if (i && !complete(PYRS[i - 1].id) && !t) { s += '<div class="card locked">' + img('stone') + '<div><h3>' + p.name + '</h3><p>Откроется после: ' + PYRS[i - 1].name + '<br>' + p.text + '</p></div><span></span></div>'; continue; }
      var chips = '<div class="phases">' + p.tiers.map(function (size, k) {
        var before = p.tiers.slice(0, k).reduce(function (a, b) { return a + b; }, 0), done = Math.max(0, Math.min(size, t - before));
        return '<span class="' + (done === size ? 'ok' : ph && ph.i === k ? 'now' : '') + '">' + PHASES[k].name + ' ' + done + '/' + size + '</span>';
      }).join('') + '</div>';
      var body = '<h3>' + p.name + '</h3><p>' + p.text + '. За всю: ' + p.doneText + '.</p>' + bar(t / total, t + ' / ' + total) + chips, btn = '<span></span>';
      if (ph) {
        if (S.job && S.job.id === p.id) { var left = (S.job.end - Date.now()) / 1000; body += '<p>Рабочие кладут ярус: ' + clock(left) + '</p>' + bar(1 - left / S.job.dur); }
        else {
          var c = tierCost(p), lk = tierLocks(p);
          body += costHtml(c) + '<p>Стройка: ' + clock(tierTime(p)) + (lk.length ? '<br><span class="no">Нужно: ' + lk.join(', ') + '</span>' : '') + '</p>';
          btn = '<button data-act="tier" data-id="' + p.id + '"' + (!can(c) || lk.length || S.job ? ' disabled' : '') + '>Класть</button>';
        }
      } else body += '<p class="ok">Достроена</p>';
      s += '<div class="card pyr">' + body + '<div class="row">' + btn + '</div></div>';
    }
    if (complete('kheops')) s += card('faith', 'Новая династия', 'Город, пирамиды, войско и земли начнутся заново. Боги и умения останутся, всё производство навсегда +50%.', null, 'dynasty', '', 'Начать', false);
    return s;
  },
  army: function () {
    var lvl = n(S.b, 'barracks');
    if (!lvl) return '<h2>Войско</h2><p class="note">Сначала постройте казармы во вкладке «Город».</p>';
    var s = marching() + '<h2>Сила: ' + fmt(power()) + ' · воинов ' + army() + ' из ' + Math.floor(S.pop) + '</h2>';
    UNITS.forEach(function (u) {
      var k = n(S.u, u.id), c = unitCost(u), lock = unitLock(u), swap = full() && weaker(u), max = k >= MAX_LVL;
      s += card(u.id, u.name, (lock || 'Сила ' + u.power * mile(k)) + levelBar(k), max ? null : c, max ? null : 'unit', u.id, swap ? 'Заменить' : 'Нанять', lock || !can(c) || (full() && !swap) || !!S.raid);
    });
    s += '<h2>Походы за добычей</h2>';
    RAIDS.forEach(function (r) {
      var loot = [], ch = chance(r.power);
      for (var k in r.loot) loot.push(img(k) + fmt(r.loot[k] * lootMult()));
      s += card(r.img, r.name, 'Нужна сила ' + fmt(r.power) + ' · ' + clock(marchTime(r.time)) + '<div class="cost">' + loot.join(' ') + '</div>', null, 'raid', r.id, ch + '%', !!S.raid || ch < 20);
    });
    return s + '<p class="note">Процент на кнопке — шанс победы. При поражении гибнет четверть отряда.<br>Когда мест нет, сильный воин заменяет слабого.</p>';
  },
  map: function () {
    var paths = '', marks = '';
    MAP.t.forEach(function (t) {
      var cls = S.lands[t.id] ? (t.id === MAP.home ? 'home' : 'mine') : attackable(t) ? 'near' : 'far';
      if (S.raid && S.raid.type === 'land' && S.raid.id === t.id) cls += ' war';
      if (picked === t.id) cls += ' sel';
      paths += '<path class="' + cls + '" d="' + t.d + '" data-act="land" data-id="' + t.id + '"><title>' + t.n + '</title></path>';
      if (S.lands[t.id]) marks += '<rect class="flag" x="' + (t.c[0] - 3) + '" y="' + (t.c[1] - 3) + '" width="6" height="6"/>';
    });
    var s = marching() + '<h2>Африка: ' + landCount() + ' из ' + (MAP.t.length - 1) + ' земель · сила ' + fmt(power()) + '</h2>' +
      '<svg id="map" viewBox="0 0 ' + MAP.w + ' ' + MAP.h + '" role="img" aria-label="Карта Африки">' + paths + marks + '</svg>';
    var t = picked && LAND[picked];
    if (t) s += landCard(t);
    s += '<h2>Соседние земли</h2>';
    var near = MAP.t.filter(attackable).sort(function (a, b) { return landPower(a) - landPower(b); });
    s += near.map(landCard).join('') || '<p class="note">Вся Африка покорена.</p>';
    return s + '<p class="note">Каждая земля платит дань и даёт +1% ко всему. Напасть можно только на соседнюю.</p>';
  },
  gods: function () {
    var s = '<h2>Милость богов</h2>' + (n(S.b, 'temple') || S.res.faith >= 1 ? '' : '<p class="note">Вера копится в храмах.</p>');
    GODS.forEach(function (g) {
      var k = n(S.g, g.id), c = godCost(g), lock = godLock(g), max = k >= MAX_LVL;
      s += card(g.id, g.name, g.desc + (lock ? '<br><span class="no">' + lock + '</span>' : '') + levelBar(k), max || lock ? null : c, max || lock ? null : 'god', g.id, 'Молить', !can(c));
    });
    return s;
  },
  more: function () {
    var s = '<h2>Умения</h2>';
    for (var r in WORK) {
      var l = skillLvl(r), a = skillXp(l), b = skillXp(l + 1);
      s += card(r, WORK[r].skill + ' · ур. ' + l, '+' + l * 10 + '%' + bar((S.xp[r] - a) / (b - a), Math.floor(S.xp[r] - a) + ' / ' + (b - a)), null);
    }
    s += '<h2>Звук</h2><div class="row"><button data-act="sfx" data-id="">Звуки: ' + (AUDIO.sfx ? 'вкл' : 'выкл') + '</button><button data-act="music" data-id="">Музыка: ' + (AUDIO.music ? 'вкл' : 'выкл') + '</button></div>';
    s += '<h2>Обновление</h2><p class="note">Версия ' + VERSION + (updateText ? ' · ' + updateText : '') + '</p><div class="row"><button data-act="check" data-id="">Проверить обновление</button></div>';
    s += '<h2>Летопись</h2><ul id="log">' + S.log.map(function (t) { return '<li>' + t + '</li>'; }).join('') + '</ul>';
    s += '<p class="note">Династия ' + S.dynasty + ' · нажатий ' + S.taps + ' · без вас город копит не дольше часа</p>';
    s += '<details><summary>Авторы картинок и звуков</summary><p>Картинки: художники Dungeon Crawl Stone Soup (CC0). Музыка: Ninja Adventure, Pixel-boy и AAA (CC0). Звуки: Kenney, kenney.nl (CC0). Карта: Natural Earth (общественное достояние). Шрифт: Tiny5 (OFL).</p></details>';
    return s + '<div class="row"><button class="danger" data-act="reset" data-id="">Начать заново</button></div>';
  }
};
function landCard(t) {
  var mine = !!S.lands[t.id], tr = tribute(t), near = attackable(t), need = landPower(t), ch = chance(need);
  var d = t.id === MAP.home ? 'Ваша столица' : 'Дань: ' + img(tr.r) + fmt(Math.round(tr.v * 10) / 10) + '/с' + (mine ? ' · ваша' : ' · нужна сила ' + fmt(need) + ' · ' + clock(marchTime(landTime(t))) + (near ? '' : '<br><span class="no">Нет общей границы</span>'));
  return card(mine ? 'barracks' : 'spear', t.n, d, null, !mine && near ? 'attack' : null, t.id, ch + '%', !!S.raid || ch < 20);
}
function renderTop() {
  put($('#res'), ['grain', 'stone', 'gold', 'faith', 'pop'].map(function (r) {
    var val = r === 'pop' ? fmt(Math.floor(S.pop)) + '/' + fmt(popCap()) : fmt(S.res[r]);
    var sub = r === 'pop' ? 'люди' : '+' + fmt(Math.round(rate(r) * 10) / 10) + '/с';
    return '<div class="r" title="' + RES[r] + '">' + img(r) + '<b>' + val + '</b><small>' + sub + '</small></div>';
  }).join(''));
}
function renderWork() {
  put($('#work'), Object.keys(WORK).map(function (r) {
    return '<button class="w' + (S.work === r ? ' on' : '') + '" data-act="work" data-id="' + r + '" aria-pressed="' + (S.work === r) + '">' + img(r) + WORK[r].name + '<small>+' + fmt(Math.round(tapValue(r) * 10) / 10) + ' за нажатие</small></button>';
  }).join(''));
}
/* перерисовываем только изменившееся, чтобы не терять нажатия */
function put(el, html) { if (el._h !== html) { el._h = html; el.innerHTML = html; } }
var down = false;
function render() {
  renderTop();
  if (down) return;
  renderWork();
  var open = !!$('#view details[open]');
  put($('#view'), VIEWS[tab]());
  if (open && $('#view details')) $('#view details').open = true;
  $('#acct').hidden = tab !== 'more';
  $('#work').hidden = tab === 'map';
}
function renderTabs() {
  put($('#tabs'), [['city', 'Город'], ['pyr', 'Пирамиды'], ['army', 'Войско'], ['map', 'Карта'], ['gods', 'Боги'], ['more', 'Ещё']].map(function (t) {
    return '<button class="' + (tab === t[0] ? 'on' : '') + '" data-act="tab" data-id="' + t[0] + '">' + t[1] + '</button>';
  }).join(''));
}
/* окна показываются по очереди */
var queue = [], showing = null;
function modal(title, body, buttons, tag) {
  if (tag) { queue = queue.filter(function (q) { return q.tag !== tag; }); if (showing && showing.tag === tag) showing = null; }
  queue.push({ title: title, body: body, buttons: buttons, tag: tag });
  nextModal();
}
function nextModal() {
  var m = $('#modal');
  if (showing) return;
  showing = queue.shift() || null;
  if (!showing) { m.hidden = true; return; }
  var box = showing;
  m.innerHTML = '<div class="box" role="dialog" aria-modal="true"><h2>' + box.title + '</h2><p>' + box.body + '</p><div class="row">' + box.buttons.map(function (b, i) { return '<button data-i="' + i + '">' + b[0] + '</button>'; }).join('') + '</div></div>';
  m.hidden = false;
  m.onclick = function (e) {
    var i = e.target.getAttribute('data-i'); if (i === null) return;
    showing = null; m.hidden = true; unlockAudio();
    if (box.buttons[i][1]) box.buttons[i][1]();
    nextModal();
  };
}

/* ---------- обновление через облако ---------- */
var updateText = '', offered = 0, asked = false, native = window.AnubisApp || null;
function offer(version, code, apply) {
  if (offered === code && !asked) return;
  offered = code; asked = false; updateText = 'есть новая версия ' + version;
  modal('Вышло обновление ' + version, 'Игра обновится за пару секунд, прогресс сохранится.', [['Позже', null], ['Обновить', function () { save(); apply(); }]], 'update');
}
function checkUpdate(manual) {
  asked = !!manual;
  if (manual) updateText = 'проверяю…';
  if (native) { native.check(); return; }
  if (!/^https?:/.test(location.protocol)) { updateText = ''; return; }
  fetch('update.json?t=' + Date.now(), { cache: 'no-store' }).then(function (r) { return r.json(); }).then(function (m) {
    if (m.code > CODE) offer(m.version, m.code, function () { location.replace(location.pathname + '?v=' + m.code); });
    else updateText = 'это самая новая';
  }).catch(function () { if (manual) updateText = 'нет связи'; });
}
/* вызывает приложение Android */
function onNative(state, version, code) {
  if (state === 'ready') offer(version, code, function () { native.restart(); });
  else if (state === 'latest') updateText = 'это самая новая';
  else if (state === 'apk') { updateText = 'нужен новый APK ' + version; if (offered !== code || asked) { offered = code; asked = false; modal('Нужен новый APK', 'Версия ' + version + ' ставится вручную. Прогресс сохранится.', [['Позже', null], ['Скачать', function () { native.openApk(); }]], 'update'); } }
  else updateText = 'нет связи';
  render();
}

/* ---------- облачное сохранение ---------- */
/* дальше ушло то сохранение, где позже начинали заново, старше династия, больше действий игрока */
function ahead(a, b) {
  var ka = [a.epoch || 0, a.dynasty || 1, a.acts || 0], kb = [b.epoch || 0, b.dynasty || 1, b.acts || 0];
  for (var i = 0; i < 3; i++) if (ka[i] !== kb[i]) return ka[i] > kb[i];
  return false;
}
var snapshot = {
  get: function () { return JSON.parse(JSON.stringify(S)); },
  merge: function (local, remote) { var r = migrate(remote); return r && ahead(r, local) ? r : local; },
  apply: function (m) { var next = migrate(JSON.parse(JSON.stringify(m))); if (next) { S = next; picked = null; catchUp(); save(); say('Загружено сохранение из облака.'); render(); } },
  key: function (s) { var c = {}; for (var k in s) if (k !== 't') c[k] = s[k]; return JSON.stringify(c); }
};

var ACT = {
  tab: function (id) { tab = id; $('#panel').scrollTop = 0; renderTabs(); play('click'); },
  work: function (id) { S.work = id; play('click'); },
  build: function (id) {
    var b = BYID.b[id], c = buildCost(b), k = n(S.b, id);
    if (!can(c) || k >= MAX_LVL) return;
    pay(c); S.b[id] = k + 1; S.acts++;
    if (!k) say('Построено: ' + b.name + '.');
    if (mile(k + 1) > mile(k)) { say(b.name + ': уровень ' + (k + 1) + ', польза удвоена.'); play('level'); } else play('buy');
  },
  unit: function (id) {
    var u = BYID.u[id], c = unitCost(u), old = full() ? weaker(u) : null, k = n(S.u, id);
    if (!can(c) || (full() && !old) || unitLock(u) || S.raid || k >= MAX_LVL) return;
    if (old) S.u[old.id]--;
    pay(c); S.u[id] = k + 1; S.acts++; play(mile(k + 1) > mile(k) ? 'level' : 'buy');
  },
  raid: function (id) {
    var r = BYID.r[id], ch = chance(r.power);
    if (S.raid || ch < 20) return;
    var d = marchTime(r.time);
    S.raid = { type: 'raid', id: id, end: Date.now() + d * 1000, dur: d, chance: ch }; S.acts++;
    say('Отряд выступил: ' + r.name + '.'); play('war');
  },
  land: function (id) { picked = id; play('click'); },
  attack: function (id) {
    var t = LAND[id], ch = chance(landPower(t));
    if (S.raid || !attackable(t) || ch < 20) return;
    var d = marchTime(landTime(t));
    S.raid = { type: 'land', id: id, end: Date.now() + d * 1000, dur: d, chance: ch }; S.acts++;
    say('Войско идёт на земли: ' + t.n + '.'); play('war');
  },
  god: function (id) {
    var g = BYID.g[id], c = godCost(g), k = n(S.g, id);
    if (!can(c) || godLock(g) || k >= MAX_LVL) return;
    pay(c); S.g[id] = k + 1; S.acts++; if (!k) say(g.name + ' благоволит городу.');
    play(mile(k + 1) > mile(k) ? 'level' : 'buy');
  },
  tier: function (id) {
    var p = BYID.p[id], c = tierCost(p);
    if (!c || S.job || !can(c) || tierLocks(p).length) return;
    pay(c); var d = tierTime(p); S.job = { id: id, end: Date.now() + d * 1000, dur: d }; S.acts++; play('buy');
  },
  sfx: function () { AUDIO.sfx = !AUDIO.sfx; saveAudio(); play('click'); },
  music: function () { AUDIO.music = !AUDIO.music; saveAudio(); music(); },
  check: function () { checkUpdate(true); },
  dynasty: function () {
    modal('Новая династия?', 'Город, пирамиды, войско и земли начнутся заново. Боги и умения останутся, всё производство +50%.', [['Отмена', null], ['Основать', function () {
      var keep = S, f = fresh(); f.g = keep.g; f.xp = keep.xp; f.dynasty = keep.dynasty + 1; f.taps = keep.taps; f.acts = keep.acts + 1; f.epoch = keep.epoch; f.log = ['Началась династия ' + f.dynasty + '.']; S = f; picked = null; save(); render();
    }]]);
  },
  reset: function () {
    modal('Начать заново?', 'Весь прогресс будет стёрт и здесь, и в облаке. Вернуть нельзя.', [['Отмена', null], ['Стереть', function () { S = fresh(); S.epoch = Date.now(); picked = null; save(); render(); if (window.MMAccount) MMAccount.changed(); }]]);
  }
};
function saveAudio() { try { localStorage.setItem('anubis.audio', JSON.stringify(AUDIO)); } catch (e) {} }
function whatsNew() {
  var seen = null; try { seen = localStorage.getItem('anubis.seen'); localStorage.setItem('anubis.seen', VERSION); } catch (e) {}
  if (seen === VERSION || (!seen && !S.taps)) return;
  modal('Что нового в ' + VERSION, 'Полоски уровней 25 / 50 / 100 · шесть пирамид по этапам · 17 богов · карта завоевания Африки · новые картинки, звуки и музыка · сохранение в облаке («Ещё») · обновление через интернет.', [['Играть', null]], 'new');
}

function boot() {
  load(); loadSprites();
  cv = $('#cv'); cx = cv.getContext('2d'); cx.imageSmoothingEnabled = false;
  document.addEventListener('pointerdown', function (e) { unlockAudio(); if (e.target.closest('#view,#work')) down = true; });
  ['pointerup', 'pointercancel'].forEach(function (ev) { document.addEventListener(ev, function () { setTimeout(function () { down = false; }, 60); }); });
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-act]');
    if (!b || b.disabled || !ACT[b.getAttribute('data-act')]) return;
    ACT[b.getAttribute('data-act')](b.getAttribute('data-id'));
    down = false; save(); render();
  });
  $('#scene').addEventListener('pointerdown', function (e) {
    var v = tap(), box = this.getBoundingClientRect(), f = document.createElement('div');
    f.className = 'float'; f.textContent = '+' + fmt(Math.round(v * 10) / 10) + ' ' + RES[S.work].toLowerCase();
    f.style.left = Math.max(40, Math.min(box.width - 40, e.clientX - box.left)) + 'px'; f.style.top = Math.max(30, e.clientY - box.top) + 'px';
    $('#fx').appendChild(f); setTimeout(function () { f.remove(); }, 800);
    shake = 3; play('tap'); renderTop();
  });
  whatsNew(); catchUp(); save(); renderTabs(); render(); draw();
  var last = Date.now(), saved = last;
  setInterval(function () {
    if (document.hidden) return;
    var now = Date.now(), dt = Math.min((now - last) / 1000, 60); last = now;
    tick(dt); render();
    if (now - saved > 5000) { save(); saved = now; }
  }, 250);
  setInterval(function () { if (!document.hidden) draw(); }, 60);
  var hidden = false;
  document.addEventListener('visibilitychange', function () {
    if (document.hidden) { if (!hidden) save(); hidden = true; music(); }
    else { hidden = false; last = Date.now(); catchUp(); save(); render(); music(); checkUpdate(false); }
  });
  /* пока страница скрыта, время ухода не переписываем */
  window.addEventListener('pagehide', function () { if (!document.hidden) save(); if (track) track.pause(); });
  if (window.MMAccount) MMAccount.setup({ app: 'anubis', title: 'Анубис', mount: '#acct', snapshot: snapshot,
    note: 'Тот же аккаунт, что на ваших других сайтах. Прогресс сохраняется на устройстве всегда, а после входа — ещё и в облаке.' });
  if (native) native.booted();
  setTimeout(function () { checkUpdate(false); }, 2500);
  setInterval(function () { checkUpdate(false); }, 30 * 60000);
}
/* для проверки баланса и для приложения */
window.Anubis = { get state() { return S; }, set state(v) { S = v; }, version: VERSION, ACT: ACT, tick: tick, tap: tap, render: render, can: can, power: power, rate: rate,
  buildCost: buildCost, unitCost: unitCost, godCost: godCost, tierCost: tierCost, tierLocks: tierLocks, godLock: godLock, unitLock: unitLock, attackable: attackable, landPower: landPower, chance: chance, migrate: migrate, snapshot: snapshot, onNative: onNative,
  pause: function () { if (track) track.pause(); }, resume: function () { music(); } };
boot();
})();
