"""Заказы с площадок: Ozon, Wildberries, Flip. Ключи берутся из настроек.

Запросы перенесены из кассы «Букинист» (marketplace_service.py): Ozon v4/posting/fbs/list, WB api/v3/orders.
Настоящие ключи в этой версии ещё не проверялись."""
import csv, io, json
from datetime import datetime, timedelta, timezone
from urllib.request import Request, urlopen

from .codes import parse_book_code


def _http(url, headers, body=None, timeout=60):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = Request(url, data=data, headers={**headers, "Content-Type": "application/json"}, method="POST" if body is not None else "GET")
    with urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _row(store, order_id, offer, name, qty, when, price=0):
    code = parse_book_code(offer)
    b = store.get_book(code) if code else None
    return {"order_id": str(order_id), "code": code or str(offer), "author": b["author"] if b else "", "title": b["title"] if b else name,
            "place": b["place"] if b else "", "price": (b["price"] if b else price) or price, "qty": qty or 1, "ordered_at": when}


def wb_cancelled(supplier: str, wb: str) -> bool:
    return supplier == "cancel" or wb.startswith("cancel") or wb in ("declined_by_client", "defect", "canceled_by_client", "canceled")


def fetch_ozon(store, s, http=_http):
    cid, key = s["ozon_client_id"], s["ozon_api_key"]
    if not cid or not key:
        raise RuntimeError("не заданы Client-Id и API-Key Ozon")
    now = datetime.now(timezone.utc)
    since = now - timedelta(days=3)
    cursor, rows = "", []
    for _ in range(50):
        body = {"dir": "DESC", "filter": {"since": since.strftime("%Y-%m-%dT%H:%M:%SZ"), "to": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "status": "awaiting_packaging"},
                "limit": 100, "with": {"analytics_data": False, "barcodes": False, "financial_data": False}}
        if cursor:
            body["cursor"] = cursor
        data = http("https://api-seller.ozon.ru/v4/posting/fbs/list", {"Client-Id": cid, "Api-Key": key}, body)
        postings = data.get("postings") or []
        for p in postings:
            if p.get("status") != "awaiting_packaging":
                continue
            for pr in p.get("products", []):
                rows.append(_row(store, p.get("posting_number", ""), pr.get("offer_id", ""), pr.get("name", ""), pr.get("quantity", 1),
                                 p.get("in_process_at") or p.get("created_at") or "", pr.get("price", 0)))
        cursor = data.get("cursor") or ""
        if not data.get("has_next") or not postings or not cursor:
            break
    return rows


def fetch_wb(store, s, http=_http):
    token = s["wb_token"]
    if not token:
        raise RuntimeError("не задан токен Wildberries")
    since = int((datetime.now(timezone.utc) - timedelta(days=3)).timestamp())
    cursor, orders = 0, []
    while True:
        data = http(f"https://marketplace-api.wildberries.ru/api/v3/orders?limit=1000&next={cursor}&dateFrom={since}", {"Authorization": token})
        batch = data.get("orders", [])
        orders.extend(batch)
        nxt = int(data.get("next") or 0)
        if not batch or not nxt or nxt == cursor:
            break
        cursor = nxt
    ids = [int(o["id"]) for o in orders if o.get("id")]
    status = {}
    for i in range(0, len(ids), 1000):
        data = http("https://marketplace-api.wildberries.ru/api/v3/orders/status", {"Authorization": token}, {"orders": ids[i:i + 1000]})
        for st in data.get("orders", []):
            status[str(st.get("id"))] = (str(st.get("supplierStatus", "")).casefold(), str(st.get("wbStatus", "")).casefold())
    rows = []
    for o in orders:
        oid = str(o.get("id", ""))
        sup, wb = status.get(oid, ("", ""))
        if wb_cancelled(sup, wb) or sup != "new":
            continue
        rows.append(_row(store, oid, o.get("article") or o.get("vendorCode") or "", "", 1, o.get("createdAt") or "", (o.get("price") or 0) // 100))
    return rows


def fetch_flip(store, s, http=None):
    """Flip: заказы лежат в таблице Google «Заказы_Flip»; нужна ссылка на её CSV (Файл → Поделиться → Опубликовать в интернете)."""
    url = s["flip_sheet_url"]
    if not url:
        raise RuntimeError("не задана ссылка на таблицу Flip")
    with urlopen(Request(url), timeout=60) as r:
        text = r.read().decode("utf-8")
    table = list(csv.reader(io.StringIO(text)))
    if not table:
        return []
    head = {n: i for i, n in enumerate(table[0])}
    def cell(row, name):
        i = head.get(name)
        return row[i].strip() if i is not None and i < len(row) else ""
    rows = []
    for row in table[1:]:
        unit = cell(row, "ID единицы")
        if not unit:
            continue
        try:
            st = int(cell(row, "Код статуса") or 0)
        except ValueError:
            st = 0
        if st not in (1, 2):   # ждут нас: «Ожидает подтверждения» и «Ожидает отправки»
            continue
        r = _row(store, unit, cell(row, "Код книги"), cell(row, "Название"), 1, cell(row, "Дата заказа").replace(" ", "T"), cell(row, "Цена Flip") or 0)
        if not r["author"]:
            r["author"] = cell(row, "Автор")
        if not r["place"]:
            r["place"] = cell(row, "Место")
        rows.append(r)
    return rows


def fetch_all(store, s):
    """Возвращает (сколько заказов с каждой площадки, список ошибок)."""
    result, errors = {}, []
    for market, fn in (("Ozon", fetch_ozon), ("WB", fetch_wb), ("Flip", fetch_flip)):
        configured = {"Ozon": s["ozon_client_id"] and s["ozon_api_key"], "WB": s["wb_token"], "Flip": s["flip_sheet_url"]}[market]
        if not configured:
            continue
        try:
            rows = fn(store, s)
            store.replace_market_orders(market, rows)
            result[market] = len({r["order_id"] for r in rows})
        except Exception as exc:  # одна площадка не должна ломать остальные
            errors.append(f"{market}: {exc}")
    if result or errors:
        store.log("pc", "получены заказы: " + ", ".join(f"{k} {v}" for k, v in result.items()) + (" · ошибки: " + "; ".join(errors) if errors else ""))
    return result, errors
