"""Раздел «Склад и веб»: склад, списки для телефона, редактор сайта."""
import os
from collections import defaultdict

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import QDialog, QFileDialog, QHBoxLayout, QInputDialog, QPlainTextEdit

from .. import mobile, sitegen
from ..codes import parse_book_code
from ..server import local_address
from ..store import now
from .kit import CrudPage, Page, ask, button, card, fill_table, info, label, make_table, money
from .content import stat_card


class Stock(Page):
    def __init__(self, win):
        super().__init__(win, "Склад OldBook")
        self.add_head(button("Приход", slot=self.intake))
        self.add_head(button("Переместить", slot=self.move))
        self.add_head(button("Списать", danger=True, slot=self.writeoff))
        st = QHBoxLayout()
        self.n = {}
        for k, t in (("books", "Названий в каталоге"), ("stock", "Штук в наличии"), ("sum", "Стоимость остатка"), ("shelves", "Полок занято")):
            f, num = stat_card(t)
            self.n[k] = num
            st.addWidget(f)
        self.outer.addLayout(st)
        body = QHBoxLayout()
        body.setSpacing(14)
        self.outer.addLayout(body, 1)
        left = card((12, 10, 12, 12))
        left.layout().addWidget(label("Полки", "h3"))
        self.shelves = make_table([("Полка", 90), ("Книг", 60), ("На сумму", None)], selectable=False)
        left.layout().addWidget(self.shelves, 1)
        body.addWidget(left, 2)
        right = card((12, 10, 12, 12))
        right.layout().addWidget(label("Журнал склада", "h3"))
        self.journal = make_table([("Когда", 110), ("Что", 100), ("Книга", 70), ("Откуда → куда", None)], selectable=False)
        right.layout().addWidget(self.journal, 1)
        body.addWidget(right, 3)

    def refresh(self):
        books = self.store.books()
        inn = [b for b in books if int(b.get("qty") or 0) > 0]
        by = defaultdict(lambda: [0, 0])
        for b in inn:
            by[b["place"] or "без полки"][0] += int(b["qty"] or 1)
            by[b["place"] or "без полки"][1] += int(b["price"] or 0) * int(b["qty"] or 1)
        self.n["books"].setText(str(len(books)))
        self.n["stock"].setText(str(sum(int(b["qty"] or 1) for b in inn)))
        self.n["sum"].setText(money(sum(v[1] for v in by.values())))
        self.n["shelves"].setText(str(len(by)))
        fill_table(self.shelves, [[k, v[0], money(v[1])] for k, v in sorted(by.items())], align_right=(2,))
        mv = self.store.rows("stock_moves", "", (), "id DESC", 200)
        fill_table(self.journal, [[m["ts"][5:16].replace("T", " "), m["kind"], m["code"], f"{m['place_from'] or '—'} → {m['place_to'] or '—'}" + (f"  ({m['note']})" if m["note"] else "")] for m in mv])

    def _ask(self, title, text):
        v, ok = QInputDialog.getText(self, title, text)
        return v.strip() if ok else ""

    def intake(self):
        code = parse_book_code(self._ask("Приход", "Номер книги:"))
        if not code:
            return
        shelf = self._ask("Приход", "На какую полку поставить:")
        if not shelf:
            return
        b = self.store.get_book(code)
        if b:
            self.store.save_book({"code": code, "qty": int(b.get("qty") or 0) + 1, "place": shelf, "stage": "shelf"})
        else:
            self.store.save_book({"code": code, "place": shelf, "qty": 1, "stage": "intake"})
        self.store.save("stock_moves", {"ts": now(), "code": code, "kind": "приход", "place_to": shelf})
        self.win.refresh()

    def move(self):
        code = parse_book_code(self._ask("Перемещение", "Номер книги:"))
        if not code:
            return
        if not self.store.get_book(code):
            info(self, f"Книги {code} нет в каталоге.")
            return
        shelf = self._ask("Перемещение", "Новая полка:")
        if shelf:
            self.store.move_book(code, shelf)
            self.win.refresh()

    def writeoff(self):
        code = parse_book_code(self._ask("Списание", "Номер книги:"))
        b = self.store.get_book(code) if code else None
        if not b:
            return
        why = self._ask("Списание", "Причина (потеряна, брак, подарок):")
        if ask(self, f"Списать «{b['title']}»?"):
            self.store.save_book({"code": code, "qty": 0, "stage": "sold"})
            self.store.save("stock_moves", {"ts": now(), "code": code, "kind": "списание", "place_from": b["place"], "note": why})
            self.win.refresh()


class MobileLists(Page):
    def __init__(self, win):
        super().__init__(win, "Мобильные списки")
        c = card((18, 14, 18, 14))
        c.layout().addWidget(label("Эти страницы открываются в браузере телефона, пока компьютер включён и телефон в той же сети Wi-Fi. Приложение ставить не нужно.", "dim", True))
        self.addr = label("", "h3", True)
        c.layout().addWidget(self.addr)
        row = QHBoxLayout()
        row.addWidget(button("Копировать: список сборки", slot=lambda: self.copy("picking")))
        row.addWidget(button("Копировать: книги по полкам", slot=lambda: self.copy("shelves")))
        row.addStretch(1)
        c.layout().addLayout(row)
        c.layout().addWidget(label("Так выглядит список сборки сейчас (книги в порядке полок):", "dim"))
        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        c.layout().addWidget(self.view, 1)
        row2 = QHBoxLayout()
        row2.addStretch(1)
        row2.addWidget(button("Сохранить как файл…", slot=self.save))
        c.layout().addLayout(row2)
        self.outer.addWidget(c, 1)

    def _url(self, name):
        port = self.win.server.port if self.win.server else self.settings["server_port"]
        return f"http://{local_address()}:{port}/list/{name}?code={self.settings['server_code']}"

    def refresh(self):
        if self.win.server:
            self.addr.setText("Список сборки:\n" + self._url("picking") + "\n\nКниги по полкам:\n" + self._url("shelves"))
        else:
            self.addr.setText("Сервер выключен. Включите его в Настройках, чтобы телефон видел списки.")
        lines = []
        for o in self.store.orders("wait"):
            for it in self.store.order(o["id"])["items"]:
                if not it["packed"]:
                    lines.append((it["place"] or "?", f"{it['place'] or '?':8} {it['code']}  {it['title']}  ({o['market']} {o['number']})"))
        self.view.setPlainText("\n".join(t for _p, t in sorted(lines)) or "Все собрано.")

    def copy(self, name):
        QGuiApplication.clipboard().setText(self._url(name))
        self.say("Адрес скопирован")

    def save(self):
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить список", "список_сборки.html", "Страница (*.html)")
        if path:
            open(path, "w", encoding="utf-8").write(mobile.picking_html(self.store))
            self.say("Сохранено: " + path)


def SiteEditor(win):
    fields = [{"key": "title", "label": "Заголовок"}, {"key": "slug", "label": "Имя страницы (латиницей)", "placeholder": "about"},
              {"key": "sort", "label": "Порядок", "kind": "int"}, {"key": "published", "label": "Показывать на сайте", "kind": "check", "default": 1},
              {"key": "body", "label": "Текст (абзацы — с новой строки)", "kind": "text", "height": 220}]
    cols = [("sort", "№", 40), ("title", "Заголовок"), ("slug", "Страница", 110), ("published", "На сайте", 80, lambda r: "да" if r["published"] else "нет")]

    def publish(page):
        folder = page.settings["site_folder"]
        if not folder:
            folder = QFileDialog.getExistingDirectory(page, "Папка для сайта")
            if not folder:
                return
            page.settings.set("site_folder", folder)
        n, pages = sitegen.build(page.store, folder)
        info(page, f"Сайт обновлён: книг {n}, страниц {pages}. Папка: {folder}")

    def before(page, d):
        if not d["title"] or not d["slug"].replace("-", "").replace("_", "").isalnum() or not d["slug"].isascii():
            info(page, "Нужны заголовок и имя страницы латиницей и цифрами (например about).")
            return None
        return d

    return CrudPage(win, "Редактор сайта", "site_blocks", cols, fields, order="sort, id", defaults={"published": 1}, before_save=before, extra=[("Опубликовать сайт", publish)],
                    add_text="Новая страница", side_title="Страница сайта", width=470)
