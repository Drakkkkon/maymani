"""Распознавание обложек книг локальной моделью Ollama (с картинками). Всё остаётся на вашем компьютере."""
import base64, json, urllib.error, urllib.request


class AiError(Exception):
    pass


PROMPT = ("Это фото книги (обложка, титул, оборот). Определи данные книги и верни ТОЛЬКО JSON с ключами: "
          "author (автор, «Фамилия И. О.»), title (название), publisher (издательство), year (год издания), language (язык), "
          "genre (жанр одним-двумя словами), binding (переплёт: твёрдый или мягкий). Если не видно — пустая строка.")


def parse_answer(text: str) -> dict:
    """Достаёт JSON из ответа модели (даже если вокруг есть лишний текст)."""
    a, b = text.find("{"), text.rfind("}")
    if a < 0 or b < a:
        raise AiError("Модель не вернула данные в нужном виде. Попробуйте другое фото или другую модель.")
    try:
        d = json.loads(text[a:b + 1])
    except ValueError:
        raise AiError("Не получилось прочитать ответ модели.")
    return {k: str(d.get(k, "") or "").strip() for k in ("author", "title", "publisher", "year", "language", "genre", "binding")}


def recognize(settings, image_paths, opener=urllib.request.urlopen) -> dict:
    model = settings["ollama_model"].strip()
    if not model:
        raise AiError("Не выбрана модель. Откройте Настройки и впишите название модели Ollama с поддержкой картинок (например llava или qwen2.5vl).")
    if not image_paths:
        raise AiError("У книги нет фото. Добавьте фото в «Товаровед (фотокабинет)».")
    images = [base64.b64encode(open(p, "rb").read()).decode() for p in image_paths[:3]]
    body = json.dumps({"model": model, "prompt": PROMPT, "images": images, "stream": False, "format": "json"}).encode()
    req = urllib.request.Request(settings["ollama_url"].rstrip("/") + "/api/generate", body, {"Content-Type": "application/json"})
    try:
        with opener(req, timeout=180) as r:
            data = json.loads(r.read().decode("utf-8"))
    except urllib.error.URLError:
        raise AiError("Ollama не отвечает. Запустите Ollama на этом компьютере и проверьте адрес в Настройках.")
    except (OSError, ValueError) as e:
        raise AiError(f"Ошибка связи с Ollama: {e}")
    if data.get("error"):
        raise AiError("Ollama: " + str(data["error"]))
    return parse_answer(data.get("response", ""))
