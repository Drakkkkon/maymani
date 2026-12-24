'use strict';
/* Разбор лент без DOMParser: нужен фоновой части сайта и сервису push-уведомлений. */
(function (root) {
  const ent = {amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' '};
  const decode = s => String(s || '').replace(/&(#x[0-9a-f]+|#\d+|\w+);/gi, (m, c) => {
    if (c[0] !== '#') return ent[c] ?? m;
    const n = c[1].toLowerCase() === 'x' ? parseInt(c.slice(2), 16) : +c.slice(1);
    return n <= 0x10ffff ? String.fromCodePoint(n) : m;
  });
  const text = s => decode(String(s || '').replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g, '$1')).replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim();
  const tag = (block, name) => (block.match(new RegExp('<' + name + '(?:\\s[^>]*)?>([\\s\\S]*?)</' + name + '>', 'i')) || [])[1] || '';
  const isGitHub = url => url.startsWith('https://api.github.com/');

  /* ---------- игры (с 1.5.0): Steam и Epic Games ---------- */
  const EPIC_FREE = 'https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions?locale=ru&country=KZ&allowCountries=KZ';
  const isGame = url => /^(game:(steam|epic):|epic:free$)/.test(url);
  const epicTitle = url => decodeURIComponent(url.slice('game:epic:'.length));
  const money = (value, currency) => (Math.round(value * 100) / 100).toLocaleString('ru-RU') + ' ' + (currency === 'KZT' ? '₸' : currency);
  // время Казахстана (UTC+5), чтобы телефон и сервер писали одинаково
  const when = iso => {
    const d = new Date(Date.parse(iso) + 5 * 3600000), two = n => String(n).padStart(2, '0');
    return two(d.getUTCDate()) + '.' + two(d.getUTCMonth() + 1) + ' в ' + two(d.getUTCHours()) + ':' + two(d.getUTCMinutes());
  };
  const norm = s => String(s).toLowerCase().replace(/ё/g, 'е').replace(/[^\p{L}\p{N}]+/gu, '');

  // Какой запрос нужен для игры. opts: key — ключ IsThereAnyDeal, id — номер игры там.
  function request(url, opts = {}) {
    if (url.startsWith('game:steam:')) return {url: 'https://store.steampowered.com/api/appdetails?appids=' + encodeURIComponent(url.slice(11)) + '&cc=kz&l=russian&filters=basic,price_overview'};
    // запрос с ключом идёт только напрямую, посредникам ключ не отдаём
    if (url.startsWith('game:epic:') && opts.key && opts.id) return {url: 'https://api.isthereanydeal.com/games/prices/v3?country=KZ&key=' + encodeURIComponent(opts.key), post: JSON.stringify([opts.id])};
    if (isGame(url)) return {url: EPIC_FREE};
    return {url};
  }

  function epicList(body, now = Date.now()) {
    const elements = JSON.parse(body).data.Catalog.searchStore.elements;
    return elements.map(e => {
      const flat = list => (list || []).flatMap(g => g.promotionalOffers || []);
      const price = (e.price || {}).totalPrice || {};
      const active = flat((e.promotions || {}).promotionalOffers).find(o => Date.parse(o.startDate) <= now && now < Date.parse(o.endDate));
      const next = flat((e.promotions || {}).upcomingPromotionalOffers).filter(o => Date.parse(o.startDate) > now).sort((a, b) => a.startDate.localeCompare(b.startDate))[0];
      const slug = String(((e.offerMappings || [])[0] || {}).pageSlug || (((e.catalogNs || {}).mappings || [])[0] || {}).pageSlug || e.productSlug || '').replace(/\/home$/, '');
      const images = e.keyImages || [];
      const image = images.find(i => i.type === 'OfferImageWide') || images.find(i => i.type === 'Thumbnail') || images[0];
      // в discountSetting указано, сколько процентов цены остаётся: 0 значит бесплатно
      const left = o => (o.discountSetting || {}).discountPercentage;
      const free = !!active && left(active) === 0 && price.discountPrice === 0;
      const cur = price.currencyCode || 'KZT';
      return {id: e.id, title: e.title, img: image ? image.url : '',
        link: slug ? 'https://store.epicgames.com/ru/' + (e.offerType === 'BUNDLE' ? 'bundles/' : 'p/') + slug : 'https://store.epicgames.com/ru/free-games',
        now: free ? 'free' : active && price.discountPrice < price.originalPrice ? 'sale' : '',
        price: money((price.discountPrice || 0) / 100, cur), full: money((price.originalPrice || 0) / 100, cur),
        start: active ? active.startDate : '', end: active ? active.endDate : '',
        next: next ? next.startDate : '', nextFree: !!next && left(next) === 0, mystery: /mystery game|тайная игра/i.test(e.title)};
    });
  }

  function parseGame(body, url) {
    const item = (id, title, text, link, img) => ({id, title, text, link, img: img || ''});
    if (url === 'epic:free') return epicList(body).filter(g => g.now === 'free' && !g.mystery)
      .map(g => item('free:' + g.id + ':' + g.start, '🎁 Бесплатно в Epic Games: ' + g.title, 'Можно забрать до ' + when(g.end) + '. Обычная цена ' + g.full + '.', g.link, g.img));
    if (url.startsWith('game:steam:')) {
      const app = url.slice(11), r = JSON.parse(body)[app];
      if (!r || !r.success) throw new Error('Steam не отдал сведения об игре');
      const d = r.data, p = d.price_overview, link = 'https://store.steampowered.com/app/' + app + '/';
      if (d.is_free) return [item('steam:' + app + ':free', '🎮 ' + d.name + ': бесплатная игра в Steam', '', link, d.header_image)];
      if (!p) return [item('steam:' + app + ':none', '🎮 ' + d.name + ': в Steam пока нет цены', '', link, d.header_image)];
      const price = money(p.final / 100, p.currency), full = money(p.initial / 100, p.currency);
      return [item('steam:' + app + ':' + p.final + ':' + p.initial,
        p.discount_percent ? '🔥 ' + d.name + ': скидка −' + p.discount_percent + '% в Steam, ' + price : '🎮 ' + d.name + ': ' + price + ' в Steam',
        p.discount_percent ? 'Было ' + full + ', стало ' + price + '.' : 'Скидки сейчас нет.', link, d.header_image)];
    }
    const name = epicTitle(url);
    if (body.trim()[0] === '[') {
      const found = JSON.parse(body)[0];
      const d = ((found || {}).deals || []).find(x => /epic/i.test((x.shop || {}).name));
      if (!d) return [item('itad:none', '🎮 ' + name + ': в Epic Games сейчас нет цены', 'По данным IsThereAnyDeal.', 'https://store.epicgames.com/ru/browse?q=' + encodeURIComponent(name))];
      const price = money(d.price.amount, d.price.currency), full = money(d.regular.amount, d.regular.currency);
      return [item('itad:' + d.price.amount + ':' + d.regular.amount,
        d.price.amount === 0 ? '🎁 ' + name + ': бесплатно в Epic Games' : d.cut ? '🔥 ' + name + ': скидка −' + d.cut + '% в Epic Games, ' + price : '🎮 ' + name + ': ' + price + ' в Epic Games',
        (d.cut ? 'Было ' + full + ', стало ' + price + '.' : 'Скидки сейчас нет.') + ' По данным IsThereAnyDeal.', d.url)];
    }
    // без ключа известны только игры из раздач и акций, которые публикует сам Epic
    const want = norm(name), list = epicList(body);
    const g = list.find(x => norm(x.title) === want) || (want.length > 4 ? list.find(x => norm(x.title).startsWith(want)) : null);
    const search = 'https://store.epicgames.com/ru/browse?q=' + encodeURIComponent(name);
    if (g && g.now === 'free') return [item('free:' + g.id + ':' + g.start, '🎁 ' + name + ': бесплатно в Epic Games', 'Можно забрать до ' + when(g.end) + '.', g.link, g.img)];
    if (g && g.now === 'sale') return [item('sale:' + g.id + ':' + g.start, '🔥 ' + name + ': скидка в Epic Games, ' + g.price, 'Было ' + g.full + '. До ' + when(g.end) + '.', g.link, g.img)];
    if (g && g.next && g.nextFree) return [item('soon:' + g.id + ':' + g.next, '⏳ ' + name + ': скоро бесплатно в Epic Games', 'С ' + when(g.next) + '.', g.link, g.img)];
    return [item('none', '🎮 ' + name + ': раздачи и акции в Epic Games пока не видно', 'Без ключа IsThereAnyDeal видны только игры из раздач и акций самого Epic.', search)];
  }

  function parse(body, url) {
    if (isGame(url)) return parseGame(body, url);
    if (url === 'hub:sites') {
      const hub = JSON.parse(body.slice(body.indexOf('{'), body.lastIndexOf('}') + 1));
      return hub.programs.flatMap(p => p.versions.map(v => ({id: p.id + '@' + v.v + '@' + v.date, title: p.name + ' ' + v.v,
        text: (v.items || []).join(' '), link: 'https://drakkkkon.github.io/maymani/' + p.page, date: Date.parse(v.date) || 0})))
        .sort((a, b) => b.date - a.date).slice(0, 40);
    }
    if (isGitHub(url)) return JSON.parse(body).map(r => ({id: r.html_url, title: r.name || r.tag_name, text: r.body || '', link: r.html_url}));
    if (!/<(rss|feed|rdf:RDF)[\s>]/i.test(body.slice(0, 3000))) throw new Error('не лента');
    return (body.match(/<(item|entry)(\s[^>]*)?>[\s\S]*?<\/\1>/gi) || []).slice(0, 60).map(b => {
      const links = b.match(/<link\s[^>]*>/gi) || [];
      const alt = links.find(l => /rel=["']alternate["']/i.test(l)) || links.find(l => !/rel=/i.test(l));
      const link = text(tag(b, 'link')) || decode((alt && alt.match(/href=["']([^"']+)["']/i) || [])[1]);
      const title = text(tag(b, 'title')) || 'Новая запись';
      // тот же идентификатор, что и на странице: guid или id, затем ссылка, затем заголовок
      const id = decode(tag(b, 'guid').replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g, '$1') || tag(b, 'id')).trim() || link || title;
      return {id, title, link, date: text(tag(b, 'pubDate') || tag(b, 'published') || tag(b, 'updated') || tag(b, 'dc:date')), text: text(tag(b, 'description') || tag(b, 'summary') || tag(b, 'content')).slice(0, 2000)};
    });
  }

  const matches = (item, words) => {
    const list = String(words || '').toLowerCase().split(',').map(w => w.trim()).filter(Boolean);
    const hay = (item.title + ' ' + item.text).toLowerCase();
    return !list.length || list.some(w => hay.includes(w));
  };

  const stopped = (item, stop) => {
    const list = String(stop || '').toLowerCase().split(',').map(w => w.trim()).filter(Boolean);
    const hay = (item.title + ' ' + item.text).toLowerCase();
    return list.some(w => hay.includes(w));
  };

  // Возвращает новые записи и обновляет seen. Первая проверка ленты только запоминает то, что уже есть.
  // У игр (game) запоминается только нынешнее состояние: та же скидка через месяц снова считается новой, слова не учитываются.
  function pick(seen, key, list, words, stop, game) {
    const old = seen[key];
    if (game) {
      seen[key] = list.map(i => i.id);
      return old ? list.filter(i => !old.includes(i.id) && !i.id.endsWith('none')) : [];
    }
    const known = new Set(old || []);
    const fresh = old ? list.filter(i => !known.has(i.id) && matches(i, words) && !stopped(i, stop)) : [];
    seen[key] = [...new Set([...list.map(i => i.id), ...known])].slice(0, 150);
    return fresh;
  }

  const api = {parse, pick, matches, stopped, isGitHub, isGame, request, epicList, when, EPIC_FREE};
  if (typeof module === 'object' && module.exports) module.exports = api; else root.FeedLite = api;
})(typeof self === 'object' ? self : globalThis);
