// Единый каталог для сайта и Classic Studio (Hub): updates/catalog.json из js/data.js.
// Запуск из корня репозитория: node tools/make_catalog.mjs [--check]
// Карточки, добавленные из Hub ("by":"hub"), и отметки владельца (статус, тесты, устройства) сохраняются.
// Стабильной версию здесь ничто не делает: новая запись получает «release» (выпущена, отметки нет), «test» или «archive».
import fs from 'node:fs';
import vm from 'node:vm';
const OUT = 'updates/catalog.json', box = { window: {} };
vm.runInNewContext(fs.readFileSync('js/data.js', 'utf8'), box);
const H = box.window.HUB, KIND = { apk: 'Android', web: 'сайт', exe: 'Windows', ipad: 'iPad 1', proj: 'исходники' }, FILE = ['apk', 'ipa', 'exe', 'zip'];
const old = fs.existsSync(OUT) ? JSON.parse(fs.readFileSync(OUT, 'utf8')) : { v: 1, programs: [] };
const clip = (s, n) => { s = String(s || '').replace(/\s+/g, ' ').trim(); return s.length > n ? s.slice(0, n - 1) + '…' : s; };
function channel(v) {
  const t = [v.v, v.flag, v.name].join(' ').toLowerCase();
  if (/не запускается|только макет|архив/.test(t)) return 'archive';
  return /альфа|alpha|бета|beta|test|не проверено|проба/.test(t) ? 'test' : 'release';
}
const programs = H.programs.map(p => {
  const was = old.programs.find(q => q.id === p.id) || { versions: [] }, mine = [];
  for (const v of p.versions) {
    const file = v.bundle || v.file, sha = v.sha256;
    if (!file || !sha || !/^[0-9a-f]{64}$/.test(sha) || !/\d/.test(v.v || '') || v.private || mine.some(x => x.sha256 === sha)) continue;
    const e = file.toLowerCase().split('.').pop(), whole = !v.missing && !v.apkParts && !v.ipaParts;
    const url = v.url ? new URL(v.url, 'https://drakkkkon.github.io/maymani/').href : H.archives.base + v.path.split('/').map(encodeURIComponent).join('/');
    const card = { version: v.v, channel: channel(v), date: v.date || '', size: v.size || 0, sha256: sha, name: file.replace(/[^\p{L}\p{N}_ .()+-]/gu, '_').slice(0, 120), kind: FILE.includes(e) ? e : 'zip', compat: KIND[v.kind] || '', changes: (v.items || []).slice(0, 3).map(t => clip(t, 160)), at: whole ? [{ kind: 'url', url }] : [] };
    if (v.warn) card.note = clip(v.warn, 200);
    const o = was.versions.find(x => x.sha256 === sha);
    if (o && o.marked) for (const k of ['channel', 'tests', 'devices', 'compat', 'marked']) if (o[k]) card[k] = o[k];
    mine.push(card);
  }
  for (const x of was.versions) if (x.by === 'hub' && !mine.some(y => y.sha256 === x.sha256)) mine.push(x);
  mine.sort((a, b) => String(b.date).localeCompare(String(a.date)) || String(b.version).localeCompare(String(a.version), 'en', { numeric: true }));
  return { id: p.id, name: p.name, platform: [...new Set(p.versions.map(v => KIND[v.kind]).filter(Boolean))].join(', ').slice(0, 60), about: clip(p.blurb, 300), private: false, versions: mine };
});
for (const p of old.programs) if (!programs.some(q => q.id === p.id) && p.versions.some(x => x.by === 'hub')) programs.push(p);
const text = '{"v":1,"updated":' + JSON.stringify(H.date) + ',"programs":[\n' + programs.map(p => JSON.stringify({ ...p, versions: undefined }).slice(0, -1) + ',"versions":[\n' + p.versions.map(x => JSON.stringify(x)).join(',\n') + ']}').join(',\n') + ']}\n';
JSON.parse(text);
if (process.argv.includes('--check')) { const same = fs.existsSync(OUT) && fs.readFileSync(OUT, 'utf8') === text; console.log(same ? 'Каталог совпадает с js/data.js' : 'Каталог устарел: запустите node tools/make_catalog.mjs'); process.exit(same ? 0 : 1); }
fs.writeFileSync(OUT, text);
console.log('Программ: ' + programs.length + ', версий: ' + programs.reduce((n, p) => n + p.versions.length, 0) + ', байт: ' + Buffer.byteLength(text));
