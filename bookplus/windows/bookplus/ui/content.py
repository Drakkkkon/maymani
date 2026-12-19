"""Раздел «Контент»: Новая сотня (ИИ), карточки Ozon и WB, цены."""
import json
import shutil
import threading
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QComboBox, QFileDialog, QHBoxLayout, QLabel, QPlainTextEdit, QScrollArea, QSpinBox, QVBoxLayout, QWidget)

from .. import ai, platforms_api
from ..store import now
from .books import photo_dir
from .kit import Form, Page, Tabs, ask, button, card, fill_table, info, label, make_table, money, selected_id

STATUS_DOT = {"": ("○", "#9a9a9a", "Новая"), "ai": ("●", "#0067c0", "Распознана ИИ"), "checked": ("●", "#0f7b0f", "Проверена"),
              "sent": ("●", "#6b2fa0", "Выгружена"), "error": ("●", "#c42b1c", "Ошибка")}

SOTNYA_FIELDS = [
    {"key": "author", "label": "Автор", "ai": True}, {"key": "title", "label": "Название", "ai": True},
    {"key": "publisher", "label": "Издательство", "ai": True}, {"key": "year", "label": "Год", "ai": True},
    {"key": "language", "label": "Язык", "ai": True, "kind": "combo", "options": ["Русский", "Казахский", "Английский", "Другой"], "editable": True},
    {"key": "genre_ozon", "label": "Жанр Ozon", "ai": True}, {"key": "genre_wb", "label": "Жанр WB", "ai": True},
    {"key": "binding", "label": "Переплёт · формат", "ai": True},
    {"key": "price", "label": "Цена, ₸", "kind": "int"}, {"key": "place", "label": "Полка"},
    {"key": "condition", "label": "Состояние (чек-лист)", "kind": "text", "height": 54, "ai": True},
]


def stat_card(title):
    f = card((14, 10, 14, 10), 2)
    f.setObjectName("stat")
    num = label("0", "statNum")
    f.layout().addWidget(num)
    f.layout().addWidget(label(title, "dim"))
    return f, num


class Sotnya(Page):
    done = Signal(object, object)

    def __init__(self, win):
        super().__init__(win, "Новая сотня (ИИ)")
        self.code = None
        self.add_head(button("Создать пустые карточки", slot=self.make_blank))
        self.add_head(button("Забрать фото из хранилища", slot=self.take_photos))
        st = QHBoxLayout()
        self.nums = {}
        for key, t in (("ai", "Распознано ИИ"), ("checked", "Проверено"), ("sent", "Выгружено на Ozon и WB"), ("error", "С ошибкой")):
            f, n = stat_card(t)
            self.nums[key] = n
            st.addWidget(f)
        self.outer.addLayout(st)
        body = QHBoxLayout()
        body.setSpacing(14)
        self.outer.addLayout(body, 1)
        left = card((12, 10, 12, 12))
        left.setFixedWidth(340)
        self.range_l = label("", "dim")
        left.layout().addWidget(self.range_l)
        self.tbl = make_table([("", 22), ("Номер", 70), ("Книга", None)])
        self.tbl.itemSelectionChanged.connect(self._pick)
        left.layout().addWidget(self.tbl, 1)
        body.addWidget(left)
        right = card((16, 12, 16, 12))
        self.h = label("Выберите книгу из сотни", "h2")
        right.layout().addWidget(self.h)
        mid = QHBoxLayout()
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        host = QWidget()
        host.setObjectName("rowsHost")
        hv = QVBoxLayout(host)
        hv.setContentsMargins(0, 0, 8, 0)
        self.form = Form(SOTNYA_FIELDS)
        hv.addWidget(self.form)
        hv.addStretch(1)
        sc.setWidget(host)
        mid.addWidget(sc, 3)
        side = QVBoxLayout()
        self.ph = [QLabel() for _ in range(3)]
        for p in self.ph:
            p.setFixedSize(150, 100)
            p.setAlignment(Qt.AlignCenter)
            p.setStyleSheet("background:#e4e4e4; border-radius:6px; color:#888;")
            side.addWidget(p)
        self.plat = card((10, 8, 10, 8), 2)
        self.plat.layout().addWidget(label("Площадки", "h3"))
        self.plat_text = label("", "dim", True)
        self.plat.layout().addWidget(self.plat_text)
        side.addWidget(self.plat)
        side.addStretch(1)
        mid.addLayout(side, 1)
        right.layout().addLayout(mid, 1)
        self.msg = label("", None, True)
        right.layout().addWidget(self.msg)
        bt = QHBoxLayout()
        bt.addWidget(button("Распознать ИИ", slot=self.recognize))
        bt.addStretch(1)
        bt.addWidget(button("Сохранить", slot=self.save))
        bt.addWidget(button("Проверено", slot=self.checked))
        bt.addWidget(button("Выгрузить на Ozon и WB", True, slot=self.upload))
        right.layout().addLayout(bt)
        body.addWidget(right, 1)
        self.done.connect(self._ai_done)

    def _range(self):
        a = int(self.settings["sotnya_start"])
        return a, a + int(self.settings["sotnya_size"])

    def _books(self):
        a, b = self._range()
        return [x for x in self.store.books() if x["code"].isdigit() and a <= int(x["code"]) < b]

    def refresh(self):
        a, b = self._range()
        books = sorted(self._books(), key=lambda x: int(x["code"]))
        self.range_l.setText(f"Номера {a}–{b - 1}. Размер сотни и начало можно поменять в Настройках.")
        total = len(books)
        for k, n in self.nums.items():
            c = sum(1 for x in books if x.get("ai_status") == k)
            if k == "ai":
                c += sum(1 for x in books if x.get("ai_status") in ("checked", "sent"))
            if k == "checked":
                c += sum(1 for x in books if x.get("ai_status") == "sent")
            n.setText(f"{c} из {total}" if k in ("ai", "checked") else str(c))
        rows = []
        for x in books:
            dot, col, _ = STATUS_DOT.get(x.get("ai_status", ""), STATUS_DOT[""])
            rows.append([dot, x["code"], f"{x['author']} — {x['title']}".strip(" —") or "(пусто)"])
        fill_table(self.tbl, rows, [x["code"] for x in books])
        for r, x in enumerate(books):
            self.tbl.item(r, 0).setForeground(__import__("PySide6.QtGui", fromlist=["QColor"]).QColor(STATUS_DOT.get(x.get("ai_status", ""), STATUS_DOT[""])[1]))
        if self.code:
            for r, x in enumerate(books):
                if x["code"] == self.code:
                    self.tbl.blockSignals(True)
                    self.tbl.selectRow(r)
                    self.tbl.blockSignals(False)

    def _pick(self):
        code = selected_id(self.tbl)
        if code:
            self.code = code
            self._show()

    def _show(self):
        b = self.store.get_book(self.code)
        if not b:
            return
        self.form.set(b)
        self.h.setText(f"Книга {b['code']}")
        photos = self.store.rows("photos", "code=?", (b["code"],), "id")
        for i, lb in enumerate(self.ph):
            pm = QPixmap(photos[i]["path"]) if i < len(photos) else QPixmap()
            if pm.isNull():
                lb.setPixmap(QPixmap())
                lb.setText("нет фото")
            else:
                lb.setPixmap(pm.scaled(150, 100, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        st = STATUS_DOT.get(b.get("ai_status", ""), STATUS_DOT[""])[2]
        self.plat_text.setText(f"Состояние: {st}\nOzon: {b.get('ozon_state') or '—'}\nWB: {b.get('wb_state') or '—'}")

    def _say(self, text, good=True):
        self.msg.setText(text)
        self.msg.setObjectName("ok" if good else "bad")
        self.msg.style().unpolish(self.msg)
        self.msg.style().polish(self.msg)

    def make_blank(self):
        a, b = self._range()
        n = 0
        for c in range(a, b):
            if not self.store.get_book(str(c)):
                self.store.save_book({"code": str(c), "author": "", "title": "", "place": "", "qty": 1})
                n += 1
        self.say(f"Создано пустых карточек: {n}")
        self.win.refresh()

    def take_photos(self):
        d = QFileDialog.getExistingDirectory(self, "Папка с фото (имена файлов начинаются с номера книги: 16601_1.jpg)")
        if not d:
            return
        codes = {b["code"] for b in self._books()}
        n = 0
        for p in sorted(Path(d).iterdir()):
            if p.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
                continue
            code = p.stem.split("_")[0].split("-")[0].strip()
            if code in codes:
                dst = photo_dir(code) / p.name
                shutil.copy2(p, dst)
                if not self.store.rows("photos", "code=? AND path=?", (code, str(dst))):
                    self.store.save("photos", {"code": code, "path": str(dst), "added": now()})
                    n += 1
        self._say(f"Забрано фото: {n}")
        self.refresh()
        if self.code:
            self._show()

    def save(self):
        if self.code:
            self.store.save_book({**self.form.get(), "code": self.code})
            self._say("Сохранено")
            self.refresh()
            self._show()

    def recognize(self):
        if not self.code:
            return
        paths = [p["path"] for p in self.store.rows("photos", "code=?", (self.code,), "id")]
        self._say("Распознаю… это может занять до минуты")
        code = self.code

        def work():
            try:
                self.done.emit(code, ai.recognize(self.settings, paths))
            except ai.AiError as e:
                self.done.emit(code, str(e))
            except Exception as e:   # на всякий случай: поток не должен молча умирать
                self.done.emit(code, f"Ошибка: {e}")
        threading.Thread(target=work, daemon=True).start()

    def _ai_done(self, code, res):
        if isinstance(res, str):
            self.store.save_book({"code": code, "ai_status": "error"}) if False else None
            self._say(res, False)
            return
        upd = {"code": code, "ai_status": "ai"}
        for k, f in (("author", "author"), ("title", "title"), ("publisher", "publisher"), ("year", "year"), ("language", "language"),
                     ("genre", "genre_ozon"), ("binding", "binding")):
            if res.get(k):
                upd[f] = res[k]
        if res.get("genre"):
            upd["genre_wb"] = res["genre"]
        self.store.save_book(upd)
        self._say("Распознано. Проверьте поля и нажмите «Проверено».")
        self.refresh()
        if self.code == code:
            self._show()

    def checked(self):
        if self.code:
            self.save()
            self.store.save_book({"code": self.code, "ai_status": "checked"})
            self.win.refresh()
            self._show()

    def upload(self):
        if not self.code:
            return
        self.save()
        b = self.store.get_book(self.code)
        if not b["title"] or not int(b["price"] or 0):
            self._say("Заполните название и цену.", False)
            return
        errs = []
        for name, fn, field in (("Ozon", platforms_api.send_ozon, "ozon_state"), ("WB", platforms_api.send_wb, "wb_state")):
            try:
                fn(self.settings, [b])
                self.store.save_book({"code": self.code, field: "отправлена " + now()[5:16].replace("T", " ")})
            except Exception as e:
                errs.append(f"{name}: {e}")
                self.store.save_book({"code": self.code, field: "ошибка"})
        if errs:
            self.store.save_book({"code": self.code, "ai_status": "error"})
            self._say("Не выгружено. " + " ".join(errs), False)
        else:
            self.store.save_book({"code": self.code, "ai_status": "sent"})
            self._say("Выгружено на Ozon и WB")
        self.win.refresh()
        self._show()


class Cards(Page):
    def __init__(self, win):
        super().__init__(win, "Карточки Ozon и WB")
        self.add_head(button("Сохранить JSON…", slot=self.dump))
        self.add_head(button("Отправить выбранные", True, slot=self.send))
        body = QHBoxLayout()
        body.setSpacing(14)
        self.outer.addLayout(body, 1)
        left = card((12, 10, 12, 12))
        self.tabs = Tabs()
        self.tabs.changed.connect(lambda _k: self.refresh())
        left.layout().addWidget(self.tabs)
        self.tbl = make_table([("Номер", 70), ("Книга", None), ("Фото", 50), ("Ozon", 130), ("WB", 130)])
        self.tbl.setSelectionMode(self.tbl.SelectionMode.ExtendedSelection)
        self.tbl.itemSelectionChanged.connect(self._pick)
        left.layout().addWidget(self.tbl, 1)
        body.addWidget(left, 3)
        right = card((14, 10, 14, 10))
        right.layout().addWidget(label("Что будет отправлено", "h3"))
        self.mk = QComboBox()
        self.mk.addItems(["Ozon", "Wildberries"])
        self.mk.currentIndexChanged.connect(self._pick)
        right.layout().addWidget(self.mk)
        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        right.layout().addWidget(self.view, 1)
        right.layout().addWidget(label("Отправка идёт только при введённых ключах и ещё не проверена на настоящих ключах. Пустые поля категорий площадка может попросить заполнить.", "dim", True))
        body.addWidget(right, 2)
        self.books = []

    def refresh(self):
        allb = [b for b in self.store.books() if b["title"]]
        groups = {"ready": [b for b in allb if b.get("ai_status") == "checked"], "sent": [b for b in allb if b.get("ai_status") == "sent"],
                  "error": [b for b in allb if b.get("ai_status") == "error"], "all": allb}
        names = {"ready": "Готовы к выгрузке", "sent": "Выгружены", "error": "С ошибкой", "all": "Все"}
        self.tabs.blockSignals(True)
        self.tabs.set([(k, f"{names[k]} · {len(groups[k])}") for k in names], self.tabs.current)
        self.tabs.blockSignals(False)
        self.books = groups[self.tabs.current or "ready"]
        fill_table(self.tbl, [[b["code"], f"{b['author']} — {b['title']}", self.store.count("photos", "code=?", (b["code"],)), b.get("ozon_state") or "—", b.get("wb_state") or "—"] for b in self.books],
                   [b["code"] for b in self.books])
        self._pick()

    def _sel(self):
        rows = sorted({i.row() for i in self.tbl.selectedItems()})
        return [self.books[r] for r in rows] or []

    def _pick(self):
        sel = self._sel() or self.books[:1]
        if not sel:
            self.view.setPlainText("")
            return
        pay = platforms_api.ozon_payload(sel) if self.mk.currentIndex() == 0 else platforms_api.wb_payload(sel)
        self.view.setPlainText(json.dumps(pay, ensure_ascii=False, indent=1))

    def dump(self):
        sel = self._sel() or self.books
        if not sel:
            return
        d = QFileDialog.getExistingDirectory(self, "Куда сохранить файлы")
        if d:
            (Path(d) / "ozon.json").write_text(json.dumps(platforms_api.ozon_payload(sel), ensure_ascii=False, indent=1), encoding="utf-8")
            (Path(d) / "wildberries.json").write_text(json.dumps(platforms_api.wb_payload(sel), ensure_ascii=False, indent=1), encoding="utf-8")
            self.say(f"Сохранено: ozon.json и wildberries.json ({len(sel)} карточек)")

    def send(self):
        sel = self._sel()
        if not sel:
            info(self, "Выберите книги в списке (можно несколько: Ctrl или Shift).")
            return
        errs = []
        for name, fn, field in (("Ozon", platforms_api.send_ozon, "ozon_state"), ("WB", platforms_api.send_wb, "wb_state")):
            try:
                fn(self.settings, sel)
                for b in sel:
                    self.store.save_book({"code": b["code"], field: "отправлена " + now()[5:16].replace("T", " ")})
            except Exception as e:
                errs.append(f"{name}: {e}")
        self.refresh()
        info(self, "Отправлено." if not errs else "Часть не отправилась:\n" + "\n".join(errs))


class Prices(Page):
    def __init__(self, win):
        super().__init__(win, "Цены")
        self.add_head(button("Применить", True, slot=self.apply))
        c = card((16, 12, 16, 12))
        r = QHBoxLayout()
        from PySide6.QtWidgets import QLineEdit
        self.flt = QLineEdit()
        self.flt.setPlaceholderText("Какие книги: слова из автора или названия, или полка (К2)")
        self.flt.textChanged.connect(self.refresh)
        self.pct = QSpinBox()
        self.pct.setRange(-90, 500)
        self.pct.setSuffix(" %")
        self.pct.valueChanged.connect(self.refresh)
        self.rnd = QComboBox()
        for t, v in (("не округлять", 1), ("до 10 ₸", 10), ("до 50 ₸", 50), ("до 100 ₸", 100)):
            self.rnd.addItem(t, v)
        self.rnd.currentIndexChanged.connect(self.refresh)
        r.addWidget(self.flt, 1)
        r.addWidget(label("Изменить на", "dim"))
        r.addWidget(self.pct)
        r.addWidget(self.rnd)
        c.layout().addLayout(r)
        self.tbl = make_table([("Номер", 80), ("Автор", 200), ("Название", None), ("Полка", 80), ("Было, ₸", 100), ("Станет, ₸", 100)], selectable=False)
        c.layout().addWidget(self.tbl, 1)
        self.cnt = label("", "dim")
        c.layout().addWidget(self.cnt)
        self.outer.addWidget(c, 1)
        self.plan = []

    def new_price(self, p):
        v = p * (100 + self.pct.value()) / 100
        step = self.rnd.currentData()
        return max(0, int(round(v / step)) * step)

    def refresh(self):
        t = self.flt.text().strip()
        rows = self.store.find_books(t, 5000) if t else self.store.books()
        self.plan = [(b, self.new_price(b["price"])) for b in rows]
        fill_table(self.tbl, [[b["code"], b["author"], b["title"], b["place"], f"{b['price']:,}".replace(",", " "), f"{n:,}".replace(",", " ")] for b, n in self.plan[:500]], align_right=(4, 5))
        ch = sum(1 for b, n in self.plan if n != b["price"])
        self.cnt.setText(f"Книг: {len(self.plan)}, цена изменится у {ch}" + (" (в таблице первые 500)" if len(self.plan) > 500 else ""))

    def apply(self):
        ch = [(b, n) for b, n in self.plan if n != b["price"]]
        if not ch:
            info(self, "Нечего менять: проценты нулевые или цены уже такие.")
            return
        if ask(self, f"Поменять цену у {len(ch)} книг?"):
            for b, n in ch:
                self.store.save_book({"code": b["code"], "price": n})
            self.pct.setValue(0)
            self.say(f"Цены изменены у {len(ch)} книг")
            self.win.refresh()
