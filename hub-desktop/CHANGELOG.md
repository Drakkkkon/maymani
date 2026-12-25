# Мои сайты 1.0.0

- Две страницы: «Программы» и «Обновления». Остальное убрано под шестерёнку.
- Одна программа, одна установленная версия, один ярлык. Папка программы больше не меняется от версии к версии.
- Единый подписанный указатель актуальных версий. Подпись, размер и SHA-256 проверяются до установки.
- «Обновить» и «Обновить всё» работают без распаковки архивов. Обрыв связи не страшен: скачивание продолжается с того же места.
- Возврат к прежней версии из карточки программы.
- Прежний Hub сохраняется целиком и открывается из настроек.

# Hub 0.6.5

- Автоматическая загрузка четырёх частей Allegro 24.1 с Google Диска и проверка SHA-256.
- Передача APK по Wi-Fi через QR-код или уже подключённый беспроводной ADB.

# Hub 0.6.4

- Новый дизайн страницы «Телефон», выбор ZIP и прогресс передачи.

# Hub 0.6.3

- Синхронизация музыкальных ZIP по Wi-Fi с Allegro 24.1.

# Hub 0.6.2

- На странице «Платформы» появились снимки версий. Нажмите на миниатюру, чтобы открыть кадр.
- В карточке Аллегро v23 Keys15 доступны три кадра из Godot, список изменений и переход к сборке APK на сайте.

# Hub 0.6.1

- Добавлена страница «Платформы» с историей Android, iPad, веб-версий и исходников из «Моё_Сайты».
- Поиск по проекту, названию файла, версии и журналу изменений. Фильтры по платформе и проекту.
- Для Аллегро на iPad доступны девять выпусков от 0.1.0 до 0.3.1 и сборка IPA на сайте.
- Закрытые и отсутствующие архивы помечены отдельно.

# Hub 0.6.0

- Hub SDK 1.0.0: verified manifests/downloads, local notifications, strictly allowlisted diagnostic records.
- New Diagnostics page with filters, tray alerts, local opt-out, explicit report preview and copy.
- Tracks launch failures, nonzero exit codes (not necessarily crashes), installation, update and catalog failures.
- Existing Fluent interface, icons, user data and reversible desktop shortcut import retained.
- Release blocked until unit tests, installed Windows smoke, real screenshots and artifact checks pass.
