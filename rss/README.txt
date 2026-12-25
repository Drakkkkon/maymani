Мое_лента 2.0.1 — RSS-читалка для Windows, телефона и браузера.
Рабочая ветка: lenta-2.0. На main и на сайте остаётся 1.5.0, её копия: ветка backup/lenta-1.5.0.
Сайт: https://drakkkkon.github.io/maymani/rss/   Архивы версий: ветка archives, папка rss/.

Как устроено
  Одна страница для всех устройств. Подписки и настройки: localStorage. Статьи, заметки, поиск: SQLite (vendor/sqlite3) внутри браузера, db-worker.js.
  core.js — подписки, загрузка, разбор RSS/Atom/JSON Feed. app.js — лента. reader.js — чтение. pages.js — подписки, заметки, статистика, настройки.
  rules.js — фильтры, слова, запросы поиска. paper.js — «Моя газета». ai.js — локальный ИИ. sync.js — аккаунт, копии, перенос. start.js — запуск и расписание.
  feedlite.js, games.js — общие правила для push-службы и Android, их идентификаторы записей менять нельзя.
  win.js + windows/ — программа для Windows (C#, .NET Framework 4.8, WebView2): прямая загрузка лент, картинки на диске, трей, уведомления, обновление, PDF.
  Приложение Android: папка android/ (открывает сайт), сборка android/build.sh. Ключ подписи в репозиторий не класть.

Новая версия
  VERSION в core.js, CACHE в sw.js, номер в windows/Program.cs, windows/app.manifest и windows/setup.iss.
  Сборка и проверки: .github/workflows/lenta-windows.yml. Слова «[долгая проверка]» в описании коммита запускают прогон на 3 часа.
  Готовый установщик положить в archives/rss/ под именем Moe_lenta_v<версия>.exe (файлы *_Setup_* уходят в LFS, и программа получит указатель вместо файла), затем обновить rss/update_win.json на main (version, url, sha256, notes): по нему программа узнаёт об обновлении.

Проверки (tools/lenta)
  unit_test.mjs — правила; ui_test.mjs win|web — сценарии в Chrome; win_test.mjs — настоящая программа в Windows; setup_test.ps1 — установщик;
  tabs_test.mjs — передача базы между вкладками сайта, 40 раз подряд; backup15_test.mjs — файл копии 1.5;
  load_test.mjs — 500 подписок и 100 000 статей; sync_test.mjs — обмен 1.5 и 2.0; ai_test.mjs — настоящие модели Ollama.

Сторонние библиотеки: SQLite WASM 3.55.0 (public domain), @mozilla/readability 0.6.0 (Apache-2.0), Fluent UI System Icons (MIT), Microsoft WebView2 SDK 1.0.3240.44 (лицензия Microsoft).
Push-уведомления: .github/workflows/lenta-push.yml и .github/lenta-push/send.js, настройки в секрете LENTA_PUSH.
