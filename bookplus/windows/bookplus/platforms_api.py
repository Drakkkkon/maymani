"""Карточки для Ozon и Wildberries, пост для Telegram. Отправка идёт только если введены ключи; на живых ключах не проверялась."""
import json, urllib.parse

from .markets import _http


def ozon_payload(books):
    items = []
    for b in books:
        items.append({"offer_id": b["code"], "name": f"{b['author']} {b['title']}".strip(), "price": str(int(b["price"] or 0)), "currency_code": "KZT",
                      "vat": "0", "description": b.get("condition", ""), "images": [], "attributes": [
                          {"complex_id": 0, "id": 4180, "values": [{"value": b["title"]}]}, {"complex_id": 0, "id": 4191, "values": [{"value": b["author"]}]},
                          {"complex_id": 0, "id": 4497, "values": [{"value": b.get("publisher", "")}]}, {"complex_id": 0, "id": 9048, "values": [{"value": b.get("year", "")}]}],
                      "genre": b.get("genre_ozon", "")})
    return {"items": items}


def wb_payload(books):
    return [{"subjectID": 0, "variants": [{"vendorCode": b["code"], "title": f"{b['title']}"[:60], "description": b.get("condition", ""),
                                           "brand": b.get("publisher", ""), "dimensions": {"length": 22, "width": 15, "height": 3},
                                           "characteristics": [{"id": 0, "name": "Автор", "value": b["author"]}, {"id": 0, "name": "Год", "value": b.get("year", "")}],
                                           "sizes": [{"price": int(b["price"] or 0), "skus": [b["code"]]}]}]} for b in books]


def send_ozon(settings, books, http=_http):
    if not (settings["ozon_client_id"] and settings["ozon_api_key"]):
        raise ValueError("Не введены ключи Ozon (Площадки → Ключи API).")
    h = {"Client-Id": settings["ozon_client_id"], "Api-Key": settings["ozon_api_key"], "Content-Type": "application/json"}
    return http("https://api-seller.ozon.ru/v3/product/import", h, ozon_payload(books))


def send_wb(settings, books, http=_http):
    if not settings["wb_token"]:
        raise ValueError("Не введён токен Wildberries (Площадки → Ключи API).")
    h = {"Authorization": settings["wb_token"], "Content-Type": "application/json"}
    return http("https://content-api.wildberries.ru/content/v2/cards/upload", h, wb_payload(books))


def telegram_send(settings, text, photo_path=None, http_post=None):
    """Отправка поста в канал или чат через Bot API. Возвращает ответ Telegram."""
    import urllib.request
    token, chat = settings["telegram_token"].strip(), settings["telegram_chat"].strip()
    if not token or not chat:
        raise ValueError("Не введены токен бота и номер чата (Площадки → Ключи API).")
    if photo_path:
        import mimetypes, uuid
        bd = uuid.uuid4().hex
        data = open(photo_path, "rb").read()
        parts = [f'--{bd}\r\nContent-Disposition: form-data; name="chat_id"\r\n\r\n{chat}\r\n', f'--{bd}\r\nContent-Disposition: form-data; name="caption"\r\n\r\n{text[:1000]}\r\n']
        body = "".join(parts).encode() + f'--{bd}\r\nContent-Disposition: form-data; name="photo"; filename="p.jpg"\r\nContent-Type: {mimetypes.guess_type(photo_path)[0] or "image/jpeg"}\r\n\r\n'.encode() + data + f"\r\n--{bd}--\r\n".encode()
        req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendPhoto", body, {"Content-Type": f"multipart/form-data; boundary={bd}"})
    else:
        body = urllib.parse.urlencode({"chat_id": chat, "text": text}).encode()
        req = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", body)
    with (http_post or urllib.request.urlopen)(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def _get(url, headers=None, timeout=10):
    import urllib.request
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def check(name, settings):
    """Проверка связи. Возвращает (получилось, сообщение по-русски)."""
    import urllib.error
    try:
        if name == "ozon":
            if not (settings["ozon_client_id"] and settings["ozon_api_key"]):
                return False, "Введите Client-Id и Api-Key"
            _http("https://api-seller.ozon.ru/v1/warehouse/list", {"Client-Id": settings["ozon_client_id"], "Api-Key": settings["ozon_api_key"]}, {}, 10)
            return True, "Ozon отвечает, ключи подходят"
        if name == "wb":
            if not settings["wb_token"]:
                return False, "Введите токен"
            _get("https://common-api.wildberries.ru/ping", {"Authorization": settings["wb_token"]})
            return True, "Wildberries отвечает, токен подходит"
        if name == "flip":
            if not settings["flip_sheet_url"]:
                return False, "Введите ссылку на таблицу"
            _get(settings["flip_sheet_url"])
            return True, "Таблица открывается"
        if name == "telegram":
            if not settings["telegram_token"]:
                return False, "Введите токен бота"
            d = json.loads(_get(f"https://api.telegram.org/bot{settings['telegram_token'].strip()}/getMe"))
            return bool(d.get("ok")), "Бот: @" + d.get("result", {}).get("username", "?")
        if name == "ollama":
            d = json.loads(_get(settings["ollama_url"].rstrip("/") + "/api/tags"))
            models = [m["name"] for m in d.get("models", [])]
            return True, "Ollama работает. Модели: " + (", ".join(models[:6]) or "пока нет")
    except urllib.error.HTTPError as e:
        return False, f"Площадка ответила ошибкой {e.code}: проверьте ключи"
    except Exception as e:
        return False, f"Нет связи: {e}"
    return False, "Неизвестная проверка"
