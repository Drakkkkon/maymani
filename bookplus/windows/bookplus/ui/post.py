"""Почта / СДЭК и сообщения между рабочими местами."""
import webbrowser

from PySide6.QtWidgets import QComboBox, QHBoxLayout, QPlainTextEdit

from ..store import now
from .kit import CrudPage, Page, button, card, fill_table, info, label, make_table, selected_id

SHIP_STATUS = [("wait", "Ждёт отправки"), ("sent", "Отправлено"), ("delivered", "Вручено"), ("returned", "Возврат")]
CARRIERS = ["СДЭК", "Казпочта", "Курьер", "Самовывоз"]


def track_url(carrier, track):
    if carrier == "СДЭК":
        return f"https://www.cdek.ru/ru/tracking?order_id={track}"
    if carrier == "Казпочта":
        return f"https://post.kz/services/postal-tracking/{track}"
    return ""


def open_track(page):
    d = page.form.get()
    url = track_url(d["carrier"], d["track"]) if d["track"] else ""
    if url:
        webbrowser.open(url)
    else:
        info(page, "Для этого перевозчика нет ссылки или не указан трек-номер.")


def PostPage(win):
    ru = dict(SHIP_STATUS)
    fields = [{"key": "carrier", "label": "Перевозчик", "kind": "combo", "options": CARRIERS},
              {"key": "status", "label": "Статус", "kind": "combo", "options": SHIP_STATUS},
              {"key": "track", "label": "Трек-номер"}, {"key": "order_number", "label": "Заказ"},
              {"key": "recipient", "label": "Получатель"}, {"key": "phone", "label": "Телефон"},
              {"key": "city", "label": "Город / адрес", "wide": True}, {"key": "note", "label": "Заметка", "kind": "text", "height": 60}]
    cols = [("carrier", "Перевозчик", 90), ("order_number", "Заказ", 100), ("recipient", "Получатель"), ("track", "Трек", 130), ("status", "Статус", 120, lambda r: ru.get(r["status"], r["status"]))]
    tabs = [("all", "Все", "", ()), ("wait", "Ждут отправки", "status='wait'", ()), ("sent", "В пути", "status='sent'", ()), ("delivered", "Вручены", "status='delivered'", ())]
    p = CrudPage(win, "Почта / СДЭК", "shipments", cols, fields, defaults={"carrier": "СДЭК", "status": "wait"}, tabs=tabs, add_text="Новое отправление",
                 extra=[("Отследить", open_track)], side_title="Отправление", width=400)
    return p


class MessagesPage(Page):
    WHO = ["Всем", "Касса", "Товаровед", "Фото", "Склад", "Курьер"]

    def __init__(self, win):
        super().__init__(win, "Сообщения")
        self.add_head(button("Прочитать всё", slot=self.read_all))
        body = QHBoxLayout()
        body.setSpacing(14)
        self.outer.addLayout(body, 1)
        left = card((12, 10, 12, 12))
        self.tbl = make_table([("", 24), ("Время", 90), ("От → кому", 160), ("Сообщение", None)])
        self.tbl.itemSelectionChanged.connect(self._pick)
        left.layout().addWidget(self.tbl, 1)
        body.addWidget(left, 3)
        right = card((16, 12, 16, 12))
        right.layout().addWidget(label("Прочитать", "h3"))
        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        self.view.setFixedHeight(120)
        right.layout().addWidget(self.view)
        right.layout().addWidget(label("Новое сообщение", "h3"))
        r = QHBoxLayout()
        r.addWidget(label("Кому", "dim"))
        self.to = QComboBox()
        self.to.addItems(self.WHO)
        r.addWidget(self.to, 1)
        right.layout().addLayout(r)
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText("Текст сообщения")
        right.layout().addWidget(self.text, 1)
        bt = QHBoxLayout()
        bt.addStretch(1)
        bt.addWidget(button("Отправить", True, slot=self.send))
        right.layout().addLayout(bt)
        body.addWidget(right, 2)

    def refresh(self):
        rows = self.store.rows("messages")
        fill_table(self.tbl, [["●" if not r["read"] else "", r["ts"][5:16].replace("T", " "), f"{r['from_who'] or 'Офис'} → {r['to_who']}", r["text"]] for r in rows], [r["id"] for r in rows])

    def _pick(self):
        rid = selected_id(self.tbl)
        m = self.store.row("messages", rid) if rid else None
        if m:
            self.view.setPlainText(f"{m['from_who'] or 'Офис'} → {m['to_who']}, {m['ts'][:16].replace('T', ' ')}\n\n{m['text']}")
            if not m["read"]:
                self.store.save("messages", {"id": rid, "read": 1})
                self.win.update_badges()
                self.tbl.item(self.tbl.currentRow(), 0).setText("")

    def read_all(self):
        for m in self.store.rows("messages", "read=0"):
            self.store.save("messages", {"id": m["id"], "read": 1})
        self.win.refresh()

    def send(self):
        t = self.text.toPlainText().strip()
        if t:
            self.store.save("messages", {"ts": now(), "to_who": self.to.currentText(), "from_who": self.settings["workplace"], "text": t, "read": 1})
            self.text.clear()
            self.refresh()
            self.say("Сообщение отправлено")
