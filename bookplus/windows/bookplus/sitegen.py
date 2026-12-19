"""Сайт-каталог: одна папка с обычными файлами (index.html и страницы блоков). Папку можно положить на любой хостинг или в GitHub Pages."""
import html
import json
from pathlib import Path


STYLE = """body{font-family:Segoe UI,Arial,sans-serif;margin:0;background:#f5f5f5;color:#1b1b1b}header{background:#fff;padding:16px 24px;border-bottom:1px solid #ddd}
h1{margin:0;font-size:22px}nav a{margin-right:14px;color:#0067c0;text-decoration:none}main{max-width:980px;margin:20px auto;padding:0 16px}
input{width:100%;padding:12px;font-size:16px;border:1px solid #bbb;border-radius:6px;box-sizing:border-box}
.b{background:#fff;border-radius:8px;padding:12px 16px;margin:8px 0;display:flex;justify-content:space-between;gap:12px}.p{font-weight:700;white-space:nowrap}.d{color:#666;font-size:14px}"""


def page(title, body, blocks, shop):
    nav = "".join(f'<a href="{html.escape(b["slug"])}.html">{html.escape(b["title"])}</a>' for b in blocks)
    return (f'<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{html.escape(title)}</title><style>{STYLE}</style></head><body><header><h1>{html.escape(shop)}</h1><nav><a href="index.html">Каталог</a>{nav}</nav></header><main>{body}</main></body></html>')


def build(store, folder, shop="Магазин старых книг"):
    """Собирает сайт в папку. Возвращает (сколько книг, сколько страниц)."""
    out = Path(folder)
    out.mkdir(parents=True, exist_ok=True)
    blocks = [b for b in store.rows("site_blocks", "published=1", (), "sort, id") if b["slug"] and b["slug"] != "index"]
    books = [b for b in store.books() if b["title"] and int(b.get("qty") or 0) > 0]
    data = [{"c": b["code"], "a": b["author"], "t": b["title"], "p": int(b["price"] or 0), "y": b.get("year", ""), "u": b.get("publisher", "")} for b in books]
    body = ('<input id="q" placeholder="Найти книгу: автор или название" autofocus><div id="n" class="d"></div><div id="list"></div>'
            f'<script>var D={json.dumps(data, ensure_ascii=False)};'
            'function r(){var q=document.getElementById("q").value.toLowerCase().replace(/ё/g,"е").split(" ").filter(Boolean);var h="",n=0;'
            'D.forEach(function(b){var s=(b.a+" "+b.t+" "+b.c).toLowerCase().replace(/ё/g,"е");if(q.every(function(w){return s.indexOf(w)>=0})){if(n++<200)h+=\'<div class="b"><div><b>\'+b.t+\'</b><div class="d">\'+b.a+(b.u?", "+b.u:"")+(b.y?", "+b.y:"")+\' · № \'+b.c+\'</div></div><div class="p">\'+b.p.toLocaleString("ru")+\' ₸</div></div>\'}});'
            'document.getElementById("list").innerHTML=h;document.getElementById("n").textContent="Найдено: "+n}'
            'document.getElementById("q").oninput=r;r();</script>')
    (out / "index.html").write_text(page(shop, body, blocks, shop), encoding="utf-8")
    for b in blocks:
        text = "".join(f"<p>{html.escape(par)}</p>" for par in b["body"].split("\n") if par.strip())
        (out / f"{b['slug']}.html").write_text(page(b["title"], f"<h2>{html.escape(b['title'])}</h2>{text}", blocks, shop), encoding="utf-8")
    return len(books), 1 + len(blocks)
