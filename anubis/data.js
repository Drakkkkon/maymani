/* Анубис: все числа игры в одном месте */
window.DATA = (function () {
'use strict';
var BUILD = [
  { id: 'farm', name: 'Поле у Нила', desc: '+1 зерна/с за уровень', cost: { grain: 15 }, out: { grain: 1 } },
  { id: 'quarry', name: 'Каменоломня', desc: '+0,5 камня/с за уровень', cost: { grain: 40 }, out: { stone: 0.5 } },
  { id: 'house', name: 'Дом из кирпича', desc: '+4 места для жителей', cost: { grain: 30, stone: 10 } },
  { id: 'market', name: 'Рынок', desc: '+0,3 золота/с за уровень', cost: { grain: 90, stone: 50 }, out: { gold: 0.3 } },
  { id: 'granary', name: 'Амбар', desc: '+5% зерна за уровень', cost: { grain: 120, stone: 80 } },
  { id: 'temple', name: 'Храм', desc: '+0,2 веры/с за уровень', cost: { stone: 160, gold: 40 }, out: { faith: 0.2 } },
  { id: 'barracks', name: 'Казармы', desc: 'Открывают войско, +3% силы за уровень', cost: { stone: 100, gold: 20 } }
];
var UNITS = [
  { id: 'spear', name: 'Копейщик', power: 2, cost: { grain: 50, gold: 5 }, need: 1 },
  { id: 'bow', name: 'Лучник', power: 5, cost: { grain: 110, gold: 16 }, need: 2 },
  { id: 'chariot', name: 'Колесница', power: 18, cost: { grain: 320, gold: 70 }, need: 4 },
  { id: 'elephant', name: 'Боевой слон', power: 70, cost: { grain: 1500, gold: 350 }, need: 10 }
];
var RAIDS = [
  { id: 'bandits', name: 'Разбойники пустыни', img: 'scorpion', power: 10, time: 30, loot: { gold: 40, stone: 60 } },
  { id: 'oasis', name: 'Нубийский оазис', img: 'jackal', power: 45, time: 90, loot: { gold: 150, grain: 600 } },
  { id: 'tomb', name: 'Гробница забытого царя', img: 'osiris', power: 130, time: 180, loot: { gold: 500, faith: 80 } },
  { id: 'sea', name: 'Народы моря', img: 'sphinx', power: 400, time: 360, loot: { gold: 2000, stone: 3000, faith: 200 } },
  { id: 'apep', name: 'Змей Апоп', img: 'snake', power: 1200, time: 600, loot: { gold: 9000, faith: 1500 } }
];
/* need: {pyr: ярусов всего, lands: земель, p: достроенная пирамида} */
var GODS = [
  { id: 'anubis', name: 'Анубис', desc: 'Нажатие +50%', base: 15 },
  { id: 'ra', name: 'Ра', desc: 'Все постройки +10%', base: 30 },
  { id: 'bastet', name: 'Бастет', desc: 'Жители приходят на 50% быстрее', base: 20 },
  { id: 'horus', name: 'Гор', desc: 'Сила войска +20%', base: 40 },
  { id: 'osiris', name: 'Осирис', desc: 'Добыча без вас +10% (всё равно не дольше часа)', base: 50 },
  { id: 'isis', name: 'Исида', desc: 'Вера +20%', base: 40, need: { pyr: 3 } },
  { id: 'thoth', name: 'Тот', desc: 'Опыт умений +25%', base: 40, need: { pyr: 5 } },
  { id: 'hapi', name: 'Хапи', desc: 'Зерно +20%', base: 60, need: { pyr: 8 } },
  { id: 'khnum', name: 'Хнум', desc: 'Камень +20%', base: 80, need: { pyr: 13 } },
  { id: 'hathor', name: 'Хатхор', desc: 'Золото +20%', base: 100, need: { lands: 4 } },
  { id: 'ptah', name: 'Птах', desc: 'Постройки дешевле на 2%', base: 120, need: { p: 'djoser' } },
  { id: 'set', name: 'Сет', desc: 'Военная добыча +20%', base: 150, need: { lands: 10 } },
  { id: 'montu', name: 'Монту', desc: 'Сила войска +15%', base: 200, need: { lands: 18 } },
  { id: 'sekhmet', name: 'Сехмет', desc: 'Отряд быстрее на 2%', base: 200, need: { p: 'bent' } },
  { id: 'sobek', name: 'Собек', desc: 'Дань с земель +15%', base: 250, need: { lands: 25 } },
  { id: 'maat', name: 'Маат', desc: 'Пирамиды дешевле на 1,5%', base: 300, need: { p: 'red' } },
  { id: 'amun', name: 'Амон', desc: 'Всё производство +10%', base: 800, need: { p: 'kheops' } }
];
var PHASES = [
  { name: 'Фундамент', mix: { stone: 1, grain: 1.5 }, req: 'quarry' },
  { name: 'Каменная кладка', mix: { stone: 1.6, grain: 1.2, gold: 0.25 }, req: 'house' },
  { name: 'Внутренние покои', mix: { stone: 1, gold: 0.8, faith: 0.07 }, req: 'temple' },
  { name: 'Облицовка и вершина', mix: { stone: 1.4, gold: 1.2, faith: 0.12 }, req: 'market' }
];
/* tiers — ярусы по этапам; bonus — за каждый ярус; done — награда за всю пирамиду */
var PYRS = [
  { id: 'djoser', name: 'Пирамида Джосера', tiers: [3, 5, 3, 2], bonus: { all: 0.05 }, text: '+5% ко всему за ярус', done: { all: 0.2 }, doneText: '+20% ко всему', req: [0, 0, 0], lands: 0 },
  { id: 'bent', name: 'Ломаная пирамида', tiers: [3, 6, 3, 3], bonus: { stone: 0.06 }, text: '+6% камня за ярус', done: { tap: 1 }, doneText: 'нажатие вдвое сильнее', req: [5, 4, 3], lands: 0 },
  { id: 'red', name: 'Красная пирамида', tiers: [4, 6, 4, 3], bonus: { grain: 0.06 }, text: '+6% зерна за ярус', done: { faith: 0.5 }, doneText: '+50% веры', req: [12, 8, 7], lands: 3 },
  { id: 'kheops', name: 'Пирамида Хеопса', tiers: [4, 8, 5, 3], bonus: { all: 0.06 }, text: '+6% ко всему за ярус', done: { all: 0.5 }, doneText: '+50% ко всему и право на новую династию', req: [25, 15, 14], lands: 8 },
  { id: 'khefren', name: 'Пирамида Хефрена и Сфинкс', tiers: [4, 8, 5, 4], bonus: { army: 0.05 }, text: '+5% силы войска за ярус', done: { army: 1 }, doneText: 'Сфинкс: сила войска вдвое', req: [40, 25, 22], lands: 16 },
  { id: 'menkaure', name: 'Пирамида Микерина', tiers: [5, 9, 6, 4], bonus: { gold: 0.05, faith: 0.05 }, text: '+5% золота и веры за ярус', done: { all: 1 }, doneText: 'всё производство вдвое', req: [60, 40, 35], lands: 30 }
];
return { BUILD: BUILD, UNITS: UNITS, RAIDS: RAIDS, GODS: GODS, PHASES: PHASES, PYRS: PYRS };
})();
