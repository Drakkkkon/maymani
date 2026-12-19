"""Хранилище: книги, заказы маркетов, отметки «пробито». SQLite, один файл."""
import sqlite3, threading
from datetime import datetime

from .codes import parse_book_code
from .search import search as search_books

SCHEMA = """
CREATE TABLE IF NOT EXISTS books(code TEXT PRIMARY KEY, author TEXT, title TEXT, place TEXT, price INTEGER DEFAULT 0, cover TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY AUTOINCREMENT, market TEXT, number TEXT, created TEXT, status TEXT DEFAULT 'wait', note TEXT DEFAULT '', demo INTEGER DEFAULT 0, UNIQUE(market, number));
CREATE TABLE IF NOT EXISTS items(id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER, code TEXT, author TEXT, title TEXT, place TEXT, price INTEGER DEFAULT 0, packed INTEGER DEFAULT 0, packed_at TEXT DEFAULT '', packed_by TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, source TEXT, text TEXT);
CREATE INDEX IF NOT EXISTS ix_items_order ON items(order_id);
"""

DEMO_BOOKS = [
    ("16601", "Толстой Л. Н.", "Война и мир. Том 1", "К2-01", 3500, "#a35d5d"),
    ("16602", "Пушкин А. С.", "Капитанская дочка", "К2-02", 2500, "#7e9bb5"),
    ("16603", "Абай Кунанбаев", "Слова назидания", "К2-15", 4500, "#c9a66b"),
    ("16604", "Толстой Л. Н.", "Война и мир. Том 2", "К2-01", 3500, "#a35d5d"),
    ("16605", "Пушкин А. С.", "Евгений Онегин", "К2-02", 2800, "#6b8e6b"),
    ("16606", "Ауэзов М. О.", "Путь Абая. Том 1", "К2-16", 5200, "#8c6a4a"),
    ("16607", "Достоевский Ф. М.", "Преступление и наказание", "К3-04", 3900, "#5d6b8c"),
    ("16608", "Достоевский Ф. М.", "Идиот", "К3-04", 3600, "#7a5d8c"),
    ("16609", "Достоевский Ф. М.", "Братья Карамазовы", "К3-05", 4200, "#4a5a6b"),
    ("16610", "Гоголь Н. В.", "Мёртвые души", "К3-07", 2900, "#6b8e6b"),
    ("16611", "Гоголь Н. В.", "Ревизор", "К3-07", 1900, "#b58a4a"),
    ("16612", "Чехов А. П.", "Рассказы", "К3-11", 2600, "#7e9bb5"),
    ("16613", "Тургенев И. С.", "Отцы и дети", "К3-12", 2400, "#8c5d6b"),
    ("16614", "Лермонтов М. Ю.", "Герой нашего времени", "К3-13", 2300, "#5d8c8a"),
    ("16615", "Булгаков М. А.", "Мастер и Маргарита", "К4-01", 4800, "#3f4a5e"),
    ("16616", "Пастернак Б. Л.", "Доктор Живаго", "К4-02", 4100, "#8c7a5d"),
    ("16617", "Бунин И. А.", "Тёмные аллеи", "К4-03", 2700, "#5e3f4a"),
    ("16618", "Горький М.", "На дне", "К4-05", 1800, "#6b6b6b"),
    ("16619", "Шолохов М. А.", "Тихий Дон. Том 1", "К4-06", 4400, "#a38a5d"),
    ("16620", "Островский А. Н.", "Гроза", "К4-08", 1700, "#5d8c6b"),
]

# (площадка, номер, время, книги, сколько уже пробито, статус)
DEMO_ORDERS = [
    ("Ozon", "48213377-0142-1", "09:12", ["16603", "16602", "16601"], 2, "wait"),
    ("WB", "3318452907", "09:05", ["16615"], 0, "wait"),
    ("Ozon", "48213377-0139-1", "08:47", ["16607"], 0, "wait"),
    ("WB", "3318440116", "08:31", ["16610"], 0, "wait"),
    ("Flip", "Ф-2291", "вчера", ["16612", "16614"], 0, "wait"),
    ("Ozon", "48213377-0135-1", "вчера", ["16620"], 0, "wait"),
    ("Ozon", "48213377-0131-1", "вчера", ["16618"], 1, "packed"),
    ("WB", "3318430001", "вчера", ["16605", "16604"], 2, "packed"),
    ("Flip", "Ф-2280", "вчера", ["16606"], 1, "packed"),
]


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


class Store:
    def __init__(self, path=":memory:"):
        self.lock = threading.RLock()
        self.db = sqlite3.connect(str(path), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        with self.lock:
            self.db.executescript(SCHEMA)
            self.db.commit()

    # ---------- книги ----------
    def books(self):
        with self.lock:
            return [dict(r) for r in self.db.execute("SELECT * FROM books ORDER BY author, title")]

    def get_book(self, code):
        code = parse_book_code(code)
        with self.lock:
            r = self.db.execute("SELECT * FROM books WHERE code=?", (code,)).fetchone()
        return dict(r) if r else None

    def find_books(self, text, limit=50):
        return search_books(self.books(), text, limit)

    def book_count(self):
        with self.lock:
            return self.db.execute("SELECT COUNT(*) FROM books").fetchone()[0]

    def add_books(self, rows):
        with self.lock:
            self.db.executemany("INSERT OR REPLACE INTO books(code,author,title,place,price,cover) VALUES(?,?,?,?,?,?)", rows)
            self.db.commit()

    # ---------- тестовые данные ----------
    def seed_demo(self):
        with self.lock:
            if self.db.execute("SELECT COUNT(*) FROM orders WHERE demo=1").fetchone()[0]:
                return
        self.add_books(DEMO_BOOKS)
        by = {b[0]: b for b in DEMO_BOOKS}
        with self.lock:
            for market, number, when, codes, done, status in reversed(DEMO_ORDERS):
                cur = self.db.execute("INSERT INTO orders(market,number,created,status,demo) VALUES(?,?,?,?,1)", (market, number, when, status))
                for i, c in enumerate(codes):
                    b = by[c]
                    packed = 1 if i < done else 0
                    self.db.execute("INSERT INTO items(order_id,code,author,title,place,price,packed,packed_at,packed_by) VALUES(?,?,?,?,?,?,?,?,?)",
                                    (cur.lastrowid, c, b[1], b[2], b[3], b[4], packed, now() if packed else "", "pc" if packed else ""))
            self.db.commit()

    def clear_demo(self):
        with self.lock:
            ids = [r[0] for r in self.db.execute("SELECT id FROM orders WHERE demo=1")]
            for i in ids:
                self.db.execute("DELETE FROM items WHERE order_id=?", (i,))
            self.db.execute("DELETE FROM orders WHERE demo=1")
            self.db.commit()

    # ---------- заказы ----------
    def _summary(self, r):
        o = dict(r)
        with self.lock:
            rows = self.db.execute("SELECT packed, price FROM items WHERE order_id=?", (o["id"],)).fetchall()
        o["total"] = len(rows)
        o["done"] = sum(1 for x in rows if x["packed"])
        o["sum"] = sum(x["price"] for x in rows)
        return o

    def orders(self, status="wait"):
        with self.lock:
            rows = self.db.execute("SELECT * FROM orders WHERE status=? ORDER BY id DESC" if status != "all" else "SELECT * FROM orders ORDER BY id DESC",
                                   (status,) if status != "all" else ()).fetchall()
        return [self._summary(r) for r in rows]

    def counts(self):
        with self.lock:
            return {r[0]: r[1] for r in self.db.execute("SELECT status, COUNT(*) FROM orders GROUP BY status")}

    def order(self, order_id):
        with self.lock:
            r = self.db.execute("SELECT * FROM orders WHERE id=?", (order_id,)).fetchone()
            if not r:
                return None
            items = [dict(x) for x in self.db.execute("SELECT * FROM items WHERE order_id=? ORDER BY id", (order_id,))]
        o = self._summary(r)
        o["items"] = items
        covers = {b["code"]: b["cover"] for b in self.books()}
        for it in items:
            it["cover"] = covers.get(it["code"], "")
        return o

    def mark_code(self, order_id, code, by="pc"):
        """Пробить книгу по номеру. Ответ: ok, reason, item, done, total."""
        code = parse_book_code(code)
        o = self.order(order_id)
        if not o:
            return {"ok": False, "reason": "no_order"}
        if o["status"] != "wait":
            return {"ok": False, "reason": "closed"}
        todo = [i for i in o["items"] if i["code"] == code and not i["packed"]]
        if not todo:
            same = [i for i in o["items"] if i["code"] == code]
            return {"ok": False, "reason": "already" if same else "not_in_order", "code": code, "done": o["done"], "total": o["total"]}
        self._set_item(todo[0]["id"], True, by)
        self.log(by, f"заказ {o['number']}: пробита книга {code}")
        o = self.order(order_id)
        return {"ok": True, "item": todo[0]["id"], "code": code, "done": o["done"], "total": o["total"]}

    def set_item(self, item_id, packed, by="pc"):
        self._set_item(item_id, packed, by)

    def _set_item(self, item_id, packed, by):
        with self.lock:
            self.db.execute("UPDATE items SET packed=?, packed_at=?, packed_by=? WHERE id=?", (1 if packed else 0, now() if packed else "", by if packed else "", item_id))
            self.db.commit()

    def find_order_with_code(self, code):
        """В каком из ждущих заказов есть эта непробитая книга (для подсказки)."""
        code = parse_book_code(code)
        with self.lock:
            rows = self.db.execute("SELECT DISTINCT o.id FROM orders o JOIN items i ON i.order_id=o.id WHERE o.status='wait' AND i.code=? AND i.packed=0", (code,)).fetchall()
        return [r[0] for r in rows]

    def finish_order(self, order_id, by="pc"):
        o = self.order(order_id)
        if not o:
            return {"ok": False, "reason": "no_order"}
        if o["done"] < o["total"]:
            return {"ok": False, "reason": "not_all", "done": o["done"], "total": o["total"]}
        with self.lock:
            self.db.execute("UPDATE orders SET status='packed' WHERE id=?", (order_id,))
            self.db.commit()
        self.log(by, f"заказ {o['number']}: упакован")
        return {"ok": True}

    # ---------- заказы с площадок ----------
    def replace_market_orders(self, market, rows):
        """rows: словари order_id, code, author, title, place, price, ordered_at, qty. Отметки «пробито» у уже известных книг сохраняются."""
        grouped = {}
        for r in rows:
            grouped.setdefault(str(r["order_id"]), []).append(r)
        with self.lock:
            keep = set(grouped)
            for oid, num in [(r["id"], r["number"]) for r in self.db.execute("SELECT id, number FROM orders WHERE market=? AND demo=0 AND status='wait'", (market,))]:
                if num not in keep:
                    self.db.execute("UPDATE orders SET status='cancelled' WHERE id=?", (oid,))
            for number, items in grouped.items():
                r = self.db.execute("SELECT id, status FROM orders WHERE market=? AND number=?", (market, number)).fetchone()
                if r and r["status"] != "wait":
                    continue
                if not r:
                    cur = self.db.execute("INSERT INTO orders(market,number,created,status,demo) VALUES(?,?,?,'wait',0)", (market, number, str(items[0].get("ordered_at", ""))[11:16] or "новый"))
                    oid = cur.lastrowid
                else:
                    oid = r["id"]
                have = {}
                for it in self.db.execute("SELECT * FROM items WHERE order_id=?", (oid,)):
                    have.setdefault(it["code"], []).append(it)
                for it in items:
                    for n in range(int(it.get("qty", 1) or 1)):
                        if have.get(it["code"]):
                            have[it["code"]].pop(0)
                            continue
                        self.db.execute("INSERT INTO items(order_id,code,author,title,place,price) VALUES(?,?,?,?,?,?)",
                                        (oid, it["code"], it.get("author", ""), it.get("title", ""), it.get("place", ""), int(float(it.get("price") or 0))))
            self.db.commit()

    # ---------- журнал ----------
    def log(self, source, text):
        with self.lock:
            self.db.execute("INSERT INTO events(ts,source,text) VALUES(?,?,?)", (now(), source, text))
            self.db.commit()

    def events(self, limit=30):
        with self.lock:
            return [dict(r) for r in self.db.execute("SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,))]
