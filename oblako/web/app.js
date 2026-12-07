(function () {
'use strict';
var $ = function (s) { return document.querySelector(s); };
var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); };
var SECRET = { tg_session: 1, tg_api_hash: 1, tg_api_id: 1 };
function vault() { return window.Native && Native.secGet ? Native : null; }
var LS = {
  get: function (k, d) {
    try {
      var V = SECRET[k] && vault();
      if (V) { var x = V.secGet(k); if (x) return x; var old = localStorage.getItem(k); if (old) { V.secSet(k, old); localStorage.removeItem(k); return old; } return d; }
      var v = localStorage.getItem(k); return v === null ? d : v;
    } catch (e) { return d; }
  },
  set: function (k, v) { try { var V = SECRET[k] && vault(); if (V) V.secSet(k, String(v)); else localStorage.setItem(k, v); } catch (e) {} },
  del: function (k) { try { var V = SECRET[k] && vault(); if (V) V.secDel(k); localStorage.removeItem(k); } catch (e) {} }
};
var VERSION = '0.3.1';

/* ---------- иконки ---------- */
function ico(p, f) { return '<svg width="24" height="24" viewBox="0 0 24 24" fill="' + (f ? 'currentColor' : 'none') + '" stroke="' + (f ? 'none' : 'currentColor') + '" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + p + '</svg>'; }
var I = {
  menu: ico('<path d="M4 7h16M4 12h16M4 17h16"/>'),
  back: ico('<path d="M15 5l-7 7 7 7"/>'),
  fwd: ico('<path d="M9 5l7 7-7 7"/>'),
  folder: ico('<path d="M3 7a2 2 0 012-2h4l2 2h8a2 2 0 012 2v8a2 2 0 01-2 2H5a2 2 0 01-2-2z"/>'),
  folderF: ico('<path d="M3 7a2 2 0 012-2h4l2 2h8a2 2 0 012 2v8a2 2 0 01-2 2H5a2 2 0 01-2-2z"/>', 1),
  home: ico('<path d="M4 11l8-7 8 7M6 10v10h12V10"/>'),
  star: ico('<path d="M12 4l2.4 5 5.4.7-4 3.8 1 5.4L12 16.3 7.2 18.9l1-5.4-4-3.8 5.4-.7z"/>'),
  starF: ico('<path d="M12 4l2.4 5 5.4.7-4 3.8 1 5.4L12 16.3 7.2 18.9l1-5.4-4-3.8 5.4-.7z"/>', 1),
  gear: ico('<circle cx="12" cy="12" r="3"/><path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1M18.4 5.6l-2.1 2.1M7.7 16.3l-2.1 2.1"/>'),
  search: ico('<circle cx="11" cy="11" r="6"/><path d="M20 20l-4.5-4.5"/>'),
  refresh: ico('<path d="M20 11a8 8 0 10-2.3 5.7M20 4v7h-7"/>'),
  dl: ico('<path d="M12 4v11m0 0l-4-4m4 4l4-4M5 20h14"/>'),
  open: ico('<path d="M14 4h6v6M20 4l-9 9M18 14v5H5V6h5"/>'),
  plane: ico('<path d="M21 4L3 11l6 2 2 6 3-4 5 4z"/>'),
  photo: '<svg width="64" height="64" viewBox="0 0 64 64" fill="none" stroke="#141414" stroke-width="3.5" stroke-linejoin="round" aria-hidden="true"><rect x="6" y="12" width="52" height="40" rx="8"/><circle cx="22" cy="28" r="5"/><path d="M8 48l18-14 12 10 8-6 12 10"/></svg>',
  check: '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 12l5 5 9-10"/></svg>',
  plus: ico('<path d="M12 5v14M5 12h14"/>')
};

/* ---------- виды файлов ---------- */
var KINDS = { photo: 'jpg jpeg png webp gif bmp heic svg', video: 'mp4 mkv mov webm avi 3gp m4v', audio: 'mp3 ogg oga m4a flac wav opus aac', text: 'txt md log json xml html htm css js ts py java kt c h cpp ini yml yaml srt sh sql conf cfg toml', pdf: 'pdf', sheet: 'csv tsv xlsx', docx: 'docx', archive: 'zip rar 7z tar gz tgz bz2 xz', doc: 'doc xls ppt pptx odt ods rtf epub fb2' };
function kindOf(mime, ext) {
  mime = (mime || '').toLowerCase(); ext = (ext || '').toLowerCase();
  if (mime.indexOf('image/') === 0) return 'photo';
  if (mime.indexOf('video/') === 0) return 'video';
  if (mime.indexOf('audio/') === 0) return 'audio';
  if (mime === 'application/pdf') return 'pdf';
  if (ext === 'csv' || ext === 'tsv' || ext === 'xlsx' || mime === 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet') return 'sheet';
  if (ext === 'docx' || mime === 'application/vnd.openxmlformats-officedocument.wordprocessingml.document') return 'docx';
  if (mime.indexOf('text/') === 0 || mime === 'application/json' || mime === 'application/xml') return 'text';
  for (var k in KINDS) if (KINDS[k].split(' ').indexOf(ext) >= 0) return k;
  return 'other';
}
function extOf(name) { var m = /\.([A-Za-z0-9]{1,6})$/.exec(name || ''); return m ? m[1].toLowerCase() : ''; }
function fsize(n) {
  if (n == null || isNaN(n)) return '';
  if (n < 1024) return n + ' Б';
  var u = ['КБ', 'МБ', 'ГБ', 'ТБ'], i = -1;
  do { n /= 1024; i++; } while (n >= 1024 && i < 3);
  return (n < 10 ? n.toFixed(1) : String(Math.round(n))).replace('.', ',') + ' ' + u[i];
}
var MON = ['янв', 'фев', 'мар', 'апр', 'мая', 'июн', 'июл', 'авг', 'сен', 'окт', 'ноя', 'дек'];
function fdate(ms, short) {
  var d = new Date(ms), n = new Date();
  if (short) return ('0' + d.getDate()).slice(-2) + '.' + ('0' + (d.getMonth() + 1)).slice(-2);
  var dd = Math.round((new Date(n.getFullYear(), n.getMonth(), n.getDate()) - new Date(d.getFullYear(), d.getMonth(), d.getDate())) / 864e5);
  if (dd === 0) return 'сегодня';
  if (dd === 1) return 'вчера';
  return d.getDate() + ' ' + MON[d.getMonth()] + (d.getFullYear() !== n.getFullYear() ? ' ' + d.getFullYear() : '');
}
function plural(n, a, b, c) { var m = n % 100, k = n % 10; return n + ' ' + (m > 10 && m < 15 ? c : k === 1 ? a : k > 1 && k < 5 ? b : c); }
function mkItem(o) {
  o.ext = o.ext || extOf(o.name);
  o.kind = kindOf(o.mime, o.ext);
  o.tag = (o.ext || (o.kind === 'photo' ? 'img' : '···')).slice(0, 4).toUpperCase();
  o.key = o.chatId + ':' + o.msgId;
  return o;
}
var TYPES = [['doc', 'Файлы'], ['photo', 'Фото'], ['video', 'Видео'], ['audio', 'Музыка'], ['voice', 'Голос']];

/* ---------- Демо-данные ---------- */
function Demo() {
  var seed = 7;
  function rnd() { seed = (seed * 1664525 + 1013904223) % 4294967296; return seed / 4294967296; }
  var names = ['Избранное', 'Семья', 'Работа', 'Друзья', 'Новости', 'Мемы', 'Учёба', 'Фото-архив'];
  var kindsOf = { doc: 0, photo: 0, video: 0, audio: 0, voice: 0 };
  var pools = {
    photo: ['IMG_', '.jpg', 'image/jpeg'], video: ['Видео_', '.mp4', 'video/mp4'], audio: ['Трек_', '.mp3', 'audio/mpeg'], voice: ['Голосовое_', '.ogg', 'audio/ogg']
  };
  var docs = [['заметки.txt', 'text/plain', 2100], ['список_покупок.txt', 'text/plain', 800], ['config.json', 'application/json', 1500], ['readme.md', 'text/markdown', 3400], ['Договор_аренды.pdf', 'application/pdf', 1800000], ['Бриф_v3.pdf', 'application/pdf', 2400000], ['архив_2025.zip', 'application/zip', 1200000000], ['смета.xlsx', 'application/vnd.ms-excel', 96000], ['отчёт.docx', 'application/msword', 220000], ['лог_сервера.log', 'text/plain', 51000]];
  var chats = names.map(function (n, i) { return { id: 'd' + i, name: n, kind: i === 0 ? 'saved' : i === 3 ? 'group' : i === 4 || i === 5 ? 'channel' : 'user', date: Date.now() - i * 3600e3 * 7, archived: i === 6, protect: i === 7 }; });
  var items = [];
  chats.forEach(function (c, ci) {
    for (var n = 0; n < 40; n++) {
      var r = rnd(), t = r < .32 ? 'photo' : r < .45 ? 'video' : r < .55 ? 'audio' : r < .62 ? 'voice' : 'doc', name, mime, size, mid = 1000 + ci * 100 + n;
      if (t === 'doc') { var d = docs[Math.floor(rnd() * docs.length)]; name = d[0]; mime = d[1]; size = d[2]; }
      else { var p = pools[t]; name = p[0] + (2000 + Math.floor(rnd() * 900)) + p[1]; mime = p[2]; size = t === 'photo' ? 800000 + Math.floor(rnd() * 3e6) : t === 'video' ? 4e7 + Math.floor(rnd() * 4e8) : 2e6 + Math.floor(rnd() * 8e6); }
      items.push(mkItem({ chatId: c.id, chatName: c.name, msgId: mid, name: name, mime: mime, size: size, date: Date.now() - (ci * 40 + n) * 3600e3 * 9, t: t === 'doc' ? 'doc' : t, protect: !!c.protect }));
    }
  });
  items.sort(function (a, b) { return b.date - a.date; });
  function match(it, type, q) { var ok = type === 'doc' ? ['text', 'pdf', 'sheet', 'docx', 'archive', 'doc', 'other'].indexOf(it.kind) >= 0 : it.t === type; return ok && (!q || it.name.toLowerCase().indexOf(q.toLowerCase()) >= 0); }
  function page(list, cursor) { var s = cursor || 0, a = list.slice(s, s + 20); return { items: a, cursor: s + 20, done: s + 20 >= list.length }; }
  function wait(v) { return new Promise(function (r) { setTimeout(function () { r(v); }, 120); }); }
  function svg(it) {
    var h = 0, s = it.name + it.msgId; for (var i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) % 360;
    return new Blob(['<svg xmlns="http://www.w3.org/2000/svg" width="800" height="600" viewBox="0 0 800 600"><rect width="800" height="600" fill="hsl(' + h + ',55%,72%)"/><circle cx="560" cy="170" r="70" fill="hsl(' + ((h + 40) % 360) + ',80%,85%)"/><path d="M0 420 L170 250 L330 380 L500 220 L800 440 L800 600 L0 600Z" fill="hsl(' + ((h + 200) % 360) + ',35%,35%)"/><text x="30" y="60" font-size="34" fill="#fff" font-family="sans-serif">Демо · ' + esc(it.name) + '</text></svg>'], { type: 'image/svg+xml' });
  }
  function text(it) {
    var s = it.name + '\n\nПример содержимого для демо-режима.\n- первая строка списка\n- вторая строка списка\n- третья строка списка\n\nНастоящие файлы появятся после входа в Telegram.\n';
    for (var i = 0; i < 12; i++) s += 'Строка ' + (i + 1) + ': демонстрационный текст для проверки прокрутки и переноса длинных строк в просмотрщике.\n';
    return new Blob([s], { type: 'text/plain' });
  }
  return {
    demo: true,
    me: function () { return 'Демо'; },
    dialogs: function () { return wait(chats); },
    count: function (c, type) { return wait(items.filter(function (i) { return i.chatId === c.id && match(i, type || 'doc'); }).length); },
    files: function (c, type, cursor, q) { return wait(page(items.filter(function (i) { return i.chatId === c.id && match(i, type, q); }), cursor)); },
    recent: function (type, cursor, q) { return wait(page(items.filter(function (i) { return match(i, type, q); }), cursor)); },
    thumb: function (it) { return wait(it.kind === 'photo' ? svg(it) : null); },
    blob: function (it, prog) { prog && prog(1); if (it.kind === 'photo') return wait(svg(it)); if (it.kind === 'text') return wait(text(it)); return wait(new Blob([it.name], { type: it.mime })); },
    stream: function (it, onChunk) { return this.blob(it).then(function (b) { return b.arrayBuffer(); }).then(function (ab) { return onChunk(new Uint8Array(ab)); }); },
    avatar: function () { return Promise.resolve(null); },
    range: function (it, a, b, onChunk) { return this.blob(it).then(function (bl) { return bl.arrayBuffer(); }).then(function (ab) { var u = new Uint8Array(ab); return onChunk(u.subarray(a, b >= 0 ? b + 1 : u.length)); }); },
    link: function () { return null; },
    logout: function () { return Promise.resolve(); }
  };
}

/* ---------- Telegram (GramJS) ---------- */
function Real() {
  var G = window.GramJS, Api = G.Api, client = null, peers = {}, self = { name: '' };
  var FILTERS = { doc: 'InputMessagesFilterDocument', photo: 'InputMessagesFilterPhotos', video: 'InputMessagesFilterVideo', audio: 'InputMessagesFilterMusic', voice: 'InputMessagesFilterVoice' };
  function filt(t) { return new Api[FILTERS[t] || FILTERS.doc](); }
  function num(x) { try { return Number(String(x)); } catch (e) { return 0; } }
  function toItem(m, chatId, chatName, link, prot) {
    var media = m.media; if (!media) return null;
    var name, mime, size = 0, ext = '';
    if (media.className === 'MessageMediaPhoto' && media.photo) {
      mime = 'image/jpeg'; ext = 'jpg'; name = 'Фото_' + m.id + '.jpg';
      var szs = media.photo.sizes || [], best = szs[szs.length - 1];
      size = best && best.size ? num(best.size) : (best && best.sizes ? num(best.sizes[best.sizes.length - 1]) : 0);
    } else if (media.className === 'MessageMediaDocument' && media.document) {
      var d = media.document; mime = d.mimeType; size = num(d.size);
      var fa = (d.attributes || []).filter(function (a) { return a.className === 'DocumentAttributeFilename'; })[0];
      var au = (d.attributes || []).filter(function (a) { return a.className === 'DocumentAttributeAudio'; })[0];
      name = fa ? fa.fileName : null;
      if (!name && au) name = (au.performer ? au.performer + ' - ' : '') + (au.title || (au.voice ? 'Голосовое_' + m.id : 'Аудио_' + m.id));
      if (!name) name = (mime || 'file').split('/')[0] + '_' + m.id;
      if (!extOf(name)) { var sub = (mime || '').split('/')[1]; if (sub) { sub = sub.replace('mpeg', 'mp3').replace('x-matroska', 'mkv').replace('quicktime', 'mov').split(';')[0]; name += '.' + sub; } }
    } else return null;
    return mkItem({ chatId: chatId, chatName: chatName, msgId: m.id, name: name, mime: mime, size: size, date: (m.date || 0) * 1000, media: media, link: link, ext: ext, protect: !!(prot || m.noforwards) });
  }
  function peerKey(p) { if (!p) return ''; return p.channelId ? 'c' + p.channelId : p.chatId ? 'g' + p.chatId : p.userId ? 'u' + p.userId : ''; }
  async function dl(media, opts) { return await client.downloadMedia(media, opts); }
  return {
    demo: false,
    async init(apiId, apiHash) {
      client = new G.TelegramClient(new G.StringSession(LS.get('tg_session', '')), +apiId, apiHash, { connectionRetries: 5, useWSS: true, deviceModel: 'Android', appVersion: VERSION });
      await client.connect();
      return await client.checkAuthorization();
    },
    async login(ask, onError) {
      var api = { apiId: +LS.get('tg_api_id', ''), apiHash: LS.get('tg_api_hash', '') };
      await client.start({ phoneNumber: function () { return ask('phone'); }, phoneCode: function () { return ask('code'); }, password: function () { return ask('password'); }, onError: function (e) { return onError(e); } });
      LS.set('tg_session', client.session.save());
    },
    me: function () { return self.name; },
    async loadMe() { try { var u = await client.getMe(); self.name = (u.firstName || '') + (u.lastName ? ' ' + u.lastName : '') || u.username || 'Я'; } catch (e) {} },
    async dialogs() {
      var out = [], seen = {};
      for (var folder = 0; folder <= 1; folder++) {
        var ds = [];
        try { ds = await client.getDialogs({ limit: 800, folder: folder }); } catch (e) { if (folder === 0) throw e; }
        ds.forEach(function (d) {
          if (!d.entity) return;
          var e = d.entity, saved = !!e.self, id = String(d.id); if (seen[id]) return; seen[id] = 1;
          out.push({ id: id, name: saved ? 'Избранное' : (d.title || d.name || 'Без названия'), kind: saved ? 'saved' : d.isChannel ? 'channel' : d.isGroup ? 'group' : 'user', date: (d.date || 0) * 1000, entity: e, username: e.username, archived: folder === 1, protect: !!e.noforwards, hasPhoto: !!(e.photo && e.photo.className !== 'ChatPhotoEmpty' && e.photo.className !== 'UserProfilePhotoEmpty') });
        });
      }
      out.sort(function (a, b) { return (a.kind === 'saved' ? -1 : 0) - (b.kind === 'saved' ? -1 : 0) || (a.archived ? 1 : 0) - (b.archived ? 1 : 0) || b.date - a.date; });
      return out;
    },
    async avatar(c) {
      if (!c.hasPhoto) return null;
      try { var b = await client.downloadProfilePhoto(c.entity, { isBig: false }); if (b && b.length) return new Blob([b], { type: 'image/jpeg' }); } catch (e) {}
      return null;
    },
    async count(c, type) {
      var r = await client.getMessages(c.entity, { limit: 1, filter: filt(type || 'doc'), search: '' });
      return r.total != null ? r.total : r.length;
    },
    async files(c, type, cursor, q) {
      var ms = await client.getMessages(c.entity, { limit: 30, offsetId: cursor || 0, filter: filt(type), search: q || '' });
      var items = [], link = c.username ? 'https://t.me/' + c.username + '/' : null;
      for (var i = 0; i < ms.length; i++) { var it = toItem(ms[i], c.id, c.name, link ? link + ms[i].id : null, c.protect); if (it) items.push(it); }
      return { items: items, cursor: ms.length ? ms[ms.length - 1].id : null, done: ms.length < 30 };
    },
    async recent(type, cursor, q) {
      var r = await client.invoke(new Api.messages.SearchGlobal({ q: q || '', filter: filt(type), minDate: 0, maxDate: 0, offsetRate: cursor ? cursor.rate : 0, offsetPeer: cursor && cursor.peer ? cursor.peer : new Api.InputPeerEmpty(), offsetId: cursor ? cursor.id : 0, limit: 20 }));
      var names = {}, prots = {};
      (r.chats || []).forEach(function (c) { var k = (c.className === 'Channel' ? 'c' : 'g') + c.id; names[k] = c.title; prots[k] = !!c.noforwards; });
      (r.users || []).forEach(function (u) { names['u' + u.id] = u.self ? 'Избранное' : ((u.firstName || '') + (u.lastName ? ' ' + u.lastName : '') || u.username || 'Чат'); });
      var items = [];
      (r.messages || []).forEach(function (m) { var k = peerKey(m.peerId); var it = toItem(m, k, names[k] || 'Чат', null, prots[k]); if (it) items.push(it); });
      var last = (r.messages || [])[(r.messages || []).length - 1], cur = null;
      if (last) { var peer = null; try { peer = await client.getInputEntity(last.peerId); } catch (e) {} cur = { rate: num(r.nextRate), peer: peer, id: last.id }; }
      return { items: items, cursor: cur, done: !last || (r.messages || []).length < 20 };
    },
    async thumb(it) {
      try { var b = await dl(it.media, { thumb: 1 }); if (b && b.length) return new Blob([b], { type: 'image/jpeg' }); } catch (e) {}
      try { var b0 = await dl(it.media, { thumb: 0 }); if (b0 && b0.length) return new Blob([b0], { type: 'image/jpeg' }); } catch (e) {}
      return null;
    },
    async blob(it, prog) {
      var b = await dl(it.media, { progressCallback: function (r, t) { try { prog && prog(num(r) / (num(t) || it.size || 1)); } catch (e) {} } });
      return new Blob([b], { type: it.mime || 'application/octet-stream' });
    },
    async range(it, start, end, onChunk) {
      var info = G.utils.getFileInfo(it.media), A = 512 * 1024, off = start - (start % A), skip = start - off, want = end >= 0 ? end - start + 1 : Infinity, sent = 0;
      while (sent < want) {
        var res = null;
        for (var tr = 0; ; tr++) {
          try {
            var sender = await client.getSender(info.dcId);
            res = await client.invokeWithSender(new Api.upload.GetFile({ location: info.location, offset: G.bigInt(off), limit: A }), sender); break;
          } catch (e) {
            var m = (e && (e.errorMessage || e.message)) || '', fl = /FLOOD_WAIT/.test(m) ? (+e.seconds || 3) : 0;
            if (tr >= 4 || /FILE_REFERENCE|AUTH_KEY|LOCATION_INVALID|FILE_ID_INVALID/.test(m)) throw e;
            await new Promise(function (r) { setTimeout(r, fl ? Math.min(fl, 30) * 1000 : 700 * (tr + 1)); });
          }
        }
        if (res.className !== 'upload.File') throw new Error('Файл на сервере-зеркале Telegram (CDN) не поддерживается');
        var u = new Uint8Array(res.bytes), more = u.length === A; off += u.length;
        if (skip) { u = u.subarray(Math.min(skip, u.length)); skip = 0; }
        if (u.length > want - sent) u = u.subarray(0, want - sent);
        if (u.length) { sent += u.length; if ((await onChunk(u)) === false) return; }
        if (!more) break;
      }
    },
    async stream(it, onChunk, prog) {
      var got = 0;
      await this.range(it, 0, -1, async function (ch) { await onChunk(ch); got += ch.length; prog && prog(it.size ? got / it.size : 0); });
    },
    link: function (it) { return it.link || null; },
    async logout() { try { await client.invoke(new Api.auth.LogOut()); } catch (e) {} LS.del('tg_session'); }
  };
}

/* ---------- состояние ---------- */
var S = { theme: LS.get('tg_theme', 'a'), nav: [{ s: 'boot' }], B: null, chats: [], recent: { type: 'doc', items: [], cursor: null, done: false, loading: false, loaded: false }, counts: {}, byKey: {}, thumbs: {}, avs: {}, sel: {}, sort: 'date', upd: null, login: null, loginErr: '', setupErr: '', busy: '' };
function cur() { return S.nav[S.nav.length - 1]; }
function go(s, p) { var o = p || {}; o.s = s; S.nav.push(o); render(); }
function back() { if (S.nav.length > 1) { var c = S.nav.pop(); if (c.s === 'viewer') cleanupViewer(c); render(); return true; } return false; }
window.onBack = function () { if (cur().s === 'login') return false; return back(); };
var toastT = null;
function toast(msg, sticky) { var t = $('#toast'); t.textContent = msg; t.className = 'on'; clearTimeout(toastT); if (!sticky) toastT = setTimeout(function () { t.className = ''; }, 2600); }
function untoast() { $('#toast').className = ''; }
function errText(e) { var m = (e && (e.errorMessage || e.message)) || String(e); if (/FLOOD/.test(m)) { var s = /(\d+)/.exec(m); return 'Telegram просит подождать' + (s ? ' ' + s[1] + ' с' : '') + ' (ограничение частоты запросов)'; } if (/API_ID_INVALID/.test(m)) return 'Неверные api_id или api_hash'; if (/PHONE_NUMBER_INVALID/.test(m)) return 'Неверный номер телефона'; if (/PHONE_CODE_INVALID/.test(m)) return 'Неверный код'; if (/PASSWORD_HASH_INVALID/.test(m)) return 'Неверный пароль'; return m; }

/* ---------- экраны ---------- */
var SCREENS = {};
function typeChips(cls, cur2, act) {
  return '<div class="chips">' + TYPES.slice(0, 4).map(function (t) { return '<button class="' + (cur2 === t[0] ? 'on' : '') + '" data-act="' + act + '" data-t="' + t[0] + '">' + t[1] + '</button>'; }).join('') + '</div>';
}
function initial() { var n = (S.B && S.B.me && S.B.me()) || 'Т'; return esc(n.charAt(0).toUpperCase()); }
function rowA(it, src, i) {
  return '<button class="row" data-act="open" data-src="' + src + '" data-i="' + i + '"><span class="badge k-' + it.kind + '">' + esc(it.tag) + '</span><span class="rt"><b>' + esc(it.name) + '</b><small>' + esc(it.chatName) + ' · ' + fdate(it.date) + ' · ' + fsize(it.size) + '</small></span></button>';
}
function rowB(it, src, i) {
  var sel = S.sel[it.key];
  return '<div class="brow ' + (sel ? 'sel' : '') + '" role="button" tabindex="0" data-act="open" data-src="' + src + '" data-i="' + i + '"><button class="cb" data-act="sel" data-src="' + src + '" data-i="' + i + '" aria-label="Выбрать ' + esc(it.name) + '">' + (sel ? I.check : '') + '</button><span class="tag">' + esc(it.tag) + '</span><span class="bn">' + esc(it.name) + '</span><span class="bm"><div>' + fsize(it.size) + '</div><div>' + fdate(it.date, 1) + '</div></span></div>';
}
function tileC(it, src, i) {
  var m = it.kind === 'photo' || it.kind === 'video';
  return '<button class="tile" data-act="open" data-src="' + src + '" data-i="' + i + '"><span class="th ' + (m ? '' : 'nb k-' + it.kind) + '" ' + (m ? 'data-thumb="' + esc(it.key) + '"' : '') + '>' + (m ? '' : esc(it.tag)) + (it.kind === 'video' ? '<em>▶</em>' : '') + '</span><b>' + esc(it.name) + '</b><small>' + esc(it.chatName) + ' · ' + fsize(it.size) + '</small></button>';
}
function reg(items) { items.forEach(function (it) { S.byKey[it.key] = it; }); }
function rowsFor(items, src) { reg(items); var f = S.theme === 'b' ? rowB : S.theme === 'c' ? tileC : rowA; return items.map(function (it, i) { return f(it, src, i); }).join(''); }
function moreBtn(o, act) { return o.loading ? '<div class="center" style="padding:20px"><div class="spin"></div></div>' : (o.loaded !== false && !o.done && o.items.length ? '<button class="more" data-act="' + act + '">Показать ещё</button>' : ''); }

function navA(on) {
  var n = [['home', 'Главная', I.home], ['chats', 'Чаты', I.folder], ['saved', 'Избранное', I.star], ['settings', 'Настройки', I.gear]];
  return '<nav class="navA">' + n.map(function (x) { return '<button class="' + (on === x[0] ? 'on' : '') + '" data-act="nav" data-t="' + x[0] + '"><i>' + x[2] + '</i>' + x[1] + '</button>'; }).join('') + '</nav>';
}
function navC(on) {
  return '<nav class="navC"><button class="' + (on === 'home' ? 'on' : '') + '" data-act="nav" data-t="home" aria-label="Главная">' + I.home + '</button><button class="' + (on === 'chats' ? 'on' : '') + '" data-act="nav" data-t="chats" aria-label="Чаты">' + I.folder + '</button><button class="plus" data-act="refresh" aria-label="Обновить">' + I.refresh + '</button><button class="' + (on === 'settings' ? 'on' : '') + '" data-act="nav" data-t="settings" aria-label="Настройки">' + I.gear + '</button></nav>';
}
function navFor(on) { return S.theme === 'a' ? navA(on) : S.theme === 'c' ? navC(on) : ''; }

SCREENS.boot = function () { return '<div class="center"><div class="spin"></div><div>Запуск…</div></div>'; };

SCREENS.setup = function () {
  return '<div class="scroll pad"><h1 style="font-size:28px;margin:24px 0 6px">Мое_облако</h1><p style="color:var(--mu);margin:0 0 8px;line-height:1.45">Файлы из ваших чатов и каналов — как в обычном проводнике. Вход идёт напрямую в Telegram, данные остаются на телефоне. Это неофициальный клиент, он использует Telegram API.</p>' +
    '<form data-submit="connect"><label class="lbl" for="aid">api_id</label><input class="field" id="aid" name="aid" inputmode="numeric" autocomplete="off" value="' + esc(LS.get('tg_api_id', '')) + '">' +
    '<label class="lbl" for="ahash">api_hash</label><input class="field" id="ahash" name="ahash" autocomplete="off" value="' + esc(LS.get('tg_api_hash', '')) + '">' +
    '<p class="hint" style="margin:10px 0">Получить свои api_id и api_hash можно бесплатно на my.telegram.org → «API development tools». Telegram требует свои ключи для каждого приложения.</p>' +
    '<div class="err">' + esc(S.setupErr) + '</div><button class="btn" style="width:100%;margin-top:6px" type="submit">Войти через Telegram</button></form>' +
    '<button class="btn alt" style="width:100%;margin-top:12px" data-act="demo">Посмотреть демо без входа</button></div>';
};

SCREENS.login = function () {
  var l = S.login || { step: 'wait' };
  if (l.step === 'wait') return '<div class="center"><div class="spin"></div><div>Подключаюсь к Telegram…</div><button class="btn alt" data-act="cancel-login">Отмена</button></div>';
  var cfg = { phone: ['Номер телефона', 'tel', '+7 700 000 00 00', 'Введите номер в международном формате'], code: ['Код из Telegram', 'numeric', '12345', 'Код придёт в приложение Telegram или по SMS'], password: ['Пароль двухэтапной проверки', 'text', '', 'У вашего аккаунта включён облачный пароль'] }[l.step];
  return '<div class="scroll pad"><h1 style="font-size:26px;margin:24px 0 6px">' + cfg[0] + '</h1><p style="color:var(--mu);margin:0 0 12px">' + cfg[3] + '</p><form data-submit="login-step"><input class="field" name="v" ' + (l.step === 'password' ? 'type="password"' : 'inputmode="' + cfg[1] + '"') + ' placeholder="' + cfg[2] + '" autocomplete="off" autofocus><div class="err">' + esc(S.loginErr) + '</div><button class="btn" style="width:100%;margin-top:8px" type="submit">Далее</button></form><button class="btn alt" style="width:100%;margin-top:12px" data-act="cancel-login">Отмена</button></div>';
};

function avHtml(c, cls) {
  var h = 0, n = c.name || '?'; for (var i = 0; i < n.length; i++) h = (h * 31 + n.charCodeAt(i)) % 360;
  var ch = c.kind === 'saved' ? '★' : (Array.from(n.trim())[0] || '?').toUpperCase();
  return '<span class="cav ' + (cls || '') + '" data-av="' + esc(c.id) + '" style="background:hsl(' + h + ',42%,46%)">' + esc(ch) + '</span>';
}
var avQ = [], avBusy = 0;
function loadAvatars() {
  document.querySelectorAll('[data-av]').forEach(function (el) {
    var id = el.getAttribute('data-av'), u = S.avs[id];
    if (u) { el.style.backgroundImage = 'url(' + u + ')'; el.textContent = ''; return; }
    if (u === false || el.__q) return; el.__q = 1; avQ.push([el, id]); avPump();
  });
}
function avPump() {
  while (avBusy < 3 && avQ.length) {
    (function (j) {
      var c = S.chats.filter(function (x) { return x.id === j[1]; })[0];
      if (!c) { S.avs[j[1]] = false; return; }
      avBusy++;
      Promise.resolve(S.B.avatar(c)).then(function (b) { if (b) { S.avs[j[1]] = URL.createObjectURL(b); if (document.contains(j[0])) { j[0].style.backgroundImage = 'url(' + S.avs[j[1]] + ')'; j[0].textContent = ''; } } else S.avs[j[1]] = false; }, function () { S.avs[j[1]] = false; }).then(function () { avBusy--; avPump(); });
    })(avQ.shift());
  }
}
var MAXPIN = 7;
function pinIds() { try { var a = JSON.parse(LS.get('tg_pins', '[]')); return Array.isArray(a) ? a.filter(function (x) { return typeof x === 'string'; }).slice(0, MAXPIN) : []; } catch (e) { return []; } }
function chatById(id) { return S.chats.filter(function (x) { return x.id === id; })[0]; }
function pinsHtml() {
  var ids = pinIds().filter(chatById);
  if (!ids.length) return '';
  return '<div class="pins" role="list" aria-label="Закреплённые чаты">' + ids.map(function (id) { var c = chatById(id); return '<button class="pinb" role="listitem" data-act="pinopen" data-id="' + esc(id) + '" aria-label="' + esc(c.name) + '">' + avHtml(c, 'pv') + '</button>'; }).join('') + '</div>';
}
function pinBtn(c) { var on = pinIds().indexOf(c.id) >= 0; return '<button class="pst' + (on ? ' on' : '') + '" data-act="pintoggle" data-id="' + esc(c.id) + '" aria-label="' + (on ? 'Открепить' : 'Закрепить сверху') + '" aria-pressed="' + on + '">' + (on ? I.starF : I.star) + '</button>'; }
function chatSub(x) { return ({ channel: 'Канал', group: 'Группа', user: 'Личный чат', saved: 'Сохранённое' }[x.kind] || '') + (x.archived ? ' · в архиве' : '') + (x.protect ? ' · защищён от сохранения' : ''); }

SCREENS.home = function () {
  var r = S.recent;
  if (S.theme === 'b') return homeB();
  if (S.theme === 'c') return homeC();
  var chats = S.chats.slice(0, 6);
  return '<div class="scroll"><div class="a-top"><button class="ic" data-act="nav" data-t="chats" aria-label="Все чаты">' + I.menu + '</button><form class="a-search" data-submit="search"><input name="q" placeholder="Поиск файлов" enterkeyhint="search" autocomplete="off" aria-label="Поиск"></form><button class="avatar" data-act="nav" data-t="settings" aria-label="Настройки">' + initial() + '</button></div>' +
    pinsHtml() + typeChips('', r.type, 'rtype') + '<h2 class="sec">Чаты и каналы</h2><div class="folders">' +
    chats.map(function (c, i) { return '<button class="fold" data-act="chat" data-i="' + i + '">' + avHtml(c, '') + '<span><b>' + esc(c.name) + '</b><small data-count="' + esc(c.id) + '">' + (S.counts[c.id] != null ? (typeof S.counts[c.id] === 'number' ? plural(S.counts[c.id], 'файл', 'файла', 'файлов') : S.counts[c.id]) : '…') + '</small></span></button>'; }).join('') + '</div>' +
    '<button class="link" data-act="nav" data-t="chats">Все чаты (' + S.chats.length + ')</button><h2 class="sec">Недавние</h2>' +
    (r.items.length ? rowsFor(r.items, 'recent') : (r.loading ? '' : '<div class="empty">Пока ничего не нашлось</div>')) + moreBtn(r, 'rmore') + '</div>' + navA('home') +
    '<button class="fab" data-act="refresh">' + I.refresh + 'Обновить</button>';
};
function homeB() {
  return '<div class="tbar"><button class="ic" data-act="nav" data-t="settings" aria-label="Настройки">' + I.gear + '</button><h1>Хранилище</h1><button class="ic" data-act="nav" data-t="search" aria-label="Поиск">' + I.search + '</button><button class="ic" data-act="refresh" aria-label="Обновить">' + I.refresh + '</button></div>' +
    pinsHtml() + '<div class="crumb"><span>tg:</span></div><div class="tools"><span>' + S.chats.length + ' чатов</span><button data-act="nav" data-t="saved">Избранное</button></div>' +
    '<div class="scroll" style="padding:0">' + S.chats.map(function (c, i) { return '<button class="brow" data-act="chat" data-i="' + i + '">' + avHtml(c, 'xs') + '<span class="bn">' + esc(c.name) + '</span><span class="bm"><div>' + (S.counts[c.id] != null ? S.counts[c.id] : '') + '</div><div>' + (c.date ? fdate(c.date, 1) : '') + '</div></span></button>'; }).join('') + '</div>';
}
function homeC() {
  var r = S.recent;
  var ph = S.recent.type === 'photo' ? r.items.slice(0, 3) : [];
  return '<div class="scroll"><div class="cbar"><span>Моё облако</span><button data-act="nav" data-t="search" aria-label="Поиск">' + I.search + '</button></div>' + pinsHtml() + '<h1 class="big">Всё, что ты<br>сохранил в<br>Telegram</h1><div class="bento">' +
    '<button class="t1" data-act="coll" data-t="photo">' + I.photo + '<span><b>Фото</b><br><small>из чатов</small></span></button><button class="t2" data-act="coll" data-t="video"><b>Видео</b></button><button class="t3" data-act="coll" data-t="doc"><b>Документы</b></button><button class="t4" data-act="coll" data-t="audio"><b>Музыка</b></button><button class="t5" data-act="nav" data-t="chats"><b>Чаты</b><small>' + S.chats.length + '</small></button></div>' +
    '<div class="shead"><b>Недавнее фото</b><button data-act="coll" data-t="photo">Все</button></div>' +
    (ph.length ? '<div class="thumbs">' + (reg(ph), ph.map(function (it, i) { return '<button data-act="open" data-src="recent" data-i="' + i + '"><span class="th" data-thumb="' + esc(it.key) + '"></span><small>' + esc(it.name) + '</small></button>'; }).join('')) + '</div>' : '<div class="empty">' + (r.loading ? 'Загружаю…' : 'Нет фото') + '</div>') + '</div>' + navC('home');
}

SCREENS.chats = function (c) {
  var q = (c.q || '').toLowerCase(), list = S.chats.map(function (x, i) { return [x, i]; }).filter(function (p) { return !q || p[0].name.toLowerCase().indexOf(q) >= 0; });
  var head = '<div class="tbar"><button class="ic" data-act="back" aria-label="Назад">' + I.back + '</button><h1>Чаты и каналы</h1></div><div style="padding:0 16px 8px"><input class="field" style="height:44px" data-input="chatq" placeholder="Найти чат" value="' + esc(c.q || '') + '" aria-label="Найти чат"></div>';
  var body = list.map(function (p) { var x = p[0]; return '<div class="cw">' + (S.theme === 'b' ? '<button class="brow" data-act="chat" data-i="' + p[1] + '">' + avHtml(x, 'xs') + '<span class="bn">' + esc(x.name) + '</span></button>' : '<button class="row" data-act="chat" data-i="' + p[1] + '">' + avHtml(x, '') + '<span class="rt"><b>' + esc(x.name) + '</b><small>' + esc(chatSub(x)) + '</small></span></button>') + pinBtn(x) + '</div>'; }).join('');
  return head + pinsHtml() + '<div class="scroll" style="padding:0">' + (body || '<div class="empty">Ничего не найдено</div>') + '</div>' + navFor('chats');
};

SCREENS.list = function (c) {
  var L = c.L, items = L.items, sb = S.theme === 'b';
  var nsel = Object.keys(S.sel).length;
  var head = '<div class="tbar"><button class="ic" data-act="back" aria-label="Назад">' + I.back + '</button><h1>' + esc(L.title) + '</h1>' + (L.chat ? pinBtn(L.chat).replace('class="pst', 'class="ic pst2') : '') + (sb ? '<button class="ic" data-act="refresh-list" aria-label="Обновить">' + I.refresh + '</button>' : '') + '</div>';
  var crumb = sb ? '<div class="crumb"><span>tg:</span><span>/</span><b>' + esc(L.title) + '</b></div><div class="tools"><span>' + items.length + (L.done ? '' : '+') + ' файлов</span><button data-act="sort">' + ({ date: 'дата ↓', name: 'имя ↑', size: 'размер ↓' }[S.sort]) + '</button><button data-act="ltype">' + esc((TYPES.filter(function (t) { return t[0] === L.type; })[0] || [0, ''])[1]) + '</button></div>' : (L.q ? '' : typeChips('', L.type, 'ltype-set'));
  var body = items.length ? (S.theme === 'c' ? '<div class="grid">' + rowsFor(items, 'list') + '</div>' : rowsFor(items, 'list')) : (L.loading ? '' : '<div class="empty">Здесь ничего нет</div>');
  var bar = sb && nsel ? '<div class="selbar"><b>' + nsel + ' выбрано</b><button data-act="sel-dl">' + I.dl + 'Скачать</button><button data-act="sel-clear">' + I.back + 'Снять</button></div>' : '';
  return head + crumb + '<div class="scroll" style="padding:' + (sb ? 0 : '0 0 24px') + '">' + body + moreBtn(L, 'lmore') + '</div>' + bar + (bar ? '' : navFor(''));
};

SCREENS.viewer = function (c) {
  var it = viewerItem(c), n = viewerList(c).length;
  var tg = S.B.link && S.B.link(it);
  return '<div class="vwr"><div class="tbar"><button class="ic" data-act="back" aria-label="Закрыть">' + I.back + '</button><h1 style="flex:1;font-size:16px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">' + esc(it.name) + '</h1><small>' + (c.i + 1) + ' / ' + n + '</small><button class="ic" data-act="vprev" aria-label="Предыдущий" ' + (c.i <= 0 ? 'disabled style="opacity:.3"' : '') + '>' + I.back + '</button><button class="ic" data-act="vnext" aria-label="Следующий" ' + (c.i >= n - 1 ? 'disabled style="opacity:.3"' : '') + '>' + I.fwd + '</button></div>' +
    '<div class="vbody" id="vbody"><div class="center"><div class="spin"></div><div class="vbar"><i style="width:0" id="vprog"></i></div></div></div><div class="vz" id="vz"></div>' +
    '<div class="vinfo"><b>' + esc(it.name) + '</b><small>' + esc(it.chatName) + ' · ' + fsize(it.size) + ' · ' + fdate(it.date) + '</small></div>' +
    '<div class="vact">' + (it.protect ? '<div class="prot">Сохранение запрещено владельцем чата</div>' : '<button data-act="vsave">' + I.dl + 'Скачать</button><button data-act="vopen">' + I.open + 'Открыть</button>') + (tg ? '<a data-act="none" href="' + esc(tg) + '" style="flex:1;color:inherit;text-decoration:none;display:flex"><button style="width:100%" tabindex="-1">' + I.plane + 'В Telegram</button></a>' : '') + '</div></div>';
};

SCREENS.search = function (c) {
  var L = c.L;
  return '<div class="tbar"><button class="ic" data-act="back" aria-label="Назад">' + I.back + '</button><form class="a-search" style="margin-right:8px" data-submit="search"><input class="field" style="height:44px" name="q" placeholder="Название файла" enterkeyhint="search" autocomplete="off" autofocus aria-label="Поиск файлов"></form></div><div class="empty">Введите часть названия и нажмите «Поиск». Ищется среди документов во всех чатах.</div>' + navFor('');
};

function secRows() {
  if (!window.Native || !Native.secure) return '';
  return '<h2 class="sec" style="color:var(--ac);margin-top:18px">Безопасность</h2>' +
    '<button class="srow" data-act="secure"><span>Скрывать от скриншотов и в списке приложений</span><small>' + (LS.get('tg_secure', '0') === '1' ? 'включено' : 'выключено') + '</small></button>' +
    (Native.pinToggle ? '<button class="srow" data-act="pin"><span>Код для входа (4 цифры)</span><small>' + (Native.pinOn() ? 'включён' : 'выключен') + '</small></button>' + (Native.pinOn() ? '<button class="srow" data-act="pinchg"><span>Сменить код</span></button>' : '') : '') +
    '<div class="hint" style="margin:0 16px 6px">Ключ входа в Telegram хранится на телефоне в зашифрованном виде (Android Keystore).</div>';
}
function updRows() {
  if (!window.Native || !Native.checkUpdate) return '';
  var u = S.upd || {}, st = { none: 'Установлена последняя версия', ready: 'Доступна версия ' + (u.version || ''), installing: 'Подтвердите установку в окне Android', perm: 'Разрешите установку и нажмите ещё раз', error: 'Не получилось: ' + (u.error || ''), wait: 'Проверяю…' }[u.state] || '';
  var ver = Native.version ? Native.version() : VERSION;
  return '<h2 class="sec" style="color:var(--ac);margin-top:18px">Обновления</h2><div class="srow"><span>Версия приложения</span><small>' + esc(ver) + '</small></div>' +
    '<button class="srow" data-act="chkupd"><span>Проверить обновления</span></button>' + (st ? '<div class="hint" style="margin:0 16px 6px">' + esc(st) + (u.notes && u.state === 'ready' ? '<br>' + esc(u.notes) : '') + '</div>' : '') +
    (u.state === 'ready' ? '<button class="srow" data-act="doupd" style="color:var(--ac);font-weight:500"><span>Скачать и установить ' + esc(u.version) + '</span></button>' : '') +
    '<button class="srow" data-act="autoupd"><span>Обновлять автоматически</span><small>' + (LS.get('tg_autoupd', '1') === '1' ? 'включено' : 'выключено') + '</small></button>';
}
SCREENS.settings = function () {
  var T = [['a', 'Классика', 'Светлый, привычный, как в облачных дисках', ['#E1E7F0', '#1976D2', '#C5CEDB'], '#F6F8FC'], ['b', 'Проводник', 'Тёмный, плотный список, пути и пакетные действия', ['#2DD4BF', '#2C3642', '#16303A'], '#0E1116'], ['c', 'Галерея', 'Яркие коллекции и крупные превью для медиа', ['#FF6B4A', '#6C4DF6', '#C8F23A'], '#F2F2EE']];
  return '<div class="tbar"><button class="ic" data-act="back" aria-label="Назад">' + I.back + '</button><h1>Настройки</h1></div><div class="scroll"><h2 class="sec" style="color:var(--ac);margin-top:8px">Оформление</h2><div style="padding:0 16px">' +
    T.map(function (t) { var on = S.theme === t[0]; return '<button class="thm ' + (on ? 'on' : '') + '" data-act="theme" data-t="' + t[0] + '" aria-pressed="' + on + '"><span class="pv" style="background:' + t[4] + '">' + t[3].map(function (c, i) { return '<i style="background:' + c + ';width:' + (i === 0 ? '60%' : '100%') + '"></i>'; }).join('') + '<i style="background:' + t[3][1] + ';opacity:.5"></i><i style="background:' + t[3][2] + ';opacity:.5"></i></span><span class="tt"><b>' + t[1] + '</b><small>' + t[2] + '</small></span><span class="rd">' + (on ? '<i></i>' : '') + '</span></button>'; }).join('') + '</div>' +
    '<h2 class="sec" style="color:var(--ac);margin-top:18px">Аккаунт</h2><div class="srow"><span>' + (S.B.demo ? 'Демо-режим' : 'Telegram') + '</span><small>' + esc(S.B.me()) + '</small></div>' +
    secRows() +
    updRows() +
    '<button class="srow" data-act="clear">Очистить кэш превью</button><button class="srow" data-act="logout" class="danger">' + (S.B.demo ? 'Выйти из демо' : 'Выйти из аккаунта') + '</button>' +
    '<p class="hint">Мое_облако ' + VERSION + '. Неофициальный клиент на Telegram API. Приложение только читает файлы и ничего не отправляет в чаты. Ключи api_id и api_hash хранятся на этом телефоне.</p></div>' + navFor('settings');
};

/* ---------- просмотрщик ---------- */
function viewerList(c) { return c.src === 'recent' ? S.recent.items : cur2List(c); }
function cur2List(c) { return c.srcList || []; }
function viewerItem(c) { return viewerList(c)[c.i]; }
var blobUrls = [];
function cleanupViewer(c) {
  if (c && c.url) { try { URL.revokeObjectURL(c.url); } catch (e) {} c.url = null; }
  if (c && c.pdf) { try { c.pdf.destroy(); } catch (e) {} c.pdf = null; }
  if (c && c.stok) { try { Native.dropStream(c.stok); } catch (e) {} delete STREAMS[c.stok]; c.stok = null; }
  var v = $('#vz'); if (v) v.innerHTML = '';
  secureNow(false);
}
var STREAMS = {}, ACTIVE = {};
function rndHex() { var a = new Uint8Array(16); crypto.getRandomValues(a); return Array.prototype.map.call(a, function (x) { return ('0' + x.toString(16)).slice(-2); }).join(''); }
function secureNow(prot) { if (window.Native && Native.secure) Native.secure(!!prot || LS.get('tg_secure', '0') === '1'); }
function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
/* Android просит у адреса moeoblako.local/__s/<ключ> байты файла (в том числе кусками, Range): отдаём их по мере скачивания из Telegram */
window.__sreq = async function (tok, id, start, end) {
  var it = STREAMS[tok]; ACTIVE[id] = 1;
  if (!it) { Native.feedEnd(id, false); return; }
  var ok = true;
  try {
    await S.B.range(it, start, end, async function (ch) {
      if (!ACTIVE[id]) return false;
      var pend = Native.feed(id, b64(ch));
      while (ACTIVE[id] && pend > 6 * 1048576) { await sleep(120); pend = Native.pending(id); }
      return !!ACTIVE[id];
    });
  } catch (e) { ok = false; }
  if (ACTIVE[id]) Native.feedEnd(id, ok);
  delete ACTIVE[id];
};
window.__scancel = function (id) { delete ACTIVE[id]; };
function loadScript(src) {
  loadScript.m = loadScript.m || {};
  return loadScript.m[src] || (loadScript.m[src] = new Promise(function (ok, no) { var s = document.createElement('script'); s.src = src; s.onload = ok; s.onerror = function () { loadScript.m[src] = null; no(new Error('Не удалось загрузить модуль просмотра')); }; document.head.appendChild(s); }));
}
var LIMIT = { text: 5, sheet: 40, docx: 40, archive: 150, pdf: 400 };
function note(el, msg) { el.innerHTML = '<div class="center"><div style="font-size:15px;color:#A9B3C1;line-height:1.5;padding:0 24px;text-align:center">' + msg + '</div></div>'; }
async function paintViewer(c) {
  var it = viewerItem(c), el = $('#vbody'); if (!it || !el) return;
  var id = ++paintViewer.n; c.token = id;
  var k = it.kind, MB = 1048576, native = !!(window.Native && Native.regStream);
  secureNow(it.protect);
  var lim = LIMIT[k], inline = k === 'photo' || k === 'video' || k === 'audio' || (lim && it.size <= lim * MB && (k !== 'archive' || it.ext === 'zip'));
  if (!inline) { note(el, lim && it.size > lim * MB ? 'Файл большой (' + fsize(it.size) + ') для встроенного просмотра.' + (it.protect ? '' : ' Скачайте его и откройте в нужном приложении.') : 'Для этого типа файла нет встроенного просмотра.' + (it.protect ? '' : ' Скачайте его или откройте в другом приложении.')); return; }
  try {
    var url = null;
    if (native && (k === 'photo' || k === 'video' || k === 'audio' || k === 'pdf')) { c.stok = rndHex(); STREAMS[c.stok] = it; Native.regStream(c.stok, it.size || 0, k === 'pdf' ? 'application/pdf' : (it.mime || 'application/octet-stream')); url = '/__s/' + c.stok; }
    if (url && k !== 'pdf') {
      var m = document.createElement(k === 'photo' ? 'img' : k), ph = '';
      m.src = url; if (k === 'photo') m.alt = it.name; else { m.controls = true; m.autoplay = true; m.preload = 'auto'; if (k === 'video') m.setAttribute('playsinline', ''); }
      m.addEventListener(k === 'photo' ? 'load' : 'loadeddata', function () { var sp = el.querySelector('.center'); if (sp) sp.remove(); });
      m.addEventListener('error', function () { if (c.token === id) { var e2 = $('#vbody'); if (e2) note(e2, '<span style="color:#FF8A80">Не удалось воспроизвести файл. ' + (it.protect ? '' : 'Скачайте его и откройте в другом приложении.') + '</span>'); } });
      el.appendChild(m); if (k === 'photo') m.style.opacity = 1;
      return;
    }
    if (k === 'pdf' && url) { await loadScript('viewers.js'); if (c.token !== id) return; el.innerHTML = ''; c.pdf = await window.Viewers.pdf(el, url); $('#vz').innerHTML = '<button data-act="vzoom" data-d="-0.5" aria-label="Уменьшить">−</button><button data-act="vzoom" data-d="0.5" aria-label="Увеличить">+</button>'; return; }
    var b = await S.B.blob(it, function (p) { var e = $('#vprog'); if (e && c.token === id) e.style.width = Math.round(Math.min(1, p) * 100) + '%'; });
    if (c.token !== id || cur() !== c) return;
    cleanupViewerUrl(c); c.cache = b;
    var html;
    if (k === 'text') {
      var txt = await b.text(); if (/\.json$/i.test(it.name) && txt.length < 2e6) { try { txt = JSON.stringify(JSON.parse(txt), null, 2); } catch (e) {} }
      html = '<pre>' + txt.split('\n').map(function (l) { return '<span>' + (esc(l) || ' ') + '</span>'; }).join('') + '</pre>'; $('#vbody').innerHTML = html;
    } else if (k === 'photo' || k === 'video' || k === 'audio') {
      c.url = URL.createObjectURL(b); html = k === 'photo' ? '<img alt="' + esc(it.name) + '" src="' + c.url + '">' : k === 'video' ? '<video controls autoplay playsinline src="' + c.url + '"></video>' : '<audio controls autoplay src="' + c.url + '"></audio>'; $('#vbody').innerHTML = html;
    } else {
      await loadScript('viewers.js'); if (c.token !== id) return; var V = window.Viewers, box = $('#vbody'), buf = await b.arrayBuffer();
      if (k === 'pdf') { box.innerHTML = ''; c.pdf = await V.pdf(box, new Uint8Array(buf)); $('#vz').innerHTML = '<button data-act="vzoom" data-d="-0.5" aria-label="Уменьшить">−</button><button data-act="vzoom" data-d="0.5" aria-label="Увеличить">+</button>'; }
      else if (k === 'docx') await V.docx(box, buf);
      else if (k === 'sheet') { if (it.ext === 'xlsx') await V.xlsx(box, buf); else V.csv(box, await b.text(), it.ext === 'tsv' ? '\t' : undefined); }
      else if (k === 'archive') V.zip(box, buf);
    }
  } catch (e) { if (c.token === id && $('#vbody')) note($('#vbody'), '<span style="color:#FF8A80">Не удалось открыть: ' + esc(errText(e)) + '</span>'); }
}
function cleanupViewerUrl(c) { if (c && c.url) { try { URL.revokeObjectURL(c.url); } catch (e) {} c.url = null; } }
paintViewer.n = 0;
function b64(u8) { var s = '', n = 0x8000; for (var i = 0; i < u8.length; i += n) s += String.fromCharCode.apply(null, u8.subarray(i, i + n)); return btoa(s); }
async function saveItems(items, openAfter) {
  for (var j = 0; j < items.length; j++) {
    var it = items[j]; if (it.protect) { toast('Владелец чата запретил сохранение: «' + it.name + '» можно только смотреть'); continue; }
    var label = items.length > 1 ? '(' + (j + 1) + '/' + items.length + ') ' : '';
    try {
      if (window.Native) {
        var h = Native.beginSave(it.name, it.mime || 'application/octet-stream');
        if (h < 0) { toast('Не удалось создать файл'); return; }
        var ok = true;
        try {
          await S.B.stream(it, async function (ch) { Native.write(h, b64(ch)); }, function (p) { toast(label + 'Скачивание ' + Math.round(Math.min(1, p) * 100) + '%', true); });
        } catch (e) { ok = false; toast('Ошибка: ' + errText(e)); }
        var uri = Native.end(h, ok);
        if (ok) { untoast(); toast('Сохранено: ' + it.name + ' → ' + (Native.where ? Native.where() : 'Загрузки')); if (openAfter && uri) Native.open(uri, it.mime || '*/*'); }
      } else {
        var blob = it.cache || await S.B.blob(it), a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = it.name; document.body.appendChild(a); a.click(); a.remove(); toast('Файл сохранён: ' + it.name);
      }
    } catch (e) { toast('Ошибка: ' + errText(e)); }
  }
}

/* ---------- загрузка данных ---------- */
async function loadChats(force) {
  if (S.chats.length && !force) return;
  try { S.chats = await S.B.dialogs(); } catch (e) { toast(errText(e)); }
}
async function loadCounts() {
  var chats = S.chats.slice(0, 6);
  for (var i = 0; i < chats.length; i++) {
    var c = chats[i]; if (S.counts[c.id] != null) continue;
    try { S.counts[c.id] = await S.B.count(c, 'doc'); } catch (e) { S.counts[c.id] = '—'; }
    var el = document.querySelector('[data-count="' + c.id + '"]'); if (el) el.textContent = typeof S.counts[c.id] === 'number' ? plural(S.counts[c.id], 'файл', 'файла', 'файлов') : S.counts[c.id];
  }
}
async function loadRecent(more, reset) {
  var r = S.recent; if (r.loading) return;
  if (reset) { r.items = []; r.cursor = null; r.done = false; }
  r.loading = true; render();
  try { var res = await S.B.recent(r.type, more ? r.cursor : null); r.items = more ? r.items.concat(res.items) : res.items; r.cursor = res.cursor; r.done = res.done; r.loaded = true; }
  catch (e) { toast(errText(e)); r.done = true; }
  r.loading = false; render();
}
async function loadList(c, more) {
  var L = c.L; if (L.loading) return;
  if (!more) { L.items = []; L.cursor = null; L.done = false; }
  L.loading = true; render();
  try {
    var res = L.chat ? await S.B.files(L.chat, L.type, more ? L.cursor : null, L.q) : await S.B.recent(L.type, more ? L.cursor : null, L.q);
    L.items = more ? L.items.concat(res.items) : res.items; L.cursor = res.cursor; L.done = res.done; sortItems(L.items);
  } catch (e) { toast(errText(e)); L.done = true; }
  L.loading = false; render();
}
function sortItems(a) { if (S.sort === 'name') a.sort(function (x, y) { return x.name.localeCompare(y.name, 'ru'); }); else if (S.sort === 'size') a.sort(function (x, y) { return y.size - x.size; }); else a.sort(function (x, y) { return y.date - x.date; }); }
function openList(spec) { var c = { s: 'list', L: { title: spec.title, chat: spec.chat || null, type: spec.type || 'doc', q: spec.q || '', items: [], cursor: null, done: false, loading: false } }; S.nav.push(c); S.sel = {}; loadList(c, false); }
var thumbQ = [], thumbBusy = 0;
function loadThumbs() {
  document.querySelectorAll('[data-thumb]').forEach(function (el) {
    var k = el.getAttribute('data-thumb'), it = S.byKey[k]; if (!it) return;
    if (S.thumbs[k]) { el.style.backgroundImage = 'url(' + S.thumbs[k] + ')'; return; }
    if (S.thumbs[k] === false || el.__q) return; el.__q = 1; thumbQ.push([el, it, k]); pump();
  });
}
function pump() {
  while (thumbBusy < 3 && thumbQ.length) {
    (function (j) { thumbBusy++; Promise.resolve(S.B.thumb(j[1])).then(function (b) { if (b) { S.thumbs[j[2]] = URL.createObjectURL(b); if (document.contains(j[0])) j[0].style.backgroundImage = 'url(' + S.thumbs[j[2]] + ')'; } else S.thumbs[j[2]] = false; }).catch(function () { S.thumbs[j[2]] = false; }).then(function () { thumbBusy--; pump(); }); })(thumbQ.shift());
  }
}

/* ---------- отрисовка ---------- */
var lastKey = '';
function render() {
  var c = cur();
  if (c.s === 'viewer' && c.painted && document.getElementById('vbody')) return;
  var key = c.s + S.nav.length, sc = document.querySelector('.scroll'), top = sc && key === lastKey ? sc.scrollTop : 0;
  document.body.setAttribute('data-theme', S.theme);
  $('#app').innerHTML = SCREENS[c.s](c);
  var n = document.querySelector('.scroll'); if (n && top) n.scrollTop = top; lastKey = key;
  if (c.s === 'viewer' && !c.painted) { c.painted = 1; paintViewer(c); }
  if (c.s === 'home') loadCounts();
  loadThumbs(); loadAvatars();
  if (window.Native && Native.bars) { var col = { a: '#F6F8FC', b: '#0E1116', c: '#F2F2EE' }[S.theme]; Native.bars(c.s === 'viewer' ? '#0C0C0E' : col, c.s !== 'viewer' && S.theme !== 'b'); }
}

/* ---------- действия ---------- */
function srcList(src) { var c = cur(); return src === 'recent' ? S.recent.items : (c.L ? c.L.items : []); }
var ACT = {
  none: function () {},
  back: function () { back(); },
  nav: function (el) {
    var t = el.dataset.t; S.nav = S.nav.slice(0, 1); S.sel = {};
    if (t === 'home') { if (!S.recent.loaded && !S.recent.loading) loadRecent(false, true); else render(); return; }
    if (t === 'saved') { var sv = S.chats.filter(function (x) { return x.kind === 'saved'; })[0]; if (sv) openList({ title: sv.name, chat: sv, type: 'doc' }); else toast('Избранное не найдено'); return; }
    if (t === 'search') { go('search', { L: {} }); return; }
    go(t);
  },
  pinopen: function (el) { var ch = chatById(el.dataset.id); if (!ch) return; S.nav = S.nav.slice(0, 1); S.sel = {}; openList({ title: ch.name, chat: ch, type: 'doc' }); },
  pintoggle: function (el) {
    var id = el.dataset.id, a = pinIds(), i = a.indexOf(id);
    if (i >= 0) a.splice(i, 1); else { if (a.length >= MAXPIN) { toast('Можно закрепить не больше ' + MAXPIN + ' чатов'); return; } a.push(id); }
    LS.set('tg_pins', JSON.stringify(a)); var c = cur(); if (c.painted != null) c.painted = 0; render();
  },
  chat: function (el) { var ch = S.chats[+el.dataset.i]; S.sel = {}; openList({ title: ch.name, chat: ch, type: 'doc' }); },
  coll: function (el) { var t = el.dataset.t, nm = { photo: 'Фото', video: 'Видео', doc: 'Документы', audio: 'Музыка' }[t]; S.sel = {}; openList({ title: nm, type: t }); },
  rtype: function (el) { S.recent.type = el.dataset.t; loadRecent(false, true); },
  rmore: function () { loadRecent(true); },
  'ltype-set': function (el) { var c = cur(); c.L.type = el.dataset.t; loadList(c, false); },
  ltype: function () { var c = cur(), i = TYPES.findIndex(function (t) { return t[0] === c.L.type; }); c.L.type = TYPES[(i + 1) % TYPES.length][0]; loadList(c, false); },
  lmore: function () { loadList(cur(), true); },
  'refresh-list': function () { loadList(cur(), false); },
  sort: function () { S.sort = { date: 'name', name: 'size', size: 'date' }[S.sort]; var c = cur(); if (c.L) sortItems(c.L.items); render(); },
  refresh: async function () { var c = cur(); if (c.s === 'list') { loadList(c, false); return; } S.counts = {}; await loadChats(true); loadRecent(false, true); },
  open: function (el) { var src = el.dataset.src, list = srcList(src); if (!list.length) return; go('viewer', { src: src, srcList: list.slice(), i: +el.dataset.i }); },
  secure: function () { LS.set('tg_secure', LS.get('tg_secure', '0') === '1' ? '0' : '1'); secureNow(false); render(); },
  pin: function () { Native.pinToggle(); },
  pinchg: function () { Native.pinChange(); },
  vzoom: function (el) { var c = cur(); if (c.pdf) c.pdf.zoom(+el.dataset.d); },
  vprev: function () { var c = cur(); if (c.i > 0) { cleanupViewer(c); c.i--; c.painted = 0; c.cache = null; render(); } },
  vnext: function () { var c = cur(); if (c.i < viewerList(c).length - 1) { cleanupViewer(c); c.i++; c.painted = 0; c.cache = null; render(); } },
  vsave: function () { var c = cur(), it = viewerItem(c); it.cache = c.cache; saveItems([it], false); },
  vopen: function () { var c = cur(), it = viewerItem(c); if (!window.Native) { toast('Открытие в других приложениях работает в Android-приложении'); return; } saveItems([it], true); },
  sel: function (el) { var it = srcList(el.dataset.src)[+el.dataset.i]; if (!it) return; if (S.sel[it.key]) delete S.sel[it.key]; else S.sel[it.key] = it; render(); },
  'sel-clear': function () { S.sel = {}; render(); },
  'sel-dl': function () { var a = Object.keys(S.sel).map(function (k) { return S.sel[k]; }); S.sel = {}; render(); saveItems(a, false); },
  theme: function (el) { S.theme = el.dataset.t; LS.set('tg_theme', S.theme); S.sel = {}; var want = S.theme === 'c' ? 'photo' : 'doc'; if (S.recent.type !== want) { S.recent.type = want; S.recent.items = []; S.recent.loaded = false; S.recent.cursor = null; S.recent.done = false; } render(); },
  chkupd: function () { S.upd = { state: 'wait', manual: 1 }; render(); Native.checkUpdate(false); },
  doupd: function () { S.upd = { state: 'wait', manual: 1, version: (S.upd || {}).version }; render(); Native.installUpdate(); },
  autoupd: function () { LS.set('tg_autoupd', LS.get('tg_autoupd', '1') === '1' ? '0' : '1'); render(); },
  clear: function () { Object.keys(S.thumbs).forEach(function (k) { if (S.thumbs[k]) { try { URL.revokeObjectURL(S.thumbs[k]); } catch (e) {} } }); S.thumbs = {}; toast('Кэш превью очищен'); },
  logout: async function () { try { await S.B.logout(); } catch (e) {} try { if (window.Native && Native.wipe) Native.wipe(); var th = LS.get('tg_theme', 'a'); localStorage.clear(); LS.set('tg_theme', th); } catch (e) {} LS.del('tg_session'); LS.del('tg_demo'); S.chats = []; S.counts = {}; S.recent = { type: 'doc', items: [], cursor: null, done: false, loading: false, loaded: false }; S.B = null; S.nav = [{ s: 'setup' }]; render(); },
  demo: function () { LS.set('tg_demo', '1'); start(); },
  'cancel-login': function () { if (S.login && S.login.reject) S.login.reject(new Error('cancel')); S.login = null; S.nav = [{ s: 'setup' }]; render(); }
};
var SUBMIT = {
  connect: function (f) {
    var id = f.aid.value.trim(), h = f.ahash.value.trim();
    if (!/^\d{3,}$/.test(id) || !/^[0-9a-f]{32}$/i.test(h)) { S.setupErr = 'api_id — цифры, api_hash — 32 символа из 0-9 и a-f'; render(); return; }
    S.setupErr = ''; LS.set('tg_api_id', id); LS.set('tg_api_hash', h); LS.del('tg_demo'); start(true);
  },
  'login-step': function (f) { var v = f.v.value.trim(); if (!v) return; var l = S.login; S.loginErr = ''; S.login = { step: 'wait' }; render(); l.resolve(v); },
  search: function (f) { var q = f.q.value.trim(); if (q.length < 2) { toast('Введите хотя бы 2 символа'); return; } S.sel = {}; if (cur().s === 'search') S.nav.pop(); openList({ title: 'Поиск: ' + q, type: 'doc', q: q }); }
};
document.addEventListener('click', function (e) {
  var el = e.target.closest('[data-act]'); if (!el || el.disabled) return;
  var f = ACT[el.dataset.act]; if (f) { if (el.tagName === 'A') e.preventDefault(); f(el, e); }
  if (el.tagName === 'A' && el.getAttribute('href') && el.dataset.act === 'none') { /* внешняя ссылка */ e.preventDefault(); window.location.href = el.getAttribute('href'); }
});
document.addEventListener('submit', function (e) { var f = e.target.closest('[data-submit]'); if (!f) return; e.preventDefault(); var h = SUBMIT[f.dataset.submit]; if (h) h(f); });
document.addEventListener('input', function (e) { if (e.target.dataset.input === 'chatq') { var c = cur(); c.q = e.target.value; var pos = e.target.selectionStart; render(); var i = document.querySelector('[data-input=chatq]'); if (i) { i.focus(); i.setSelectionRange(pos, pos); } } });

/* ---------- запуск ---------- */
function askStep(step) { return new Promise(function (resolve, reject) { S.login = { step: step, resolve: resolve, reject: reject }; if (cur().s !== 'login') S.nav = [{ s: 'login' }]; render(); }); }
async function afterAuth() {
  if (S.B.loadMe) await S.B.loadMe();
  S.recent.type = S.theme === 'c' ? 'photo' : 'doc';
  S.nav = [{ s: 'home' }]; render();
  await loadChats(true); render();
  loadRecent(false, true);
}
async function start(fresh) {
  if (LS.get('tg_demo', '')) { S.B = Demo(); await afterAuth(); return; }
  var id = LS.get('tg_api_id', ''), h = LS.get('tg_api_hash', '');
  if (!id || !h) { S.nav = [{ s: 'setup' }]; render(); return; }
  S.nav = [{ s: 'login' }]; S.login = { step: 'wait' }; render();
  try {
    S.B = Real();
    var ok = await S.B.init(id, h);
    if (!ok) {
      await S.B.login(askStep, function (e) { var m = errText(e); if (/cancel/.test(m)) return true; S.loginErr = m; if (/API_ID_INVALID/.test(String(e && e.errorMessage || e))) { S.setupErr = m; S.nav = [{ s: 'setup' }]; render(); return true; } if (S.login && S.login.step) { S.login = { step: 'wait' }; } render(); return false; });
    }
    if (S.nav[0].s === 'setup') return;
    await afterAuth();
  } catch (e) {
    var m = errText(e); if (/cancel/.test(m)) return;
    S.setupErr = 'Не удалось войти: ' + m; S.B = null; S.nav = [{ s: 'setup' }]; render();
  }
}
window.__pin = function (st) { if (st === 'on') toast('Код включён: приложение спросит его при запуске и после выхода из приложения'); else if (st === 'off') toast('Код выключен'); if (cur().s === 'settings') { S.nav[S.nav.length - 1].painted = 0; render(); } };
window.__upd = function (o) {
  var manual = S.upd && S.upd.manual; S.upd = o; if (manual) o.manual = 1;
  if (cur().s === 'settings') render();
  if (o.state === 'installing') toast('Обновление ' + (o.version || '') + ' скачано: подтвердите установку', false);
  else if (o.state === 'perm') toast('Разрешите этому приложению устанавливать обновления, потом вернитесь назад', false);
  else if (o.state === 'ready' && !manual) toast('Есть новая версия ' + (o.version || '') + ': Настройки → Обновления', false);
  else if (manual && o.state === 'none') toast('Установлена последняя версия');
  else if (manual && o.state === 'error') toast('Обновление не получилось: ' + (o.error || ''));
};
if (/[?&]test=1/.test(location.search)) window.__T = { Real: Real, Demo: Demo, S: S, LS: LS };
window.addEventListener('DOMContentLoaded', function () {
  secureNow(false); render(); start();
  if (window.Native && Native.checkUpdate && LS.get('tg_autoupd', '1') === '1') {
    var last = +LS.get('tg_updchk', '0');
    if (Date.now() - last > 6 * 3600e3) { LS.set('tg_updchk', String(Date.now())); setTimeout(function () { Native.checkUpdate(true); }, 3000); }
  }
});
})();
