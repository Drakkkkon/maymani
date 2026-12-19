"""Заказы маркетов и заказы магазина: список слева, сборка справа (штрихкод или щелчок по книге)."""
from PySide6.QtCore import QMargins, Qt, Signal
from PySide6.QtWidgets import (QApplication, QDialog, QFormLayout, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit,
                               QProgressBar, QPushButton, QScrollArea, QVBoxLayout, QWidget, QComboBox)

from ..codes import parse_book_code
from .. import labels
from .icons import icon
from .kit import Page, Tabs, ask, books_word, button, card, info, label, money

STATUS_RU = {"wait": "Ждёт упаковки", "packed": "Упакован", "cancelled": "Отменён покупателем"}
CHANNELS = ["Магазин", "Сайт", "Telegram", "Instagram", "Телефон"]


class ClickFrame(QFrame):
    clicked = Signal()

    def mousePressEvent(self, e):
        self.clicked.emit()


def chip(text, market):
    w = label(text, "chip" + (market if market in ("Ozon", "WB", "Flip") else "Shop"))
    w.setAlignment(Qt.AlignCenter)
    w.setMinimumWidth(64 if market in ("Ozon", "WB", "Flip") else 88)
    return w


class OrdersPage(Page):
    group = "market"
    title_text = "Заказы маркетов"

    def __init__(self, win):
        super().__init__(win, self.title_text)
        self.status, self.order_id = "wait", None
        self._head_buttons()
        body = QHBoxLayout()
        body.setSpacing(14)
        self.outer.addLayout(body, 1)

        left = card((14, 10, 14, 10))
        self.tabs = Tabs()
        self.tabs.changed.connect(self._tab)
        left.layout().addWidget(self.tabs)
        self.lst = QListWidget()
        self.lst.setObjectName("orders")
        self.lst.currentItemChanged.connect(self._selected)
        left.layout().addWidget(self.lst, 1)
        left.setFixedWidth(560)
        body.addWidget(left)

        self.detail = card((18, 16, 18, 14))
        dv = self.detail.layout()
        top = QHBoxLayout()
        self.d_chip = chip("", "Ozon")
        self.d_number = label("", "h2")
        self.d_info = label("", "dim")
        top.addWidget(self.d_chip)
        top.addWidget(self.d_number)
        top.addStretch(1)
        top.addWidget(self.d_info)
        dv.addLayout(top)
        self.d_who = label("", "dim", True)
        dv.addWidget(self.d_who)
        pr = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(8)
        self.d_done = label("", "h3")
        pr.addWidget(self.progress, 1)
        pr.addWidget(self.d_done)
        dv.addLayout(pr)
        self.rows_host = QWidget()
        self.rows_host.setObjectName("rowsHost")
        self.rows_lay = QVBoxLayout(self.rows_host)
        self.rows_lay.setContentsMargins(0, 0, 0, 0)
        self.rows_lay.setSpacing(8)
        self.rows_lay.addStretch(1)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setWidget(self.rows_host)
        dv.addWidget(sc, 1)
        self.d_next = label("", "dim")
        dv.addWidget(self.d_next)
        sr = QHBoxLayout()
        self.scan = QLineEdit()
        self.scan.setObjectName("scan")
        self.scan.setPlaceholderText("Отсканируйте штрихкод книги")
        self.scan.addAction(icon("barcode", "#5d5d5d", 22), QLineEdit.LeadingPosition)
        self.scan.returnPressed.connect(self._scan)
        sr.addWidget(self.scan, 1)
        self.ready = label("Сканер готов", "ok")
        sr.addWidget(self.ready)
        dv.addLayout(sr)
        self.feedback = label("", None, True)
        dv.addWidget(self.feedback)
        bt = QHBoxLayout()
        self.btn_cancel = button("Отменить заказ", danger=True, slot=self._cancel)
        self.btn_print = button("Печать наклейки", slot=self._print)
        self.btn_finish = button("Упаковано", True, slot=self._finish)
        bt.addWidget(self.btn_cancel)
        bt.addStretch(1)
        self._extra_buttons(bt)
        bt.addWidget(self.btn_print)
        bt.addWidget(self.btn_finish)
        dv.addLayout(bt)
        body.addWidget(self.detail, 1)

    def _head_buttons(self):
        s = self.settings
        for name, ok in (("Ozon", s["ozon_api_key"]), ("Wildberries", s["wb_token"]), ("Flip", s["flip_sheet_url"])):
            col = "#0f7b0f" if (ok or s["demo"]) else "#9a9a9a"
            d = label(f'<span style="color:{col}">●</span> {name}', "dim")
            d.setTextFormat(Qt.RichText)
            self.add_head(d)
        self.add_head(button("Обновить", slot=self.win.refresh))
        self.add_head(button("Получить заказы", True, slot=lambda: self.win.fetch_orders()))

    def _extra_buttons(self, lay):
        pass

    def _tab(self, key):
        self.status, self.order_id = key, None
        self.refresh()

    def refresh(self):
        counts = self.store.counts(self.group)
        names = {"wait": "Ждут сборки", "packed": "Упаковано", "cancelled": "Отменены покупателем"}
        self.tabs.blockSignals(True)
        self.tabs.set([(k, f"{names[k]} · {counts.get(k, 0)}") for k in names], self.status)
        self.tabs.blockSignals(False)
        orders = self.store.orders(self.status, self.group)
        self.lst.blockSignals(True)
        self.lst.clear()
        sel = None
        for o in orders:
            it = QListWidgetItem()
            it.setData(Qt.UserRole, o["id"])
            w = QWidget()
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
            h = QHBoxLayout(w)
            h.setContentsMargins(4, 2, 4, 2)
            c = chip(o["market"], o["market"])
            col = QVBoxLayout()
            col.setSpacing(0)
            col.addWidget(label(o["number"]))
            sub = f"{books_word(o['total'])} · {o['done']} из {o['total']} собрано" if o["status"] == "wait" else f"{books_word(o['total'])} · {STATUS_RU.get(o['status'], '')}"
            col.addWidget(label(sub, "dim"))
            h.addWidget(c)
            h.addLayout(col, 1)
            h.addWidget(label(o["created"], "dim"))
            it.setSizeHint(w.sizeHint().expandedTo(w.minimumSizeHint()).grownBy(QMargins(0, 8, 0, 8)))
            self.lst.addItem(it)
            self.lst.setItemWidget(it, w)
            if o["id"] == self.order_id:
                sel = it
        if sel is None and self.lst.count():
            sel = self.lst.item(0)
            self.order_id = sel.data(Qt.UserRole)
        if sel is not None:
            self.lst.setCurrentItem(sel)
        self.lst.blockSignals(False)
        if not orders:
            self.order_id = None
        self._fill_detail()

    def _selected(self, cur, _prev):
        self.order_id = cur.data(Qt.UserRole) if cur else None
        self.feedback.setText("")
        self._fill_detail()

    def _fill_detail(self):
        while self.rows_lay.count() > 1:
            w = self.rows_lay.takeAt(0).widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        o = self.store.order(self.order_id) if self.order_id else None
        if not o:
            self.d_chip.setText("")
            self.d_number.setText("Нет заказов в этом списке")
            for w in (self.d_info, self.d_who, self.d_done, self.d_next):
                w.setText("")
            self.progress.setValue(0)
            for w in (self.scan, self.btn_finish, self.btn_print, self.btn_cancel):
                w.setEnabled(False)
            return
        self.d_chip.setText(o["market"])
        self.d_chip.setObjectName("chip" + (o["market"] if o["market"] in ("Ozon", "WB", "Flip") else "Shop"))
        self.d_chip.style().unpolish(self.d_chip)
        self.d_chip.style().polish(self.d_chip)
        self.d_number.setText(o["number"])
        self.d_info.setText(f"{books_word(o['total'])} · {money(o['sum'])}")
        who = " · ".join(x for x in (o.get("customer"), o.get("phone"), o.get("address"), o.get("note")) if x)
        self.d_who.setText(who)
        self.d_who.setVisible(bool(who))
        self.progress.setMaximum(max(o["total"], 1))
        self.progress.setValue(o["done"])
        self.d_done.setText(f"Собрано {o['done']} из {o['total']}")
        cur = next((i for i in o["items"] if not i["packed"]), None)
        active = o["status"] == "wait"
        for it in o["items"]:
            self.rows_lay.insertWidget(self.rows_lay.count() - 1, self._book_row(it, it is cur and active, active))
        self.d_next.setText(f"Следующая: {cur['author']} — «{cur['title']}», полка {cur['place']}" if cur and active else "")
        self.scan.setEnabled(active)
        self.btn_cancel.setEnabled(active)
        self.btn_print.setEnabled(True)
        self.btn_finish.setEnabled(active and o["done"] == o["total"])
        self.btn_finish.setText("Упаковано" if active else STATUS_RU.get(o["status"], ""))
        if active:
            self.scan.setFocus()

    def _book_row(self, it, current, active):
        f = ClickFrame()
        f.setObjectName("bookRow")
        f.setProperty("current", "true" if current else "false")
        h = QHBoxLayout(f)
        h.setContentsMargins(10, 8, 12, 8)
        cover = QLabel()
        cover.setFixedSize(34, 48)
        cover.setStyleSheet(f"background:{it.get('cover') or '#b8b8b8'}; border-radius:3px;")
        h.addWidget(cover)
        col = QVBoxLayout()
        col.setSpacing(1)
        t = label(it["title"])
        t.setStyleSheet("font-weight:600;")
        col.addWidget(t)
        col.addWidget(label(f"{it['author']} · код {it['code']}", "dim"))
        h.addLayout(col, 1)
        pl = QVBoxLayout()
        pl.setSpacing(0)
        pl.addWidget(label("Полка", "dim"), 0, Qt.AlignRight)
        p = label(it["place"])
        p.setStyleSheet("font-weight:700; font-size:15px;")
        pl.addWidget(p, 0, Qt.AlignRight)
        h.addLayout(pl)
        mark = QLabel()
        mark.setFixedSize(28, 28)
        mark.setAlignment(Qt.AlignCenter)
        if it["packed"]:
            mark.setText("✔")
            mark.setStyleSheet("background:#0f7b0f; color:white; border-radius:14px; font-weight:700;")
        else:
            mark.setStyleSheet("border:2px solid #9a9a9a; border-radius:14px;")
        h.addWidget(mark)
        if active:
            f.clicked.connect(lambda i=it: self._toggle(i))
            f.setToolTip("Щёлкните, чтобы отметить или снять отметку")
        return f

    def _toggle(self, it):
        self.store.set_item(it["id"], not it["packed"], "pc")
        self.win.refresh()

    def _scan(self):
        raw = self.scan.text()
        self.scan.clear()
        if not raw.strip() or not self.order_id:
            return
        code = parse_book_code(raw)
        r = self.store.mark_code(self.order_id, code, "pc")
        if r["ok"]:
            b = self.store.get_book(code)
            self._say(f"Пробита: {b['title'] if b else code}", True)
        elif r["reason"] == "already":
            self._say(f"Книга {code} в этом заказе уже пробита", False)
        else:
            others = [i for i in self.store.find_order_with_code(code) if i != self.order_id]
            if others:
                self._say(f"Книги {code} нет в этом заказе, она в заказе {self.store.order(others[0])['number']}", False)
            else:
                self._say(f"Книги {code} нет в этом заказе", False)
            QApplication.beep()
        self.win.refresh()
        self.scan.setFocus()

    def _say(self, text, good):
        self.feedback.setObjectName("ok" if good else "bad")
        self.feedback.style().unpolish(self.feedback)
        self.feedback.style().polish(self.feedback)
        self.feedback.setText(text)

    def _finish(self):
        if self.order_id and self.store.finish_order(self.order_id, "pc")["ok"]:
            self.order_id = None
            self.win.refresh()

    def _cancel(self):
        if self.order_id and ask(self, "Отменить этот заказ?"):
            self.store.cancel_order(self.order_id)
            self.order_id = None
            self.win.refresh()

    def _print(self):
        o = self.store.order(self.order_id) if self.order_id else None
        if o:
            labels.print_labels(self, [o], "order", (100, 70))

    def tick(self):
        pass


class MarketOrders(OrdersPage):
    group, title_text = "market", "Заказы маркетов"


class ShopOrders(OrdersPage):
    group, title_text = "shop", "Заказы магазина"

    def _head_buttons(self):
        self.add_head(button("Обновить", slot=self.win.refresh))
        self.add_head(button("Новый заказ", True, slot=self.new_order))

    def _extra_buttons(self, lay):
        lay.addWidget(button("Создать отправление", slot=self._shipment))

    def _shipment(self):
        o = self.store.order(self.order_id) if self.order_id else None
        if not o:
            return
        self.store.save("shipments", {"carrier": "СДЭК", "order_number": o["number"], "recipient": o.get("customer", ""), "phone": o.get("phone", ""),
                                      "city": o.get("address", ""), "created": o["created"], "status": "wait"})
        self.win.update_badges()
        info(self, f"Отправление для заказа {o['number']} создано. Его можно открыть в разделе «Почта / СДЭК».")

    def new_order(self):
        dlg = QDialog(self)
        dlg.setWindowTitle("Новый заказ магазина")
        dlg.setMinimumWidth(460)
        f = QFormLayout(dlg)
        ch = QComboBox()
        ch.addItems(CHANNELS)
        name, phone, addr = QLineEdit(), QLineEdit(), QLineEdit()
        codes = QPlainTextEdit()
        codes.setPlaceholderText("Номера книг: по одному в строке или через запятую")
        codes.setFixedHeight(90)
        note = QLineEdit()
        for cap, w in (("Откуда заказ", ch), ("Клиент", name), ("Телефон", phone), ("Адрес / город", addr), ("Книги", codes), ("Заметка", note)):
            f.addRow(cap, w)
        ok = button("Создать заказ", True)
        ok.clicked.connect(dlg.accept)
        f.addRow(ok)
        if dlg.exec() != QDialog.Accepted:
            return
        lst = [parse_book_code(c) for c in codes.toPlainText().replace(",", "\n").split() if c.strip()]
        if not lst:
            info(self, "Укажите хотя бы одну книгу.")
            return
        self.status = "wait"
        self.order_id = self.store.create_shop_order(ch.currentText(), name.text().strip(), phone.text().strip(), lst, addr.text().strip(), note.text().strip())
        self.win.refresh()
