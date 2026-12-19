"""Главное окно Book+: верхняя строка с поиском, меню из 6 групп и 27 разделов, страницы, строка состояния."""
import importlib
import threading
from datetime import datetime

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (QApplication, QButtonGroup, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QPushButton,
                               QScrollArea, QStackedWidget, QVBoxLayout, QWidget)

from .. import __version__, markets
from ..server import BookPlusServer
from .icons import icon
from .kit import label
from .themes import build

# (группа, [(раздел, ключ страницы, ключ значка-счётчика)])
MENU = [
    ("Заказы", [("Заказы маркетов", "orders_market", "market"), ("Заказы магазина", "orders_shop", "shop"), ("Продажа и заказ", "sale", ""),
                ("Почта / СДЭК", "post", ""), ("Сообщения", "messages", "msg")]),
    ("Книги", [("Книга в каталоге", "book_card", ""), ("Искать книги", "book_search", ""), ("Инвентаризация", "inventory", ""),
               ("Печать ШК", "labels", ""), ("Товаровед (фотокабинет)", "photo", "")]),
    ("Контент", [("Новая сотня (ИИ)", "sotnya", ""), ("Карточки Ozon и WB", "cards", ""), ("Цены", "prices", "")]),
    ("Площадки", [("Telegram", "telegram", ""), ("Instagram", "instagram", ""), ("Сайт", "site", ""), ("Скидки WB", "wb_discounts", ""), ("Ключи API", "keys", "")]),
    ("Учёт работы", [("Конвейер", "conveyor", ""), ("Работники", "workers", ""), ("Расценки", "rates", ""), ("Ссылки «Смены»", "shifts", "")]),
    ("Склад и веб", [("Склад OldBook", "stock", ""), ("Мобильные списки", "mobile", ""), ("Редактор сайта", "editor", "")]),
]
PAGE_MODULES = {
    "orders_market": ("orders", "MarketOrders"), "orders_shop": ("orders", "ShopOrders"), "sale": ("sales", "SalePage"), "post": ("post", "PostPage"),
    "messages": ("post", "MessagesPage"), "book_card": ("books", "BookCard"), "book_search": ("books", "BookSearch"), "inventory": ("books", "Inventory"),
    "labels": ("books", "LabelsPage"), "photo": ("books", "PhotoCabinet"), "sotnya": ("content", "Sotnya"), "cards": ("content", "Cards"), "prices": ("content", "Prices"),
    "telegram": ("platforms", "Telegram"), "instagram": ("platforms", "Instagram"), "site": ("platforms", "SitePage"), "wb_discounts": ("platforms", "WbDiscounts"),
    "keys": ("platforms", "Keys"), "conveyor": ("work", "Conveyor"), "workers": ("work", "Workers"), "rates": ("work", "Rates"), "shifts": ("work", "Shifts"),
    "stock": ("warehouse", "Stock"), "mobile": ("warehouse", "MobileLists"), "editor": ("warehouse", "SiteEditor"), "settings": ("settings", "SettingsPage"),
}
# какие группы видны на рабочем месте
WORKPLACES = {
    "Офис": None,
    "Касса": {"Заказы", "Книги", "Площадки"},
    "Склад": {"Заказы", "Книги", "Склад и веб"},
    "Товаровед": {"Книги", "Контент", "Учёт работы"},
    "Фото": {"Книги", "Контент", "Учёт работы"},
}


def _pages_for_packager():
    """Страницы подгружаются по имени; эта строка нужна сборщику exe, чтобы он положил их в программу."""
    from . import books, content, orders, platforms, post, sales, settings, warehouse, work  # noqa: F401


class SideButton(QPushButton):
    def __init__(self, text, name, badge=False):
        super().__init__(text)
        self.setObjectName(name)
        self.setCheckable(name != "navGroup")
        self.setCursor(Qt.PointingHandCursor)
        self.lay = QHBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 10, 0)
        self.lay.addStretch(1)
        self.chev = QLabel()
        self.chev.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.badge = QLabel("")
        self.badge.setObjectName("badge")
        self.badge.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.badge.hide()
        self.lay.addWidget(self.badge)
        self.lay.addWidget(self.chev)
        self.chev.hide()

    def set_badge(self, n):
        self.badge.setText(str(n))
        self.badge.setVisible(bool(n))


class MainWindow(QMainWindow):
    server_changed = Signal()
    fetched = Signal(object)

    def __init__(self, store, settings):
        super().__init__()
        self.store, self.settings = store, settings
        self.server, self.server_error = None, ""
        self.page_widgets, self.page_index = {}, {}
        self.nav_buttons, self.group_buttons, self.group_items, self.badges = {}, {}, {}, {}
        self.current_key = None
        self.last_update = datetime.now()
        self.setWindowTitle(f"Book+ Windows · Рабочее место: {settings['workplace']}")
        self.resize(1280, 800)
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._topbar())
        body = QHBoxLayout()
        body.setSpacing(0)
        outer.addLayout(body, 1)
        body.addWidget(self._sidebar())
        self.pages = QStackedWidget()
        self.pages.setObjectName("content")
        body.addWidget(self.pages, 1)

        sb = self.statusBar()
        self.st_catalog, self.st_google, self.st_store, self.st_markets, self.st_ver = QLabel(), QLabel(), QLabel(), QLabel(), QLabel()
        for w in (self.st_catalog, self.st_google, self.st_store, self.st_markets):
            sb.addWidget(w)
        sb.addPermanentWidget(self.st_ver)

        self.server_changed.connect(self._server_event)
        self.fetched.connect(self._fetched)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(2500)
        self.apply_theme(settings["theme"])
        self.start_server()
        self.go("orders_market")

    # ---------- верхняя строка ----------
    def _topbar(self):
        bar = QWidget()
        bar.setObjectName("topbar")
        h = QHBoxLayout(bar)
        h.setContentsMargins(14, 6, 14, 6)
        logo = QLabel()
        logo.setPixmap(icon("Книги", "#0067c0", 20).pixmap(QSize(20, 20)))
        h.addWidget(logo)
        self.title_label = QLabel(f"Book+ Windows · Рабочее место: {self.settings['workplace']}")
        self.title_label.setObjectName("h3")
        h.addWidget(self.title_label)
        h.addStretch(1)
        self.search = QLineEdit()
        self.search.setObjectName("search")
        self.search.setPlaceholderText("Найти книгу: код, автор, название (каталог Excel / Word)")
        self.search.setFixedWidth(520)
        self.search.addAction(icon("search", "#5d5d5d", 16), QLineEdit.LeadingPosition)
        self.search.textChanged.connect(self._search_changed)
        self.search.returnPressed.connect(self._search_enter)
        h.addWidget(self.search)
        h.addStretch(2)
        self.popup = QListWidget(self)
        self.popup.setObjectName("popup")
        self.popup.hide()
        self.popup.itemClicked.connect(lambda it: self._open_found(it.data(Qt.UserRole)))
        return bar

    def _search_changed(self, text):
        self.popup.clear()
        text = text.strip()
        if not text:
            self.popup.hide()
            return
        rows = self.store.find_books(text, 8)
        for b in rows:
            it = QListWidgetItem(f"{b['code']}   {b['author']} — {b['title']}   ·   {b['place']}   ·   {b['price']:,} ₸".replace(",", " "))
            it.setData(Qt.UserRole, b["code"])
            self.popup.addItem(it)
        if not rows:
            it = QListWidgetItem("Ничего не найдено")
            it.setFlags(Qt.NoItemFlags)
            self.popup.addItem(it)
        pos = self.search.mapTo(self, self.search.rect().bottomLeft())
        self.popup.setGeometry(pos.x(), pos.y() + 2, self.search.width() + 120, min(8, self.popup.count()) * 32 + 8)
        self.popup.show()
        self.popup.raise_()

    def _search_enter(self):
        if self.popup.isVisible() and self.popup.count() and self.popup.item(0).data(Qt.UserRole):
            self._open_found(self.popup.item(0).data(Qt.UserRole))

    def _open_found(self, code):
        self.popup.hide()
        self.search.clear()
        self.open_book(code)

    def open_book(self, code):
        self.go("book_card", code=code)

    # ---------- меню ----------
    def _sidebar(self):
        side = QWidget()
        side.setObjectName("side")
        side.setFixedWidth(244)
        v = QVBoxLayout(side)
        v.setContentsMargins(8, 4, 8, 8)
        v.setSpacing(1)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        host = QWidget()
        host.setObjectName("side")
        hv = QVBoxLayout(host)
        hv.setContentsMargins(0, 0, 0, 0)
        hv.setSpacing(1)
        sc.setWidget(host)
        v.addWidget(sc, 1)
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        allowed = WORKPLACES.get(self.settings["workplace"])
        for gname, items in MENU:
            gb = SideButton(gname, "navGroup")
            gb.setIcon(icon(gname, "#1b1b1b", 18))
            gb.setIconSize(QSize(18, 18))
            gb.chev.setPixmap(icon("chev", "#5d5d5d", 14).pixmap(QSize(14, 14)))
            gb.chev.show()
            hv.addWidget(gb)
            self.group_buttons[gname] = gb
            self.group_items[gname] = []
            gb.setVisible(allowed is None or gname in allowed)
            for title, key, badge in items:
                b = SideButton(title, "navItem")
                self.nav_group.addButton(b)
                hv.addWidget(b)
                b.hide()
                b.clicked.connect(lambda _=False, k=key: self.go(k))
                self.nav_buttons[key] = b
                self.group_items[gname].append(b)
                if badge:
                    self.badges[badge] = b
            gb.clicked.connect(lambda _=False, g=gname: self._toggle_group(g))
        hv.addStretch(1)
        self.btn_settings = SideButton("Настройки", "navBottom")
        self.btn_settings.setIcon(icon("Настройки", "#1b1b1b", 18))
        self.btn_settings.setIconSize(QSize(18, 18))
        self.nav_group.addButton(self.btn_settings)
        self.btn_settings.clicked.connect(lambda: self.go("settings"))
        self.nav_buttons["settings"] = self.btn_settings
        v.addWidget(self.btn_settings)
        return side

    def _toggle_group(self, g, force=None):
        opened = any(b.isVisible() for b in self.group_items[g]) if force is None else not force
        for b in self.group_items[g]:
            b.setVisible(not opened)
        gb = self.group_buttons[g]
        gb.chev.setPixmap(icon("chevdown" if not opened else "chev", "#5d5d5d", 14).pixmap(QSize(14, 14)))

    def update_badges(self):
        self.badges["market"].set_badge(self.store.counts("market").get("wait", 0))
        self.badges["shop"].set_badge(self.store.counts("shop").get("wait", 0))
        self.badges["msg"].set_badge(self.store.unread_messages())

    # ---------- переходы ----------
    def page(self, key):
        if key not in self.page_widgets:
            mod, cls = PAGE_MODULES[key]
            m = importlib.import_module(f"bookplus.ui.{mod}")
            w = getattr(m, cls)(self)
            self.page_widgets[key] = w
            self.page_index[key] = self.pages.addWidget(w)
        return self.page_widgets[key]

    def go(self, key, **kw):
        w = self.page(key)
        self.pages.setCurrentIndex(self.page_index[key])
        self.current_key = key
        for g, items in MENU:
            if any(k == key for _t, k, _b in items):
                self._toggle_group(g, True)
        b = self.nav_buttons.get(key)
        if b:
            b.setChecked(True)
        if hasattr(w, "open") and kw:
            w.open(**kw)
        self.refresh()

    def refresh(self):
        w = self.page_widgets.get(self.current_key)
        if w:
            w.refresh()
        self.update_badges()
        self._update_status()

    # ---------- оформление ----------
    def apply_theme(self, name=None, scale=None):
        name = name or self.settings["theme"]
        scale = scale or self.settings["ui_scale"]
        QApplication.instance().setStyleSheet(build(name, scale))
        self.settings.set("theme", name)
        self.settings.set("ui_scale", scale)

    # ---------- сервер для iPad и телефона ----------
    def start_server(self):
        self.stop_server()
        if not self.settings["server_on"]:
            return
        try:
            self.server = BookPlusServer(self.store, self.settings)
            self.server.listeners.append(self.server_changed.emit)
            self.server.start()
            self.server_error = ""
        except OSError as e:
            self.server, self.server_error = None, str(e)

    def stop_server(self):
        if self.server:
            self.server.stop()
            self.server = None

    def _server_event(self):
        self.last_update = datetime.now()
        self.refresh()

    # ---------- получение заказов с площадок ----------
    def fetch_orders(self, done=None):
        s = self.settings
        if not (s["ozon_api_key"] or s["wb_token"] or s["flip_sheet_url"]):
            self.statusBar().showMessage("Площадки не настроены: Площадки → Ключи API", 7000)
            if done:
                done()
            return
        self.statusBar().showMessage("Получаю заказы…")
        self._fetch_done = done
        threading.Thread(target=lambda: self.fetched.emit(markets.fetch_all(self.store, self.settings)), daemon=True).start()

    def _fetched(self, res):
        result, errors = res
        self.statusBar().showMessage(("Получено: " + ", ".join(f"{k} {v}" for k, v in result.items())) + (" · ошибки: " + "; ".join(errors) if errors else ""), 10000)
        self.last_update = datetime.now()
        self.refresh()
        if getattr(self, "_fetch_done", None):
            self._fetch_done()

    # ---------- строка состояния ----------
    def _tick(self):
        self._update_status()
        w = self.page_widgets.get(self.current_key)
        if w and hasattr(w, "tick"):
            w.tick()

    def _update_status(self):
        s = self.settings
        mark = lambda ok: "✓" if ok else "—"
        self.st_catalog.setText(f"Каталог: {self.store.book_count()} книг" + (" (тестовые)" if s["demo"] else ""))
        self.st_google.setText(f"   Google {mark(s['google_file'])}")
        self.st_store.setText("   Хранилище ✓")
        self.st_markets.setText(f"   Ozon {mark(s['ozon_api_key'])} · WB {mark(s['wb_token'])} · Flip {mark(s['flip_sheet_url'])}")
        c = self.server.connected() if self.server else {}
        self.st_ver.setText((f"iPad и телефон: {', '.join(c)}   " if c else "") + f"Версия {__version__} · обновлено в {self.last_update:%H:%M}")

    def set_workplace(self, name):
        self.settings.set("workplace", name)
        allowed = WORKPLACES.get(name)
        for g, gb in self.group_buttons.items():
            vis = allowed is None or g in allowed
            gb.setVisible(vis)
            if not vis:
                for b in self.group_items[g]:
                    b.hide()
        self.setWindowTitle(f"Book+ Windows · Рабочее место: {name}")
        self.title_label.setText(f"Book+ Windows · Рабочее место: {name}")

    def closeEvent(self, e):
        self.stop_server()
        super().closeEvent(e)
