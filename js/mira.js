/* Дополнение к каталогу Мое_Сайты: Мира */
(function(){if(window.HUB && !HUB.programs.some(p=>p.id==='mira')) HUB.programs.unshift({
  "id": "mira",
  "name": "Мира — Local AI Companion",
  "page": "mira.html",
  "icon": "icons/mira.svg",
  "site": "https://mira-local-ai-companion.workspace-176834.chatgpt.site",
  "blurb": "Персональный локальный ИИ-собеседник для Windows и Android с памятью, персонажами и играми. iOS в планах.",
  "siteBlurb": "Локальный ИИ-компаньон: общение, память, ролевые игры. Windows и Android 0.2 Alpha.",
  "groups": {
    "win": "Windows x64",
    "android": "Android ARM64",
    "site": "Сайт и демонстрация"
  },
  "versions": [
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
    },
    {
      "v": "0.2.0",
      "name": "Сайт проекта",
      "date": "2026-12-18",
      "group": "site",
      "kind": "web",
      "openUrl": "https://mira-local-ai-companion.workspace-176834.chatgpt.site",
      "items": [
        "Интерактивная демонстрация персонажей с подготовленными ответами, описание проекта и загрузки. Сайт закрыт; требуется вход ChatGPT."
      ]
    }
  ]
});})();
