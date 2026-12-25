# Клик 2.0

Спокойная idle-игра для Android. Чистая Java и Canvas, без движка и сторонних библиотек.

| Что | Где |
| --- | --- |
| Правила игры | `Economy.java` (без Android), таблицы и тексты — `Content.java` |
| Экран | `GameView.java`, строки страницы «Мир» — `World.java`, цвета — `Theme.java`, подсказка внизу — `Goals.java`, программы чтения с экрана — `Access.java` |
| Сохранения | `SaveFile.java` (файл, копии, код переноса, время), `Store.java` (JSON и перенос из 0.4.2), `Keeper.java` (копии, перенос и аккаунт, общий для Android и Windows). Описание — `SAVES.md` |
| Облако | `Cloud.java` (сеть), `CloudSync.java` (правила и конфликты), `firebase/klik2.rules.json` (предлагаемые правила, не применены) |
| Окно и диалоги Android | `MainActivity.java` |
| Перевод | `L.java`, `En.java`: ключ — русский текст |
| Числа, дневник, разбор дохода | `Fmt.java`, `History.java`, `Report.java` |
| Симулятор баланса | `sim/` (`lab.sh` — опыты), результаты — `BALANCE.md` |
| Windows | `../klikwin`: те же файлы игры и свой экран, проверка — `../klikwin/ci/window.py` |
| Проверка на эмуляторах | `ci/device.py`, запускается в GitHub Actions (`klik2.yml`) |
| Google Play | `store/`, подпись — `SIGNING.md`, чужие материалы — `LICENSES.md` |

Сборка: JDK 17 или новее, Android SDK 36, Gradle 8.14.

```
gradle -p klik testSiteReleaseUnitTest     # тесты
gradle -p klik assembleSiteRelease         # APK для сайта, ставится поверх 0.2–0.4.2
gradle -p klik bundlePlayRelease           # AAB для Google Play, без подписи
```

Программа для Windows собирается из этой же ветки: `klikwin/build.sh`, готовый архив делает GitHub Actions. Прошлая 0.4.2 остаётся в ветке `klik`.

Обновление и откат — `UPDATE.md`.
