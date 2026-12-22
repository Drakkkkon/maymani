#!/usr/bin/env python3
"""Шрифт программы: TT2020 Style E (Fredrick R. Brennan, SIL OFL 1.1) — только кириллица и латиница, плюс казахские Ү ү Ұ ұ.
Запуск: python3 tools/font.py TT2020StyleE-Regular.ttf core/mashinka.woff2"""
import sys
from fontTools.ttLib import TTFont
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.transformPen import TransformPen
from fontTools import subset
f = TTFont(sys.argv[1]); cm = f.getBestCmap(); gs = f.getGlyphSet(); g = f['glyf']
box = lambda ch: (g[cm[ord(ch)]].yMin, g[cm[ord(ch)]].yMax)
adv = f['hmtx'][cm[ord('Y')]][0]; cap = box('Y')[1]; xh = box('х')[1]; desc = box('р')[0]
def make(name, cp, bar, top, bottom, sx):
    pen = TTGlyphPen(gs); k = (top - bottom) / cap
    gs[cm[ord('Y')]].draw(TransformPen(pen, (sx, 0, 0, k, adv * (1 - sx) / 2, bottom)))
    if bar:
        h = g[cm[ord('-')]]; mid = (h.yMin + h.yMax) / 2; want = bottom + (top - bottom) * .27
        gs[cm[ord('-')]].draw(TransformPen(pen, (.8, 0, 0, .8, adv * .1, want - mid * .8)))
    f.setGlyphOrder(f.getGlyphOrder() + [name]) if name not in f.getGlyphOrder() else None
    g[name] = pen.glyph(); f['hmtx'][name] = (adv, 0); g[name].recalcBounds(g)
    for t in f['cmap'].tables:
        if t.isUnicode(): t.cmap[cp] = name
make('uni04AE', 0x4AE, 0, cap, 0, 1); make('uni04B0', 0x4B0, 1, cap, 0, 1)
make('uni04AF', 0x4AF, 0, xh, desc, .92); make('uni04B1', 0x4B1, 1, xh, desc, .92)
u = set(range(0x20, 0x7F)) | set(range(0x410, 0x450)) | {0xA0, 0xA7, 0xAB, 0xB0, 0xBB, 0x401, 0x451, 0x2013, 0x2014, 0x2018, 0x2019, 0x201C, 0x201D, 0x201E, 0x2026, 0x2116, 0x20AC,
    0x492, 0x493, 0x49A, 0x49B, 0x4A2, 0x4A3, 0x4AE, 0x4AF, 0x4B0, 0x4B1, 0x4D8, 0x4D9, 0x4E8, 0x4E9, 0x4BA, 0x4BB, 0x406, 0x456}
o = subset.Options(); o.layout_features = ['*']; o.flavor = 'woff2'; o.name_IDs = ['*']; o.notdef_outline = True
f.save('/tmp/_m.ttf'); f = subset.load_font('/tmp/_m.ttf', o); s = subset.Subsetter(o); s.populate(unicodes=u); s.subset(f); subset.save_font(f, sys.argv[2], o)
