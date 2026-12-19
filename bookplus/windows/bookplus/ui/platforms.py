"""Раздел «Площадки»: Telegram, Instagram, Сайт, Скидки WB, Ключи API."""
import os
import threading
import webbrowser
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import QFileDialog, QHBoxLayout, QLineEdit, QScrollArea, QVBoxLayout, QWidget

from .. import platforms_api, sitegen
from ..store import now
from .kit import CrudPage, Page, button, card, info, label

POST_STATUS = [("queue", "В очереди"), ("sent", "Опубликован"), ("error", "Ошибка")]


def post_text(b, settings):
    parts = [f"📚 {b['author']} — «{b['title']}»".strip()]
    line = ", ".join(x for x in (b.get("publisher"), str(b.get("year") or "")) if x)
    if line:
        parts.append(line)
    if b.get("condition"):
        parts.append("Состояние: " + b["condition"].replace(" | ", ", "))
    parts.append(f"Цена: {int(b['price'] or 0):,} ₸".replace(",", " "))
    parts.append(f"Номер книги: {b['code']}")
    if settings["site_url"]:
        parts.append(settings["site_url"])
    return "\n".join(parts)


def _post_page(win, title, channel, sender=None):
    ru = dict(POST_STATUS)
    fields = [{"key": "code", "label": "Номер книги"}, {"key": "status", "label": "Статус", "kind": "combo", "options": POST_STATUS},
              {"key": "text", "label": "Текст поста", "kind": "text", "height": 190}]
    cols = [("ts", "Когда", 110, lambda r: (r["ts"] or "")[5:16].replace("T", " ")), ("code", "Книга", 70), ("text", "Текст"), ("status", "Статус", 110, lambda r: ru.get(r["status"], r["status"]))]

    def fill_text(page):
        code = page.form.w["code"].text().strip()
        b = page.store.get_book(code)
        if not b:
            info(page, "Такой книги нет в каталоге. Введите номер книги.")
            return
        page.form.w["text"].setPlainText(post_text(b, page.settings))

    def before(page, d):
        d["channel"], d["ts"] = channel, d.get("ts") or now()
        if not d["text"]:
            info(page, "Напишите текст поста или нажмите «Текст из книги».")
            return None
        return d

    def copy(page):
        QGuiApplication.clipboard().setText(page.form.w["text"].toPlainText())
        page.say("Текст скопирован")

    def mark_done(page):
        if page.cur_id:
            page.store.save("posts", {"id": page.cur_id, "status": "sent"})
            page.refresh()

    def send(page):
        d = page.form.get()
        if not d["text"]:
            return
        photos = page.store.rows("photos", "code=?", (d["code"],), "id")
        try:
            r = platforms_api.telegram_send(page.settings, d["text"], photos[0]["path"] if photos else None)
            ok = bool(r.get("ok"))
            msg = "Опубликовано в Telegram" if ok else f"Telegram ответил: {r}"
        except Exception as e:
            ok, msg = False, f"Не отправилось: {e}"
        d["status"] = "sent" if ok else "error"
        page.form.set(d)
        page.save()
        info(page, msg)

    extra = [("Текст из книги", fill_text)] + ([("Отправить сейчас", send)] if sender else [("Скопировать", copy), ("Опубликовано", mark_done)])
    return CrudPage(win, title, "posts", cols, fields, where=f"channel='{channel}'", defaults={"status": "queue"}, extra=extra, before_save=before, add_text="Новый пост", side_title="Пост", width=560)


def Telegram(win):
    return _post_page(win, "Telegram", "telegram", sender=True)


def Instagram(win):
    return _post_page(win, "Instagram", "instagram")


class SitePage(Page):
    def __init__(self, win):
        super().__init__(win, "Сайт")
        c = card((18, 14, 18, 14))
        c.layout().addWidget(label("Сайт-каталог — обычная папка с файлами. Книги в наличии попадут на сайт с поиском, а блоки из «Редактора сайта» станут страницами.", "dim", True))
        r = QHBoxLayout()
        self.folder = QLineEdit(self.settings["site_folder"])
        self.folder.setPlaceholderText("Папка для сайта")
        r.addWidget(self.folder, 1)
        r.addWidget(button("Выбрать…", slot=self.pick))
        c.layout().addLayout(r)
        self.url = QLineEdit(self.settings["site_url"])
        self.url.setPlaceholderText("Адрес сайта в интернете (если уже есть) — попадёт в посты")
        c.layout().addWidget(self.url)
        self.info = label("", "dim", True)
        c.layout().addWidget(self.info)
        bt = QHBoxLayout()
        bt.addStretch(1)
        bt.addWidget(button("Открыть папку", slot=self.open_folder))
        bt.addWidget(button("Собрать сайт", True, slot=self.build))
        c.layout().addLayout(bt)
        c.layout().addStretch(1)
        self.outer.addWidget(c, 1)

    def refresh(self):
        n = len([b for b in self.store.books() if b["title"] and int(b.get("qty") or 0) > 0])
        self.info.setText(f"Книг в наличии для сайта: {n}. Блоков страниц: {self.store.count('site_blocks', 'published=1')}.")

    def pick(self):
        d = QFileDialog.getExistingDirectory(self, "Папка для сайта")
        if d:
            self.folder.setText(d)

    def _save(self):
        self.settings.set("site_folder", self.folder.text().strip())
        self.settings.set("site_url", self.url.text().strip())

    def build(self):
        self._save()
        if not self.folder.text().strip():
            info(self, "Выберите папку для сайта.")
            return
        n, pages = sitegen.build(self.store, self.folder.text().strip())
        self.say(f"Сайт собран: книг {n}, страниц {pages}")
        info(self, f"Готово. В папке {self.folder.text().strip()} лежат index.html и страницы. Книг на сайте: {n}.")

    def open_folder(self):
        f = self.folder.text().strip()
        if f and os.path.isdir(f):
            QDesktopServices.openUrl(QUrl.fromLocalFile(f))


def WbDiscounts(win):
    st = win.store
    ru = {"plan": "План", "active": "Действует", "ended": "Закончилась"}
    fields = [{"key": "code", "label": "Номер книги"}, {"key": "percent", "label": "Скидка, %", "kind": "int", "max": 90, "default": 10},
              {"key": "date_from", "label": "С (дата)", "placeholder": "2026-12-20"}, {"key": "date_to", "label": "По (дата)"},
              {"key": "status", "label": "Статус", "kind": "combo", "options": [("plan", "План"), ("active", "Действует"), ("ended", "Закончилась")]}]
    book = lambda r: (st.get_book(r["code"]) or {}).get("title", "нет в каталоге")
    cols = [("code", "Книга", 70), ("title", "Название", None, book), ("percent", "Скидка", 70, lambda r: f"{r['percent']} %"), ("date_to", "До", 100),
            ("status", "Статус", 110, lambda r: ru.get(r["status"], r["status"]))]

    def export(page):
        path, _ = QFileDialog.getSaveFileName(page, "Файл скидок", "скидки_wb.csv", "CSV (*.csv)")
        if not path:
            return
        import csv
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f, delimiter=";")
            w.writerow(["Артикул", "Цена", "Скидка %", "Цена со скидкой", "С", "По"])
            for r in page.store.rows("wb_discounts", "status!='ended'"):
                b = page.store.get_book(r["code"]) or {"price": 0}
                w.writerow([r["code"], b["price"], r["percent"], int(b["price"] * (100 - r["percent"]) / 100), r["date_from"], r["date_to"]])
        page.say("Файл для загрузки скидок сохранён")
    return CrudPage(win, "Скидки WB", "wb_discounts", cols, fields, defaults={"percent": 10, "status": "plan"}, extra=[("Выгрузить CSV", export)], add_text="Новая скидка", side_title="Скидка", width=400)


KEY_ROWS = [
    ("Ozon", "ozon", [("ozon_client_id", "Client-Id", False), ("ozon_api_key", "Api-Key", True)]),
    ("Wildberries", "wb", [("wb_token", "Токен", True)]),
    ("Flip (таблица заказов)", "flip", [("flip_sheet_url", "Ссылка на таблицу (CSV)", False)]),
    ("Google-таблицы и Склад", None, [("google_file", "Файл доступа (json)", False)]),
    ("Telegram", "telegram", [("telegram_token", "Токен бота", True), ("telegram_chat", "Номер чата или @канал", False)]),
    ("ИИ (Ollama на этом компьютере)", "ollama", [("ollama_url", "Адрес", False), ("ollama_model", "Модель с картинками", False)]),
]


class Keys(Page):
    def __init__(self, win):
        super().__init__(win, "Ключи API")
        self.add_head(button("Сохранить", True, slot=self.save))
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        host = QWidget()
        host.setObjectName("rowsHost")
        v = QVBoxLayout(host)
        v.setSpacing(12)
        self.edits, self.res = {}, {}
        for title, check, fields in KEY_ROWS:
            c = card((16, 12, 16, 12), 6)
            top = QHBoxLayout()
            top.addWidget(label(title, "h3"), 1)
            if check:
                top.addWidget(button("Проверить связь", slot=lambda k=check: self.test(k)))
            c.layout().addLayout(top)
            for key, cap, secret in fields:
                c.layout().addWidget(label(cap, "dim"))
                e = QLineEdit(str(self.settings[key]))
                if secret:
                    e.setEchoMode(QLineEdit.Password)
                self.edits[key] = e
                c.layout().addWidget(e)
            r = label("", "dim", True)
            self.res[check or title] = r
            c.layout().addWidget(r)
            v.addWidget(c)
        v.addStretch(1)
        sc.setWidget(host)
        self.outer.addWidget(sc, 1)
        self.note = label("Ключи лежат только в файле настроек на этом компьютере. Связь с Ozon, Wildberries, Telegram на настоящих ключах в этой версии ещё не проверялась.", "dim", True)
        self.outer.addWidget(self.note)

    def save(self):
        for k, e in self.edits.items():
            self.settings.set(k, e.text().strip())
        self.say("Ключи сохранены")
        self.win.refresh()

    def test(self, name):
        self.save()
        lab = self.res[name]
        lab.setText("Проверяю…")
        from PySide6.QtWidgets import QApplication
        QApplication.processEvents()
        ok, msg = platforms_api.check(name, self.settings)
        lab.setText(("✔ " if ok else "✖ ") + msg)
        lab.setObjectName("ok" if ok else "bad")
        lab.style().unpolish(lab)
        lab.style().polish(lab)
