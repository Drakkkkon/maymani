"""Продажа и заказ: корзина, продажа в магазине, оформление заказа клиента."""
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLineEdit

from ..codes import parse_book_code
from ..store import now
from .kit import Page, button, card, fill_table, info, label, make_table, money, selected_id


class SalePage(Page):
    def __init__(self, win):
        super().__init__(win, "Продажа и заказ")
        self.cart = []
        body = QHBoxLayout()
        body.setSpacing(14)
        self.outer.addLayout(body, 1)
        left = card((16, 12, 16, 12))
        r = QHBoxLayout()
        self.code = QLineEdit()
        self.code.setObjectName("scan")
        self.code.setPlaceholderText("Отсканируйте книгу или введите номер, затем Enter")
        self.code.returnPressed.connect(self.add)
        r.addWidget(self.code, 1)
        left.layout().addLayout(r)
        self.tbl = make_table([("Номер", 80), ("Автор", 170), ("Название", None), ("Цена, ₸", 90)])
        left.layout().addWidget(self.tbl, 1)
        self.msg = label("", None, True)
        left.layout().addWidget(self.msg)
        self.total = label("Итого: 0 ₸", "h2")
        left.layout().addWidget(self.total)
        f = QHBoxLayout()
        self.method = QComboBox()
        self.method.addItems(["Наличные", "Карта", "Перевод"])
        self.customer = QLineEdit()
        self.customer.setPlaceholderText("Клиент (необязательно)")
        self.phone = QLineEdit()
        self.phone.setPlaceholderText("Телефон — для заказа")
        for w in (self.method, self.customer, self.phone):
            f.addWidget(w, 1)
        left.layout().addLayout(f)
        bt = QHBoxLayout()
        bt.addWidget(button("Убрать выбранную", slot=self.remove))
        bt.addWidget(button("Очистить", slot=self.clear))
        bt.addStretch(1)
        bt.addWidget(button("Оформить заказ клиента", slot=self.make_order))
        bt.addWidget(button("Продать", True, slot=self.sell))
        left.layout().addLayout(bt)
        body.addWidget(left, 3)
        right = card((14, 12, 14, 12))
        right.layout().addWidget(label("Продажи сегодня", "h2"))
        self.hist = make_table([("Время", 60), ("Сумма", None), ("Оплата", 90)], selectable=False)
        right.layout().addWidget(self.hist, 1)
        self.day = label("", "dim")
        right.layout().addWidget(self.day)
        body.addWidget(right, 2)

    def refresh(self):
        self._cart()
        today = now()[:10]
        rows = self.store.rows("sales", "ts LIKE ?", (today + "%",))
        fill_table(self.hist, [[r["ts"][11:16], money(r["total"]), r["method"]] for r in rows], align_right=(1,))
        self.day.setText(f"Сегодня продано на {money(sum(r['total'] for r in rows))}, чеков: {len(rows)}")
        self.code.setFocus()

    def _cart(self):
        fill_table(self.tbl, [[b["code"], b["author"], b["title"], f"{b['price']:,}".replace(",", " ")] for b in self.cart], [b["code"] for b in self.cart], align_right=(3,))
        self.total.setText(f"Итого: {money(sum(b['price'] for b in self.cart))}   ·   {len(self.cart)} шт")

    def add(self):
        code = parse_book_code(self.code.text())
        self.code.clear()
        if not code:
            return
        b = self.store.get_book(code)
        if not b:
            self.msg.setText(f"Книги {code} нет в каталоге")
            self.msg.setObjectName("bad")
        elif any(x["code"] == code for x in self.cart):
            self.msg.setText(f"Книга {code} уже в корзине")
            self.msg.setObjectName("bad")
        elif int(b.get("qty") or 0) <= 0:
            self.msg.setText(f"Книга {code} уже продана (остаток 0)")
            self.msg.setObjectName("bad")
        else:
            self.cart.append(b)
            self.msg.setText(f"Добавлена: {b['title']} — полка {b['place']}")
            self.msg.setObjectName("ok")
        self.msg.style().unpolish(self.msg)
        self.msg.style().polish(self.msg)
        self._cart()

    def remove(self):
        c = selected_id(self.tbl)
        self.cart = [b for b in self.cart if b["code"] != c]
        self._cart()

    def clear(self):
        self.cart = []
        self._cart()

    def sell(self):
        if not self.cart:
            return
        sid, total = self.store.sell([b["code"] for b in self.cart], self.method.currentText(), self.customer.text().strip())
        self.say(f"Продано на {money(total)}", 8000)
        self.cart = []
        self.customer.clear()
        self.win.refresh()

    def make_order(self):
        if not self.cart:
            return
        if not self.customer.text().strip() and not self.phone.text().strip():
            info(self, "Для заказа укажите клиента или телефон.")
            return
        self.store.create_shop_order("Магазин", self.customer.text().strip(), self.phone.text().strip(), [b["code"] for b in self.cart])
        self.cart = []
        self.customer.clear()
        self.phone.clear()
        self.say("Заказ клиента создан: он в «Заказы магазина»", 8000)
        self.win.refresh()
