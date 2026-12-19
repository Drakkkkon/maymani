"""Наклейки: штрихкод книги (EAN-13), наклейка на посылку, бейдж работника (CODE128). Рисуются в PDF или на принтер; размер по умолчанию 58×40 мм."""
from PySide6.QtCore import QMarginsF, QRectF, QSizeF, Qt
from PySide6.QtGui import QColor, QFont, QPageLayout, QPageSize, QPainter, QPdfWriter

from .codes import book_barcode

_L = ["0001101", "0011001", "0010011", "0111101", "0100011", "0110001", "0101111", "0111011", "0110111", "0001011"]
_G = ["0100111", "0110011", "0011011", "0100001", "0011101", "0111001", "0000101", "0010001", "0001001", "0010111"]
_R = ["1110010", "1100110", "1101100", "1000010", "1011100", "1001110", "1010000", "1000100", "1001000", "1110100"]
_PAR = ["LLLLLL", "LLGLGG", "LLGGLG", "LLGGGL", "LGLLGG", "LGGLLG", "LGGGLL", "LGLGLG", "LGLGGL", "LGGLGL"]


def ean13_bits(d13: str) -> str:
    """95 модулей EAN-13 (1 — чёрный)."""
    assert len(d13) == 13 and d13.isdigit()
    par = _PAR[int(d13[0])]
    bits = "101"
    for i, ch in enumerate(d13[1:7]):
        bits += (_L if par[i] == "L" else _G)[int(ch)]
    bits += "01010"
    for ch in d13[7:]:
        bits += _R[int(ch)]
    return bits + "101"


_C128 = ("212222 222122 222221 121223 121322 131222 122213 122312 132212 221213 221312 231212 112232 122132 122231 113222 123122 123221 223211 221132 221231 "
         "213212 223112 312131 311222 321122 321221 312212 322112 322211 212123 212321 232121 111323 131123 131321 112313 132113 132311 211313 231113 231311 "
         "112133 112331 132131 113123 113321 133121 313121 211331 231131 213113 213311 213131 311123 311321 331121 312113 312311 332111 314111 221411 431111 "
         "111224 111422 121124 121421 141122 141221 112214 112412 122114 122411 142112 142211 241211 221114 413111 241112 134111 111242 121142 121241 114212 "
         "124112 124211 411212 421112 421211 212141 214121 412121 111143 111341 131141 114113 114311 411113 411311 113141 114131 311141 411131 211412 211214 "
         "211232 2331112").split()


def code128_bits(text: str) -> str:
    """CODE128 набор B (латиница, цифры, знаки)."""
    vals = [104] + [ord(c) - 32 for c in text]
    vals.append((vals[0] + sum(i * v for i, v in enumerate(vals[1:], 1))) % 103)
    vals.append(106)
    bits, black = "", True
    for v in vals:
        for w in _C128[v]:
            bits += ("1" if black else "0") * int(w)
            black = not black
    return bits


def _bars(p: QPainter, bits: str, x, y, w, h):
    mod = w / len(bits)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("black"))
    i = 0
    while i < len(bits):
        if bits[i] == "1":
            j = i
            while j < len(bits) and bits[j] == "1":
                j += 1
            p.drawRect(QRectF(x + i * mod, y, (j - i) * mod, h))
            i = j
        else:
            i += 1


def _text(p: QPainter, rect, text, size, bold=False, align=Qt.AlignCenter):
    f = QFont("Arial")
    f.setPointSizeF(size)
    f.setBold(bold)
    p.setFont(f)
    p.setPen(QColor("black"))
    p.drawText(rect, int(align) | Qt.TextWordWrap, text)


def draw_book_label(p: QPainter, r: QRectF, b: dict):
    """Наклейка книги: номер, полка, автор, название, цена, штрихкод."""
    m = r.width() * 0.04
    r = r.adjusted(m, m, -m, -m)
    h = r.height()
    _text(p, QRectF(r.x(), r.y(), r.width() * 0.6, h * 0.16), f"№ {b['code']}", 11, True, Qt.AlignLeft | Qt.AlignVCenter)
    _text(p, QRectF(r.x() + r.width() * 0.55, r.y(), r.width() * 0.45, h * 0.16), f"полка {b.get('place', '')}", 9, False, Qt.AlignRight | Qt.AlignVCenter)
    _text(p, QRectF(r.x(), r.y() + h * 0.17, r.width(), h * 0.30), f"{b.get('author', '')}\n{b.get('title', '')}", 7.5, False, Qt.AlignLeft | Qt.AlignTop)
    code = book_barcode(b["code"])
    _bars(p, ean13_bits(code), r.x() + r.width() * 0.08, r.y() + h * 0.48, r.width() * 0.84, h * 0.34)
    _text(p, QRectF(r.x(), r.y() + h * 0.83, r.width() * 0.62, h * 0.17), " ".join([code[0], code[1:7], code[7:]]), 7.5, False, Qt.AlignLeft | Qt.AlignVCenter)
    if b.get("price"):
        _text(p, QRectF(r.x() + r.width() * 0.55, r.y() + h * 0.83, r.width() * 0.45, h * 0.17), f"{int(b['price']):,} ₸".replace(",", " "), 10, True, Qt.AlignRight | Qt.AlignVCenter)


def draw_order_label(p: QPainter, r: QRectF, o: dict):
    """Наклейка на посылку: площадка, номер заказа, список книг, штрихкод номера заказа."""
    m = r.width() * 0.04
    r = r.adjusted(m, m, -m, -m)
    h = r.height()
    _text(p, QRectF(r.x(), r.y(), r.width(), h * 0.16), f"{o['market']}   {o['number']}", 11, True, Qt.AlignLeft | Qt.AlignVCenter)
    lines = [f"{it['place']}  {it['title'][:26]}" for it in o.get("items", [])][:4]
    more = len(o.get("items", [])) - 4
    if more > 0:
        lines.append(f"… и ещё {more}")
    _text(p, QRectF(r.x(), r.y() + h * 0.17, r.width(), h * 0.38), "\n".join(lines), 7.5, False, Qt.AlignLeft | Qt.AlignTop)
    if o.get("customer"):
        _text(p, QRectF(r.x(), r.y() + h * 0.55, r.width(), h * 0.12), f"{o['customer']} {o.get('phone', '')}", 7.5, False, Qt.AlignLeft | Qt.AlignVCenter)
    _bars(p, code128_bits(str(o["number"])), r.x(), r.y() + h * 0.68, r.width(), h * 0.22)
    _text(p, QRectF(r.x(), r.y() + h * 0.90, r.width(), h * 0.10), f"{len(o.get('items', []))} шт · собрано {o.get('done', 0)}", 7, False, Qt.AlignLeft | Qt.AlignVCenter)


def draw_badge_label(p: QPainter, r: QRectF, w: dict):
    """Бейдж работника: имя и штрихкод CODE128 (P0001)."""
    m = r.width() * 0.05
    r = r.adjusted(m, m, -m, -m)
    h = r.height()
    _text(p, QRectF(r.x(), r.y(), r.width(), h * 0.30), w["name"], 16, True)
    _bars(p, code128_bits(w["badge"]), r.x() + r.width() * 0.05, r.y() + h * 0.34, r.width() * 0.9, h * 0.42)
    _text(p, QRectF(r.x(), r.y() + h * 0.78, r.width(), h * 0.2), w["badge"], 10)


DRAWERS = {"book": draw_book_label, "order": draw_order_label, "badge": draw_badge_label}


def _paint(p: QPainter, device, items, kind):
    from PySide6.QtGui import QPageLayout
    first = True
    for it in items:
        if not first:
            device.newPage()
        first = False
        rect = QRectF(0, 0, device.width(), device.height())
        DRAWERS[kind](p, rect, it)


def export_pdf(path, items, kind="book", size_mm=(58, 40)):
    """Одна наклейка на странице; размер страницы равен размеру наклейки."""
    w = QPdfWriter(str(path))
    w.setPageSize(QPageSize(QSizeF(*size_mm), QPageSize.Millimeter))
    w.setPageMargins(QMarginsF(0, 0, 0, 0))
    w.setResolution(300)
    p = QPainter(w)
    _paint(p, w, items, kind)
    p.end()
    return path


def print_labels(parent, items, kind="book", size_mm=(58, 40)):
    """Диалог печати Windows; можно выбрать принтер этикеток или «Печать в PDF»."""
    from PySide6.QtPrintSupport import QPrintDialog, QPrinter
    pr = QPrinter(QPrinter.HighResolution)
    pr.setPageSize(QPageSize(QSizeF(*size_mm), QPageSize.Millimeter))
    pr.setPageMargins(QMarginsF(0, 0, 0, 0))
    dlg = QPrintDialog(pr, parent)
    if dlg.exec() != QPrintDialog.Accepted:
        return False
    p = QPainter(pr)
    _paint(p, pr, items, kind)
    p.end()
    return True


def preview_image(item, kind="book", size_mm=(58, 40), px_per_mm=8):
    """Картинка наклейки для показа на экране."""
    from PySide6.QtGui import QImage
    img = QImage(int(size_mm[0] * px_per_mm), int(size_mm[1] * px_per_mm), QImage.Format_RGB32)
    img.fill(QColor("white"))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    DRAWERS[kind](p, QRectF(0, 0, img.width(), img.height()), item)
    p.end()
    return img
