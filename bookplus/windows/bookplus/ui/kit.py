"""Общие кирпичики окон: заголовки, карточки, формы, таблицы и универсальная страница «список + карточка»."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QAbstractItemView, QButtonGroup, QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                               QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QSpinBox, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)


def label(text="", name=None, wrap=False):
    w = QLabel(str(text))
    if name:
        w.setObjectName(name)
    w.setWordWrap(wrap)
    return w


def card(margins=(16, 14, 16, 14), spacing=10):
    f = QFrame()
    f.setObjectName("card")
    v = QVBoxLayout(f)
    v.setContentsMargins(*margins)
    v.setSpacing(spacing)
    return f


def button(text, accent=False, danger=False, slot=None):
    b = QPushButton(text)
    if accent:
        b.setObjectName("accent")
    elif danger:
        b.setObjectName("danger")
    if slot:
        b.clicked.connect(lambda _=False: slot())
    return b


def money(v):
    return f"{int(v or 0):,}".replace(",", " ") + " ₸"


def books_word(n):
    m, k = n % 100, n % 10
    return f"{n} " + ("книг" if 10 < m < 15 else "книга" if k == 1 else "книги" if 2 <= k <= 4 else "книг")


def info(parent, text, title="Book+"):
    QMessageBox.information(parent, title, text)


def ask(parent, text, title="Book+"):
    return QMessageBox.question(parent, title, text, QMessageBox.Yes | QMessageBox.No, QMessageBox.No) == QMessageBox.Yes


class Page(QWidget):
    """Страница раздела: заголовок, справа кнопки; метод refresh() вызывается при показе."""
    def __init__(self, win, title, subtitle=""):
        super().__init__()
        self.win, self.store, self.settings = win, win.store, win.settings
        self.setObjectName("page")
        self.outer = QVBoxLayout(self)
        self.outer.setContentsMargins(20, 6, 20, 12)
        self.outer.setSpacing(12)
        self.head = QHBoxLayout()
        self.title = label(title, "h1")
        self.head.addWidget(self.title, 1)
        if subtitle:
            self.head.addWidget(label(subtitle, "dim"))
        self.outer.addLayout(self.head)

    def add_head(self, w):
        self.head.addWidget(w)
        return w

    def refresh(self):
        pass

    def say(self, text, ms=6000):
        self.win.statusBar().showMessage(text, ms)


class Form(QWidget):
    """Поля по описанию: {'key','label','kind': line|text|combo|int|check, 'options', 'ai', 'wide', 'placeholder', 'readonly'}. Поля идут по два в ряд."""
    def __init__(self, fields):
        super().__init__()
        self.fields, self.w = fields, {}
        g = QGridLayout(self)
        g.setContentsMargins(0, 0, 0, 0)
        g.setHorizontalSpacing(12)
        g.setVerticalSpacing(6)
        row, col = 0, 0
        for f in fields:
            kind = f.get("kind", "line")
            wide = f.get("wide") or kind == "text"
            if wide and col:
                row, col = row + 1, 0
            box = QWidget()
            v = QVBoxLayout(box)
            v.setContentsMargins(0, 0, 0, 0)
            v.setSpacing(3)
            cap = QHBoxLayout()
            cap.setSpacing(6)
            if kind != "check":
                cap.addWidget(label(f["label"], "dim"))
            if f.get("ai"):
                cap.addWidget(label("ИИ", "ai"))
            cap.addStretch(1)
            v.addLayout(cap)
            if kind == "text":
                w = QPlainTextEdit()
                w.setFixedHeight(f.get("height", 80))
            elif kind == "combo":
                w = QComboBox()
                for o in f.get("options", []):
                    w.addItem(o[1], o[0]) if isinstance(o, (tuple, list)) else w.addItem(o, o)
                if f.get("editable"):
                    w.setEditable(True)
            elif kind == "int":
                w = QSpinBox()
                w.setRange(f.get("min", 0), f.get("max", 10_000_000))
                w.setGroupSeparatorShown(True)
            elif kind == "check":
                w = QCheckBox(f["label"])
            else:
                w = QLineEdit()
                w.setPlaceholderText(f.get("placeholder", ""))
                if f.get("readonly"):
                    w.setReadOnly(True)
            v.addWidget(w)
            self.w[f["key"]] = w
            g.addWidget(box, row, col, 1, 2 if wide else 1)
            if wide:
                row, col = row + 1, 0
            else:
                col += 1
                if col == 2:
                    row, col = row + 1, 0
        g.setColumnStretch(0, 1)
        g.setColumnStretch(1, 1)

    def set(self, data):
        for f in self.fields:
            w, val = self.w[f["key"]], (data or {}).get(f["key"], f.get("default", ""))
            k = f.get("kind", "line")
            if k == "text":
                w.setPlainText(str(val or ""))
            elif k == "combo":
                i = w.findData(val)
                if i < 0:
                    i = w.findText(str(val))
                if i >= 0:
                    w.setCurrentIndex(i)
                elif f.get("editable"):
                    w.setEditText(str(val or ""))
                else:
                    w.setCurrentIndex(0)
            elif k == "int":
                w.setValue(int(val or 0))
            elif k == "check":
                w.setChecked(bool(int(val or 0)))
            else:
                w.setText(str(val if val is not None else ""))

    def get(self):
        out = {}
        for f in self.fields:
            w, k = self.w[f["key"]], f.get("kind", "line")
            if k == "text":
                out[f["key"]] = w.toPlainText().strip()
            elif k == "combo":
                out[f["key"]] = (w.currentData() if w.currentData() is not None else w.currentText()) if not w.isEditable() else w.currentText().strip()
            elif k == "int":
                out[f["key"]] = w.value()
            elif k == "check":
                out[f["key"]] = 1 if w.isChecked() else 0
            else:
                out[f["key"]] = w.text().strip()
        return out


def make_table(columns, selectable=True):
    """columns: [(заголовок, ширина или None для растяжения)]"""
    t = QTableWidget(0, len(columns))
    t.setHorizontalHeaderLabels([c[0] for c in columns])
    t.verticalHeader().setVisible(False)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.SingleSelection if selectable else QAbstractItemView.NoSelection)
    t.setShowGrid(False)
    t.setAlternatingRowColors(False)
    t.verticalHeader().setDefaultSectionSize(34)
    hh = t.horizontalHeader()
    hh.setHighlightSections(False)
    for i, c in enumerate(columns):
        if c[1] is None:
            hh.setSectionResizeMode(i, QHeaderView.Stretch)
        else:
            hh.setSectionResizeMode(i, QHeaderView.Fixed)
            t.setColumnWidth(i, c[1])
    return t


def fill_table(t, rows, ids=None, align_right=()):
    t.setRowCount(len(rows))
    for r, row in enumerate(rows):
        for c, val in enumerate(row):
            it = QTableWidgetItem(str(val))
            if c in align_right:
                it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            if c == 0 and ids is not None:
                it.setData(Qt.UserRole, ids[r])
            t.setItem(r, c, it)


def selected_id(t):
    r = t.currentRow()
    if r < 0:
        return None
    it = t.item(r, 0)
    return it.data(Qt.UserRole) if it else None


class Tabs(QWidget):
    """Полоса вкладок-фильтров: «Ждут сборки · 6»."""
    changed = Signal(str)

    def __init__(self):
        super().__init__()
        self.h = QHBoxLayout(self)
        self.h.setContentsMargins(0, 0, 0, 0)
        self.group = QButtonGroup(self)
        self.btn = {}
        self.current = None

    def set(self, items, current=None):
        """items: [(ключ, подпись)]"""
        for b in self.btn.values():
            self.group.removeButton(b)
            self.h.removeWidget(b)
            b.deleteLater()
        self.btn = {}
        self.h.takeAt(self.h.count() - 1) if self.h.count() and self.h.itemAt(self.h.count() - 1).spacerItem() else None
        for key, text in items:
            b = QPushButton(text)
            b.setObjectName("tab")
            b.setCheckable(True)
            self.group.addButton(b)
            self.h.addWidget(b)
            b.clicked.connect(lambda _=False, k=key: self._click(k))
            self.btn[key] = b
        self.h.addStretch(1)
        self.current = current if current in self.btn else (items[0][0] if items else None)
        if self.current in self.btn:
            self.btn[self.current].setChecked(True)

    def _click(self, key):
        self.current = key
        self.changed.emit(key)


class CrudPage(Page):
    """Универсальная страница «таблица слева, карточка справа» для простых справочников и журналов."""
    def __init__(self, win, title, table, columns, fields, order="id DESC", where="", args=(), defaults=None, subtitle="", add_text="Добавить",
                 tabs=None, extra=(), side_title="Карточка", before_save=None, width=470):
        super().__init__(win, title, subtitle)
        self.table, self.cols, self.order, self.where, self.args = table, columns, order, where, args
        self.defaults, self.tabs_def, self.before_save = defaults or {}, tabs, before_save
        self.cur_id = None
        self.rows = []
        self.btn_add = self.add_head(button(add_text, True, slot=self.new))
        body = QHBoxLayout()
        body.setSpacing(14)
        self.outer.addLayout(body, 1)
        left = card((12, 10, 12, 12))
        if tabs:
            self.tabs = Tabs()
            self.tabs.changed.connect(lambda _k: self.refresh())
            left.layout().addWidget(self.tabs)
        self.tbl = make_table([(c[1], c[2] if len(c) > 2 else None) for c in columns])
        self.tbl.itemSelectionChanged.connect(self._selected)
        left.layout().addWidget(self.tbl, 1)
        body.addWidget(left, 1)
        right = card()
        right.setFixedWidth(width)
        self.side_title = label(side_title, "h2")
        right.layout().addWidget(self.side_title)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        self.form = Form(fields)
        host = QWidget()
        host.setObjectName("rowsHost")
        hv = QVBoxLayout(host)
        hv.setContentsMargins(0, 0, 6, 0)
        hv.addWidget(self.form)
        hv.addStretch(1)
        sc.setWidget(host)
        right.layout().addWidget(sc, 1)
        self.note = label("", "dim", True)
        right.layout().addWidget(self.note)
        bt = QHBoxLayout()
        self.btn_save = button("Сохранить", True, slot=self.save)
        self.btn_del = button("Удалить", danger=True, slot=self.delete)
        bt.addWidget(self.btn_del)
        bt.addStretch(1)
        for text, fn in extra:
            bt.addWidget(button(text, slot=lambda f=fn: f(self)))
        bt.addWidget(self.btn_save)
        right.layout().addLayout(bt)
        body.addWidget(right)
        self.form.set(self.defaults)

    def _where(self):
        w, a = self.where, list(self.args)
        if self.tabs_def and getattr(self, "tabs", None) and self.tabs.current is not None:
            for key, _t, cond, args in self.tabs_def:
                if key == self.tabs.current and cond:
                    w = f"({w}) AND ({cond})" if w else cond
                    a += list(args)
        return w, tuple(a)

    def refresh(self):
        if self.tabs_def:
            items = []
            for key, text, cond, args in self.tabs_def:
                w = f"({self.where}) AND ({cond})" if self.where and cond else (cond or self.where)
                items.append((key, f"{text} · {self.store.count(self.table, w, tuple(self.args) + tuple(args))}"))
            self.tabs.blockSignals(True)
            self.tabs.set(items, self.tabs.current)
            self.tabs.blockSignals(False)
        w, a = self._where()
        self.rows = self.store.rows(self.table, w, a, self.order)
        keep = self.cur_id
        fill_table(self.tbl, [[(c[3](r) if len(c) > 3 and c[3] else r.get(c[0], "")) for c in self.cols] for r in self.rows], [r["id"] for r in self.rows])
        self.tbl.blockSignals(True)
        if keep is not None:
            for i, r in enumerate(self.rows):
                if r["id"] == keep:
                    self.tbl.selectRow(i)
        self.tbl.blockSignals(False)
        self.btn_del.setEnabled(self.cur_id is not None)

    def _selected(self):
        rid = selected_id(self.tbl)
        if rid is None:
            return
        self.cur_id = rid
        data = self.store.row(self.table, rid) or {}
        self.form.set(data)
        self.btn_del.setEnabled(True)
        self.side_title.setText("Карточка")
        self.on_select(data)

    def on_select(self, data):
        pass

    def new(self):
        self.cur_id = None
        self.tbl.clearSelection()
        self.form.set(self.defaults)
        self.btn_del.setEnabled(False)
        self.side_title.setText("Новая запись")

    def save(self):
        d = self.form.get()
        if self.before_save:
            d = self.before_save(self, d)
            if d is None:
                return
        if self.cur_id:
            d["id"] = self.cur_id
        self.cur_id = self.store.save(self.table, d)
        self.refresh()
        self.say("Сохранено")
        self.win.update_badges()

    def delete(self):
        if self.cur_id and ask(self, "Удалить запись?"):
            self.store.delete(self.table, self.cur_id)
            self.cur_id = None
            self.new()
            self.refresh()
            self.win.update_badges()
