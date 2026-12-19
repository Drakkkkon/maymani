import threading

from PySide6.QtCore import QMargins, Qt, Signal, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow,
                               QProgressBar, QPushButton, QRadioButton, QScrollArea, QStackedWidget, QStatusBar, QTableWidget, QTableWidgetItem,
                               QVBoxLayout, QWidget, QHeaderView, QAbstractItemView, QPlainTextEdit)

from .. import __version__, markets
from ..codes import parse_book_code
from ..server import BookPlusServer, local_address
from .themes import THEMES

STATUS_RU = {"wait": "Ждёт упаковки", "packed": "Упакован", "cancelled": "Отменён покупателем"}


def label(text="", name=None, wrap=False):
    w = QLabel(text)
    if name:
        w.setObjectName(name)
    w.setWordWrap(wrap)
    return w


def card():
    f = QFrame()
    f.setObjectName("card")
    return f


class ClickFrame(QFrame):
    clicked = Signal()

    def mousePressEvent(self, e):
        self.clicked.emit()


class MainWindow(QMainWindow):
    server_changed = Signal()
    fetched = Signal(object)

    def __init__(self, store, settings):
        super().__init__()
        self.store, self.settings = store, settings
        self.server = None
        self.status_filter = "wait"
        self.order_id = None
        self.setWindowTitle(f"Book Plus Windows {__version__}")
        self.resize(1180, 760)
        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        lay = QHBoxLayout(root)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        self.nav = QListWidget()
        self.nav.setObjectName("nav")
        self.nav.setFixedWidth(200)
        for t in ("Заказы маркетов", "Книги", "Настройки"):
            self.nav.addItem(t)
        lay.addWidget(self.nav)
        self.pages = QStackedWidget()
        lay.addWidget(self.pages, 1)
        self.pages.addWidget(self._orders_page())
        self.pages.addWidget(self._books_page())
        self.pages.addWidget(self._settings_page())
        self.nav.currentRowChanged.connect(self._nav_changed)

        sb = QStatusBar()
        self.setStatusBar(sb)
        self.st_catalog, self.st_ipad, self.st_ver = QLabel(), QLabel(), QLabel(f"Версия {__version__}")
        sb.addWidget(self.st_catalog)
        sb.addWidget(self.st_ipad)
        sb.addPermanentWidget(self.st_ver)

        self.server_changed.connect(self.refresh)
        self.fetched.connect(self._fetched)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(2000)
        self.apply_theme(settings["theme"])
        self.start_server()
        self.nav.setCurrentRow(0)
        self.refresh()

    # ---------- оформление ----------
    def apply_theme(self, name):
        QApplication.instance().setStyleSheet(THEMES.get(name, THEMES["fluent"]))
        self.settings.set("theme", name)

    # ---------- заказы ----------
    def _orders_page(self):
        page = QWidget()
        page.setObjectName("page")
        v = QVBoxLayout(page)
        v.setContentsMargins(20, 14, 20, 12)
        v.setSpacing(12)
        head = QHBoxLayout()
        head.addWidget(label("Заказы маркетов", "h1"), 1)
        self.market_dots = label("", "dim")
        head.addWidget(self.market_dots)
        self.btn_refresh = QPushButton("Обновить")
        self.btn_fetch = QPushButton("Получить заказы")
        self.btn_fetch.setObjectName("accent")
        head.addWidget(self.btn_refresh)
        head.addWidget(self.btn_fetch)
        v.addLayout(head)
        body = QHBoxLayout()
        body.setSpacing(14)
        v.addLayout(body, 1)

        left = card()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(14, 10, 14, 10)
        tabs = QHBoxLayout()
        self.tab_group = QButtonGroup(self)
        self.tab_btn = {}
        for key in ("wait", "packed", "cancelled"):
            b = QPushButton()
            b.setObjectName("tab")
            b.setCheckable(True)
            self.tab_group.addButton(b)
            self.tab_btn[key] = b
            b.clicked.connect(lambda _=False, k=key: self._set_filter(k))
            tabs.addWidget(b)
        tabs.addStretch(1)
        lv.addLayout(tabs)
        self.order_list = QListWidget()
        self.order_list.setObjectName("orders")
        self.order_list.currentItemChanged.connect(self._order_selected)
        lv.addWidget(self.order_list, 1)
        left.setFixedWidth(400)
        body.addWidget(left)

        self.detail = card()
        dv = QVBoxLayout(self.detail)
        dv.setContentsMargins(18, 16, 18, 14)
        dv.setSpacing(10)
        top = QHBoxLayout()
        self.d_chip = label("", "chipOzon")
        self.d_number = label("", "h2")
        self.d_info = label("", "dim")
        top.addWidget(self.d_chip)
        top.addWidget(self.d_number)
        top.addStretch(1)
        top.addWidget(self.d_info)
        dv.addLayout(top)
        pr = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(8)
        self.d_done = label("", "h2")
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
        sc.viewport().setAutoFillBackground(False)
        dv.addWidget(sc, 1)
        self.d_next = label("", "dim")
        dv.addWidget(self.d_next)
        self.scan = QLineEdit()
        self.scan.setObjectName("scan")
        self.scan.setPlaceholderText("Номер книги или штрихкод, затем Enter")
        self.scan.returnPressed.connect(self._scan)
        dv.addWidget(self.scan)
        self.feedback = label("", None, True)
        dv.addWidget(self.feedback)
        bt = QHBoxLayout()
        bt.addStretch(1)
        self.btn_finish = QPushButton("Упаковано")
        self.btn_finish.setObjectName("accent")
        bt.addWidget(self.btn_finish)
        dv.addLayout(bt)
        body.addWidget(self.detail, 1)

        self.btn_refresh.clicked.connect(self.refresh)
        self.btn_fetch.clicked.connect(self.fetch_orders)
        self.btn_finish.clicked.connect(self._finish)
        return page

    def _set_filter(self, key):
        self.status_filter = key
        self.order_id = None
        self.refresh()

    def _fill_orders(self):
        counts = self.store.counts()
        names = {"wait": "Ждут сборки", "packed": "Упаковано", "cancelled": "Отменены"}
        for k, b in self.tab_btn.items():
            b.setText(f"{names[k]} · {counts.get(k, 0)}")
            b.setChecked(k == self.status_filter)
        orders = self.store.orders(self.status_filter)
        self.order_list.blockSignals(True)
        self.order_list.clear()
        sel = None
        for o in orders:
            it = QListWidgetItem()
            it.setData(Qt.UserRole, o["id"])
            w = QWidget()
            w.setAttribute(Qt.WA_TransparentForMouseEvents)
            h = QHBoxLayout(w)
            h.setContentsMargins(4, 2, 4, 2)
            chip = label({"Ozon": "Ozon", "WB": "WB", "Flip": "Flip"}.get(o["market"], o["market"]), "chip" + o["market"])
            chip.setFixedWidth(54)
            chip.setAlignment(Qt.AlignCenter)
            col = QVBoxLayout()
            col.setSpacing(0)
            col.addWidget(label(o["number"]))
            col.addWidget(label(f"{self._books_word(o['total'])} · {o['done']} из {o['total']} собрано" if o["status"] == "wait" else f"{self._books_word(o['total'])} · {STATUS_RU.get(o['status'], '')}", "dim"))
            h.addWidget(chip)
            h.addLayout(col, 1)
            h.addWidget(label(o["created"], "dim"))
            it.setSizeHint(w.sizeHint().expandedTo(w.minimumSizeHint()).grownBy(QMargins(0, 8, 0, 8)))
            self.order_list.addItem(it)
            self.order_list.setItemWidget(it, w)
            if o["id"] == self.order_id:
                sel = it
        if sel is None and self.order_list.count():
            sel = self.order_list.item(0)
            self.order_id = sel.data(Qt.UserRole)
        if sel is not None:
            self.order_list.setCurrentItem(sel)
        self.order_list.blockSignals(False)
        if not orders:
            self.order_id = None

    @staticmethod
    def _books_word(n):
        m, k = n % 100, n % 10
        return f"{n} " + ("книг" if 10 < m < 15 else "книга" if k == 1 else "книги" if 2 <= k <= 4 else "книг")

    def _order_selected(self, cur, _prev):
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
        self.detail.setVisible(True)
        if not o:
            self.d_chip.setText("")
            self.d_number.setText("Нет заказов в этом списке")
            self.d_info.setText("")
            self.progress.setValue(0)
            self.d_done.setText("")
            self.d_next.setText("")
            self.scan.setEnabled(False)
            self.btn_finish.setEnabled(False)
            return
        self.d_chip.setText(o["market"])
        self.d_chip.setObjectName("chip" + o["market"])
        self.d_chip.style().unpolish(self.d_chip)
        self.d_chip.style().polish(self.d_chip)
        self.d_number.setText(o["number"])
        self.d_info.setText(f"{self._books_word(o['total'])} · {o['sum']:,} ₸".replace(",", " "))
        self.progress.setMaximum(max(o["total"], 1))
        self.progress.setValue(o["done"])
        self.d_done.setText(f"Собрано {o['done']} из {o['total']}")
        cur = next((i for i in o["items"] if not i["packed"]), None)
        for it in o["items"]:
            self.rows_lay.insertWidget(self.rows_lay.count() - 1, self._book_row(it, it is cur and o["status"] == "wait", o["status"] == "wait"))
        self.d_next.setText(f"Следующая: {cur['author']} — «{cur['title']}», полка {cur['place']}" if cur and o["status"] == "wait" else "")
        active = o["status"] == "wait"
        self.scan.setEnabled(active)
        self.btn_finish.setEnabled(active and o["done"] == o["total"])
        self.btn_finish.setText("Упаковано" if active else STATUS_RU.get(o["status"], ""))

    def _book_row(self, it, current, active):
        f = ClickFrame()
        f.setObjectName("bookRow")
        f.setProperty("current", "true" if current else "false")
        f.setProperty("done", "true" if it["packed"] else "false")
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
        col.addWidget(label(f"{it['author']} · номер {it['code']}", "dim"))
        h.addLayout(col, 1)
        pl = QVBoxLayout()
        pl.setSpacing(0)
        pl.addWidget(label("Полка", "dim"), 0, Qt.AlignRight)
        p = label(it["place"])
        p.setStyleSheet("font-weight:700; font-size:16px;")
        pl.addWidget(p, 0, Qt.AlignRight)
        h.addLayout(pl)
        mark = label("✔" if it["packed"] else "○", "ok" if it["packed"] else "dim")
        mark.setStyleSheet("font-size:20px;")
        mark.setFixedWidth(28)
        mark.setAlignment(Qt.AlignCenter)
        h.addWidget(mark)
        if active:
            f.clicked.connect(lambda i=it: self._toggle(i))
            f.setToolTip("Щёлкните, чтобы отметить или снять отметку")
        return f

    def _toggle(self, it):
        self.store.set_item(it["id"], not it["packed"], "pc")
        self.refresh()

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
                o = self.store.order(others[0])
                self._say(f"Книги {code} нет в этом заказе, она в заказе {o['number']}", False)
            else:
                self._say(f"Книги {code} нет в этом заказе", False)
            QApplication.beep()
        self.refresh()
        self.scan.setFocus()

    def _say(self, text, good):
        self.feedback.setObjectName("ok" if good else "bad")
        self.feedback.style().unpolish(self.feedback)
        self.feedback.style().polish(self.feedback)
        self.feedback.setText(text)

    def _finish(self):
        if self.order_id:
            r = self.store.finish_order(self.order_id, "pc")
            if r["ok"]:
                self.order_id = None
            self.refresh()

    # ---------- книги ----------
    def _books_page(self):
        page = QWidget()
        page.setObjectName("page")
        v = QVBoxLayout(page)
        v.setContentsMargins(20, 14, 20, 12)
        v.setSpacing(12)
        v.addWidget(label("Книги", "h1"))
        self.book_q = QLineEdit()
        self.book_q.setPlaceholderText("Найти книгу: номер, автор, название (слова в любом порядке)")
        self.book_q.textChanged.connect(self._fill_books)
        v.addWidget(self.book_q)
        self.book_table = QTableWidget(0, 5)
        self.book_table.setHorizontalHeaderLabels(["Номер", "Автор", "Название", "Полка", "Цена, ₸"])
        self.book_table.verticalHeader().setVisible(False)
        self.book_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.book_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        hh = self.book_table.horizontalHeader()
        hh.setSectionResizeMode(2, QHeaderView.Stretch)
        hh.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        v.addWidget(self.book_table, 1)
        self.book_count = label("", "dim")
        v.addWidget(self.book_count)
        return page

    def _fill_books(self):
        q = self.book_q.text()
        rows = self.store.find_books(q, 200) if q.strip() else self.store.books()
        self.book_table.setRowCount(len(rows))
        for r, b in enumerate(rows):
            for c, val in enumerate((b["code"], b["author"], b["title"], b["place"], f"{b['price']:,}".replace(",", " "))):
                it = QTableWidgetItem(val)
                if c == 4:
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.book_table.setItem(r, c, it)
        self.book_count.setText(f"Показано {len(rows)} из {self.store.book_count()}")

    # ---------- настройки ----------
    def _settings_page(self):
        page = QWidget()
        page.setObjectName("page")
        outer = QVBoxLayout(page)
        outer.setContentsMargins(20, 14, 20, 12)
        outer.addWidget(label("Настройки", "h1"))
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        host = QWidget()
        host.setObjectName("page")
        v = QVBoxLayout(host)
        v.setSpacing(14)
        sc.setWidget(host)
        outer.addWidget(sc, 1)

        # оформление
        c = card()
        cv = QVBoxLayout(c)
        cv.setContentsMargins(18, 14, 18, 14)
        cv.addWidget(label("Оформление", "h2"))
        self.r_fluent, self.r_aero = QRadioButton("Fluent (Windows 11) — основная тема"), QRadioButton("Windows Aero (Windows 7)")
        (self.r_aero if self.settings["theme"] == "aero" else self.r_fluent).setChecked(True)
        self.r_fluent.toggled.connect(lambda on: on and self.apply_theme("fluent"))
        self.r_aero.toggled.connect(lambda on: on and self.apply_theme("aero"))
        cv.addWidget(self.r_fluent)
        cv.addWidget(self.r_aero)
        v.addWidget(c)

        # iPad и телефон
        c = card()
        cv = QVBoxLayout(c)
        cv.setContentsMargins(18, 14, 18, 14)
        cv.addWidget(label("iPad для упаковки и телефон", "h2"))
        self.cb_server = QCheckBox("Показывать заказы на iPad (Book Plus Classic) и на телефоне (Book Plus Android)")
        self.cb_server.setChecked(bool(self.settings["server_on"]))
        self.cb_server.toggled.connect(self._server_toggled)
        cv.addWidget(self.cb_server)
        self.l_ipad_state = label("", None, True)
        self.l_addr = label("", None, True)
        self.l_code = label("", None, True)
        cv.addWidget(self.l_ipad_state)
        cv.addWidget(self.l_addr)
        row = QHBoxLayout()
        row.addWidget(self.l_code, 1)
        b = QPushButton("Новый код")
        b.clicked.connect(self._new_code)
        row.addWidget(b)
        cv.addLayout(row)
        self.cb_covers = QCheckBox("Отправлять цвет обложки на iPad и телефон (картинок книг пока нет)")
        self.cb_covers.setChecked(bool(self.settings["send_covers"]))
        self.cb_covers.toggled.connect(lambda on: self.settings.set("send_covers", bool(on)))
        cv.addWidget(self.cb_covers)
        cv.addWidget(label("Что происходит (последние события)", "dim"))
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setFixedHeight(120)
        cv.addWidget(self.log)
        v.addWidget(c)

        # площадки
        c = card()
        cv = QVBoxLayout(c)
        cv.setContentsMargins(18, 14, 18, 14)
        cv.addWidget(label("Площадки", "h2"))
        self.f_ozon_id, self.f_ozon_key, self.f_wb, self.f_flip = QLineEdit(), QLineEdit(), QLineEdit(), QLineEdit()
        for edit, key, ph in ((self.f_ozon_id, "ozon_client_id", "Ozon: Client-Id"), (self.f_ozon_key, "ozon_api_key", "Ozon: API-ключ"),
                              (self.f_wb, "wb_token", "Wildberries: токен"), (self.f_flip, "flip_sheet_url", "Flip: ссылка на таблицу «Заказы_Flip» в виде CSV")):
            edit.setPlaceholderText(ph)
            edit.setText(self.settings[key])
            if key in ("ozon_api_key", "wb_token"):
                edit.setEchoMode(QLineEdit.Password)
            cv.addWidget(edit)
        cv.addWidget(label("Ключи лежат только в вашем компьютере (папка BookPlus в %APPDATA%). Настоящие ключи в этой версии ещё не проверялись.", "dim", True))
        b = QPushButton("Сохранить ключи")
        b.clicked.connect(self._save_keys)
        cv.addWidget(b, 0, Qt.AlignLeft)
        v.addWidget(c)

        # данные
        c = card()
        cv = QVBoxLayout(c)
        cv.setContentsMargins(18, 14, 18, 14)
        cv.addWidget(label("Данные", "h2"))
        cv.addWidget(label("Сейчас в программе тестовые данные: 20 выдуманных книг и 9 заказов. Настоящий каталог (Excel и облако) подключим позже.", None, True))
        row = QHBoxLayout()
        b1, b2 = QPushButton("Убрать тестовые заказы"), QPushButton("Вернуть тестовые данные")
        b1.clicked.connect(lambda: (self.store.clear_demo(), self.settings.set("demo", False), self.refresh()))
        b2.clicked.connect(lambda: (self.store.seed_demo(), self.settings.set("demo", True), self.refresh()))
        row.addWidget(b1)
        row.addWidget(b2)
        row.addStretch(1)
        cv.addLayout(row)
        v.addWidget(c)
        v.addStretch(1)
        return page

    def _save_keys(self):
        for key, edit in (("ozon_client_id", self.f_ozon_id), ("ozon_api_key", self.f_ozon_key), ("wb_token", self.f_wb), ("flip_sheet_url", self.f_flip)):
            self.settings.set(key, edit.text().strip())
        self.statusBar().showMessage("Ключи сохранены", 4000)

    def _new_code(self):
        import secrets
        self.settings.set("server_code", "".join(secrets.choice("0123456789") for _ in range(4)))
        self._update_ipad_info()

    # ---------- сервер для iPad ----------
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

    def _server_toggled(self, on):
        self.settings.set("server_on", bool(on))
        self.start_server()
        self._update_ipad_info()

    def _update_ipad_info(self):
        s = self.server
        if not self.settings["server_on"]:
            self.l_ipad_state.setText("Выключено: iPad и телефон заказы не видят.")
            self.l_addr.setText("")
        elif not s:
            self.l_ipad_state.setText(f"Не удалось запустить: {getattr(self, 'server_error', '')}. Возможно, порт {self.settings['server_port']} занят.")
            self.l_addr.setText("")
        else:
            c = s.connected()
            self.l_ipad_state.setText("Подключено: " + ", ".join(c) if c else "Пока никто не подключён.")
            self.l_addr.setText(f"Адрес для iPad и телефона: http://{local_address()}:{s.port}")
        self.l_code.setText(f"Код подключения: {self.settings['server_code']}")
        self.log.setPlainText("\n".join(f"{e['ts'][11:]}  {e['source']}: {e['text']}" for e in self.store.events(12)))

    # ---------- получение заказов ----------
    def fetch_orders(self):
        s = self.settings
        if not (s["ozon_api_key"] or s["wb_token"] or s["flip_sheet_url"]):
            self.statusBar().showMessage("Площадки не настроены: Настройки → Площадки", 6000)
            return
        self.btn_fetch.setEnabled(False)
        self.statusBar().showMessage("Получаю заказы…")
        threading.Thread(target=lambda: self.fetched.emit(markets.fetch_all(self.store, self.settings)), daemon=True).start()

    def _fetched(self, res):
        result, errors = res
        self.btn_fetch.setEnabled(True)
        self.statusBar().showMessage(("Получено: " + ", ".join(f"{k} {v}" for k, v in result.items())) + (" · ошибки: " + "; ".join(errors) if errors else ""), 10000)
        self.refresh()

    # ---------- обновление ----------
    def _nav_changed(self, row):
        self.pages.setCurrentIndex(max(row, 0))
        self.refresh()

    def _tick(self):
        self._update_status()
        if self.pages.currentIndex() == 2:
            self._update_ipad_info()

    def _update_status(self):
        self.st_catalog.setText(f"Каталог: {self.store.book_count()} книг" + (" (тестовые)" if self.settings["demo"] else ""))
        c = self.server.connected() if self.server else {}
        self.st_ipad.setText("   iPad и телефон: " + (", ".join(c) if c else ("ждут подключения" if self.server else "выключено")))
        s = self.settings
        marks = [f"● {n}" for n, on in (("Ozon", s["ozon_api_key"]), ("Wildberries", s["wb_token"]), ("Flip", s["flip_sheet_url"])) if on]
        self.market_dots.setText("   ".join(marks) if marks else "площадки не настроены")

    def refresh(self):
        self._fill_orders()
        self._fill_detail()
        self._fill_books()
        self._update_status()
        self._update_ipad_info()

    def closeEvent(self, e):
        self.stop_server()
        super().closeEvent(e)
