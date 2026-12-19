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
CREATE TABLE IF NOT EXISTS sales(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, total INTEGER DEFAULT 0, method TEXT DEFAULT '', customer TEXT DEFAULT '', note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS sale_items(id INTEGER PRIMARY KEY AUTOINCREMENT, sale_id INTEGER, code TEXT, title TEXT, price INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS shipments(id INTEGER PRIMARY KEY AUTOINCREMENT, carrier TEXT DEFAULT 'СДЭК', track TEXT DEFAULT '', order_number TEXT DEFAULT '', recipient TEXT DEFAULT '', phone TEXT DEFAULT '', city TEXT DEFAULT '', status TEXT DEFAULT 'wait', created TEXT DEFAULT '', note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, to_who TEXT DEFAULT 'Всем', from_who TEXT DEFAULT '', text TEXT DEFAULT '', read INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS inv_sessions(id INTEGER PRIMARY KEY AUTOINCREMENT, shelf TEXT, started TEXT, closed TEXT DEFAULT '', note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS inv_scans(id INTEGER PRIMARY KEY AUTOINCREMENT, session_id INTEGER, code TEXT, ts TEXT);
CREATE TABLE IF NOT EXISTS photos(id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT, path TEXT, added TEXT);
CREATE TABLE IF NOT EXISTS posts(id INTEGER PRIMARY KEY AUTOINCREMENT, channel TEXT, ts TEXT, code TEXT DEFAULT '', text TEXT DEFAULT '', status TEXT DEFAULT 'queue');
CREATE TABLE IF NOT EXISTS wb_discounts(id INTEGER PRIMARY KEY AUTOINCREMENT, code TEXT, percent INTEGER DEFAULT 10, date_from TEXT DEFAULT '', date_to TEXT DEFAULT '', status TEXT DEFAULT 'plan');
CREATE TABLE IF NOT EXISTS workers(id INTEGER PRIMARY KEY AUTOINCREMENT, badge TEXT, name TEXT, jobs TEXT DEFAULT '', active INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS rates(id INTEGER PRIMARY KEY AUTOINCREMENT, job TEXT, unit TEXT DEFAULT 'книг', rate INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS work_log(id INTEGER PRIMARY KEY AUTOINCREMENT, worker TEXT, job TEXT, started TEXT, ended TEXT DEFAULT '', qty INTEGER DEFAULT 0, unit TEXT DEFAULT 'книг', status TEXT DEFAULT 'open');
CREATE TABLE IF NOT EXISTS links(id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, url TEXT, note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS stock_moves(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, code TEXT, kind TEXT, place_from TEXT DEFAULT '', place_to TEXT DEFAULT '', note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS demo_rows(tbl TEXT, rid INTEGER);
CREATE TABLE IF NOT EXISTS site_blocks(id INTEGER PRIMARY KEY AUTOINCREMENT, slug TEXT, title TEXT, body TEXT DEFAULT '', published INTEGER DEFAULT 1, sort INTEGER DEFAULT 0);
"""

# Колонки, которых не было в первой версии: добавляются в старый файл базы сами.
EXTRA_COLUMNS = {
    "books": [("publisher", "TEXT DEFAULT ''"), ("year", "TEXT DEFAULT ''"), ("language", "TEXT DEFAULT 'Русский'"), ("genre_ozon", "TEXT DEFAULT ''"),
              ("genre_wb", "TEXT DEFAULT ''"), ("binding", "TEXT DEFAULT ''"), ("condition", "TEXT DEFAULT ''"), ("ai_status", "TEXT DEFAULT ''"),
              ("ozon_state", "TEXT DEFAULT ''"), ("wb_state", "TEXT DEFAULT ''"), ("qty", "INTEGER DEFAULT 1"), ("stage", "TEXT DEFAULT 'shelf'"),
              ("photo_ready", "INTEGER DEFAULT 0")],
    "orders": [("customer", "TEXT DEFAULT ''"), ("phone", "TEXT DEFAULT ''"), ("address", "TEXT DEFAULT ''"), ("channel", "TEXT DEFAULT ''")],
}
GENERIC_TABLES = {"sales", "sale_items", "shipments", "messages", "inv_sessions", "inv_scans", "photos", "posts", "wb_discounts", "workers", "rates", "work_log",
                  "links", "stock_moves", "site_blocks", "books", "orders"}
MARKETS = ("Ozon", "WB", "Flip")   # остальное (Магазин, Сайт, Telegram, Instagram, Телефон) — «Заказы магазина»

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
            for table, cols in EXTRA_COLUMNS.items():
                have = {r[1] for r in self.db.execute(f"PRAGMA table_info({table})")}
                for name, decl in cols:
                    if name not in have:
                        self.db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {decl}")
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
        self.seed_demo_extra()

    def seed_demo_extra(self):
        """Тестовые данные для остальных разделов (почта, сообщения, учёт работы и так далее)."""
        if self.count("workers"):
            return
        def sv(table, data):
            rid = self.save(table, data)
            self.db.execute("INSERT INTO demo_rows(tbl,rid) VALUES(?,?)", (table, rid))
            self.db.commit()
            return rid
        pub = ["Художественная литература", "Эксмо", "Азбука", "Жазушы", "Просвещение"]
        gen = ["Классическая проза", "Русская классика", "Поэзия", "Драма"]
        states = ["", "ai", "checked", "sent", "error"]
        for i, b in enumerate(DEMO_BOOKS):
            self.save_book({"code": b[0], "publisher": pub[i % 5], "year": str(1960 + (i * 7) % 50), "language": "Казахский" if "Абай" in b[1] or "Ауэзов" in b[1] else "Русский",
                            "genre_ozon": gen[i % 4], "genre_wb": "Классика", "binding": "Твёрдый · 84×108/32" if i % 3 else "Мягкий · 60×90/16",
                            "condition": "Хорошее" if i % 4 else "Хорошее · пятно на форзаце", "ai_status": states[i % 5], "stage": ["shelf", "shelf", "photo", "card"][i % 4] if i > 12 else "shelf",
                            "ozon_state": "карточка создана" if i % 5 == 3 else "", "wb_state": "создаётся" if i % 5 == 3 else "", "photo_ready": 1 if i % 3 == 0 else 0})
        oids = []
        oids.append(self.create_shop_order("Магазин", "Айгуль К.", "+7 701 000 00 01", ["16603"], note="Заберёт сама"))
        oids.append(self.create_shop_order("Telegram", "Данияр Т.", "+7 702 000 00 02", ["16611", "16613"], address="Алматы, ул. Абая 10"))
        with self.lock:
            self.db.executemany("UPDATE orders SET demo=1 WHERE id=?", [(i,) for i in oids])
            self.db.commit()
        sv("shipments", {"carrier": "СДЭК", "track": "1234567890", "order_number": "48213377-0131-1", "recipient": "Ержан А.", "city": "Астана", "status": "sent", "created": "вчера"})
        sv("shipments", {"carrier": "Казпочта", "track": "RR123456789KZ", "order_number": "3318430001", "recipient": "Марат С.", "city": "Караганда", "status": "wait", "created": "сегодня"})
        sv("messages", {"ts": now(), "to_who": "Всем", "from_who": "Склад", "text": "Книга К2-02 найдена на другой полке", "read": 0})
        sv("messages", {"ts": now(), "to_who": "Касса", "from_who": "Товаровед", "text": "Сотня 16601–16700: фото готовы, жду проверки", "read": 0})
        sv("messages", {"ts": now(), "to_who": "Офис", "from_who": "Курьер", "text": "Заказ Ф-2280 вручён", "read": 1})
        for badge, name, jobs in (("P0001", "Асель", "Товаровед;Фото"), ("P0002", "Ерлан", "Раскладка;Упаковка"), ("P0003", "Мадина", "Упаковка;Доставка")):
            sv("workers", {"badge": badge, "name": name, "jobs": jobs, "active": 1})
        for job, unit, rate in (("Товаровед", "книг", 120), ("Фото", "книг", 80), ("Раскладка", "книг", 30), ("Упаковка", "посылок", 250), ("Доставка", "доставок", 400)):
            sv("rates", {"job": job, "unit": unit, "rate": rate})
        for i, (w, job, q, u) in enumerate((("Асель", "Товаровед", 37, "книг"), ("Ерлан", "Упаковка", 10, "посылок"), ("Асель", "Фото", 52, "книг"))):
            sv("work_log", {"worker": w, "job": job, "started": now()[:11] + f"{9 + i:02d}:00:00", "ended": now()[:11] + f"{10 + i:02d}:30:00", "qty": q, "unit": u, "status": "done"})
        sv("links", {"title": "Таблица «Учёт работы OldBook»", "url": "https://docs.google.com/spreadsheets", "note": "лист «Смена — записи»"})
        sv("links", {"title": "Смена: Товаровед", "url": "https://example.com/smena/tovaroved", "note": "ссылка для ноутбука товароведа"})
        for ch, text, code, st in (("telegram", "Новое поступление: «Слова назидания» Абая, 4 500 ₸", "16603", "sent"), ("telegram", "«Мастер и Маргарита», 4 800 ₸", "16615", "queue"), ("instagram", "Классика на полке: «Тихий Дон»", "16619", "queue")):
            sv("posts", {"channel": ch, "ts": now(), "code": code, "text": text, "status": st})
        sv("wb_discounts", {"code": "16606", "percent": 15, "date_from": "2026-12-20", "date_to": "2026-12-31", "status": "plan"})
        for sort, (slug, title, body) in enumerate((("home", "Главная", "Букинистический магазин OldBook: старые и новые книги."), ("about", "О магазине", "Мы покупаем и продаём книги с 2015 года."), ("contacts", "Контакты", "Алматы, телефон +7 700 000 00 00")), 1):
            sv("site_blocks", {"slug": slug, "title": title, "body": body, "published": 1, "sort": sort})

    def clear_demo(self):
        """Убирает тестовые заказы, тестовые записи разделов и тестовые книги (только те, что совпадают с тестовыми целиком)."""
        with self.lock:
            ids = [r[0] for r in self.db.execute("SELECT id FROM orders WHERE demo=1")]
            for i in ids:
                self.db.execute("DELETE FROM items WHERE order_id=?", (i,))
            self.db.execute("DELETE FROM orders WHERE demo=1")
            for tbl, rid in self.db.execute("SELECT tbl, rid FROM demo_rows").fetchall():
                if tbl in GENERIC_TABLES:
                    self.db.execute(f"DELETE FROM {tbl} WHERE id=?", (rid,))
            self.db.execute("DELETE FROM demo_rows")
            for code, author, title, *_ in DEMO_BOOKS:
                self.db.execute("DELETE FROM books WHERE code=? AND author=? AND title=?", (code, author, title))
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

    def orders(self, status="wait", group=None):
        """group: 'market' (Ozon, WB, Flip), 'shop' (всё остальное) или None (все)."""
        where, args = [], []
        if status != "all":
            where.append("status=?")
            args.append(status)
        if group == "market":
            where.append("market IN ('Ozon','WB','Flip')")
        elif group == "shop":
            where.append("market NOT IN ('Ozon','WB','Flip')")
        with self.lock:
            rows = self.db.execute("SELECT * FROM orders" + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY id DESC", args).fetchall()
        return [self._summary(r) for r in rows]

    def counts(self, group=None):
        cond = " WHERE market IN ('Ozon','WB','Flip')" if group == "market" else " WHERE market NOT IN ('Ozon','WB','Flip')" if group == "shop" else ""
        with self.lock:
            return {r[0]: r[1] for r in self.db.execute("SELECT status, COUNT(*) FROM orders" + cond + " GROUP BY status")}

    def create_shop_order(self, channel, customer, phone, codes, address="", note=""):
        """Заказ клиента магазина: каналы Магазин, Сайт, Telegram, Instagram, Телефон. Возвращает id заказа."""
        with self.lock:
            n = self.db.execute("SELECT COUNT(*) FROM orders WHERE market NOT IN ('Ozon','WB','Flip')").fetchone()[0] + 1
            number = f"М-{n:04d}"
            cur = self.db.execute("INSERT INTO orders(market,number,created,status,note,customer,phone,address,channel) VALUES(?,?,?,?,?,?,?,?,?)",
                                  (channel, number, now()[11:16], "wait", note, customer, phone, address, channel))
            oid = cur.lastrowid
            for c in codes:
                c = parse_book_code(c)
                b = self.db.execute("SELECT * FROM books WHERE code=?", (c,)).fetchone()
                self.db.execute("INSERT INTO items(order_id,code,author,title,place,price) VALUES(?,?,?,?,?,?)",
                                (oid, c, b["author"] if b else "", b["title"] if b else "Книга " + c, b["place"] if b else "", b["price"] if b else 0))
            self.db.commit()
        self.log("pc", f"новый заказ магазина {number} ({channel})")
        return oid

    def cancel_order(self, order_id):
        with self.lock:
            self.db.execute("UPDATE orders SET status='cancelled' WHERE id=?", (order_id,))
            self.db.commit()

    # ---------- общие таблицы (продажи, почта, сообщения, учёт и так далее) ----------
    def rows(self, table, where="", args=(), order="id DESC", limit=1000):
        assert table in GENERIC_TABLES
        with self.lock:
            return [dict(r) for r in self.db.execute(f"SELECT * FROM {table}" + (f" WHERE {where}" if where else "") + f" ORDER BY {order} LIMIT {int(limit)}", args)]

    def row(self, table, rid):
        assert table in GENERIC_TABLES
        with self.lock:
            r = self.db.execute(f"SELECT * FROM {table} WHERE id=?", (rid,)).fetchone()
        return dict(r) if r else None

    def save(self, table, data):
        """Если есть id — обновляет, иначе добавляет. Возвращает id."""
        assert table in GENERIC_TABLES
        with self.lock:
            cols = [r[1] for r in self.db.execute(f"PRAGMA table_info({table})")]
            d = {k: v for k, v in data.items() if k in cols}
            if d.get("id"):
                rid = d.pop("id")
                if d:
                    self.db.execute(f"UPDATE {table} SET " + ",".join(f"{k}=?" for k in d) + " WHERE id=?", (*d.values(), rid))
            else:
                d.pop("id", None)
                cur = self.db.execute(f"INSERT INTO {table}(" + ",".join(d) + ") VALUES(" + ",".join("?" * len(d)) + ")", tuple(d.values()))
                rid = cur.lastrowid
            self.db.commit()
        return rid

    def delete(self, table, rid):
        assert table in GENERIC_TABLES
        with self.lock:
            self.db.execute(f"DELETE FROM {table} WHERE id=?", (rid,))
            self.db.commit()

    def count(self, table, where="", args=()):
        assert table in GENERIC_TABLES
        with self.lock:
            return self.db.execute(f"SELECT COUNT(*) FROM {table}" + (f" WHERE {where}" if where else ""), args).fetchone()[0]

    # ---------- книги: карточка ----------
    def save_book(self, data):
        """Добавляет или обновляет книгу по номеру (code)."""
        code = parse_book_code(data.get("code", ""))
        if not code:
            raise ValueError("нет номера книги")
        with self.lock:
            cols = [r[1] for r in self.db.execute("PRAGMA table_info(books)")]
            d = {k: v for k, v in data.items() if k in cols and k != "code"}
            if self.db.execute("SELECT 1 FROM books WHERE code=?", (code,)).fetchone():
                if d:
                    self.db.execute("UPDATE books SET " + ",".join(f"{k}=?" for k in d) + " WHERE code=?", (*d.values(), code))
            else:
                d["code"] = code
                for k in ("author", "title", "place"):
                    d.setdefault(k, "")
                self.db.execute("INSERT INTO books(" + ",".join(d) + ") VALUES(" + ",".join("?" * len(d)) + ")", tuple(d.values()))
            self.db.commit()
        return code

    def delete_book(self, code):
        with self.lock:
            self.db.execute("DELETE FROM books WHERE code=?", (parse_book_code(code),))
            self.db.commit()

    def move_book(self, code, place, kind="перемещение", note=""):
        b = self.get_book(code)
        if not b:
            return False
        self.save_book({"code": b["code"], "place": place})
        self.save("stock_moves", {"ts": now(), "code": b["code"], "kind": kind, "place_from": b["place"], "place_to": place, "note": note})
        return True

    def next_book_code(self):
        with self.lock:
            r = self.db.execute("SELECT MAX(CAST(code AS INTEGER)) FROM books").fetchone()[0]
        return str((r or 16600) + 1)

    # ---------- продажа ----------
    def sell(self, codes, method="Наличные", customer="", note=""):
        """Продажа книг в магазине. Каждая проданная книга уменьшает остаток. Возвращает (id продажи, сумма)."""
        total = 0
        sid = self.save("sales", {"ts": now(), "method": method, "customer": customer, "note": note, "total": 0})
        for c in codes:
            b = self.get_book(c)
            price = b["price"] if b else 0
            total += price
            self.save("sale_items", {"sale_id": sid, "code": parse_book_code(c), "title": b["title"] if b else "", "price": price})
            if b:
                self.save_book({"code": b["code"], "qty": max(0, int(b.get("qty") or 1) - 1), "stage": "sold" if int(b.get("qty") or 1) <= 1 else b.get("stage", "shelf")})
        self.save("sales", {"id": sid, "total": total})
        self.log("pc", f"продажа {len(codes)} книг на {total} ₸")
        return sid, total

    # ---------- инвентаризация ----------
    def inv_report(self, session_id):
        ses = self.row("inv_sessions", session_id)
        scanned = {r["code"] for r in self.rows("inv_scans", "session_id=?", (session_id,))}
        here = {b["code"]: b for b in self.books() if b["place"] == ses["shelf"] and int(b.get("qty") or 1) > 0}
        found = [here[c] for c in sorted(scanned) if c in here]
        missing = [b for c, b in sorted(here.items()) if c not in scanned]
        extra = [self.get_book(c) or {"code": c, "author": "", "title": "нет в каталоге", "place": ""} for c in sorted(scanned) if c not in here]
        return {"shelf": ses["shelf"], "found": found, "missing": missing, "extra": extra}

    def unread_messages(self):
        return self.count("messages", "read=0")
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
