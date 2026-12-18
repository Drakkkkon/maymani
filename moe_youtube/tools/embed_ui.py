"""Вставляет ui/app.html в server/moe_youtube_server.py (между метками APP_PAGE).
Сервер — один файл, потому что при самообновлении заменяется только он.
Запуск: python3 tools/embed_ui.py"""
import os, re, sys
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(root, "ui", "app.html"), encoding="utf-8").read()
assert '"""' not in src
p = os.path.join(root, "server", "moe_youtube_server.py")
code = open(p, encoding="utf-8").read()
new = '# <<APP_PAGE\nAPP_PAGE = r"""' + src + '"""\n# APP_PAGE>>'
if "# <<APP_PAGE" in code:
    code = re.sub(r"# <<APP_PAGE.*?# APP_PAGE>>", lambda m: new, code, flags=re.S)
else:
    code = code.replace("\nWEB_PAGE = u", "\n" + new + "\n\n\nWEB_PAGE = u", 1)
open(p, "w", encoding="utf-8").write(code)
print("ok", len(src))
