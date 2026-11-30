/* Анубис 1.0.0 — пиксельный кликер-градострой */
(function () {
'use strict';
var VERSION = '1.0.0', KEY = 'anubis.save';

/* ---------- данные ---------- */
var RES = { grain: 'Зерно', stone: 'Камень', gold: 'Золото', faith: 'Вера', pop: 'Люди' };
var BUILD = [
  { id: 'farm', name: 'Поле у Нила', desc: '+1 зерна в секунду', cost: { grain: 15 }, out: { grain: 1 } },
  { id: 'quarry', name: 'Каменоломня', desc: '+0,5 камня в секунду', cost: { grain: 40 }, out: { stone: 0.5 } },
  { id: 'house', name: 'Дом из кирпича', desc: '+4 места для жителей', cost: { grain: 30, stone: 10 } },
  { id: 'market', name: 'Рынок', desc: '+0,3 золота в секунду', cost: { grain: 90, stone: 50 }, out: { gold: 0.3 } },
  { id: 'granary', name: 'Амбар', desc: '+15% ко всему зерну', cost: { grain: 120, stone: 80 } },
  { id: 'temple', name: 'Храм', desc: '+0,2 веры в секунду', cost: { stone: 160, gold: 40 }, out: { faith: 0.2 } },
  { id: 'barracks', name: 'Казармы', desc: 'Открывают войско, +10% силы', cost: { stone: 100, gold: 20 } }
];
var UNITS = [
  { id: 'spear', name: 'Копейщик', power: 2, cost: { grain: 50, gold: 5 }, need: 1 },
  { id: 'bow', name: 'Лучник', power: 5, cost: { grain: 110, gold: 16 }, need: 2 },
  { id: 'chariot', name: 'Колесница', power: 18, cost: { grain: 320, gold: 70 }, need: 4 }
];
var RAIDS = [
  { id: 'bandits', name: 'Разбойники пустыни', power: 10, time: 30, loot: { gold: 40, stone: 60 } },
  { id: 'oasis', name: 'Нубийский оазис', power: 45, time: 90, loot: { gold: 150, grain: 600 } },
  { id: 'tomb', name: 'Гробница забытого царя', power: 130, time: 180, loot: { gold: 500, faith: 80 } },
  { id: 'sea', name: 'Народы моря', power: 400, time: 360, loot: { gold: 2000, stone: 3000, faith: 200 } },
  { id: 'apep', name: 'Змей Апоп', power: 1200, time: 600, loot: { gold: 9000, faith: 1500 } }
];
var GODS = [
  { id: 'anubis', name: 'Анубис', desc: 'Нажатие сильнее на 50%', base: 15 },
  { id: 'ra', name: 'Ра', desc: 'Все постройки +15%', base: 30 },
  { id: 'bastet', name: 'Бастет', desc: 'Жители приходят быстрее', base: 20 },
  { id: 'horus', name: 'Гор', desc: 'Сила войска +20%', base: 40 },
  { id: 'osiris', name: 'Осирис', desc: '+2 часа работы без вас', base: 50 }
];
var WORK = { grain: { name: 'Жатва', skill: 'Жнец', tap: 1 }, stone: { name: 'Тесать', skill: 'Каменотёс', tap: 0.6 }, gold: { name: 'Мыть золото', skill: 'Старатель', tap: 0.2 } };
var PYR_MAX = 10;
function pyramidCost(l) { var k = Math.pow(2.5, l); return { stone: Math.ceil(400 * k), gold: Math.ceil(100 * k), grain: Math.ceil(600 * k) }; }

/* ---------- состояние ---------- */
function fresh() {
  return { res: { grain: 0, stone: 0, gold: 0, faith: 0 }, pop: 0, b: {}, u: {}, g: {}, xp: { grain: 0, stone: 0, gold: 0 },
    work: 'grain', pyr: 0, dynasty: 1, raid: null, taps: 0, log: ['Анубис привёл вас на берег Нила. Нажимайте на картинку, чтобы собрать первый урожай.'], t: Date.now() };
}
var S = fresh();
function load() {
  try {
    var raw = JSON.parse(localStorage.getItem(KEY));
    if (raw && raw.res) {
      var f = fresh();
      for (var k in f) if (raw[k] === undefined) raw[k] = f[k];
      S = raw;
    }
  } catch (e) {}
}
function save() { S.t = Date.now(); try { localStorage.setItem(KEY, JSON.stringify(S)); } catch (e) {} }

/* ---------- формулы ---------- */
function n(o, id) { return o[id] || 0; }
function skillLvl(r) { return Math.floor(Math.pow(S.xp[r] / 25, 1 / 1.6)); }
function skillXp(l) { return Math.ceil(25 * Math.pow(l, 1.6)); }
function globalMult() { return (1 + 0.1 * S.pyr) * (1 + 0.5 * (S.dynasty - 1)); }
function rate(r) {
  var v = 0;
  BUILD.forEach(function (b) { if (b.out && b.out[r]) v += b.out[r] * n(S.b, b.id) * Math.pow(2, Math.floor(n(S.b, b.id) / 25)); });
  v *= (1 + 0.15 * n(S.g, 'ra')) * globalMult() * (1 + 0.01 * S.pop);
  if (S.xp[r] !== undefined) v *= 1 + 0.1 * skillLvl(r);
  if (r === 'grain') v *= 1 + 0.15 * n(S.b, 'granary');
  if (r === 'gold') v += 0.02 * S.pop * globalMult();
  return v;
}
function tapValue(r) {
  return (WORK[r].tap * (1 + 0.1 * skillLvl(r)) * globalMult() + 0.1 * rate(r)) * (1 + 0.5 * n(S.g, 'anubis'));
}
function popCap() { return 4 * n(S.b, 'house'); }
function army() { return UNITS.reduce(function (a, u) { return a + n(S.u, u.id); }, 0); }
function power() {
  var p = UNITS.reduce(function (a, u) { return a + u.power * n(S.u, u.id); }, 0);
  return Math.floor(p * (1 + 0.1 * n(S.b, 'barracks')) * (1 + 0.2 * n(S.g, 'horus')));
}
function scale(cost, count, k) { var o = {}; for (var r in cost) o[r] = Math.ceil(cost[r] * Math.pow(k, count)); return o; }
function buildCost(b) { return scale(b.cost, n(S.b, b.id), 1.17); }
function unitCost(u) { return scale(u.cost, n(S.u, u.id), 1.08); }
function godCost(g) { return { faith: Math.ceil(g.base * Math.pow(1.8, n(S.g, g.id))) }; }
function can(c) { for (var r in c) if (S.res[r] < c[r]) return false; return true; }
function pay(c) { for (var r in c) S.res[r] -= c[r]; }
function weaker(u) { return UNITS.filter(function (x) { return x.power < u.power && n(S.u, x.id) > 0; })[0]; }
function full() { return army() >= Math.floor(S.pop); }
function chance(raid) { return Math.min(95, Math.round(70 * power() / raid.power)); }
function offlineHours() { return 4 + 2 * n(S.g, 'osiris'); }

/* ---------- действия ---------- */
function say(text) { S.log.unshift(text); S.log.length = Math.min(S.log.length, 40); }
function tap() {
  var r = S.work, v = tapValue(r), before = skillLvl(r);
  S.res[r] += v; S.xp[r] += 1; S.taps++;
  if (skillLvl(r) > before) say(WORK[r].skill + ' достиг уровня ' + skillLvl(r) + '.');
  return v;
}
function tick(dt) {
  ['grain', 'stone', 'gold', 'faith'].forEach(function (r) { S.res[r] += rate(r) * dt; });
  var cap = popCap();
  if (S.pop < cap) S.pop = Math.min(cap, S.pop + dt * 0.2 * (1 + 0.5 * n(S.g, 'bastet')));
  if (S.raid && Date.now() >= S.raid.end) finishRaid();
}
function finishRaid() {
  var raid = RAIDS.filter(function (x) { return x.id === S.raid.id; })[0];
  var win = Math.random() * 100 < S.raid.chance;
  if (win) {
    var got = [];
    for (var r in raid.loot) { var v = Math.round(raid.loot[r] * globalMult()); S.res[r] += v; got.push(RES[r].toLowerCase() + ' ' + fmt(v)); }
    say('Победа: ' + raid.name + '. Добыча: ' + got.join(', ') + '.');
  } else {
    var lost = 0;
    UNITS.forEach(function (u) { var l = Math.floor(n(S.u, u.id) * 0.25); S.u[u.id] = n(S.u, u.id) - l; lost += l; });
    say('Поражение: ' + raid.name + '. Потеряно воинов: ' + lost + '.');
  }
  S.raid = null; dirty = true;
}
function catchUp() {
  var away = (Date.now() - S.t) / 1000;
  if (!(away > 60)) return;
  var dt = Math.min(away, offlineHours() * 3600), before = {};
  for (var r in S.res) before[r] = S.res[r];
  for (var i = 0; i < 100; i++) tick(dt / 100);
  var got = [];
  for (r in S.res) { var d = S.res[r] - before[r]; if (d >= 1) got.push(RES[r] + ': +' + fmt(d)); }
  S.t = Date.now();
  if (got.length) modal('Пока вас не было', got.join('<br>'), [['Принять', null]]);
}

/* ---------- пиксельные значки ---------- */
var PAL = { k: '#1a0f05', y: '#f6b93b', Y: '#ffe08a', o: '#b9741f', g: '#7fbf5a', G: '#3f7d35', s: '#a9a49a', S: '#6d675e', w: '#f6efd9', b: '#2455a4', B: '#5a97e8', r: '#a63a28', n: '#7a4a24', N: '#4d2d14', t: '#e0b56a', c: '#d18b5a' };
var ART = {
  grain: ['....y.....', '..y.Yy.y..', '.yY.yY.Yy.', '..yY.y.yY.', '.y.yYoYy..', '..yYooyY..', '....oo....', '...rrrr...', '....oo....', '...o..o...'],
  stone: ['..........', '....sss...', '...swsss..', '...sssSS..', '.sssSSSS..', 'swssSsssS.', 'sssSswsSS.', 'ssSSssSSS.', 'SSSSSSSSS.', '..........'],
  gold: ['..........', '...oooo...', '..oyyyyo..', '.oyYYyyyo.', '.oyYooyyo.', '.oyyooyyo.', '.oyyyyyyo.', '..oyyyyo..', '...oooo...', '..........'],
  faith: ['...yyyy...', '..y....y..', '..y....y..', '...y..y...', '....yy....', '.yyyyyyyy.', '....yy....', '....yy....', '....yy....', '....yy....'],
  pop: ['...kkkk...', '..kkcckk..', '..kccccK..', '..kkccck..', '....cc....', '..wwyywww.', '.cwwwwwwc.', '.c.wwww.c.', '...wwww...', '...c..c...'],
  farm: ['..........', '.y..y..y..', 'yYy.Y.yYy.', '.y.yYy.y..', '.G..G..G..', '.G..G..G..', 'nnnnnnnnnn', 'NNNNNNNNNN', 'bBbbBbbBbb', 'bbbBbbbBbb'],
  quarry: ['......ss..', '.....sSSs.', '..n..s..S.', '...n......', '....n.....', '..sssn....', '.swssSn...', 'ssSSsssSss', 'sSssSsSSsS', 'SSSSSSSSSS'],
  house: ['..........', '..........', 'nnnnnnnnnn', '.tttttttt.', '.tbbttbbt.', '.tbbttbbt.', '.tttttttt.', '.tttNNttt.', '.tttNNttt.', 'oooooooooo'],
  market: ['rwrwrwrwrw', 'rwrwrwrwrw', 'r.r.r.r.r.', '.n......n.', '.n..cc..n.', '.n.wwww.n.', 'nnnnnnnnnn', 'ntygtrtbtn', 'nttttttttn', 'N........N'],
  granary: ['...tttt...', '..tttttt..', '.tttyyttt.', '.ttyYYytt.', '.tttttttt.', '.tttttttt.', '.tttttttt.', '.ttNNNNtt.', '.ttNyyNtt.', 'oooooooooo'],
  temple: ['yyyyyyyyyy', 'bbbbbbbbbb', '.t.t..t.t.', '.o.o..o.o.', '.t.t..t.t.', '.t.tNNt.t.', '.t.tNNt.t.', '.o.oNNo.o.', 'tttttttttt', 'oooooooooo'],
  barracks: ['....s.....', '...sss....', '....n.rrr.', '....n.ryr.', '....n.rrr.', 't.t.nt.t.t', 'tttttttttt', 'ttttNNtttt', 'ttttNNtttt', 'oooooooooo'],
  spear: ['.......ss.', '......sss.', '......ns..', '.kkk..n...', '.kcc.cn...', '..c..n....', '.wwwwc....', '.cwwn.....', '..ww......', '..c.c.....'],
  bow: ['.....n....', '.....wn...', '.kkk.w.n..', '.kcc.w..n.', 'sssscccccn', '.wwwww..n.', '.cww.w.n..', '..ww.wn...', '..ww.n....', '..c.c.....'],
  chariot: ['..........', '..kk......', '..cc......', '.wwww.....', 'yyyyyy..n.', 'yrrrry.nnn', 'yyyyyynnnn', '.NssN..n.n', '.s..s..n.n', '.NssN.....'],
  anubis: ['.k......k.', '.kk....kk.', '.kyk..kyk.', '.kkkkkkkk.', 'bkkkkkkkkb', 'bkyykkyykb', 'bykkkkkkyb', 'by.kkkk.yb', 'bb..kk..bb', 'yybbyybbyy'],
  ra: ['....rr....', '..rryyrr..', '.ryyYYyyr.', '.ryYYYYyr.', '..rryyrr..', '...kkkk...', '..bkykyb..', '..bkkkyy..', '..bbkky...', '..ybbkby..'],
  bastet: ['.k......k.', '.kk....kk.', '.kkkkkkkk.', '.kkkkkkkk.', '.kgkkkkgk.', '.kkkyykkk.', '..kkkkkk..', '...kkkk...', '..yyyyyy..', '.yb.yy.by.'],
  horus: ['...bbbb...', '..bnnnnb..', '.bnwwnnnb.', '.bnwknnnb.', '.bnwwyyyb.', '.bnnnyyk..', '.bnnnnk...', '.bwwwww...', 'yybbyybbyy', '..........'],
  osiris: ['....ww....', '...wwww...', '..ywwwwy..', '..ywwwwy..', '...gggg...', '...gkgk...', '...gggg...', '....kk....', '.yrbkkbry.', '.byyyyyyb.']
};
var ICON = {};
function icons() {
  for (var id in ART) {
    var c = document.createElement('canvas'); c.width = c.height = 10;
    var x = c.getContext('2d');
    ART[id].forEach(function (row, j) { for (var i = 0; i < row.length; i++) { var p = PAL[row[i].toLowerCase() === 'k' ? 'k' : row[i]]; if (p) { x.fillStyle = p; x.fillRect(i, j, 1, 1); } } });
    ICON[id] = c.toDataURL();
  }
}

/* ---------- сцена ---------- */
var cv, cx, frame = 0, shake = 0;
function R(x, y, w, h, c) { cx.fillStyle = c; cx.fillRect(Math.round(x), Math.round(y), w, h); }
function tri(mx, base, h, c1, c2, rows) {
  for (var i = 0; i < rows; i++) { var w = h - i; R(mx - w, base - i - 1, w, 1, c1); R(mx, base - i - 1, w, 1, c2); }
}
function palm(x, y) {
  R(x, y - 12, 2, 12, '#7a4a24');
  [[-6, -11, 5], [-4, -14, 5], [1, -14, 5], [3, -11, 5], [-1, -16, 3]].forEach(function (l) { R(x + l[0], y + l[1], l[2], 2, '#3f7d35'); });
}
function house(x, y) { R(x, y, 10, 8, '#e0b56a'); R(x - 1, y - 1, 12, 2, '#7a4a24'); R(x + 4, y + 4, 3, 4, '#4d2d14'); R(x + 1, y + 2, 2, 2, '#2455a4'); }
function draw() {
  frame++;
  var W = 180, H = 112, i;
  var day = (Math.sin(frame / 600) + 1) / 2;
  R(0, 0, W, 20, day > 0.25 ? '#5aa7d8' : '#2b3566'); R(0, 20, W, 14, day > 0.25 ? '#8fc6df' : '#6b4f7d'); R(0, 34, W, 20, day > 0.25 ? '#f1d9a0' : '#c9765a');
  R(150, 8, 12, 12, '#ffe08a'); R(148, 10, 16, 8, '#ffe08a');
  R((frame / 8) % 220 - 30, 12, 16, 3, '#ffffff88'); R((frame / 8) % 220 - 26, 10, 8, 2, '#ffffff88');
  tri(22, 50, 20, '#c99a55', '#a97b3c', 16);
  /* великая пирамида растёт по ярусам */
  var h = 34, rows = Math.round(h * S.pyr / PYR_MAX);
  for (i = 0; i < h; i += 3) { R(90 - (h - i), 54 - i, 1, 1, '#7a4a24'); R(90 + (h - i), 54 - i, 1, 1, '#7a4a24'); }
  if (rows) tri(90, 55, h, '#f0d08a', '#c99a55', rows);
  for (i = 4; i < rows; i += 4) R(90 - (h - i) , 54 - i, 2 * (h - i), 1, '#b4884a');
  if (S.pyr >= PYR_MAX) { tri(90, 55 - h + 8, 8, '#ffe08a', '#f6b93b', 8); }
  R(0, 54, W, 58, '#e0b56a');
  for (i = 0; i < 60; i++) R((i * 47) % W, 56 + (i * 29) % 40, 2, 1, '#c99a55');
  /* Нил */
  R(0, 98, W, 14, '#2455a4');
  for (i = 0; i < 14; i++) R((i * 31 + frame / 4) % W, 101 + (i * 7) % 9, 5, 1, '#5a97e8');
  var bx = (frame / 5) % 220 - 25; R(bx, 105, 18, 3, '#7a4a24'); R(bx + 2, 108, 14, 1, '#4d2d14'); R(bx + 8, 94, 1, 11, '#4d2d14'); R(bx + 9, 95, 7, 7, '#f6efd9');
  /* храм */
  var c = Math.min(n(S.b, 'temple'), 5);
  if (c) { var tx = 126, ty = 46; R(tx, ty, 6 + c * 6, 3, '#f6b93b'); R(tx, ty + 3, 6 + c * 6, 2, '#2455a4'); for (i = 0; i <= c; i++) R(tx + 1 + i * 6, ty + 5, 3, 13, '#f0d08a'); R(tx - 2, ty + 18, 10 + c * 6, 3, '#b9741f'); }
  /* дома */
  c = Math.min(n(S.b, 'house'), 8);
  for (i = 0; i < c; i++) house(4 + (i % 4) * 13 + (i > 3 ? 6 : 0), 54 + (i > 3 ? 12 : 0));
  /* амбары */
  c = Math.min(n(S.b, 'granary'), 3);
  for (i = 0; i < c; i++) { var gx = 60 + i * 11; R(gx, 62, 8, 9, '#d6a15c'); R(gx + 1, 59, 6, 3, '#d6a15c'); R(gx + 3, 66, 2, 5, '#4d2d14'); }
  /* рынок */
  c = Math.min(n(S.b, 'market'), 3);
  for (i = 0; i < c; i++) { var mx = 96 + i * 15; for (var k = 0; k < 6; k++) R(mx + k * 2, 66, 2, 4, k % 2 ? '#f6efd9' : '#a63a28'); R(mx, 70, 1, 7, '#4d2d14'); R(mx + 11, 70, 1, 7, '#4d2d14'); R(mx, 74, 12, 3, '#7a4a24'); R(mx + 3, 72, 2, 2, '#f6b93b'); R(mx + 7, 72, 2, 2, '#3f7d35'); }
  /* казармы */
  if (n(S.b, 'barracks')) { R(146, 68, 28, 11, '#c99a55'); for (i = 0; i < 5; i++) R(146 + i * 6, 65, 4, 3, '#c99a55'); R(157, 72, 6, 7, '#4d2d14'); R(176, 56, 1, 23, '#4d2d14'); R(167, 56, 9, 5, '#a63a28'); }
  /* каменоломня */
  c = Math.min(n(S.b, 'quarry'), 6);
  for (i = 0; i < c; i++) { var qx = 140 + (i % 3) * 11, qy = 90 - (i > 2 ? 6 : 0); R(qx, qy, 9, 6, '#a9a49a'); R(qx, qy, 9, 1, '#d8d3c6'); R(qx + 8, qy, 1, 6, '#6d675e'); }
  /* поля */
  c = Math.min(n(S.b, 'farm'), 12);
  for (i = 0; i < c; i++) { var fx = 6 + (i % 6) * 14, fy = 84 + (i > 5 ? 7 : 0); R(fx, fy + 4, 12, 2, '#7a4a24'); for (var j = 0; j < 4; j++) { var sway = (frame / 20 + i + j) % 2 < 1 ? 0 : 1; R(fx + 1 + j * 3 + sway, fy, 1, 2, '#ffe08a'); R(fx + 1 + j * 3, fy + 2, 1, 2, '#3f7d35'); } }
  palm(55, 97); palm(130, 97); palm(172, 52);
  /* жители */
  var folk = Math.min(Math.floor(S.pop), 14);
  for (i = 0; i < folk; i++) {
    var span = 150, t = (frame / (4 + i % 3) + i * 37) % (span * 2), px = 12 + (t < span ? t : span * 2 - t), py = 76 + (i % 3) * 3;
    R(px, py - 5, 2, 2, '#4d2d14'); R(px, py - 3, 2, 3, '#f6efd9'); R(px + ((frame >> 3) + i) % 2, py, 1, 1, '#7a4a24');
  }
  /* статуя Анубиса */
  var sy = shake > 0 ? 1 : 0; if (shake > 0) shake--;
  var ax = 84, ay = 66 + sy;
  R(ax - 3, 88, 20, 4, '#b9741f'); R(ax - 1, 85, 16, 3, '#f0d08a');
  R(ax + 2, ay, 2, 5, '#1a0f05'); R(ax + 10, ay, 2, 5, '#1a0f05'); R(ax + 3, ay + 4, 8, 6, '#1a0f05');
  R(ax + 4, ay + 6, 2, 1, '#ffe08a'); R(ax + 8, ay + 6, 2, 1, '#ffe08a'); R(ax + 5, ay + 10, 4, 2, '#1a0f05');
  R(ax + 1, ay + 5, 2, 8, '#2455a4'); R(ax + 11, ay + 5, 2, 8, '#2455a4'); R(ax + 2, ay + 12, 10, 2, '#f6b93b'); R(ax + 3, ay + 14, 8, 5 - sy, '#1a0f05'); R(ax + 4, ay + 16, 6, 2, '#f6b93b');
}

/* ---------- интерфейс ---------- */
var tab = 'city', dirty = true, lastHtml = '';
function $(s) { return document.querySelector(s); }
function fmt(v) {
  var u = ['', 'к', 'М', 'Б', 'Т'], i = 0;
  while (v >= 1000 && i < u.length - 1) { v /= 1000; i++; }
  var d = i ? (v < 10 ? 2 : v < 100 ? 1 : 0) : (v < 10 && v % 1 ? 1 : 0);
  var m = Math.pow(10, d);
  return String(Math.floor(v * m + 1e-6) / m).replace('.', ',') + u[i];
}
function img(id) { return '<img src="' + ICON[id] + '" alt="">'; }
function costHtml(c) {
  var s = '<div class="cost">';
  for (var r in c) s += '<span class="' + (S.res[r] < c[r] ? 'no' : '') + '" title="' + RES[r] + '">' + img(r) + fmt(c[r]) + '</span>';
  return s + '</div>';
}
function card(icon, title, desc, cost, act, id, label, off) {
  return '<div class="card">' + img(icon) + '<div><h3>' + title + '</h3><p>' + desc + '</p>' + (cost ? costHtml(cost) : '') + '</div>' +
    (act ? '<button data-act="' + act + '" data-id="' + id + '"' + (off ? ' disabled' : '') + '>' + label + '</button>' : '<span></span>') + '</div>';
}
var VIEWS = {
  city: function () {
    var s = '';
    if (S.pyr < PYR_MAX) {
      var c = pyramidCost(S.pyr);
      s += card('faith', 'Великая пирамида ' + S.pyr + '/' + PYR_MAX, 'Каждый ярус: +10% ко всему<div class="bar"><i style="width:' + S.pyr * 10 + '%"></i></div>', c, 'pyr', '', 'Класть', !can(c));
    } else s += card('faith', 'Пирамида завершена', 'Начните новую династию: город с нуля, но навсегда +50% ко всему. Боги и умения остаются.', null, 'dynasty', '', 'Начать', false);
    BUILD.forEach(function (b) {
      var c = buildCost(b), k = n(S.b, b.id);
      s += card(b.id, b.name + (k ? ' ×' + k : ''), b.desc + (b.out ? ' · на 25-й вдвое' : ''), c, 'build', b.id, 'Строить', !can(c));
    });
    return s;
  },
  army: function () {
    var lvl = n(S.b, 'barracks');
    if (!lvl) return '<h2>Войско</h2><p class="note">Сначала постройте казармы во вкладке «Город».</p>';
    var s = '<h2>Сила: ' + fmt(power()) + ' · воинов ' + army() + ' из ' + Math.floor(S.pop) + '</h2>';
    UNITS.forEach(function (u) {
      var c = unitCost(u), locked = lvl < u.need;
      var swap = full() && weaker(u);
      s += card(u.id, u.name + (n(S.u, u.id) ? ' ×' + n(S.u, u.id) : ''), locked ? 'Нужно казарм: ' + u.need : 'Сила ' + u.power, c, 'unit', u.id, swap ? 'Заменить' : 'Нанять', locked || !can(c) || (full() && !swap) || !!S.raid);
    });
    s += '<h2>Походы</h2>';
    RAIDS.forEach(function (r) {
      var going = S.raid && S.raid.id === r.id, loot = [];
      for (var k in r.loot) loot.push(img(k) + fmt(r.loot[k] * globalMult()));
      var d = 'Нужна сила ' + fmt(r.power) + ' · ' + clock(r.time) + '<div class="cost">' + loot.join(' ') + '</div>';
      if (going) { var left = Math.max(0, (S.raid.end - Date.now()) / 1000); d = 'Отряд в пути, осталось ' + clock(left) + '<div class="bar"><i style="width:' + Math.round(100 - left / r.time * 100) + '%"></i></div>'; }
      s += card('spear', r.name, d, null, 'raid', r.id, going ? 'В пути' : chance(r) + '%', !!S.raid || chance(r) < 20);
    });
    return s + '<p class="note">Процент на кнопке — шанс победы. При поражении гибнет четверть отряда.<br>Когда мест нет, сильный воин заменяет слабого.</p>';
  },
  gods: function () {
    var s = '<h2>Милость богов</h2>' + (n(S.b, 'temple') || S.res.faith >= 1 ? '' : '<p class="note">Вера копится в храмах.</p>');
    GODS.forEach(function (g) {
      var c = godCost(g), k = n(S.g, g.id);
      s += card(g.id, g.name + (k ? ' · ' + k : ''), g.desc, c, 'god', g.id, 'Молить', !can(c));
    });
    return s;
  },
  book: function () {
    var s = '<h2>Умения</h2>';
    for (var r in WORK) {
      var l = skillLvl(r), a = skillXp(l), b = skillXp(l + 1);
      s += card(r, WORK[r].skill + ' · ур. ' + l, '+' + l * 10 + '% · ' + Math.max(0, S.xp[r] - a) + ' / ' + (b - a) + '<div class="bar"><i style="width:' + Math.min(100, Math.round((S.xp[r] - a) / (b - a) * 100)) + '%"></i></div>', null);
    }
    s += '<h2>Летопись</h2><ul id="log">' + S.log.map(function (t) { return '<li>' + t + '</li>'; }).join('') + '</ul>';
    s += '<p class="note">Династия ' + S.dynasty + ' · нажатий ' + S.taps + ' · без вас город трудится до ' + offlineHours() + ' ч<br>Анубис ' + VERSION + '</p><div class="row"><button class="danger" data-act="reset" data-id="">Начать заново</button></div>';
    return s;
  }
};
function clock(s) { s = Math.ceil(s); return Math.floor(s / 60) + ':' + ('0' + s % 60).slice(-2); }
function renderTop() {
  $('#res').innerHTML = ['grain', 'stone', 'gold', 'faith', 'pop'].map(function (r) {
    var val = r === 'pop' ? Math.floor(S.pop) + '/' + popCap() : fmt(S.res[r]);
    var sub = r === 'pop' ? 'люди' : '+' + fmt(Math.round(rate(r) * 10) / 10) + '/с';
    return '<div class="r" title="' + RES[r] + '">' + img(r) + '<b>' + val + '</b><small>' + sub + '</small></div>';
  }).join('');
}
function renderWork() {
  var html = Object.keys(WORK).map(function (r) {
    return '<button class="w' + (S.work === r ? ' on' : '') + '" data-act="work" data-id="' + r + '" aria-pressed="' + (S.work === r) + '">' + img(r) + WORK[r].name + '<small>+' + fmt(Math.round(tapValue(r) * 10) / 10) + ' за нажатие</small></button>';
  }).join('');
  put($('#work'), html);
}
/* перерисовываем только изменившееся, чтобы не терять нажатия */
function put(el, html) { if (el._h !== html) { el._h = html; el.innerHTML = html; } }
var down = false;
function render() {
  renderTop();
  if (down) return;
  renderWork();
  put($('#panel'), VIEWS[tab]());
}
function renderTabs() {
  put($('#tabs'), [['city', 'Город'], ['army', 'Войско'], ['gods', 'Боги'], ['book', 'Летопись']].map(function (t) {
    return '<button class="' + (tab === t[0] ? 'on' : '') + '" data-act="tab" data-id="' + t[0] + '">' + t[1] + '</button>';
  }).join(''));
}
function modal(title, body, buttons) {
  var m = $('#modal');
  m.innerHTML = '<div class="box" role="dialog" aria-modal="true"><h2>' + title + '</h2><p>' + body + '</p><div class="row">' + buttons.map(function (b, i) { return '<button data-i="' + i + '">' + b[0] + '</button>'; }).join('') + '</div></div>';
  m.hidden = false;
  m.onclick = function (e) { var i = e.target.getAttribute('data-i'); if (i === null) return; m.hidden = true; if (buttons[i][1]) buttons[i][1](); };
}
var ACT = {
  tab: function (id) { tab = id; $('#panel').scrollTop = 0; renderTabs(); },
  work: function (id) { S.work = id; },
  build: function (id) {
    var b = BUILD.filter(function (x) { return x.id === id; })[0], c = buildCost(b);
    if (!can(c)) return;
    pay(c); S.b[id] = n(S.b, id) + 1;
    if (S.b[id] === 1) say('Построено: ' + b.name + '.');
  },
  unit: function (id) {
    var u = UNITS.filter(function (x) { return x.id === id; })[0], c = unitCost(u);
    var old = full() ? weaker(u) : null;
    if (!can(c) || (full() && !old) || n(S.b, 'barracks') < u.need || S.raid) return;
    if (old) S.u[old.id]--;
    pay(c); S.u[id] = n(S.u, id) + 1;
  },
  raid: function (id) {
    var r = RAIDS.filter(function (x) { return x.id === id; })[0];
    if (S.raid || chance(r) < 20) return;
    S.raid = { id: id, end: Date.now() + r.time * 1000, chance: chance(r) };
    say('Отряд выступил: ' + r.name + '.');
  },
  god: function (id) {
    var g = GODS.filter(function (x) { return x.id === id; })[0], c = godCost(g);
    if (!can(c)) return;
    pay(c); S.g[id] = n(S.g, id) + 1; say(g.name + ' благоволит городу.');
  },
  pyr: function () {
    var c = pyramidCost(S.pyr);
    if (S.pyr >= PYR_MAX || !can(c)) return;
    pay(c); S.pyr++; say('Возведён ярус пирамиды ' + S.pyr + ' из ' + PYR_MAX + '.');
    if (S.pyr === PYR_MAX) modal('Пирамида достроена', 'Анубис доволен. Теперь можно основать новую династию.', [['Славно', null]]);
  },
  dynasty: function () {
    modal('Новая династия?', 'Город, войско и запасы начнутся заново. Боги и умения останутся, всё производство +50%.', [['Отмена', null], ['Основать', function () {
      var keep = S, f = fresh(); f.g = keep.g; f.xp = keep.xp; f.dynasty = keep.dynasty + 1; f.taps = keep.taps; f.log = ['Началась династия ' + f.dynasty + '.']; S = f; save(); render();
    }]]);
  },
  reset: function () {
    modal('Начать заново?', 'Весь прогресс будет стёрт без возможности вернуть.', [['Отмена', null], ['Стереть', function () { S = fresh(); save(); render(); }]]);
  }
};

function boot() {
  icons(); load();
  cv = $('#cv'); cx = cv.getContext('2d');
  document.addEventListener('pointerdown', function (e) { if (e.target.closest('#panel,#work')) down = true; });
  ['pointerup', 'pointercancel'].forEach(function (ev) { document.addEventListener(ev, function () { setTimeout(function () { down = false; }, 60); }); });
  document.addEventListener('click', function (e) {
    var b = e.target.closest('[data-act]');
    if (!b || b.disabled) return;
    ACT[b.getAttribute('data-act')](b.getAttribute('data-id'));
    down = false; save(); render();
  });
  $('#scene').addEventListener('pointerdown', function (e) {
    var v = tap(), box = this.getBoundingClientRect(), f = document.createElement('div');
    f.className = 'float'; f.textContent = '+' + fmt(Math.round(v * 10) / 10) + ' ' + RES[S.work].toLowerCase();
    f.style.left = Math.max(40, Math.min(box.width - 40, e.clientX - box.left)) + 'px'; f.style.top = Math.max(30, e.clientY - box.top) + 'px';
    $('#fx').appendChild(f); setTimeout(function () { f.remove(); }, 800);
    shake = 3; renderTop();
  });
  catchUp(); renderTabs(); render(); draw();
  var last = Date.now(), saved = last;
  setInterval(function () {
    var now = Date.now(), dt = Math.min((now - last) / 1000, offlineHours() * 3600); last = now;
    tick(dt); render();
    if (now - saved > 5000) { save(); saved = now; }
  }, 250);
  setInterval(function () { if (!document.hidden) draw(); }, 60);
  document.addEventListener('visibilitychange', function () {
    if (document.hidden) save();
    else { last = Date.now(); catchUp(); save(); render(); }
  });
  window.addEventListener('pagehide', save);
}
/* для проверки баланса */
window.Anubis = { get state() { return S; }, ACT: ACT, tick: tick, tap: tap, render: render, can: can, buildCost: buildCost, unitCost: unitCost, godCost: godCost, pyramidCost: pyramidCost, chance: chance, BUILD: BUILD, UNITS: UNITS, RAIDS: RAIDS, GODS: GODS };
boot();
})();
