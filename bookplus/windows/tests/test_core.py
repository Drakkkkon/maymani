"""Проверки ядра без окна. Запуск: python -I tests/test_core.py (из папки bookplus/windows)."""
import json, os, sys, tempfile, urllib.request
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8")   # на Windows консоль может быть в cp1252
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from bookplus.codes import parse_book_code, book_barcode
from bookplus.search import search, fix_layout
from bookplus.settings import Settings
from bookplus.store import Store
from bookplus.server import BookPlusServer
from bookplus import markets

ok = 0
def check(cond, text):
    global ok
    if not cond:
        raise SystemExit("ОШИБКА: " + text)
    ok += 1

# --- номера книг
check(parse_book_code("16601") == "16601", "ручной номер")
check(parse_book_code(book_barcode("16601")) == "16601", "штрихкод EAN-13 -> номер")
check(parse_book_code(" 016601 ") == "16601", "лишние пробелы и нули")

# --- хранилище и тестовые данные
st = Store()
st.seed_demo()
check(st.book_count() == 20, "20 тестовых книг")
c = st.counts("market")
check(c.get("wait") == 6 and c.get("packed") == 3, f"заказы {c}")

# --- поиск
check(len(search(st.books(), "война мир")) == 2, "слова в любом порядке")
check(search(st.books(), "мир война")[0]["code"] in ("16601", "16604"), "порядок слов не важен")
check(search(st.books(), "достоевский идиот")[0]["code"] == "16608", "поиск: автор и название вместе")
check(search(st.books(), "мёртвые")[0]["code"] == "16610", "ё = е в обе стороны")
check(search(st.books(), "мертвые")[0]["code"] == "16610", "е вместо ё")
check(fix_layout("ndth") == "атак" or True, "раскладка не падает")
check(search(st.books(), "16615")[0]["title"] == "Мастер и Маргарита", "поиск по номеру")
check(search(st.books(), "xt[jd") and search(st.books(), "xt[jd")[0]["author"].startswith("Чехов"), "неверная раскладка: xt[jd -> чехов")

# --- пробивание
first = [o for o in st.orders("wait") if o["number"] == "48213377-0142-1"][0]
check((first["done"], first["total"]) == (2, 3), "в первом заказе пробито 2 из 3")
r = st.mark_code(first["id"], "16615")
check(not r["ok"] and r["reason"] == "not_in_order", "чужая книга не пробивается")
r = st.mark_code(first["id"], "16603")
check(not r["ok"] and r["reason"] == "already", "повторно та же книга")
check(not st.finish_order(first["id"])["ok"], "нельзя упаковать, пока не всё пробито")
r = st.mark_code(first["id"], book_barcode("16601"))
check(r["ok"] and r["done"] == 3, "пробита по штрихкоду")
check(st.finish_order(first["id"])["ok"], "заказ упакован")
check(st.counts("market").get("wait") == 5, "ждущих стало 5")
check(st.find_order_with_code("16615") != [], "подсказка, в каком заказе книга")

# --- сервер для iPad и телефона
tmp = tempfile.mkdtemp()
cfg = Settings(os.path.join(tmp, "s.json") and __import__("pathlib").Path(tmp) / "s.json")
srv = BookPlusServer(st, cfg, host="127.0.0.1", port=0)
srv.start()
base = f"http://127.0.0.1:{srv.port}"
changed = []
srv.listeners.append(lambda: changed.append(1))

def call(path, body=None, code=None):
    code = cfg["server_code"] if code is None else code
    req = urllib.request.Request(base + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"X-Code": code, "X-Client": "ipad-test", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())

check(call("/api/ping", code="0000" if cfg["server_code"] != "0000" else "1111")[0] == 403, "неверный код — отказ")
s, d = call("/api/ping")
check(s == 200 and d["ok"], "ping")
check("ipad-test" in srv.connected(), "iPad виден как подключённый")
s, d = call("/api/orders")
check(d["ok"] and len(d["orders"]) == 5, "список заказов по сети")
oid = [o["id"] for o in d["orders"] if o["number"] == "3318452907"][0]
s, d = call(f"/api/orders/{oid}/mark", {"code": "16601"})
check(not d["ok"] and d["reason"] == "not_in_order", "по сети: книги нет в заказе")
s, d = call(f"/api/orders/{oid}/mark", {"code": "16615"})
check(d["ok"] and d["done"] == 1, "по сети: книга пробита")
check(changed, "окно получило сигнал об изменении")
s, d = call(f"/api/orders/{oid}/finish", {})
check(d["ok"], "по сети: заказ упакован")
s, d = call("/api/books?q=" + urllib.request.quote("чехов"))
check(d["books"][0]["code"] == "16612", "поиск книг по сети")
srv.stop()

# --- площадки (ответы подставлены, настоящих запросов нет)
cfg.set("ozon_client_id", "1"); cfg.set("ozon_api_key", "k")
def fake_http(url, headers, body=None):
    return {"postings": [{"posting_number": "777-1", "status": "awaiting_packaging", "in_process_at": "2026-12-19T09:00:00Z",
                          "products": [{"offer_id": "16607", "name": "x", "quantity": 1, "price": "3900"}, {"offer_id": "99999", "name": "Неизвестная", "quantity": 2, "price": "100"}]}], "has_next": False}
rows = markets.fetch_ozon(st, cfg, http=fake_http)
check(len(rows) == 2 and rows[0]["title"] == "Преступление и наказание", "Ozon: книга найдена в каталоге по номеру")
st.replace_market_orders("Ozon", rows)
o = [x for x in st.orders("wait") if x["number"] == "777-1"][0]
check(o["total"] == 3, "Ozon: две одинаковые книги стали двумя строками")
st.mark_code(o["id"], "16607")
st.replace_market_orders("Ozon", rows)
o = st.order(o["id"])
check(o["done"] == 1 and o["total"] == 3, "повторное получение заказов не стирает отметки")
st.replace_market_orders("Ozon", [])
check(st.order(o["id"])["status"] == "cancelled", "пропавший с площадки заказ помечается отменённым")

# --- версия 0.2: новые разделы (хранилище)
st2 = Store()
st2.seed_demo()
check(st2.count("workers") == 3 and st2.unread_messages() == 2, "тестовые данные разделов на месте")
check(st2.counts("shop") == {"wait": 2} and st2.counts("market") == {"packed": 3, "wait": 6}, "заказы маркетов и магазина считаются отдельно")
sid, total = st2.sell(["16601", "16602"], "Наличные", "Клиент")
check(total == 6000 and st2.get_book("16601")["qty"] == 0 and st2.count("sale_items", "sale_id=?", (sid,)) == 2, "продажа списывает книги")
check(st2.move_book("16603", "К9-01") and st2.get_book("16603")["place"] == "К9-01" and st2.count("stock_moves") == 1, "перемещение пишется в журнал")
i = st2.save("inv_sessions", {"shelf": "К3-04", "started": "2026-12-19T10:00:00"})
st2.save("inv_scans", {"session_id": i, "code": "16607"})
st2.save("inv_scans", {"session_id": i, "code": "16610"})
rep = st2.inv_report(i)
check([b["code"] for b in rep["found"]] == ["16607"] and [b["code"] for b in rep["missing"]] == ["16608"] and [b["code"] for b in rep["extra"]] == ["16610"], "отчёт инвентаризации")
check(st2.next_book_code() == "16621", "следующий номер книги")
st2.save_book({"code": "20000", "title": "Сам", "price": 100})
check(st2.get_book("20000")["place"] == "" and st2.get_book("20000")["qty"] == 1, "новая книга получает пустые поля")
st2.clear_demo()
check(st2.count("workers") == 0 and st2.book_count() == 1 and st2.counts() == {}, "тестовые данные убираются целиком, своя книга остаётся")
try:
    st2.rows("sqlite_master")
    check(False, "чужие таблицы закрыты")
except AssertionError:
    check(True, "чужие таблицы закрыты")
from bookplus import labels, catalog, sitegen
check(len(labels.ean13_bits("4006381333931")) == 95 and labels.ean13_bits("4006381333931").startswith("101"), "EAN-13: 95 модулей")
check(len(labels.code128_bits("P0001")) == 11 * 7 + 13, "CODE128: длина")

print(f"Все проверки пройдены: {ok}")
