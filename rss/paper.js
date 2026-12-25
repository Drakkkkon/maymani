'use strict';
/* «Моя газета»: выпуск за период. Отбор простой и виден читателю, без рекомендаций. */
let edition = null, issue = null, issueRun = 0, issueNote = '';
const EDITIONS = [['morning', 'Утренний выпуск'], ['evening', 'Вечерний выпуск'], ['day', 'За сутки'], ['three', 'За три дня'], ['week', 'Итоги недели']];
function span(kind, now = new Date()) {
  const d0 = dayStart(now), t = now.getTime();
  return {morning: [d0 - 6 * 3600000, Math.min(t, d0 + 12 * 3600000)], evening: [d0 + 8 * 3600000, t], day: [t - DAY, t], three: [t - 3 * DAY, t], week: [t - 7 * DAY, t]}[kind];
}
const cut = (s, n) => { if (s.length <= n) return s; const p = s.slice(0, n), e = Math.max(p.lastIndexOf('. '), p.lastIndexOf('! '), p.lastIndexOf('? ')); return e > n * 0.5 ? p.slice(0, e + 1) : p.slice(0, p.lastIndexOf(' ')) + '…'; };
const topDir = f => dirPath(f?.dir)[dirPath(f?.dir).length - 1];
async function makeIssue(kind) {
  const [from, to] = span(kind), long = kind === 'week' || kind === 'three';
  const live = feeds.filter(f => isLive(f) && !isSpecial(f.url)).map(f => f.url);
  const all = live.length ? await DB.list({view: 'all', from, to, feeds: live, limit: 1500}) : [];
  const heads = groupStories(all), same = dups;
  const score = i => (i.important ? 60 : 0) + (same.get(i)?.length || 0) * 25 + (feedBy(i.feed)?.star ? 15 : 0) + (i.img || i.og ? 6 : 0) + (i.excerpt.length > 120 ? 4 : 0) + 10 * (i.date - from) / Math.max(1, to - from);
  const by = {}, ranked = heads.map(i => ({i, s: score(i)})).sort((a, b) => b.s - a.s).map(x => x.i).filter(i => (by[i.feed] = (by[i.feed] || 0) + 1) <= (long ? 8 : 4));
  const lead = ranked.find(i => (i.img || i.og) && i.excerpt.length > 100) || ranked.find(i => i.excerpt.length > 100) || ranked[0];
  const secs = new Map();
  for (const i of ranked) if (i !== lead) { const d = topDir(feedBy(i.feed)), k = d?.id || ''; if (!secs.has(k)) secs.set(k, {name: d?.name || 'Разное', n: d ? d.n ?? 0 : 1e6, list: []}); const s = secs.get(k); if (s.list.length < (long ? 12 : 7)) s.list.push(i); }
  return {kind, from, to, lead, same, secs: [...secs.values()].sort((a, b) => a.n - b.n), total: all.length};
}
const pic = i => { const u = i.img || i.og; return u && set.images ? `<img src="${esc(picUrl(https(u)))}" alt="" referrerpolicy="no-referrer">` : ''; };
const lede = (i, n) => { const t = i.excerpt.length > 316 ? cut(i.excerpt, 316) : i.excerpt; return t && !Rules.norm(t).startsWith(Rules.norm(i.title).slice(0, 50)) ? cut(t, n) : ''; };
const srcLine = (i, p) => `<p class="meta">${esc(srcName(i))}, ${new Date(i.date).toLocaleString('ru-RU', {day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit'})}${p.same.get(i)?.length ? ', об этом ещё ' + p.same.get(i).length : ''}</p>`;
const plink = i => `<a href="${esc(i.link)}" target="_blank" rel="noopener noreferrer">${esc(i.title)}</a>`;
function paperHtml(p) {
  const name = EDITIONS.find(e => e[0] === p.kind)[1], D = {day: 'numeric', month: 'long'};
  const when = p.kind === 'morning' || p.kind === 'evening' ? new Date(p.to).toLocaleDateString('ru-RU', {weekday: 'long', ...D, year: 'numeric'}) : new Date(p.from).toLocaleDateString('ru-RU', D) + ' – ' + new Date(p.to).toLocaleDateString('ru-RU', {...D, year: 'numeric'});
  const l = p.lead, lp = l && pic(l);
  return `<article class="paper" lang="ru"><header class="phead"><h1>Моя газета</h1><p><span>${esc(when)}</span><span>${name}</span><span>${plural(p.total, 'публикация', 'публикации', 'публикаций')} за период</span></p></header>
${issueNote ? `<div class="ainote">${issueNote}</div>` : ''}
${l ? `<section class="plead ${lp ? '' : 'nopic'}">${lp}<div><h2>${plink(l)}</h2><p>${esc(lede(l, 420))}</p>${srcLine(l, p)}</div></section>` : ''}
${p.secs.map(s => `<section class="psec"><h2>${esc(s.name)}</h2><div class="pcols">${s.list.map((i, n) => `<div class="pit"><div class="ph">${n % 3 === 0 ? pic(i) : ''}<h3>${plink(i)}</h3></div>${lede(i, 230) ? `<p>${esc(lede(i, 230))}</p>` : ''}${srcLine(i, p)}</div>`).join('')}</div></section>`).join('')}</article>`;
}
function pagePaper() {
  edition ??= new Date().getHours() < 14 ? 'morning' : 'evening';
  if (!issue || issue.kind !== edition) {
    const run = ++issueRun;
    makeIssue(edition).then(p => { if (run !== issueRun) return; issue = p; if (page === 'paper') render(); }, e => toast(e.message));
  }
  const bar = `<div class="pbar"><select id="edition" aria-label="Выпуск">${EDITIONS.map(([k, n]) => `<option value="${k}" ${k === edition ? 'selected' : ''}>${n}</option>`).join('')}</select><button data-p="pdf">${ic('pdf')}Сохранить PDF</button><button data-p="print">${ic('print')}Печать</button><button data-p="again">${ic('refresh')}Собрать заново</button>${aiReady() ? `<button data-p="ai">${ic('ai')}Сводка от ИИ</button>` : ''}</div>`;
  if (!issue || issue.kind !== edition) return bar + '<p class="meta">Собираю выпуск…</p>';
  if (!issue.lead) return bar + '<div class="empty"><h2>За это время публикаций нет</h2><p>Выберите другой выпуск или добавьте подписки.</p></div>';
  return bar + paperHtml(issue) + '<p class="meta">Как отбирается: сначала важное по вашим словам и правилам, потом то, о чём написали несколько источников, избранные источники и более свежее. Разделы повторяют ваши папки.</p>';
}
document.addEventListener('change', e => { if (e.target.id === 'edition') { edition = e.target.value; issueNote = ''; render(); } });
document.addEventListener('click', async e => {
  const b = e.target.closest('[data-p]'); if (!b) return;
  const file = () => 'Moya_gazeta_' + new Date(issue.to).toLocaleDateString('sv');
  const pics = () => Promise.all($$('.paper img').map(i => i.complete ? 0 : new Promise(r => { i.onload = i.onerror = r; setTimeout(r, 6000); })));
  if (b.dataset.p === 'again') { issue = null; issueNote = ''; return render(); }
  if (!issue?.lead) return;
  if (b.dataset.p === 'print') { await pics(); return window.Win ? Win.print() : print(); }
  // для PDF картинки уменьшаем до ширины печати, иначе файл весит десятки мегабайт
  const shrink = () => Promise.all($$('.paper img').map(async i => { try { const m = await createImageBitmap(await (await fetch(i.src)).blob()), w = Math.min(m.width, i.closest('.plead') ? 1100 : 640), c = document.createElement('canvas'); c.width = w; c.height = m.height * w / m.width; c.getContext('2d').drawImage(m, 0, 0, c.width, c.height); i.src = c.toDataURL('image/jpeg', 0.82); await i.decode(); } catch { /* останется как была */ } }));
  if (b.dataset.p === 'pdf') { b.disabled = true; await pics(); if (window.Win) await shrink(); if (window.Win) await Win.pdf(file()).catch(err => toast('Не получилось: ' + err.message)); else { toast('В окне печати выберите «Сохранить как PDF»'); const t = document.title; document.title = file(); print(); document.title = t; } b.disabled = false; return; }
  if (b.dataset.p === 'ai') { b.disabled = true; b.textContent = 'Готовлю сводку…'; const p = issue; try { const html = await aiDigest([p.lead, ...p.secs.flatMap(s => s.list.slice(0, 4))].slice(0, 24)); if (issue === p) issueNote = html; } catch (err) { toast('ИИ: ' + err.message); } if (page === 'paper') render(); }
});
document.addEventListener('error', e => { if (e.target.tagName === 'IMG' && e.target.closest('.paper')) { e.target.closest('.plead')?.classList.add('nopic'); e.target.remove(); } }, true);
