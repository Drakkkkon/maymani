"""Списки для телефона: обычные веб-страницы, которые открываются в браузере телефона по адресу компьютера в домашней сети."""
import html

CSS = ("body{font-family:Arial,sans-serif;margin:0;background:#f2f2f2;color:#222}h1{font-size:20px;margin:0;padding:14px 16px;background:#0067c0;color:#fff}"
       ".c{background:#fff;margin:10px;padding:10px 14px;border-radius:8px}.s{font-size:20px;font-weight:700;color:#0067c0}.d{color:#666;font-size:14px}"
       "a{color:#0067c0}.row{display:flex;justify-content:space-between;gap:10px;padding:6px 0;border-bottom:1px solid #eee}")


def _page(title, body, refresh=True):
    return (f'<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            + ('<meta http-equiv="refresh" content="20">' if refresh else "") + f"<title>{html.escape(title)}</title><style>{CSS}</style></head><body><h1>{html.escape(title)}</h1>{body}</body></html>")


def picking_html(store):
    """Список сборки: книги ждущих заказов по порядку полок, чтобы пройти склад один раз."""
    items = []
    for o in store.orders("wait"):
        for it in store.order(o["id"])["items"]:
            if not it["packed"]:
                items.append((it["place"] or "?", it["code"], it["author"], it["title"], o["market"], o["number"]))
    items.sort()
    if not items:
        return _page("Список сборки", '<div class="c">Все собрано. Ждущих книг нет.</div>')
    out = []
    cur = None
    for place, code, author, title, market, number in items:
        if place != cur:
            if cur is not None:
                out.append("</div>")
            cur = place
            out.append(f'<div class="c"><div class="s">Полка {html.escape(place)}</div>')
        out.append(f'<div class="row"><div><b>{html.escape(title)}</b><div class="d">{html.escape(author)} · № {html.escape(code)}</div></div><div class="d">{html.escape(market)}<br>{html.escape(number)}</div></div>')
    out.append("</div>")
    return _page(f"Список сборки · {len(items)} книг", "".join(out))


def shelves_html(store, query=""):
    """Книги по полкам (для проверки с телефона)."""
    books = [b for b in store.books() if int(b.get("qty") or 0) > 0 and b["title"]]
    q = (query or "").strip().casefold()
    if q:
        books = [b for b in books if str(b["place"]).casefold().startswith(q)]
    books.sort(key=lambda b: (str(b["place"]), b["author"]))
    out, cur = [], None
    for b in books[:600]:
        if b["place"] != cur:
            if cur is not None:
                out.append("</div>")
            cur = b["place"]
            out.append(f'<div class="c"><div class="s">Полка {html.escape(str(cur))}</div>')
        out.append(f'<div class="row"><div><b>{html.escape(b["title"])}</b><div class="d">{html.escape(b["author"])} · № {html.escape(b["code"])}</div></div><div class="d">{int(b["price"] or 0)} ₸</div></div>')
    if out:
        out.append("</div>")
    return _page("Книги по полкам", "".join(out) or '<div class="c">Ничего не найдено.</div>', refresh=False)
