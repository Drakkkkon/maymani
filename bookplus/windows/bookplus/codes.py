"""Номер книги: из ручного ввода или штрихкода (EAN-13 с нулями и контрольной цифрой)."""
import re

SCANNER_MIN_LEN = 8  # длинное значение — со сканера, последняя цифра контрольная


def parse_book_code(raw: str) -> str:
    value = str(raw or "").strip()
    if not value:
        return ""
    if re.fullmatch(r"\d+", value):
        return _norm(value)
    m = re.search(r"(\d{2,})", value)
    return _norm(m.group(1)) if m else value


def _norm(digits: str) -> str:
    if len(digits) >= SCANNER_MIN_LEN:
        digits = digits[:-1]
    return str(int(digits)) if digits else ""


def ean13_check(twelve: str) -> str:
    total = sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(twelve))
    return str((-total) % 10)


def book_barcode(code: str) -> str:
    """Штрихкод наклейки: код книги, дополненный нулями до 12 цифр, и контрольная цифра."""
    twelve = str(int(code)).zfill(12)
    return twelve + ean13_check(twelve)
