"""Запуск: python -m bookplus.app. Для проверок: --selftest (без показа окна), --shot файл.png --theme fluent|aero --page 0|1|2."""
import argparse, os, sys


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        if s is not None and hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")   # на Windows консоль может быть в cp1252
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--shot")
    ap.add_argument("--theme")
    ap.add_argument("--page", type=int, default=0)
    ap.add_argument("--home", help="папка данных (для проверок)")
    a = ap.parse_args(argv)
    if a.home:
        os.environ["BOOKPLUS_HOME"] = a.home
    if a.selftest or a.shot:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    from PySide6.QtWidgets import QApplication
    from .settings import Settings, data_dir
    from .store import Store
    from .ui.main_window import MainWindow

    app = QApplication(sys.argv[:1])
    settings = Settings()
    if a.theme:
        settings.values["theme"] = a.theme
    if a.selftest or a.shot:
        settings.values["server_port"] = 0   # любой свободный порт: проверка не мешает рабочей копии
    store = Store(":memory:" if (a.selftest or a.shot) else data_dir() / "bookplus.db")
    if settings["demo"]:
        store.seed_demo()
    win = MainWindow(store, settings)
    if a.shot:
        win.nav.setCurrentRow(a.page)
        win.show()
        app.processEvents()
        win.grab().save(a.shot)
        win.close()
        return 0
    if a.selftest:
        return selftest(win, store)
    win.show()
    return app.exec()


def selftest(win, store):
    """Проходит по окну как человек: пробивает книги, упаковывает, листает страницы, переключает тему."""
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import Qt
    app = QApplication.instance()
    def check(c, t):
        if not c:
            print("ОШИБКА:", t)
            raise SystemExit(1)
    app.processEvents()
    check(win.order_list.count() == 6, "в списке 6 ждущих заказов")
    check(win.tab_btn["wait"].text().endswith("· 6"), "счётчик на вкладке")
    check(win.d_number.text() == "48213377-0142-1", "выбран первый заказ")
    check(not win.btn_finish.isEnabled(), "«Упаковано» выключено, пока не всё пробито")
    win.scan.setText("16615")      # книги нет в этом заказе
    win._scan()
    check("нет в этом заказе" in win.feedback.text() and "3318452907" in win.feedback.text(), "подсказка про другой заказ")
    win.scan.setText("16601")
    win._scan()
    check(win.d_done.text() == "Собрано 3 из 3" and win.btn_finish.isEnabled(), "последняя книга пробита")
    win.btn_finish.click()
    app.processEvents()
    check(win.order_list.count() == 5 and win.tab_btn["packed"].text().endswith("· 4"), "заказ ушёл в «Упаковано»")
    win.nav.setCurrentRow(1)
    win.book_q.setText("война мир")
    app.processEvents()
    check(win.book_table.rowCount() == 2, "поиск на странице «Книги»")
    win.nav.setCurrentRow(2)
    win.r_aero.setChecked(True)
    app.processEvents()
    check(win.settings["theme"] == "aero", "тема Aero включилась")
    win.r_fluent.setChecked(True)
    check(win.server is not None, "сервер для iPad запущен")
    import json, urllib.request
    url = f"http://127.0.0.1:{win.server.port}/api/orders?code={win.settings['server_code']}&client=selftest"
    d = json.loads(urllib.request.urlopen(url, timeout=5).read().decode())
    check(d["ok"] and len(d["orders"]) == 5, "iPad получает заказы")
    app.processEvents()
    win._update_ipad_info()
    check("selftest" in win.l_ipad_state.text(), "в настройках видно, что подключился клиент")
    print("Окно: все проверки пройдены")
    win.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
