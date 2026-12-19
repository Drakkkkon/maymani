"""Раздел «Книги»: карточка, поиск, инвентаризация, печать ШК, фотокабинет товароведа."""
import shutil
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QScrollArea, QSpinBox, QVBoxLayout, QWidget)

from .. import catalog, labels
from ..codes import book_barcode, parse_book_code
from ..settings import data_dir
from ..store import now
from .kit import Form, Page, ask, button, card, fill_table, info, label, make_table, money, selected_id

BOOK_FIELDS = [
    {"key": "code", "label": "Номер книги"}, {"key": "place", "label": "Полка"},
    {"key": "author", "label": "Автор"}, {"key": "title", "label": "Название"},
    {"key": "publisher", "label": "Издательство"}, {"key": "year", "label": "Год"},
    {"key": "language", "label": "Язык", "kind": "combo", "options": ["Русский", "Казахский", "Английский", "Другой"], "editable": True},
    {"key": "binding", "label": "Переплёт · формат"},
    {"key": "genre_ozon", "label": "Жанр Ozon"}, {"key": "genre_wb", "label": "Жанр WB"},
    {"key": "price", "label": "Цена, ₸", "kind": "int"}, {"key": "qty", "label": "Количество", "kind": "int", "default": 1},
    {"key": "condition", "label": "Состояние", "kind": "text", "height": 60},
]
LABEL_SIZES = {"58×40 мм": (58, 40), "40×30 мм": (40, 30), "100×70 мм": (100, 70)}


def photo_dir(code):
    p = data_dir() / "photos" / str(code)
    p.mkdir(parents=True, exist_ok=True)
    return p


class BookCard(Page):
    def __init__(self, win):
        super().__init__(win, "Книга в каталоге")
        self.code = None
        self.add_head(button("Новая книга", True, slot=self.new))
        body = QHBoxLayout()
        body.setSpacing(14)
        self.outer.addLayout(body, 1)
        left = card((12, 10, 12, 12))
        left.setFixedWidth(430)
        self.q = QLineEdit()
        self.q.setPlaceholderText("Найти: номер, автор, название")
        self.q.textChanged.connect(self._fill_list)
        left.layout().addWidget(self.q)
        self.tbl = make_table([("Номер", 70), ("Автор", 130), ("Название", None), ("Полка", 62)])
        self.tbl.itemSelectionChanged.connect(self._pick)
        left.layout().addWidget(self.tbl, 1)
        body.addWidget(left)
        right = card((18, 14, 18, 14))
        self.h = label("Новая книга", "h2")
        right.layout().addWidget(self.h)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        host = QWidget()
        host.setObjectName("rowsHost")
        hv = QVBoxLayout(host)
        hv.setContentsMargins(0, 0, 8, 0)
        self.form = Form(BOOK_FIELDS)
        hv.addWidget(self.form)
        self.preview = QLabel()
        self.preview.setAlignment(Qt.AlignLeft)
        hv.addWidget(label("Наклейка", "dim"))
        hv.addWidget(self.preview)
        hv.addStretch(1)
        sc.setWidget(host)
        right.layout().addWidget(sc, 1)
        bt = QHBoxLayout()
        self.btn_del = button("Удалить", danger=True, slot=self.delete)
        bt.addWidget(self.btn_del)
        bt.addStretch(1)
        bt.addWidget(button("Печать наклейки", slot=self.print))
        bt.addWidget(button("Сохранить", True, slot=self.save))
        right.layout().addLayout(bt)
        body.addWidget(right, 1)
        self.new()

    def refresh(self):
        self._fill_list()

    def open(self, code=None):
        self.q.setText("")
        self.show_book(code)

    def _fill_list(self):
        t = self.q.text()
        rows = self.store.find_books(t, 200) if t.strip() else self.store.books()[:200]
        fill_table(self.tbl, [[b["code"], b["author"], b["title"], b["place"]] for b in rows], [b["code"] for b in rows])

    def _pick(self):
        code = selected_id(self.tbl)
        if code:
            self.show_book(code, False)

    def show_book(self, code, select=True):
        b = self.store.get_book(code) if code else None
        if not b:
            return
        self.code = b["code"]
        self.form.set(b)
        self.form.w["code"].setEnabled(False)
        self.h.setText(f"{b['author']} — {b['title']}")
        self.btn_del.setEnabled(True)
        self._preview(b)

    def _preview(self, b):
        img = labels.preview_image(b, "book", (58, 40), 5)
        self.preview.setPixmap(QPixmap.fromImage(img))

    def new(self):
        self.code = None
        self.tbl.clearSelection()
        self.form.set({"code": self.store.next_book_code(), "qty": 1, "language": "Русский"})
        self.form.w["code"].setEnabled(True)
        self.h.setText("Новая книга")
        self.btn_del.setEnabled(False)
        self.preview.clear()

    def save(self):
        d = self.form.get()
        if not d["code"]:
            info(self, "Введите номер книги.")
            return
        if self.code:
            d["code"] = self.code
        try:
            code = self.store.save_book(d)
        except ValueError as e:
            info(self, str(e))
            return
        self.code = code
        self.form.w["code"].setEnabled(False)
        self.show_book(code)
        self._fill_list()
        self.say(f"Книга {code} сохранена")

    def delete(self):
        if self.code and ask(self, f"Удалить книгу {self.code} из каталога?"):
            self.store.delete_book(self.code)
            self.new()
            self._fill_list()

    def print(self):
        b = self.store.get_book(self.code) if self.code else None
        if b:
            labels.print_labels(self, [b], "book")


class BookSearch(Page):
    def __init__(self, win):
        super().__init__(win, "Искать книги")
        self.rows = []
        self.add_head(button("Загрузить каталог…", slot=self.load_catalog))
        self.add_head(button("Выгрузить в CSV", slot=self.export))
        c = card((14, 10, 14, 12))
        fl = QHBoxLayout()
        self.q = QLineEdit()
        self.q.setPlaceholderText("Номер, автор, название (слова в любом порядке, можно в английской раскладке)")
        self.q.textChanged.connect(self.refresh)
        self.shelf = QLineEdit()
        self.shelf.setPlaceholderText("Полка (начало): К2")
        self.shelf.setFixedWidth(150)
        self.shelf.textChanged.connect(self.refresh)
        self.pmin, self.pmax = QSpinBox(), QSpinBox()
        for w, t in ((self.pmin, "Цена от"), (self.pmax, "до")):
            w.setRange(0, 10_000_000)
            w.setSpecialValueText(t)
            w.setFixedWidth(120)
            w.valueChanged.connect(self.refresh)
        self.stock = QCheckBox("Только в наличии")
        self.stock.setChecked(True)
        self.stock.toggled.connect(self.refresh)
        for w in (self.q, self.shelf, self.pmin, self.pmax, self.stock):
            fl.addWidget(w, 1 if w is self.q else 0)
        c.layout().addLayout(fl)
        self.tbl = make_table([("Номер", 80), ("Автор", 200), ("Название", None), ("Издательство", 160), ("Год", 60), ("Полка", 80), ("Цена, ₸", 90), ("Кол.", 50)])
        self.tbl.doubleClicked.connect(self.open_card)
        c.layout().addWidget(self.tbl, 1)
        self.cnt = label("", "dim")
        c.layout().addWidget(self.cnt)
        bt = QHBoxLayout()
        bt.addStretch(1)
        bt.addWidget(button("Открыть карточку", True, slot=self.open_card))
        c.layout().addLayout(bt)
        self.outer.addWidget(c, 1)

    def refresh(self):
        t = self.q.text()
        rows = self.store.find_books(t, 5000) if t.strip() else self.store.books()
        s = self.shelf.text().strip().casefold()
        if s:
            rows = [b for b in rows if str(b["place"] or "").casefold().startswith(s)]
        if self.pmin.value():
            rows = [b for b in rows if b["price"] >= self.pmin.value()]
        if self.pmax.value():
            rows = [b for b in rows if b["price"] <= self.pmax.value()]
        if self.stock.isChecked():
            rows = [b for b in rows if int(b.get("qty") or 0) > 0]
        self.rows = rows
        shown = rows[:500]
        fill_table(self.tbl, [[b["code"], b["author"], b["title"], b.get("publisher", ""), b.get("year", ""), b["place"], f"{b['price']:,}".replace(",", " "), b.get("qty", 1)] for b in shown],
                   [b["code"] for b in shown], align_right=(6,))
        self.cnt.setText(f"Найдено {len(rows)} из {self.store.book_count()}" + (" (показаны первые 500)" if len(rows) > 500 else ""))

    def open_card(self, *_):
        code = selected_id(self.tbl)
        if code:
            self.win.open_book(code)

    def load_catalog(self):
        path, _ = QFileDialog.getOpenFileName(self, "Каталог книг", "", "Каталог (*.xlsx *.xlsm *.docx *.csv *.txt)")
        if not path:
            return
        try:
            new, upd = catalog.import_catalog(self.store, path)
        except Exception as e:
            info(self, f"Не получилось прочитать файл: {e}")
            return
        self.settings.set("demo", False) if new or upd else None
        info(self, f"Готово. Добавлено книг: {new}, обновлено: {upd}.")
        self.win.refresh()

    def export(self):
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить список", "каталог.csv", "CSV (*.csv)")
        if path:
            catalog.export_csv(path, self.rows)
            self.say(f"Сохранено {len(self.rows)} книг: {path}")


class Inventory(Page):
    def __init__(self, win):
        super().__init__(win, "Инвентаризация")
        self.sid = None
        self.add_head(button("Начать по полке", True, slot=self.start))
        body = QHBoxLayout()
        body.setSpacing(14)
        self.outer.addLayout(body, 1)
        left = card((12, 10, 12, 12))
        left.setFixedWidth(360)
        left.layout().addWidget(label("Проверки", "h2"))
        self.tbl = make_table([("Полка", 90), ("Начата", None), ("Закрыта", 90)])
        self.tbl.itemSelectionChanged.connect(self._pick)
        left.layout().addWidget(self.tbl, 1)
        body.addWidget(left)
        right = card((18, 14, 18, 14))
        self.h = label("Начните проверку: нажмите «Начать по полке»", "h2")
        right.layout().addWidget(self.h)
        self.scan = QLineEdit()
        self.scan.setObjectName("scan")
        self.scan.setPlaceholderText("Отсканируйте книги на полке")
        self.scan.returnPressed.connect(self._scan)
        right.layout().addWidget(self.scan)
        self.sum = label("", "dim", True)
        right.layout().addWidget(self.sum)
        self.rep = make_table([("Статус", 130), ("Номер", 80), ("Автор", 170), ("Название", None), ("Полка в каталоге", 120)], selectable=False)
        right.layout().addWidget(self.rep, 1)
        bt = QHBoxLayout()
        bt.addStretch(1)
        self.btn_fix = button("Поставить лишние на эту полку", slot=self.fix)
        self.btn_close = button("Закрыть проверку", True, slot=self.close_ses)
        bt.addWidget(self.btn_fix)
        bt.addWidget(self.btn_close)
        right.layout().addLayout(bt)
        body.addWidget(right, 1)

    def refresh(self):
        rows = self.store.rows("inv_sessions")
        fill_table(self.tbl, [[r["shelf"], r["started"][5:16].replace("T", " "), r["closed"][5:16].replace("T", " ") if r["closed"] else "идёт"] for r in rows], [r["id"] for r in rows])
        self._report()

    def start(self):
        from PySide6.QtWidgets import QInputDialog
        shelf, ok = QInputDialog.getText(self, "Инвентаризация", "Номер полки (например К2-15):")
        if ok and shelf.strip():
            self.sid = self.store.save("inv_sessions", {"shelf": shelf.strip(), "started": now()})
            self.refresh()
            self.scan.setFocus()

    def _pick(self):
        rid = selected_id(self.tbl)
        if rid:
            self.sid = rid
            self._report()

    def _scan(self):
        code = parse_book_code(self.scan.text())
        self.scan.clear()
        ses = self.store.row("inv_sessions", self.sid) if self.sid else None
        if code and ses and not ses["closed"]:
            if not self.store.rows("inv_scans", "session_id=? AND code=?", (self.sid, code)):
                self.store.save("inv_scans", {"session_id": self.sid, "code": code, "ts": now()})
            self._report()

    def _report(self):
        ses = self.store.row("inv_sessions", self.sid) if self.sid else None
        for w in (self.scan, self.btn_close, self.btn_fix):
            w.setEnabled(bool(ses))
        if not ses:
            self.rep.setRowCount(0)
            return
        r = self.store.inv_report(self.sid)
        self.h.setText(f"Полка {r['shelf']}" + ("  ·  закрыта" if ses["closed"] else ""))
        self.scan.setEnabled(not ses["closed"])
        self.btn_close.setEnabled(not ses["closed"])
        self.sum.setText(f"На месте: {len(r['found'])}   ·   Не нашли: {len(r['missing'])}   ·   Лишние (по каталогу на другой полке): {len(r['extra'])}")
        rows = [("На месте", b) for b in r["found"]] + [("Не найдена", b) for b in r["missing"]] + [("Лишняя", b) for b in r["extra"]]
        fill_table(self.rep, [[s, b["code"], b["author"], b["title"], b["place"]] for s, b in rows])
        self.btn_fix.setEnabled(bool(r["extra"]))

    def fix(self):
        r = self.store.inv_report(self.sid)
        for b in r["extra"]:
            if b.get("place") is not None and self.store.get_book(b["code"]):
                self.store.move_book(b["code"], r["shelf"], "инвентаризация", "поставлена на полку при проверке")
        self._report()

    def close_ses(self):
        if self.sid:
            self.store.save("inv_sessions", {"id": self.sid, "closed": now()})
            self.refresh()


def parse_range(text):
    """«16601-16620», «16601, 16605 16610» -> список номеров."""
    out = []
    for part in text.replace(";", ",").replace("\n", ",").replace(" ", ",").split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            if a.isdigit() and b.isdigit() and int(b) >= int(a) and int(b) - int(a) < 5000:
                out += [str(n) for n in range(int(a), int(b) + 1)]
                continue
        out.append(parse_book_code(part))
    return out


class LabelsPage(Page):
    def __init__(self, win):
        super().__init__(win, "Печать ШК")
        c = card((18, 14, 18, 14))
        c.layout().addWidget(label("Какие книги печатать: диапазон 16601-16620 или список через запятую", "dim"))
        self.q = QLineEdit()
        self.q.setPlaceholderText("16601-16620")
        self.q.textChanged.connect(self._update)
        c.layout().addWidget(self.q)
        r = QHBoxLayout()
        r.addWidget(label("Размер наклейки", "dim"))
        self.size = QComboBox()
        self.size.addItems(LABEL_SIZES)
        self.size.currentIndexChanged.connect(self._update)
        r.addWidget(self.size)
        r.addStretch(1)
        self.cnt = label("", "dim")
        r.addWidget(self.cnt)
        c.layout().addLayout(r)
        self.preview = QLabel()
        self.preview.setAlignment(Qt.AlignCenter)
        c.layout().addWidget(self.preview, 1)
        bt = QHBoxLayout()
        bt.addStretch(1)
        bt.addWidget(button("Сохранить PDF…", slot=self.pdf))
        bt.addWidget(button("Печать", True, slot=self.print))
        c.layout().addLayout(bt)
        self.outer.addWidget(c, 1)
        self.items = []

    def refresh(self):
        self._update()

    def _update(self):
        codes = parse_range(self.q.text())
        self.items = [self.store.get_book(c) or {"code": c, "author": "", "title": "нет в каталоге", "place": "", "price": 0} for c in codes]
        self.cnt.setText(f"Наклеек: {len(self.items)}")
        if self.items:
            size = LABEL_SIZES[self.size.currentText()]
            self.preview.setPixmap(QPixmap.fromImage(labels.preview_image(self.items[0], "book", size, 8)))
        else:
            self.preview.clear()

    def pdf(self):
        if not self.items:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить наклейки", "наклейки.pdf", "PDF (*.pdf)")
        if path:
            labels.export_pdf(path, self.items, "book", LABEL_SIZES[self.size.currentText()])
            self.say(f"Сохранено: {path}")

    def print(self):
        if self.items:
            labels.print_labels(self, self.items, "book", LABEL_SIZES[self.size.currentText()])


CHECKS = ["Нет вырванных страниц", "Нет пометок и подчёркиваний", "Обложка целая", "Корешок целый", "Нет запаха и пятен", "Блок не рассыпается"]


class PhotoCabinet(Page):
    def __init__(self, win):
        super().__init__(win, "Товаровед (фотокабинет)")
        self.code = None
        body = QHBoxLayout()
        body.setSpacing(14)
        self.outer.addLayout(body, 1)
        left = card((12, 10, 12, 12))
        left.setFixedWidth(430)
        self.q = QLineEdit()
        self.q.setPlaceholderText("Найти: номер, автор, название")
        self.q.textChanged.connect(self.refresh)
        left.layout().addWidget(self.q)
        self.only = QCheckBox("Только без фото или не готовые")
        self.only.toggled.connect(self.refresh)
        left.layout().addWidget(self.only)
        self.tbl = make_table([("Номер", 70), ("Название", None), ("Фото", 50), ("Готова", 60)])
        self.tbl.itemSelectionChanged.connect(self._pick)
        left.layout().addWidget(self.tbl, 1)
        body.addWidget(left)
        right = card((18, 14, 18, 14))
        self.h = label("Выберите книгу слева", "h2")
        right.layout().addWidget(self.h)
        self.strip = QHBoxLayout()
        host = QWidget()
        host.setLayout(self.strip)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFixedHeight(190)
        sc.setWidget(host)
        right.layout().addWidget(sc)
        pb = QHBoxLayout()
        pb.addWidget(button("Добавить фото…", slot=self.add_photos))
        pb.addWidget(button("Забрать фото из папки…", slot=self.from_folder))
        pb.addStretch(1)
        right.layout().addLayout(pb)
        right.layout().addWidget(label("Состояние книги", "h3"))
        self.checks = [QCheckBox(t) for t in CHECKS]
        for ch in self.checks:
            right.layout().addWidget(ch)
        self.note = QLineEdit()
        self.note.setPlaceholderText("Свои замечания к состоянию")
        right.layout().addWidget(self.note)
        right.layout().addStretch(1)
        bt = QHBoxLayout()
        bt.addStretch(1)
        bt.addWidget(button("Сохранить состояние", slot=self.save_state))
        bt.addWidget(button("Готова к выгрузке", True, slot=self.ready))
        right.layout().addLayout(bt)
        body.addWidget(right, 1)

    def refresh(self):
        t = self.q.text()
        rows = self.store.find_books(t, 300) if t.strip() else self.store.books()[:300]
        data = []
        for b in rows:
            n = self.store.count("photos", "code=?", (b["code"],))
            if self.only.isChecked() and n and b.get("photo_ready"):
                continue
            data.append((b, n))
        fill_table(self.tbl, [[b["code"], f"{b['author']} — {b['title']}", n, "да" if b.get("photo_ready") else "нет"] for b, n in data], [b["code"] for b, _ in data])

    def _pick(self):
        code = selected_id(self.tbl)
        if not code:
            return
        self.code = code
        b = self.store.get_book(code)
        self.h.setText(f"{b['author']} — {b['title']}  ·  номер {code}")
        self._strip()
        cond = b.get("condition") or ""
        for ch in self.checks:
            ch.setChecked(ch.text() in cond)
        self.note.setText(cond.split(" | ")[-1] if cond and cond.split(" | ")[-1] not in CHECKS else "")

    def _strip(self):
        while self.strip.count():
            w = self.strip.takeAt(0).widget()
            if w:
                w.deleteLater()
        for p in self.store.rows("photos", "code=?", (self.code,), "id"):
            lb = QLabel()
            pm = QPixmap(p["path"])
            lb.setPixmap(pm.scaledToHeight(160, Qt.SmoothTransformation) if not pm.isNull() else QPixmap())
            lb.setToolTip(p["path"])
            self.strip.addWidget(lb)
        self.strip.addStretch(1)

    def _add(self, paths):
        if not self.code:
            info(self, "Сначала выберите книгу.")
            return
        for p in paths:
            dst = photo_dir(self.code) / f"{len(list(photo_dir(self.code).iterdir())) + 1}_{Path(p).name}"
            shutil.copy2(p, dst)
            self.store.save("photos", {"code": self.code, "path": str(dst), "added": now()})
        self._strip()
        self.refresh()

    def add_photos(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Фото книги", "", "Фото (*.jpg *.jpeg *.png *.webp)")
        if paths:
            self._add(paths)

    def from_folder(self):
        d = QFileDialog.getExistingDirectory(self, "Папка с фото этой книги")
        if d:
            self._add(sorted(str(p) for p in Path(d).iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")))

    def save_state(self):
        if self.code:
            parts = [ch.text() for ch in self.checks if ch.isChecked()] + ([self.note.text().strip()] if self.note.text().strip() else [])
            self.store.save_book({"code": self.code, "condition": " | ".join(parts)})
            self.say("Состояние сохранено")

    def ready(self):
        if self.code:
            self.save_state()
            self.store.save_book({"code": self.code, "photo_ready": 1})
            self.refresh()
            self.say("Книга готова к выгрузке на площадки")
