"""Проверка окна «как человек»: проходит по всем разделам, пробивает книги, продаёт, печатает, собирает сайт. Запуск: BookPlus.exe --selftest"""
import json
import tempfile
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


def selftest(win, store):
    from PySide6.QtWidgets import QApplication
    from . import __version__, ai, catalog, labels, platforms_api, sitegen
    from .ui.shell import MENU, PAGE_MODULES
    app = QApplication.instance()

    def check(c, t):
        if not c:
            print("ОШИБКА:", t)
            raise SystemExit(1)
    pump = app.processEvents
    pump()
    tmp = Path(tempfile.mkdtemp())

    # --- все разделы открываются ---
    keys = [k for _g, items in MENU for _t, k, _b in items] + ["settings"]
    check(len(keys) == 26 and set(keys) == set(PAGE_MODULES), "25 разделов меню и настройки")
    for k in keys:
        win.go(k)
        pump()
        check(win.page_widgets[k].isVisible(), f"раздел {k} показан")
    check(win.badges["market"].badge.text() == "6" and win.badges["shop"].badge.text() == "2" and win.badges["msg"].badge.text() == "2", "счётчики в меню")

    # --- заказы маркетов ---
    win.go("orders_market")
    p = win.page_widgets["orders_market"]
    check(p.lst.count() == 6 and p.tabs.btn["wait"].text().endswith("· 6"), "6 ждущих заказов")
    check(p.d_number.text() == "48213377-0142-1", "выбран первый заказ")
    check(not p.btn_finish.isEnabled(), "«Упаковано» выключено")
    p.scan.setText("16615")
    p._scan()
    check("нет в этом заказе" in p.feedback.text() and "3318452907" in p.feedback.text(), "подсказка про другой заказ")
    p.scan.setText("16601")
    p._scan()
    check(p.d_done.text() == "Собрано 3 из 3" and p.btn_finish.isEnabled(), "последняя книга пробита")
    p.btn_finish.click()
    pump()
    check(p.lst.count() == 5 and p.tabs.btn["packed"].text().endswith("· 4"), "заказ ушёл в «Упаковано»")
    o = store.order(p.order_id) if p.order_id else store.order(store.orders("packed", "market")[0]["id"])
    img = labels.preview_image(o, "order", (100, 70), 4)
    check(img.width() == 400, "наклейка заказа рисуется")

    # --- заказы магазина, продажа ---
    win.go("orders_shop")
    s = win.page_widgets["orders_shop"]
    check(s.lst.count() == 2, "2 заказа магазина")
    oid = store.create_shop_order("Сайт", "Тест", "+7", ["16620", "16618"])
    win.refresh()
    check(s.lst.count() == 3 and store.counts("shop")["wait"] == 3, "новый заказ магазина")
    s.order_id = oid
    win.go("sale")
    sp = win.page_widgets["sale"]
    sp.code.setText("16610")
    sp.add()
    sp.code.setText("16610")
    sp.add()
    check(len(sp.cart) == 1, "одну книгу нельзя положить дважды")
    sp.code.setText("99999")
    sp.add()
    check(len(sp.cart) == 1 and "нет в каталоге" in sp.msg.text(), "неизвестной книги нет в корзине")
    sp.sell()
    check(store.get_book("16610")["qty"] == 0 and store.count("sales") == 1, "продажа списала книгу")

    # --- каталог: загрузка из Excel, поиск, карточка, наклейки ---
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Номер", "Автор", "Название", "Полка", "Цена"])
    ws.append([17001, "Тест А.", "Новая книга", "Т1-01", 1500])
    wb.save(tmp / "c.xlsx")
    new, upd = catalog.import_catalog(store, tmp / "c.xlsx")
    check((new, upd) == (1, 0) and store.get_book("17001")["price"] == 1500, "каталог загружен из Excel")
    win.search.setText("тест новая")
    pump()
    check(win.popup.count() == 1 and win.popup.isVisible(), "верхний поиск находит книгу")
    win._open_found("17001")
    check(win.current_key == "book_card" and win.page_widgets["book_card"].code == "17001", "поиск открывает карточку")
    bc = win.page_widgets["book_card"]
    bc.form.w["price"].setValue(1700)
    bc.save()
    check(store.get_book("17001")["price"] == 1700, "карточка сохраняется")
    bs = win.page_widgets["book_search"] if "book_search" in win.page_widgets else win.page("book_search")
    win.go("book_search")
    bs.q.setText("война")
    pump()
    check(bs.tbl.rowCount() == 2, "поиск книг")
    pdf = tmp / "l.pdf"
    labels.export_pdf(pdf, [store.get_book("16601"), store.get_book("16602")], "book")
    check(pdf.stat().st_size > 800 and pdf.read_bytes()[:4] == b"%PDF", "наклейки сохраняются в PDF")
    check(len(labels.ean13_bits("4006381333931")) == 95, "штрихкод EAN-13")

    # --- инвентаризация ---
    win.go("inventory")
    inv = win.page_widgets["inventory"]
    sid = store.save("inv_sessions", {"shelf": "К2-01", "started": "2026-12-19T10:00:00"})
    inv.sid = sid
    inv.scan.setText("16601")
    inv._scan()
    inv.scan.setText("16603")
    inv._scan()
    r = store.inv_report(sid)
    check([b["code"] for b in r["found"]] == ["16601"] and [b["code"] for b in r["extra"]] == ["16603"] and [b["code"] for b in r["missing"]] == ["16604"], "отчёт инвентаризации")
    inv.fix()
    check(store.get_book("16603")["place"] == "К2-01" and store.count("stock_moves") == 1, "лишняя книга поставлена на полку, ход записан")

    # --- сотня и ИИ (поддельный Ollama) ---
    class Fake(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers["Content-Length"]))
            body = json.dumps({"response": 'вот {"author":"Гоголь Н. В.","title":"Нос","publisher":"Эксмо","year":"1990","language":"Русский","genre":"Проза","binding":"Мягкий"}'}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    fk = HTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=fk.serve_forever, daemon=True).start()
    win.settings.values["ollama_url"] = f"http://127.0.0.1:{fk.server_port}"
    win.settings.values["ollama_model"] = "test"
    (tmp / "p.jpg").write_bytes(b"\xff\xd8\xff\xd9")
    res = ai.recognize(win.settings, [str(tmp / "p.jpg")])
    check(res["title"] == "Нос" and res["year"] == "1990", "ИИ вернул данные карточки")
    win.settings.values["ollama_model"] = ""
    try:
        ai.recognize(win.settings, [str(tmp / "p.jpg")])
        check(False, "без модели должна быть понятная ошибка")
    except ai.AiError as e:
        check("модел" in str(e), "понятная ошибка без модели")
    fk.shutdown()
    win.go("sotnya")
    so = win.page_widgets["sotnya"]
    so.code = "16602"
    so._ai_done("16602", res)
    check(store.get_book("16602")["title"] == "Нос" and store.get_book("16602")["ai_status"] == "ai", "распознанное попало в карточку")
    so._show()
    so.checked()
    check(store.get_book("16602")["ai_status"] == "checked", "кнопка «Проверено»")
    so.make_blank()
    check(store.book_count() >= 100, "пустые карточки сотни созданы")

    # --- карточки площадок (поддельные запросы) ---
    sent = []
    win.settings.values.update(ozon_client_id="1", ozon_api_key="k", wb_token="t")
    platforms_api.send_ozon(win.settings, [store.get_book("16601")], http=lambda u, h, b: sent.append((u, b)) or {})
    platforms_api.send_wb(win.settings, [store.get_book("16601")], http=lambda u, h, b: sent.append((u, b)) or {})
    check(sent[0][1]["items"][0]["offer_id"] == "16601" and sent[1][1][0]["variants"][0]["vendorCode"] == "16601", "собираются карточки Ozon и WB")
    win.settings.values.update(ozon_client_id="", ozon_api_key="", wb_token="")

    # --- цены ---
    win.go("prices")
    pr = win.page_widgets["prices"]
    pr.flt.setText("16602")
    pr.pct.setValue(10)
    pump()
    check(pr.new_price(1000) == 1100, "расчёт цены")
    pr.rnd.setCurrentIndex(3)
    check(pr.new_price(2570) == 2800, "округление до 100")

    # --- площадки, учёт, склад ---
    win.go("telegram")
    tg = win.page_widgets["telegram"]
    tg.new()
    tg.form.w["code"].setText("16601")
    from .ui.platforms import post_text
    tg.form.w["text"].setPlainText(post_text(store.get_book("16601"), win.settings))
    tg.save()
    check(store.count("posts", "channel='telegram'") == 3, "пост сохранён в очередь")
    try:
        platforms_api.telegram_send(win.settings, "x")
        check(False, "без токена должна быть ошибка")
    except ValueError:
        pass
    n, pages = sitegen.build(store, tmp / "site")
    check((tmp / "site" / "index.html").exists() and (tmp / "site" / "about.html").exists() and n > 10, "сайт собран")
    win.go("workers")
    wk = win.page_widgets["workers"]
    wk.new()
    wk.form.w["name"].setText("Новый")
    wk.save()
    check(store.rows("workers", "name='Новый'")[0]["badge"] == "P0004", "бейдж работника выдан сам")
    check(len(labels.code128_bits("P0004")) > 50, "штрихкод бейджа")
    win.go("shifts")
    sh = win.page_widgets["shifts"]
    sh.who.setEditText("P0001")
    sh.job.setCurrentText("Товаровед")
    sh.start()
    sh.qty.setValue(5)
    sh.stop()
    check(store.rows("work_log", "worker='Асель' AND status='done' AND qty=5"), "смена начата и закончена")
    win.go("conveyor")
    cv = win.page_widgets["conveyor"]
    check(sum(cv.cols[k].count() for k in cv.cols) > 0, "конвейер показывает книги")
    win.go("stock")
    st = win.page_widgets["stock"]
    check(st.n["books"].text().isdigit(), "склад считает книги")
    win.go("editor")
    win.go("mobile")
    check("К3-04" in win.page_widgets["mobile"].view.toPlainText(), "список сборки для телефона")

    # --- настройки и темы ---
    win.go("settings")
    for th in ("aero", "fluent"):
        win.page_widgets["settings"].theme_btn[th].click()
        pump()
        check(win.settings["theme"] == th, f"тема {th}")
    win.apply_theme("fluent", 120)
    pump()
    check(win.settings["ui_scale"] == 120, "размер интерфейса")
    win.apply_theme("fluent", 100)
    win.set_workplace("Касса")
    check(not win.group_buttons["Учёт работы"].isVisible() and win.group_buttons["Заказы"].isVisible(), "рабочее место прячет разделы")
    win.set_workplace("Офис")
    pump()

    # --- сервер для iPad и телефона ---
    check(win.server is not None, "сервер запущен")
    base = f"http://127.0.0.1:{win.server.port}"
    q = f"code={win.settings['server_code']}&client=selftest"
    d = json.loads(urllib.request.urlopen(f"{base}/api/orders?{q}", timeout=5).read().decode())
    check(d["ok"] and len(d["orders"]) >= 5, "iPad получает заказы")
    html = urllib.request.urlopen(f"{base}/list/picking?{q}", timeout=5).read().decode()
    check("Полка К3-04" in html, "телефон получает список сборки")
    html = urllib.request.urlopen(f"{base}/list/shelves?{q}&q=%D0%9A2", timeout=5).read().decode()
    check("К2-0" in html, "телефон получает книги по полкам")
    pump()
    win.go("settings")
    check("selftest" in win.page_widgets["settings"].conn["ipad"].text(), "в настройках видно подключённого клиента")
    check(f"Версия {__version__}" in win.st_ver.text(), "версия в строке состояния")

    # --- тестовые данные можно убрать ---
    store.clear_demo()
    check(store.counts("market") == {} and store.counts("shop") == {"wait": 1} and store.count("messages") == 0 and store.count("workers") == 1, "тестовые данные убираются, свои остаются")
    print(f"Окно: все проверки пройдены (версия {__version__})")
    win.close()
    return 0
