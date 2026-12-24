# Чужие материалы в «Клике»

| Что | Откуда | Лицензия |
| --- | --- | --- |
| Звуки `res/raw/sfx_*.wav` | Kenney.nl, Interface Sounds 1.0 | CC0 1.0, можно в любых целях, указывать автора не обязательно. Текст: `SOUNDS_LICENSE.txt` |
| Шрифт | Системный шрифт Android, в APK не входит | — |
| Значок, фигуры, питомцы | Свои, рисуются кодом (`tools/make_icon.py`, `GameView.java`) | Свои |

В APK нет сторонних библиотек: игра использует только сам Android.

Только для сборки и тестов, в APK не попадают: Android Gradle Plugin и Gradle (Apache 2.0), JUnit 4 (EPL 1.0), org.json (Public Domain).
