"""Загрузка каталога из CSV, Excel (.xlsx) и Word (.docx с таблицей). Колонки ищутся по названию: Номер/Код, Автор, Название, Полка/Место, Цена и так далее."""
import csv, io, re, zipfile
from xml.etree import ElementTree as ET

FIELDS = {
    "code": ("код", "номер", "номер книги", "code", "id", "артикул"),
    "author": ("автор", "авторы", "author"),
    "title": ("название", "наименование", "книга", "title", "заглавие"),
    "place": ("полка", "место", "стеллаж", "place", "shelf"),
    "price": ("цена", "стоимость", "price", "цена тг", "цена, ₸"),
    "publisher": ("издательство", "издат", "publisher"),
    "year": ("год", "год издания", "year"),
    "language": ("язык", "language"),
    "binding": ("переплёт", "переплет", "binding"),
    "condition": ("состояние", "condition"),
    "qty": ("количество", "кол-во", "остаток", "qty"),
}


def _map(header):
    cols = {}
    for i, h in enumerate(header):
        key = re.sub(r"\s+", " ", str(h or "").strip().casefold().replace("ё", "е"))
        for field, names in FIELDS.items():
            if key in {n.replace("ё", "е") for n in names} and field not in cols:
                cols[field] = i
    return cols


def _rows_to_books(table):
    """table: список строк (списки). Первая строка с найденными колонками «код» и «название» считается заголовком."""
    for n, row in enumerate(table[:15]):
        cols = _map(row)
        if "code" in cols and ("title" in cols or "author" in cols):
            break
    else:
        raise ValueError("Не нашёл заголовок: нужны колонки «Номер» (или «Код») и «Название» / «Автор».")
    out = []
    for row in table[n + 1:]:
        d = {}
        for f, i in cols.items():
            v = row[i] if i < len(row) else ""
            d[f] = "" if v is None else str(v).strip()
        d["code"] = re.sub(r"\.0$", "", d.get("code", ""))
        if not d["code"]:
            continue
        for f in ("price", "qty"):
            if f in d:
                try:
                    d[f] = int(float(re.sub(r"[^\d.,]", "", d[f]).replace(",", ".") or 0))
                except ValueError:
                    d[f] = 0
        out.append(d)
    return out


def read_csv(path):
    raw = open(path, "rb").read()
    for enc in ("utf-8-sig", "cp1251"):
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    sample = text[:4000]
    delim = ";" if sample.count(";") > sample.count(",") else "\t" if sample.count("\t") > sample.count(",") else ","
    return _rows_to_books(list(csv.reader(io.StringIO(text), delimiter=delim)))


def read_xlsx(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    last = None
    for ws in wb.worksheets:
        try:
            return _rows_to_books([list(r) for r in ws.iter_rows(values_only=True)])
        except ValueError as e:
            last = e
    raise last or ValueError("пустой файл")


def read_docx(path):
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("word/document.xml"))
    table = []
    for tr in root.iter(ns + "tr"):
        table.append(["".join(t.text or "" for t in tc.iter(ns + "t")) for tc in tr.iter(ns + "tc")])
    return _rows_to_books(table)


def read_catalog(path):
    p = str(path).lower()
    if p.endswith((".xlsx", ".xlsm")):
        return read_xlsx(path)
    if p.endswith(".docx"):
        return read_docx(path)
    return read_csv(path)


def import_catalog(store, path):
    """Добавляет и обновляет книги. Возвращает (добавлено, обновлено)."""
    new = upd = 0
    for d in read_catalog(path):
        if store.get_book(d["code"]):
            upd += 1
        else:
            new += 1
        store.save_book(d)
    return new, upd


def export_csv(path, books):
    cols = ["code", "author", "title", "place", "price", "publisher", "year", "language", "binding", "condition", "qty"]
    head = ["Номер", "Автор", "Название", "Полка", "Цена", "Издательство", "Год", "Язык", "Переплёт", "Состояние", "Количество"]
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(head)
        for b in books:
            w.writerow([b.get(c, "") for c in cols])
