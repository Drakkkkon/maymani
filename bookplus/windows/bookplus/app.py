"""Запуск: python -m bookplus.app. Для проверок: --selftest (без показа окна), --shot файл.png --theme fluent|aero --page ключ_раздела (например orders_market, sotnya, settings), --size ШxВ."""
import argparse, os, sys


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        if s is not None and hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8")   # на Windows консоль может быть в cp1252
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--shot")
    ap.add_argument("--theme")
    ap.add_argument("--page", default="orders_market")
    ap.add_argument("--size", default="1280x800")
    ap.add_argument("--home", help="папка данных (для проверок)")
    a = ap.parse_args(argv)
    if a.home:
        os.environ["BOOKPLUS_HOME"] = a.home
    if a.selftest or a.shot:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    from PySide6.QtWidgets import QApplication
    from .settings import Settings, data_dir
    from .store import Store
    from .ui.shell import MainWindow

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
        w, h = (int(x) for x in a.size.split("x"))
        win.resize(w, h)
        win.go(a.page)
        win.show()
        app.processEvents()
        win.grab().save(a.shot)
        win.close()
        return 0
    if a.selftest:
        win.show()
        return selftest(win, store)
    win.show()
    return app.exec()


from .selftest import selftest   # noqa


if __name__ == "__main__":
    sys.exit(main())
