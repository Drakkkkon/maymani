"""Раздел «Учёт работы»: конвейер книг, работники, расценки, смены."""
import webbrowser
from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QInputDialog, QListWidget, QListWidgetItem, QSpinBox, QVBoxLayout

from .. import labels
from ..store import now
from .kit import CrudPage, Page, ask, button, card, fill_table, info, label, make_table, money, selected_id

STAGES = [("intake", "Приход"), ("photo", "Фото"), ("card", "Карточка"), ("ready", "К выгрузке"), ("shelf", "На полке")]


class Conveyor(Page):
    def __init__(self, win):
        super().__init__(win, "Конвейер")
        self.add_head(button("← Назад", slot=lambda: self.move(-1)))
        self.add_head(button("Дальше →", True, slot=lambda: self.move(1)))
        row = QHBoxLayout()
        row.setSpacing(12)
        self.cols, self.heads = {}, {}
        for key, name in STAGES:
            c = card((10, 10, 10, 10), 6)
            self.heads[key] = label(name, "h3")
            c.layout().addWidget(self.heads[key])
            lw = QListWidget()
            lw.setObjectName("plain")
            lw.itemSelectionChanged.connect(lambda k=key: self._only(k))
            lw.itemDoubleClicked.connect(lambda _i: self.move(1))
            c.layout().addWidget(lw, 1)
            self.cols[key] = lw
            row.addWidget(c, 1)
        self.outer.addLayout(row, 1)
        self.outer.addWidget(label("Выберите книгу и нажмите «Дальше» (или щёлкните по ней дважды). Когда книга прошла этап «К выгрузке», она встаёт на полку.", "dim", True))

    def refresh(self):
        books = [b for b in self.store.books() if b.get("stage") in dict(STAGES)]
        for key, name in STAGES:
            lw = self.cols[key]
            lw.blockSignals(True)
            lw.clear()
            mine = [b for b in books if b["stage"] == key]
            for b in mine[:300]:
                it = QListWidgetItem(f"{b['code']}  {b['title'] or '(без названия)'}")
                it.setData(Qt.UserRole, b["code"])
                lw.addItem(it)
            lw.blockSignals(False)
            self.heads[key].setText(f"{name} · {len(mine)}")

    def _only(self, key):
        for k, lw in self.cols.items():
            if k != key:
                lw.blockSignals(True)
                lw.clearSelection()
                lw.blockSignals(False)

    def move(self, d):
        for i, (k, _n) in enumerate(STAGES):
            it = self.cols[k].currentItem()
            if it and it.isSelected():
                j = i + d
                if 0 <= j < len(STAGES):
                    self.store.save_book({"code": it.data(Qt.UserRole), "stage": STAGES[j][0]})
                    self.store.log("pc", f"книга {it.data(Qt.UserRole)}: этап «{STAGES[j][1]}»")
                    self.refresh()
                return


def month_earned(store, name):
    rates = {r["job"]: r["rate"] for r in store.rows("rates")}
    month = now()[:7]
    return sum(int(w["qty"] or 0) * rates.get(w["job"], 0) for w in store.rows("work_log", "worker=? AND started LIKE ?", (name, month + "%")))


def Workers(win):
    st = win.store
    fields = [{"key": "badge", "label": "Код бейджа", "placeholder": "P0001 (сам)"}, {"key": "name", "label": "Имя"},
              {"key": "jobs", "label": "Какие работы делает", "kind": "text", "height": 70}, {"key": "active", "label": "Работает сейчас", "kind": "check", "default": 1}]
    cols = [("badge", "Бейдж", 80), ("name", "Имя"), ("jobs", "Работы", 200), ("earn", "За месяц", 110, lambda r: money(month_earned(st, r["name"])))]

    def before(page, d):
        if not d["name"]:
            info(page, "Введите имя.")
            return None
        if not d["badge"]:
            n = max([int(w["badge"][1:]) for w in page.store.rows("workers") if w["badge"][1:].isdigit()] or [0]) + 1
            d["badge"] = f"P{n:04d}"
        return d

    def badge(page):
        d = page.form.get()
        if d["badge"] and d["name"]:
            labels.print_labels(page, [d], "badge", (85, 55))

    return CrudPage(win, "Работники", "workers", cols, fields, order="badge", defaults={"active": 1}, before_save=before, extra=[("Печать бейджа", badge)], add_text="Новый работник", side_title="Работник", width=400)


def Rates(win):
    fields = [{"key": "job", "label": "Работа", "wide": True}, {"key": "unit", "label": "За что платим", "kind": "combo", "options": ["книг", "штук", "часов", "заказов"], "editable": True},
              {"key": "rate", "label": "Ставка, ₸", "kind": "int"}]
    cols = [("job", "Работа"), ("unit", "За что", 90), ("rate", "Ставка, ₸", 100)]
    return CrudPage(win, "Расценки", "rates", cols, fields, order="job", defaults={"unit": "книг"}, add_text="Новая расценка", side_title="Расценка", width=380)


class Shifts(Page):
    def __init__(self, win):
        super().__init__(win, "Ссылки «Смены»")
        body = QHBoxLayout()
        body.setSpacing(14)
        self.outer.addLayout(body, 1)
        left = card((14, 12, 14, 12))
        left.layout().addWidget(label("Смены", "h2"))
        r = QHBoxLayout()
        self.who = QComboBox()
        self.who.setEditable(True)
        self.who.lineEdit().setPlaceholderText("Бейдж или имя")
        self.job = QComboBox()
        self.qty = QSpinBox()
        self.qty.setRange(0, 100000)
        self.qty.setSuffix(" шт")
        r.addWidget(self.who, 2)
        r.addWidget(self.job, 2)
        r.addWidget(self.qty, 1)
        left.layout().addLayout(r)
        bt = QHBoxLayout()
        bt.addWidget(button("Начать", slot=self.start))
        bt.addWidget(button("Закончить", True, slot=self.stop))
        bt.addStretch(1)
        left.layout().addLayout(bt)
        self.tbl = make_table([("Работник", 120), ("Работа", None), ("Начал", 90), ("Закончил", 90), ("Сделано", 80), ("Заработано", 100)], selectable=False)
        left.layout().addWidget(self.tbl, 1)
        body.addWidget(left, 3)
        right = card((14, 12, 14, 12))
        right.layout().addWidget(label("Ссылки", "h2"))
        self.links = make_table([("Название", 140), ("Адрес", None)])
        right.layout().addWidget(self.links, 1)
        lb = QHBoxLayout()
        lb.addWidget(button("Добавить", slot=self.add_link))
        lb.addWidget(button("Открыть", slot=self.open_link))
        lb.addWidget(button("Удалить", danger=True, slot=self.del_link))
        right.layout().addLayout(lb)
        body.addWidget(right, 2)

    def refresh(self):
        workers = self.store.rows("workers", "active=1", (), "badge")
        self.who.clear()
        for w in workers:
            self.who.addItem(f"{w['badge']} {w['name']}", w["name"])
        self.job.clear()
        self.job.addItems([r["job"] for r in self.store.rows("rates", "", (), "job")])
        rates = {r["job"]: r["rate"] for r in self.store.rows("rates")}
        rows = self.store.rows("work_log", "", (), "id DESC", 200)
        fill_table(self.tbl, [[w["worker"], w["job"], w["started"][5:16].replace("T", " "), w["ended"][11:16] if w["ended"] else "идёт", w["qty"], money(int(w["qty"] or 0) * rates.get(w["job"], 0))] for w in rows], align_right=(5,))
        ls = self.store.rows("links")
        fill_table(self.links, [[l["title"], l["url"]] for l in ls], [l["id"] for l in ls])

    def _name(self):
        t = self.who.currentText().strip()
        i = self.who.findText(t)
        if i >= 0:
            return self.who.itemData(i)
        for w in self.store.rows("workers"):
            if t.upper() == w["badge"] or t.casefold() == w["name"].casefold():
                return w["name"]
        return t

    def start(self):
        name = self._name()
        if not name or not self.job.currentText():
            info(self, "Выберите работника и работу (расценки — в разделе «Расценки»).")
            return
        self.store.save("work_log", {"worker": name, "job": self.job.currentText(), "started": now(), "status": "open"})
        self.refresh()

    def stop(self):
        name = self._name()
        for w in self.store.rows("work_log", "worker=? AND status='open'", (name,)):
            self.store.save("work_log", {"id": w["id"], "ended": now(), "qty": self.qty.value(), "status": "done"})
            self.qty.setValue(0)
            break
        else:
            info(self, "У этого работника нет начатой смены.")
        self.refresh()

    def add_link(self):
        t, ok = QInputDialog.getText(self, "Ссылка", "Название:")
        if ok and t.strip():
            u, ok = QInputDialog.getText(self, "Ссылка", "Адрес (https://…):")
            if ok and u.strip():
                self.store.save("links", {"title": t.strip(), "url": u.strip()})
                self.refresh()

    def open_link(self):
        i = selected_id(self.links)
        l = self.store.row("links", i) if i else None
        if l:
            webbrowser.open(l["url"])

    def del_link(self):
        i = selected_id(self.links)
        if i and ask(self, "Удалить ссылку?"):
            self.store.delete("links", i)
            self.refresh()
