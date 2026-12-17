/* Дополнение к каталогу Мое_Сайты: Мира */
(function(){if(window.HUB && !HUB.programs.some(p=>p.id==='mira')) HUB.programs.unshift({
  "id": "mira",
  "name": "Мира — Local AI Companion",
  "page": "mira.html",
  "icon": "icons/mira.svg",
  "site": "mira.html",
  "blurb": "Мира 0.3 · Локальный ИИ-собеседник с памятью. Скачать для Windows, Android, планшета и iPhone.",
  "siteBlurb": "Мира 0.3 · Локальный ИИ-собеседник с памятью. Скачать для Windows, Android, планшета и iPhone.",
  "groups": {
    "win": "Windows x64",
    "android": "Android · телефон",
    "tablet": "Android · планшет",
    "ios": "iPhone · без подписи"
  },
  "versions": [
    {
      "v": "0.3.0",
      "name": "Android · телефон",
      "date": "2026-12-18",
      "group": "android",
      "kind": "apk",
      "file": "Mira-Android-arm64.zip",
      "size": 46209815,
      "sha256": "08287cbacd43b9ff8dffaab5ec2efa55107b0307aabecae542c87d25427c3f29",
      "url": "https://github.com/Drakkkkon/local-ai-companion/actions/runs/50157194471/artifacts/17166040368",
      "items": [
        "Распакуйте ZIP и установите APK на телефоне ARM64.",
        "Новый интерфейс со статичным персонажем. На устройствах пока не проверено.",
        "Архив GitHub Actions доступен владельцу приватного репозитория после входа; срок хранения — до 17 марта 2027 года."
      ]
    },
    {
      "v": "0.3.0",
      "name": "Windows",
      "date": "2026-12-18",
      "group": "win",
      "kind": "exe",
      "file": "Mira-Windows-x64.zip",
      "size": 60952409,
      "sha256": "e499e477e9fdc0f5975b01072231b13471e9f2d4c83cea6bfdc1661953814565",
      "url": "https://github.com/Drakkkkon/local-ai-companion/actions/runs/50157194471/artifacts/17165110550",
      "items": [
        "Распакуйте весь ZIP и запустите mira_companion.exe.",
        "Новый интерфейс со статичным персонажем. На устройствах пока не проверено.",
        "Архив GitHub Actions доступен владельцу приватного репозитория после входа; срок хранения — до 17 марта 2027 года."
      ]
    },
    {
      "v": "0.3.0",
      "name": "Android · планшет",
      "date": "2026-12-18",
      "group": "tablet",
      "kind": "apk",
      "file": "Mira-Tablet-arm64.zip",
      "size": 46209914,
      "sha256": "20847bd644e01c1ceae4e28bff5420346174e8fda70d1558f7f71a59990ca853",
      "url": "https://github.com/Drakkkkon/local-ai-companion/actions/runs/50157194471/artifacts/17164929066",
      "items": [
        "APK для планшета ARM64. Использует тот же идентификатор, что и телефонная версия.",
        "Новый интерфейс со статичным персонажем. На устройствах пока не проверено.",
        "Архив GitHub Actions доступен владельцу приватного репозитория после входа; срок хранения — до 17 марта 2027 года."
      ]
    },
    {
      "v": "0.3.0",
      "name": "iPhone · IPA без подписи",
      "date": "2026-12-18",
      "group": "ios",
      "kind": "ipa",
      "file": "Mira-iOS-unsigned.zip",
      "size": 28711260,
      "sha256": "8c7c2d3aafe91b1da6e8cace041b4aa8a3a76ddea1534dd421fcd30ee905f4b2",
      "url": "https://github.com/Drakkkkon/local-ai-companion/actions/runs/50157194471/artifacts/17164111647",
      "items": [
        "Перед установкой IPA потребуется подпись Apple.",
        "Новый интерфейс со статичным персонажем. На устройствах пока не проверено.",
        "Архив GitHub Actions доступен владельцу приватного репозитория после входа; срок хранения — до 17 марта 2027 года."
      ]
    },
    {
      "v": "0.2.0",
      "name": "Alpha · Windows",
      "date": "2026-12-18",
      "group": "win",
      "kind": "exe",
      "file": "Mira-Windows-x64.zip",
      "size": 60805613,
      "sha256": "d96e6e04de486e88b1d6e7f6fba12803662c34dd48f166765e2d136d3f71b2b4",
      "url": "https://github.com/Drakkkkon/local-ai-companion/actions/runs/50153287265/artifacts/17161308665",
      "items": [
        "Локальное общение, персонажи, текстовые игры и подтверждённая долговременная память.",
        "Модели GGUF приобретаются отдельно; доступно подключение к Ollama.",
        "Альфа: сборка и автоматические тесты прошли, запуск на устройствах ещё не проверен.",
        "Архив GitHub Actions доступен владельцу приватного репозитория после входа; срок хранения — до 17 марта 2027 года.",
        "Распакуйте ZIP целиком и запустите mira_companion.exe."
      ]
    },
    {
      "v": "0.2.0",
      "name": "Alpha · Android",
      "date": "2026-12-18",
      "group": "android",
      "kind": "apk",
      "file": "Mira-Android-arm64.zip",
      "size": 46063452,
      "sha256": "95061a25d92464222e359d3d3b6c90380c2f9d2bdbb6350ddc9915b7d105702a",
      "url": "https://github.com/Drakkkkon/local-ai-companion/actions/runs/50153287265/artifacts/17163111953",
      "items": [
        "Локальное общение, персонажи, текстовые игры и подтверждённая долговременная память.",
        "Модели GGUF приобретаются отдельно; доступно подключение к Ollama.",
        "Альфа: сборка и автоматические тесты прошли, запуск на устройствах ещё не проверен.",
        "Архив GitHub Actions доступен владельцу приватного репозитория после входа; срок хранения — до 17 марта 2027 года.",
        "Распакуйте ZIP и установите app-release.apk на ARM64-устройство."
      ]
    }
  ]
});})();