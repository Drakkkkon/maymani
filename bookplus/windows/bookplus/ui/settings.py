"""Настройки: оформление, рабочее место, подключения, iPad и телефон, тестовые данные."""
import webbrowser

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication, QLinearGradient, QColor, QPainter, QPixmap
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSpinBox, QVBoxLayout, QWidget, QFrame)

from .. import __version__
from ..server import local_address
from .kit import Page, ask, button, card, info, label
from .shell import WORKPLACES


def _thumb(aero):
    pm = QPixmap(270, 70)
    p = QPainter(pm)
    g = QLinearGradient(0, 0, 270, 70)
    if aero:
        g.setColorAt(0, QColor("#3a7dc0"))
        g.setColorAt(1, QColor("#14407a"))
    else:
        g.setColorAt(0, QColor("#cfd9ff"))
        g.setColorAt(1, QColor("#f0d9f0"))
    p.fillRect(pm.rect(), g)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#ffffff"))
    p.drawRoundedRect(60, 14, 190, 52, 3 if aero else 8, 3 if aero else 8)
    p.setBrush(QColor("#d6e8fb" if aero else "#e1ecfa"))
    p.drawRect(70, 30, 170, 10)
    p.setBrush(QColor("#e6e6e6"))
    p.drawRect(14, 26, 38, 8)
    p.drawRect(14, 40, 38, 8)
    p.end()
    return pm


def row(title, sub, right):
    f = QWidget()
    h = QHBoxLayout(f)
    h.setContentsMargins(0, 6, 0, 6)
    col = QVBoxLayout()
    col.setSpacing(0)
    col.addWidget(label(title))
    col.addWidget(label(sub, "dim"))
    h.addLayout(col, 1)
    h.addWidget(right)
    return f


def line():
    f = QFrame()
    f.setObjectName("line")
    return f


class SettingsPage(Page):
    def __init__(self, win):
        super().__init__(win, "Настройки")
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        host = QWidget()
        host.setObjectName("rowsHost")
        v = QVBoxLayout(host)
        v.setSpacing(14)
        v.setContentsMargins(0, 0, 8, 0)
        sc.setWidget(host)
        self.outer.addWidget(sc, 1)

        # оформление
        c = card((20, 14, 20, 14))
        c.layout().addWidget(label("Оформление", "h2"))
        tr = QHBoxLayout()
        self.group = QButtonGroup(self)
        self.theme_btn = {}
        for key, name, sub in (("fluent", "Windows 11 (Fluent)", "Основная тема: светлая, скруглённая"), ("aero", "Windows 7 (Aero)", "Стекло, панель команд, как в проводнике")):
            b = QPushButton()
            b.setObjectName("themeCard")
            b.setCheckable(True)
            b.setFixedSize(300, 150)
            lay = QVBoxLayout(b)
            th = QLabel()
            th.setPixmap(_thumb(key == "aero").scaled(270, 70, Qt.IgnoreAspectRatio, Qt.SmoothTransformation))
            th.setAttribute(Qt.WA_TransparentForMouseEvents)
            lay.addWidget(th)
            t = label(name)
            t.setStyleSheet("font-weight:700;")
            t.setAttribute(Qt.WA_TransparentForMouseEvents)
            s = label(sub, "dim")
            s.setAttribute(Qt.WA_TransparentForMouseEvents)
            lay.addWidget(t)
            lay.addWidget(s)
            self.group.addButton(b)
            self.theme_btn[key] = b
            b.clicked.connect(lambda _=False, k=key: self.win.apply_theme(k))
            tr.addWidget(b)
        tr.addWidget(label("Тема меняется сразу, без перезапуска.\nРасположение разделов и все функции одинаковы в обеих темах.", "dim", True), 1)
        c.layout().addLayout(tr)
        c.layout().addWidget(line())
        self.scale = QComboBox()
        for n in (100, 110, 120, 130, 150):
            self.scale.addItem(f"{n} %", n)
        self.scale.setFixedWidth(130)
        self.scale.currentIndexChanged.connect(self._scale)
        c.layout().addWidget(row("Размер интерфейса", "Крупнее — удобно на сенсорном экране", self.scale))
        v.addWidget(c)

        # рабочее место
        c = card((20, 14, 20, 14))
        c.layout().addWidget(label("Рабочее место", "h2"))
        self.place = QComboBox()
        self.place.addItems(list(WORKPLACES))
        self.place.setFixedWidth(130)
        self.place.currentTextChanged.connect(self.win.set_workplace)
        c.layout().addWidget(row("Это рабочее место", "От него зависит, какие разделы видны в меню", self.place))
        c.layout().addWidget(line())
        sc_l = label('<span style="color:#0f7b0f">●</span> Готов')
        sc_l.setTextFormat(Qt.RichText)
        c.layout().addWidget(row("Сканер штрихкодов", "Работает как клавиатура, дополнительных настроек нет", sc_l))
        v.addWidget(c)

        # подключения
        c = card((20, 14, 20, 14))
        c.layout().addWidget(label("Подключения", "h2"))
        self.conn = {}
        for key, title, sub, target in (("ozon", "Ozon", "Client-Id и ключ API. Сами ключи на экране не показываются", "keys"), ("wb", "Wildberries", "Токен API", "keys"),
                                         ("google", "Google-таблицы и Склад", "Файл доступа сервисного аккаунта", "keys"), ("ipad", "iPad и телефон для упаковки", "Показывает заказы, принимает отметки «пробито»", None)):
            st = label("")
            st.setTextFormat(Qt.RichText)
            self.conn[key] = st
            box = QWidget()
            hb = QHBoxLayout(box)
            hb.setContentsMargins(0, 0, 0, 0)
            hb.addWidget(st)
            hb.addWidget(button("Изменить" if target else "Настроить", slot=(lambda t=target: self.win.go(t)) if target else self.ipad_open))
            c.layout().addWidget(row(title, sub, box))
            c.layout().addWidget(line())
        v.addWidget(c)

        # iPad и телефон
        self.ipad_card = card((20, 14, 20, 14))
        c = self.ipad_card
        c.layout().addWidget(label("iPad (Book Plus Classic) и телефон (Book Plus Android)", "h2"))
        self.on = QCheckBox("Сервер включён (нужен, чтобы iPad и телефон видели заказы)")
        self.on.toggled.connect(self._server_toggle)
        c.layout().addWidget(self.on)
        self.addr = label("", "h3", True)
        c.layout().addWidget(self.addr)
        r = QHBoxLayout()
        r.addWidget(label("Порт", "dim"))
        self.port = QSpinBox()
        self.port.setRange(1024, 65535)
        r.addWidget(self.port)
        r.addWidget(button("Применить порт", slot=self._port))
        r.addWidget(button("Новый код", slot=self._newcode))
        r.addWidget(button("Копировать адрес", slot=self._copy))
        r.addStretch(1)
        c.layout().addLayout(r)
        self.covers = QCheckBox("Отправлять обложки (цвета) на iPad")
        self.covers.toggled.connect(lambda on: self.settings.set("send_covers", on))
        c.layout().addWidget(self.covers)
        self.ev = label("", "dim", True)
        c.layout().addWidget(self.ev)
        v.addWidget(c)

        # данные
        c = card((20, 14, 20, 14))
        c.layout().addWidget(label("Данные", "h2"))
        self.demo = label("", "dim", True)
        c.layout().addWidget(self.demo)
        r = QHBoxLayout()
        r.addWidget(button("Добавить тестовые данные", slot=self._seed))
        r.addWidget(button("Убрать тестовые данные", danger=True, slot=self._clear))
        r.addStretch(1)
        c.layout().addLayout(r)
        c.layout().addWidget(label(f"Book+ Windows {__version__}. Данные лежат в папке программы на этом компьютере.", "dim"))
        v.addWidget(c)
        v.addStretch(1)

    def refresh(self):
        s = self.settings
        for k, b in self.theme_btn.items():
            b.setChecked(k == s["theme"])
        for w, val in ((self.scale, s["ui_scale"]),):
            w.blockSignals(True)
            i = w.findData(val)
            w.setCurrentIndex(i if i >= 0 else 0)
            w.blockSignals(False)
        self.place.blockSignals(True)
        self.place.setCurrentText(s["workplace"])
        self.place.blockSignals(False)
        self._status()

    def _dot(self, ok, text_ok, text_no="Не подключено"):
        return f'<span style="color:{"#0f7b0f" if ok else "#9a9a9a"}">●</span> {text_ok if ok else text_no}'

    def tick(self):
        self._status()

    def _status(self):
        s = self.settings
        self.conn["ozon"].setText(self._dot(s["ozon_api_key"], "Подключён"))
        self.conn["wb"].setText(self._dot(s["wb_token"], "Подключён"))
        self.conn["google"].setText(self._dot(s["google_file"], "Подключено"))
        srv = self.win.server
        cl = srv.connected() if srv else {}
        self.conn["ipad"].setText(self._dot(bool(cl), "Подключён: " + ", ".join(cl), "Сервер работает, ждём подключения" if srv else "Выключено"))
        self.on.blockSignals(True)
        self.on.setChecked(bool(s["server_on"]))
        self.on.blockSignals(False)
        self.covers.blockSignals(True)
        self.covers.setChecked(bool(s["send_covers"]))
        self.covers.blockSignals(False)
        self.port.setValue(int(s["server_port"]) or 8765)
        if srv:
            self.addr.setText(f"Адрес для iPad и телефона:  {local_address()}:{srv.port}      Код: {s['server_code']}")
        else:
            self.addr.setText(("Сервер не запустился: " + self.win.server_error) if self.win.server_error else "Сервер выключен.")
        ev = self.store.events(5)
        self.ev.setText("Последние события:\n" + "\n".join(f"{e['ts'][11:16]}  {e['source']}: {e['text']}" for e in ev) if ev else "Событий пока нет.")
        self.demo.setText("Сейчас в каталоге есть тестовые книги и заказы." if s["demo"] else "Тестовые данные выключены: работают только ваши данные.")

    def _scale(self):
        self.win.apply_theme(None, self.scale.currentData())

    def ipad_open(self):
        self.ipad_card.setFocus()
        self.outer.itemAt(1).widget().ensureWidgetVisible(self.ipad_card)

    def _server_toggle(self, on):
        self.settings.set("server_on", on)
        self.win.start_server()
        self._status()

    def _port(self):
        self.settings.set("server_port", self.port.value())
        self.win.start_server()
        self._status()

    def _newcode(self):
        import secrets
        self.settings.set("server_code", "".join(secrets.choice("0123456789") for _ in range(4)))
        self._status()

    def _copy(self):
        if self.win.server:
            QGuiApplication.clipboard().setText(f"{local_address()}:{self.win.server.port}")
            self.say("Адрес скопирован")

    def _seed(self):
        self.store.seed_demo()
        self.settings.set("demo", True)
        self.win.refresh()

    def _clear(self):
        if ask(self, "Убрать тестовые книги и тестовые заказы? Ваши данные останутся."):
            self.store.clear_demo()
            self.settings.set("demo", False)
            self.win.refresh()
