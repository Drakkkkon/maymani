# -*- coding: utf-8 -*-
"""Печатает список модулей стандартной библиотеки, которые нужны yt-dlp (он подгружается во время работы
из скачанного колеса, и PyInstaller сам их не увидит). Использование:
    python tools/hidden_imports.py путь/к/yt_dlp-*.whl ... > hidden.txt
Каждая строка — один модуль; для PyInstaller превращается в --hidden-import."""
import ast, importlib.util, sys, zipfile

std = set(sys.stdlib_module_names)
found = set()


def want(name):
    top = name.split(".")[0]
    if top not in std:
        return
    try:
        if importlib.util.find_spec(name) is not None:
            found.add(name)
    except (ImportError, ValueError, AttributeError):
        pass


for whl in sys.argv[1:]:
    with zipfile.ZipFile(whl) as z:
        for n in z.namelist():
            if not n.endswith(".py"):
                continue
            try:
                tree = ast.parse(z.read(n))
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for a in node.names:
                        want(a.name)
                elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                    want(node.module)
                    for a in node.names:
                        want(node.module + "." + a.name)
for m in sorted(found):
    print(m)
