// Правила, поиск, чистка текста: без браузера.
import assert from 'node:assert/strict'; import {createRequire} from 'node:module'; import test from 'node:test';
const R = createRequire(import.meta.url)('../../rss/rules.js');
test('текст из HTML', () => { assert.equal(R.text('<p>Раз&nbsp;<b>два</b></p><script>x</script>&laquo;три&raquo;'), 'Раз два «три»'); assert.equal(R.text('&#x41;&#1078;&#xD800;'), 'Aж'); });
test('слова: часть и целиком', () => { assert(R.has('который', R.split('кот'))); assert(!R.has('который', R.split('=кот'))); assert(R.has('мой кот спит', R.split('=кот'))); assert(R.has('елка', R.split('Ёлка'))); });
test('правила', () => {
  const o = R.compile({stop: 'футбол', words: 'книга', rules: [{on: true, field: 'title', words: 'распродажа', act: 'hide', where: '*'}, {on: true, field: 'source', words: 'хабр', act: 'read', where: 'dir:d1'}, {on: false, field: 'any', words: 'выкл', act: 'fav'}]});
  assert.equal(R.apply({title: 'Книга недели', text: ''}, {}, o).important, 1); assert.equal(R.apply({title: 'a', text: 'про футбол'}, {}, o).hidden, 1);
  assert.equal(R.apply({title: 'a', text: 'распродажа'}, {}, o).hidden, 0); assert.equal(R.apply({title: 'Распродажа', text: ''}, {}, o).hidden, 1);
  assert.equal(R.apply({title: 'a', text: ''}, {title: 'Хабр', dirs: ['d1']}, o).read, 1); assert.equal(R.apply({title: 'a', text: ''}, {title: 'Хабр', dirs: ['d2']}, o).read, 0); assert.equal(R.apply({title: 'выкл', text: ''}, {}, o).fav, 0);
});
test('запрос поиска безопасен', () => { for (const q of ['"', '*', 'a" OR "b', 'NEAR(', "'; DROP TABLE articles;--", '-', '""', '-слово']) assert(!/DROP TABLE articles;|NEAR\(/.test(R.ftsQuery(q))); assert.equal(R.ftsQuery('издательства'), '("издательст"*)'); assert.equal(R.ftsQuery('"белый кит" -море'), '("белый кит") NOT "море"*'); });
