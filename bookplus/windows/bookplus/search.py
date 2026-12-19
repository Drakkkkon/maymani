"""Поиск книг: слова в любом порядке, ё = е, исправление неверной раскладки."""
RU = "йцукенгшщзхъфывапролджэячсмитьбю"
EN = "qwertyuiop[]asdfghjkl;'zxcvbnm,."
_TO_RU = {ord(e): r for e, r in zip(EN, RU)}


def norm(value) -> str:
    return " ".join(str(value or "").casefold().replace("ё", "е").split())


def fix_layout(text: str) -> str:
    """«ndth‘l» набрали в английской раскладке -> русские буквы."""
    return norm(text).translate(_TO_RU)


def search(books, text: str, limit: int = 50):
    """books: список словарей с ключами code, author, title, place. Сначала точный номер, потом начало фамилии."""
    q = norm(text)
    if not q:
        return []
    variants = [q.split()]
    fixed = fix_layout(text)
    if fixed != q and not q.isdigit():
        variants.append(fixed.split())
    found = []
    for b in books:
        hay = norm(" ".join((b["code"], b["author"], b["title"], b.get("place", ""))))
        for words in variants:
            if all(w in hay for w in words):
                rank = 0 if str(b["code"]) == words[0] else 1 if norm(b["author"]).startswith(words[0]) else 2 if norm(b["title"]).startswith(words[0]) else 3
                found.append((rank, norm(b["author"]), norm(b["title"]), b))
                break
    found.sort(key=lambda t: t[:3])
    return [t[3] for t in found[:limit]]
