# Клик 2.0

Спокойная idle-игра для Android. Чистая Java и Canvas, без движка и сторонних библиотек.

| Что | Где |
| --- | --- |
| Правила игры | `Economy.java` (без Android), таблицы и тексты — `Content.java` |
| Экран | `GameView.java`, строки страницы «Мир» — `World.java`, цвета — `Theme.java`, подсказка внизу — `Goals.java` |
| Сохранения | `SaveFile.java` (файл, копии, код переноса, время), `Store.java` (JSON и перенос из 0.4.2) |
| Окно, диалоги, облако | `MainActivity.java`, `Cloud.java` |
| Перевод | `L.java`, `En.java`: ключ — русский текст |
| Числа и график | `Fmt.java`, `History.java` |
| Симулятор баланса | `sim/`, результаты — `BALANCE.md` |
| Проверка на эмуляторах | `ci/device.py`, запускается в GitHub Actions (`klik2.yml`) |
| Google Play | `store/`, подпись — `SIGNING.md`, чужие материалы — `LICENSES.md` |

Сборка: JDK 17 или новее, Android SDK 36, Gradle 8.14.

```
gradle -p klik testSiteReleaseUnitTest     # тесты
gradle -p klik assembleSiteRelease         # APK для сайта, ставится поверх 0.2–0.4.2
gradle -p klik bundlePlayRelease           # AAB для Google Play, без подписи
```

Программа для Windows (`klikwin/`) остаётся на 0.4.2 и собирается из ветки `klik`: с кодом 2.0 она пока не совмещена.
