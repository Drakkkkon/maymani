#!/usr/bin/env python3
"""Все картинки игры, нарисованные кодом (пиксель в пиксель). Запуск: python3 tools/art.py (нужен Pillow)."""
import os, random, math
from PIL import Image, ImageDraw, ImageChops
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'img'))
random.seed(5)
O=(35,18,8,255)
g='#f2b82e'; gh='#ffe68a'; gd='#a86f12'; t='#1f8f90'; r='#b83c2a'; b='#2a4fa8'; w='#f5ead0'; wd='#c6b187'
wall='#dcaa69'; hi='#f7da9e'; sd='#a8723e'; wood='#7a4a22'; dark='#2a1608'
sk='#b06c3c'; skh='#d28d57'; skd='#834a27'; hair='#1c1009'; k='#241c2c'; kh='#4a3c58'; green='#4f9a38'; greenh='#8bd060'; greend='#276b35'

class P:
    """Холст: каждая деталь рисуется слоем и получает тёмный контур в 1 пиксель."""
    def __init__(s,W,H): s.im=Image.new('RGBA',(W,H))
    def part(s,fn,line=True):
        im=Image.new('RGBA',s.im.size); d=ImageDraw.Draw(im); fn(d)
        if line:
            a=im.getchannel('A'); m=a
            for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                z=Image.new('L',im.size); z.paste(a,(dx,dy)); m=ImageChops.lighter(m,z)
            o=Image.new('RGBA',im.size); o.paste(O,(0,0),m); o.alpha_composite(im); im=o
        s.im.alpha_composite(im); return s
    def save(s,n): s.im.save(n+'.png',optimize=True)
def R(d,x,y,w_,h,c):
    if w_>0 and h>0: d.rectangle([x,y,x+w_-1,y+h-1],fill=c)
def E(d,x,y,w_,h,c): d.ellipse([x,y,x+w_-1,y+h-1],fill=c)
def G(d,pts,c): d.polygon(pts,fill=c)
def L(d,pts,c,wi=1): d.line(pts,fill=c,width=wi,joint='curve')
def bricks(d,x,y,w_,h,bw=8,bh=4,m='#b58048'):
    for row,yy in enumerate(range(y,y+h,bh)):
        if yy+bh-1<y+h: R(d,x,yy+bh-1,w_,1,m)
        for xx in range(x+(row%2)*(bw//2)+bw-1,x+w_,bw): R(d,xx,yy,1,min(bh,y+h-yy),m)
        for xx in range(x+(row%2)*(bw//2),x+w_-bw+1,bw):
            q=random.random()
            if q<.18: R(d,xx,yy,bw-1,1,hi)
            elif q<.27: R(d,xx,yy,bw-1,bh-1,'#cb9657')

# ---------- постройки на картине города ----------
def s_house():
    p=P(32,34)
    def body(d,x,y,wi,h):
        R(d,x,y,wi,h,wall); bricks(d,x,y+3,wi,h-3); R(d,x+wi-5,y+3,5,h-3,sd); R(d,x-1,y,wi+2,3,hi); R(d,x+wi-5,y+1,6,2,wall); R(d,x,y+h-2,wi,2,sd)
    p.part(lambda d:body(d,8,2,15,11)); p.part(lambda d:body(d,2,12,28,21))
    p.part(lambda d:[R(d,x,16,2,2,wood) for x in range(4,28,4)],False)
    for x,y in ((11,5),(17,5),(4,20),(23,20)):
        p.part(lambda d:(R(d,x,y,4,5,dark),R(d,x+2,y,1,5,wood),R(d,x-1,y+5,6,1,hi)))
    p.part(lambda d:(R(d,11,20,10,13,hi),R(d,12,21,8,1,t),R(d,13,23,6,10,'#6b3f1c'),R(d,15,23,1,10,'#4a2810'),R(d,17,26,1,1,g),R(d,17,29,1,1,g)))
    p.part(lambda d:(E(d,23,27,6,6,'#b9622f'),R(d,24,25,4,3,'#da8a50'),R(d,24,29,4,1,w)))
    p.save('s_house')
def s_granary():
    p=P(24,36)
    p.part(lambda d:(d.pieslice([2,1,21,23],180,360,fill=hi),R(d,3,12,18,23,wall),bricks(d,3,13,18,22,6,4),R(d,16,12,5,23,sd),R(d,6,5,3,7,'#fff0c0')))
    p.part(lambda d:(R(d,9,0,6,3,wood),R(d,2,12,20,2,hi),R(d,3,18,18,2,r),R(d,5,18,1,2,g),R(d,11,18,1,2,g),R(d,17,18,1,2,g)))
    p.part(lambda d:(R(d,8,25,8,10,dark),R(d,7,23,10,2,hi),G(d,[(9,34),(12,29),(15,34)],g),R(d,12,28,1,2,gh)))
    p.save('s_granary')
def s_market():
    p=P(32,32)
    p.part(lambda d:(R(d,2,6,2,25,wood),R(d,28,6,2,25,wood)))
    p.part(lambda d:(R(d,4,11,24,10,'#7d512b'),[R(d,x,11,1,10,'#68421f') for x in range(8,28,5)]))
    p.part(lambda d:[(E(d,x,14+(x%3),4,5,c),R(d,x+1,12+(x%3),2,3,c)) for x,c in ((6,'#b9622f'),(11,t),(22,'#b9622f'))])
    p.part(lambda d:(R(d,3,22,26,9,'#9a6636'),R(d,3,22,26,2,'#d0a060'),[R(d,x,25,1,6,wood) for x in range(8,28,6)]))
    for x,c in ((5,g),(11,'#5f9c3a'),(17,r),(23,'#8d52a0')):
        p.part(lambda d:(E(d,x,19,3,3,c),E(d,x+2,19,3,3,c),E(d,x+1,17,3,3,c),R(d,x+2,18,1,1,gh)))
    def awn(d):
        for i in range(6):
            c=r if i%2==0 else w
            G(d,[(4+i*4,2),(8+i*4,2),(1+i*5+5,9),(1+i*5,9)],c); d.pieslice([1+i*5,6,5+i*5,12],0,180,fill=c)
        R(d,3,1,26,2,wood)
    p.part(awn); p.save('s_market')
def s_barracks():
    p=P(60,40)
    p.part(lambda d:(R(d,3,10,54,29,wall),bricks(d,3,11,54,28),R(d,3,10,54,2,hi),R(d,3,37,54,2,sd)))
    for x in range(3,56,9): p.part(lambda d:(R(d,x,5,6,6,wall),R(d,x,5,6,2,hi),R(d,x+4,7,2,4,sd)))
    for x in (1,47):
        p.part(lambda d:(R(d,x,7,12,32,wall),bricks(d,x,10,12,29,6,4),R(d,x+8,10,4,29,sd),R(d,x-1,6,14,3,hi),R(d,x+4,14,3,6,dark)))
    p.part(lambda d:(d.pieslice([22,19,37,34],180,360,fill=hi),R(d,22,26,16,13,hi),d.pieslice([24,21,35,32],180,360,fill=dark),R(d,24,26,12,13,dark),[R(d,x,27,1,12,'#6b4a2a') for x in (26,29,32)],R(d,24,31,12,1,'#6b4a2a')))
    for x in (15,41):
        p.part(lambda d:(R(d,x,13,5,13,r),G(d,[(x,26),(x+2,23),(x+4,26)],wall),R(d,x+1,16,3,3,g),R(d,x-1,12,7,1,g)))
    p.part(lambda d:(E(d,26,13,8,8,g),E(d,28,15,4,4,r)))
    p.part(lambda d:[(R(d,x,24,1,15,wood),G(d,[(x-1,24),(x,19),(x+1,24)],'#d8dde0')) for x in (18,42)])
    p.save('s_barracks')
def s_temple():
    p=P(108,70)
    for x,y,wi in ((2,65,104),(5,61,98)): p.part(lambda d:(R(d,x,y,wi,4,wall),R(d,x,y,wi,1,hi),[R(d,i,y+1,1,3,sd) for i in range(x+9,x+wi,11)]))
    p.part(lambda d:(R(d,14,20,80,41,'#b98a52'),bricks(d,14,20,80,41,8,4,'#98683a')))
    for x0,x1 in ((7,31),(77,101)):
        c=(x0+x1)//2
        def pylon(d):
            G(d,[(x0+3,13),(x1-3,13),(x1,60),(x0,60)],wall); bricks(d,x0+3,16,x1-x0-6,44)
            G(d,[(x1-6,13),(x1-3,13),(x1,60),(x1-4,60)],sd); R(d,x0+1,9,x1-x0-1,4,hi); R(d,x0+2,13,x1-x0-3,2,t)
            R(d,c-5,20,11,30,'#c28f50')
            d.ellipse([c-2,22,c+2,27],outline=g); R(d,c,27,1,7,g); R(d,c-3,29,7,1,g)
            R(d,c-3,38,7,1,dark); R(d,c-3,40,7,1,hi); R(d,c-1,39,3,3,b); R(d,c-1,42,1,3,dark)
            R(d,c-2,46,5,2,t); R(d,c-3,45,2,2,t); R(d,c-1,48,1,2,dark); R(d,c+1,48,1,2,dark)
        p.part(pylon)
        p.part(lambda d:(R(d,c-1,0,1,9,wood),G(d,[(c,1),(c+8,2),(c+5,4),(c+8,6),(c,5)],r),R(d,c+1,3,3,1,g)))
    p.part(lambda d:(R(d,28,22,52,7,wall),R(d,28,22,52,1,hi),[(R(d,x,24,2,4,b),R(d,x+3,24,2,4,r)) for x in range(30,76,6)]))
    p.part(lambda d:R(d,26,18,56,4,hi))
    def sun(d):
        for i,c in enumerate((t,r,g)):
            G(d,[(50,21+i*2),(33+i*3,19+i*2),(36+i*3,22+i*2),(50,24+i*2)],c); G(d,[(58,21+i*2),(75-i*3,19+i*2),(72-i*3,22+i*2),(58,24+i*2)],c)
        E(d,49,17,10,10,'#e0552e'); R(d,51,19,3,3,'#ff9a52')
    p.part(sun)
    p.part(lambda d:(R(d,44,34,20,27,hi),R(d,42,32,24,3,hi),R(d,43,35,22,1,t),R(d,47,38,14,23,'#241206'),R(d,47,38,14,3,'#0f0702'),E(d,52,46,4,4,g),R(d,53,50,2,8,g),R(d,50,53,8,1,g)))
    for x in (34,67):
        p.part(lambda d:(R(d,x,37,7,23,wall),R(d,x+1,37,2,23,hi),R(d,x+5,37,2,23,sd),[R(d,x,y,7,1,c) for y,c in ((39,r),(41,g),(43,t),(54,t),(56,g),(58,r))],G(d,[(x-2,31),(x+8,31),(x+6,36),(x,36)],t),[L(d,[(i,32),(x+3,36)],g) for i in range(x-1,x+9,3)],R(d,x-2,29,11,2,hi),R(d,x-2,59,11,2,hi)))
    p.save('s_temple')
def s_altar():
    p=P(16,22)
    p.part(lambda d:(R(d,4,13,8,8,wall),R(d,9,13,3,8,sd),R(d,2,11,12,3,hi),R(d,3,20,10,2,hi),R(d,5,16,6,2,t)))
    p.part(lambda d:(G(d,[(5,10),(4,6),(7,3),(8,0),(10,5),(12,7),(10,10)],'#ff7a1a'),G(d,[(6,10),(7,6),(9,5),(10,10)],'#ffd23e'),R(d,7,8,2,2,'#fff4a0')))
    p.save('altar')
def s_farm():
    p=P(18,22)
    p.part(lambda d:(R(d,1,15,16,6,'#6b4220'),R(d,1,17,16,1,'#4a2c12'),R(d,1,20,16,1,'#2f86a8'),R(d,1,15,16,1,'#8a5a2c')),False)
    for x,h in ((3,10),(7,13),(11,11),(14,9)):
        p.part(lambda d:(R(d,x,16-h,1,h,'#7aa832'),L(d,[(x,13),(x-2,10)],greenh),L(d,[(x,11),(x+2,8)],green),R(d,x-1,16-h-3,3,4,g),R(d,x,16-h-4,1,2,gh),R(d,x+1,16-h-2,1,2,gd)),False)
    p.save('s_farm')
def s_stone():
    p=P(24,18)
    p.part(lambda d:(R(d,2,5,20,12,'#c3ae8d'),R(d,2,5,20,3,'#e8d9b8'),R(d,16,8,6,9,'#8f7a62'),L(d,[(6,9),(9,12),(8,16)],'#8f7a62'),R(d,11,11,2,1,'#e8d9b8'),R(d,4,14,3,1,'#a58f72')))
    p.part(lambda d:(G(d,[(3,3),(11,1),(14,5),(5,6)],'#e8d9b8'),R(d,18,15,5,3,'#a58f72')))
    p.save('s_stone')
def palm(n,W,H,lean):
    p=P(W,H); bx=W//2-lean//2; th=H-22
    def trunk(d):
        for i in range(th):
            x=bx+int((i/th)**2*lean); y=H-2-i
            R(d,x-2,y,5,1,'#a9713a'); R(d,x+1,y,2,1,'#6f4320'); R(d,x-1,y,1,1,'#cb9356')
            if i%3==0: R(d,x-2,y,5,1,'#5a3418')
    p.part(trunk)
    tx,ty=bx+lean,H-th
    for dx,dy,c in ((-21,8,greend),(21,9,greend),(-18,-4,green),(18,-5,green),(-6,-13,green),(8,-12,greend),(-12,11,green),(13,12,green)):
        def frond(d):
            pts=[(round(tx+dx*s/14),round(ty+dy*(s/14)**2-9*(s/14)*(1-s/14))) for s in range(15)]
            for s,(x,y) in enumerate(pts[1:],1):
                n_=max(1,int(6*math.sin(math.pi*s/15)))
                if s%2: L(d,[(x,y),(x+(-2 if dx<0 else 2),y+n_)],c)
            L(d,pts,c,2); L(d,pts[:10],greenh)
        p.part(frond,False)
    p.part(lambda d:[(E(d,tx+ox,ty+oy,4,4,'#a2501c'),R(d,tx+ox+1,ty+oy+1,1,1,'#f0a848')) for ox,oy in ((-4,0),(1,1),(-2,3))])
    p.save(n)
def column():
    p=P(16,40)
    p.part(lambda d:(R(d,4,9,8,28,wall),R(d,5,9,2,28,hi),R(d,10,9,2,28,sd),[R(d,4,y,8,2,c) for y,c in ((12,r),(15,g),(18,t),(30,t),(33,r))]))
    p.part(lambda d:(G(d,[(1,3),(14,3),(11,9),(4,9)],t),[L(d,[(x,4),(7,8)],g) for x in (3,6,9,12)],R(d,1,1,14,2,hi),R(d,2,36,12,3,hi)))
    p.save('column')

# ---------- люди и войско ----------
def human(p,ox,oy,skin=(sk,skh,skd),kilt=w,band=g,woman=False,legs=True):
    s,sh,sdk=skin
    if woman:
        p.part(lambda d:(G(d,[(ox+5,oy+9),(ox+11,oy+9),(ox+13,oy+22),(ox+3,oy+22)],kilt),R(d,ox+6,oy+12,1,9,wd),R(d,ox+5,oy+13,6,1,t),R(d,ox+4,oy+22,3,2,skd),R(d,ox+9,oy+22,3,2,skd)))
    else:
        if legs: p.part(lambda d:(R(d,ox+5,oy+17,2,6,s),R(d,ox+9,oy+17,2,6,sdk),R(d,ox+5,oy+23,4,1,wood),R(d,ox+9,oy+23,4,1,wood)))
        p.part(lambda d:(R(d,ox+5,oy+9,7,6,s),R(d,ox+5,oy+9,2,6,sh),R(d,ox+10,oy+10,2,5,sdk)))
        p.part(lambda d:(G(d,[(ox+5,oy+14),(ox+11,oy+14),(ox+13,oy+18),(ox+3,oy+18)],kilt),R(d,ox+5,oy+14,7,1,r),R(d,ox+8,oy+15,2,4,band)))
    p.part(lambda d:(R(d,ox+6,oy+2,5,6,s),R(d,ox+8,oy+3,2,2,sh),R(d,ox+4,oy+1,6,3,hair),R(d,ox+4,oy+1,3,8 if woman else 6,hair),R(d,ox+9,oy+4,1,1,'#ffffff'),R(d,ox+10,oy+4,1,1,dark),R(d,ox+5,oy+2,6,1,band),R(d,ox+6,oy+8,5,1,t)))
def s_worker():
    p=P(18,30); human(p,1,5)
    p.part(lambda d:(E(d,3,0,8,7,'#b9622f'),R(d,5,0,4,1,'#da8a50'),R(d,4,3,6,1,w),R(d,5,2,2,1,'#da8a50')))
    p.part(lambda d:(L(d,[(6,15),(3,11),(5,7)],sk,2),L(d,[(12,15),(14,20)],sk,2))); p.save('s_worker')
def s_woman():
    p=P(18,28); human(p,1,3,woman=True)
    p.part(lambda d:(L(d,[(12,13),(14,18)],sk,2),E(d,11,17,6,6,'#c99456'),R(d,12,17,4,1,g),E(d,12,16,3,3,green))); p.save('s_woman')
def s_spear():
    p=P(22,30); human(p,2,5,kilt='#f5ead0',band=b)
    p.part(lambda d:(R(d,17,4,1,25,wood),G(d,[(15,6),(17,0),(19,6)],'#dfe6ea')))
    p.part(lambda d:(L(d,[(12,15),(16,18)],sk,2),d.pieslice([2,13,10,22],180,360,fill=r),R(d,2,17,9,9,r),R(d,5,18,3,4,g),R(d,2,24,9,2,gd))); p.save('s_spear')
def s_bow():
    p=P(22,30); human(p,2,5,band=r)
    p.part(lambda d:(R(d,3,11,3,9,wood),R(d,3,9,1,3,w),R(d,5,8,1,4,r)))
    p.part(lambda d:(d.arc([8,6,20,28],-80,80,fill='#c08838',width=2),L(d,[(15,7),(15,27)],w)),False)
    p.part(lambda d:(L(d,[(11,16),(19,17)],sk,2),L(d,[(8,17),(19,17)],wood),G(d,[(18,15),(21,17),(18,19)],'#dfe6ea'))); p.save('s_bow')
def s_chariot():
    p=P(46,34)
    def horse(d):
        c='#8a5430'; cd='#5e351c'
        for x,dx in ((24,-3),(27,1),(36,-1),(39,3)): L(d,[(x,23),(x+dx,32)],cd if x in (27,39) else c,2)
        E(d,22,16,20,10,c); G(d,[(36,19),(40,9),(44,9),(42,20)],c); G(d,[(39,8),(43,7),(46,14),(43,15),(40,12)],c)
        R(d,39,5,2,3,cd); R(d,42,9,1,1,dark); L(d,[(38,10),(36,18)],hair,2); L(d,[(23,18),(19,26)],hair,2); R(d,26,17,10,5,r); R(d,26,21,10,1,g); R(d,29,18,3,2,t)
    p.part(horse); p.part(lambda d:(R(d,42,0,2,6,r),R(d,40,1,2,3,g)))
    human(p,5,1,legs=False)
    p.part(lambda d:(G(d,[(3,15),(15,15),(19,19),(19,27),(3,27)],g),R(d,3,15,13,2,gh),R(d,5,19,12,2,t),R(d,5,23,12,2,r),L(d,[(19,23),(28,21)],wood)))
    p.part(lambda d:(L(d,[(16,12),(28,14),(40,12)],wood)),False)
    p.part(lambda d:(d.ellipse([4,20,16,32],outline=wood,width=2),L(d,[(10,21),(10,31)],g),L(d,[(5,26),(15,26)],g),L(d,[(6,22),(14,30)],g),L(d,[(14,22),(6,30)],g),E(d,9,25,3,3,gh)))
    p.save('s_chariot')
def s_elephant():
    p=P(46,42); c='#8d8696'; ch='#aea7b8'; cd='#625b6e'
    p.part(lambda d:[(R(d,x,26,6,15,col),R(d,x,39,6,2,'#e6dcc8')) for x,col in ((8,cd),(24,cd),(3,c),(19,c))])
    p.part(lambda d:(E(d,1,13,31,23,c),E(d,5,15,18,8,ch),L(d,[(2,22),(0,33)],cd,2)))
    p.part(lambda d:(E(d,25,10,17,19,c),E(d,31,12,8,6,ch),L(d,[(39,21),(42,30),(41,36),(44,37)],c,4)))
    p.part(lambda d:(E(d,23,12,11,17,cd),E(d,25,15,6,11,'#a8707a'),R(d,36,17,2,2,dark),R(d,36,17,1,1,'#ffffff')))
    p.part(lambda d:L(d,[(36,25),(39,30),(44,29)],'#fff4dc',2))
    p.part(lambda d:(R(d,7,15,16,11,r),R(d,7,24,16,2,g),[R(d,x,26,1,3,g) for x in range(8,23,3)],R(d,12,18,6,4,t),R(d,30,10,8,3,g)))
    human(p,7,-3,legs=False)
    p.part(lambda d:(R(d,8,8,14,8,wood),R(d,8,8,14,2,g),R(d,11,11,3,5,dark),R(d,17,11,3,5,dark)))
    p.save('s_elephant')

# ---------- статуя и сфинкс ----------
def statue():
    p=P(48,66); X=24
    p.part(lambda d:(R(d,39,10,2,54,g),R(d,39,10,1,54,gh),G(d,[(37,6),(39,9),(44,7),(43,10),(39,11),(36,9)],g),[R(d,39,y,2,1,t) for y in (22,40,56)]))
    p.part(lambda d:L(d,[(16,38),(11,46),(10,58),(12,62)],k,2))
    for x in (17,25): p.part(lambda d:(R(d,x,46,5,17,k),R(d,x+1,46,1,17,kh),R(d,x,63,8,3,k),R(d,x,59,5,2,g)))
    p.part(lambda d:(G(d,[(15,23),(33,23),(30,38),(18,38)],k),R(d,17,25,2,12,kh)))
    p.part(lambda d:(G(d,[(17,38),(31,38),(34,49),(14,49)],w),[L(d,[(24+(x-24)//2,39),(x,48)],wd) for x in (16,20,28,32)],R(d,17,37,14,3,g),G(d,[(22,40),(27,40),(28,51),(21,51)],t),[R(d,22,y,6,1,g) for y in (43,46,49)]))
    p.part(lambda d:(L(d,[(15,25),(12,33),(13,41)],k,3),R(d,11,31,4,2,g),R(d,11,39,4,2,g)))
    p.part(lambda d:(L(d,[(33,25),(36,32),(39,29)],k,3),R(d,33,30,4,2,g),R(d,37,26,4,4,k)))
    p.part(lambda d:(d.ellipse([9,43,13,47],outline=g),R(d,11,47,1,6,g),R(d,9,49,5,1,g)))
    p.part(lambda d:(G(d,[(17,11),(29,11),(34,27),(29,29),(27,20),(21,20),(18,29),(14,27)],g),[L(d,[(14,y),(34,y)],b) for y in (24,27)],[R(d,x,y,3,1,b) for x in (17,28) for y in (15,18,21)]))
    p.part(lambda d:(d.pieslice([15,15,33,29],0,180,fill=g),d.pieslice([18,17,30,26],0,180,fill=t),d.pieslice([21,19,27,24],0,180,fill=r)))
    p.part(lambda d:(G(d,[(19,10),(18,0),(21,2),(24,9)],k),G(d,[(25,9),(27,2),(30,0),(29,11)],k),R(d,20,3,1,6,'#8a4a52'),R(d,28,3,1,6,'#8a4a52'),G(d,[(19,10),(23,8),(29,10),(31,13),(39,16),(39,18),(33,19),(28,20),(21,20),(18,15)],k),L(d,[(21,10),(27,10)],kh),L(d,[(31,15),(37,17)],kh),R(d,26,12,3,2,g),R(d,28,12,1,2,dark),R(d,21,13,5,1,g),R(d,38,16,2,2,dark),R(d,19,8,10,1,g)))
    p.save('s_anubis')
def sphinx():
    p=P(64,46); s='#d9aa62'; sh='#f3cf8e'; sdk='#a8723e'
    p.part(lambda d:(R(d,1,41,62,4,wall),R(d,1,41,62,1,hi)))
    p.part(lambda d:(E(d,2,20,28,22,s),R(d,12,24,30,17,s),E(d,6,22,14,8,sh),L(d,[(5,34),(2,40),(16,40)],sdk,2),d.arc([10,28,30,48],180,300,fill=sdk,width=2)))
    p.part(lambda d:(R(d,36,34,24,7,s),R(d,36,34,24,2,sh),[R(d,x,37,1,4,sdk) for x in (54,57)]))
    p.part(lambda d:(G(d,[(35,6),(49,6),(55,28),(48,30),(46,38),(36,38),(35,30),(30,28)],g),[L(d,[(30,y),(55,y)],b) for y in range(10,30,4)]))
    p.part(lambda d:(R(d,37,9,11,15,s),R(d,43,10,3,8,sh),R(d,38,15,3,1,dark),R(d,44,15,3,1,dark),R(d,38,13,3,1,sdk),R(d,44,13,3,1,sdk),R(d,42,16,1,3,sdk),R(d,40,21,5,1,r),R(d,41,24,3,7,g),R(d,41,26,3,1,b),R(d,37,7,11,2,g),R(d,41,3,3,5,r)))
    p.save('sphinx')

# ---------- значки карточек 48×48 ----------
def icon(n,src,scale=1):
    im=Image.open(src+'.png').convert('RGBA'); box=im.getbbox(); im=im.crop(box)
    if scale>1: im=im.resize((im.width*scale,im.height*scale),Image.NEAREST)
    c=Image.new('RGBA',(48,48)); c.alpha_composite(im.crop((0,0,min(48,im.width),min(48,im.height))),(max(0,(48-im.width)//2),max(0,47-im.height))); c.save(n+'.png',optimize=True)
def i_quarry():
    p=P(48,48)
    p.part(lambda d:(G(d,[(2,46),(6,16),(14,8),(24,12),(28,46)],'#a8906e'),G(d,[(8,17),(14,10),(20,13),(13,19)],'#d3bd98'),[L(d,[(4,y),(27,y-2)],'#826c52') for y in (24,34,42)],L(d,[(15,22),(13,32),(18,42)],'#826c52')))
    for x,y,wi,h in ((22,32,20,14),(31,22,15,11)):
        p.part(lambda d:(R(d,x,y,wi,h,'#c9b493'),R(d,x,y,wi,3,'#ecdfc0'),R(d,x+wi-5,y+3,5,h-3,'#8f7a62'),L(d,[(x+4,y+6),(x+7,y+h-2)],'#8f7a62')))
    p.part(lambda d:(L(d,[(20,30),(34,8)],wood,3),G(d,[(25,4),(36,6),(45,15),(42,16),(34,11),(27,8)],'#c9d2d8'),L(d,[(27,5),(36,7)],'#ffffff')))
    p.save('quarry')
def res():
    p=P(48,48)
    for x,tx in ((20,9),(24,24),(28,39)):
        p.part(lambda d:(L(d,[(x,45),(24,32),(tx,12)],'#c89a30',2),[(E(d,tx-5,y,6,5,g),E(d,tx,y+2,6,5,g),R(d,tx-3,y+1,2,1,gh)) for y in (6,11,16)],E(d,tx-3,1,6,7,gh)))
    p.part(lambda d:(R(d,17,31,15,5,r),R(d,17,31,15,1,'#e06a48'),R(d,22,31,4,5,t))); p.save('grain')
    p=P(48,48)
    for x,y in ((4,28),(24,28),(14,13)):
        p.part(lambda d:(G(d,[(x,y+5),(x+5,y),(x+21,y),(x+16,y+5)],'#ecdfc0'),R(d,x,y+5,17,12,'#c3ae8d'),G(d,[(x+16,y+5),(x+21,y),(x+21,y+11),(x+16,y+16)],'#8f7a62'),L(d,[(x+4,y+8),(x+7,y+12),(x+6,y+16)],'#8f7a62'),R(d,x+2,y+7,3,1,'#ecdfc0')))
    p.save('stone')
    p=P(48,48)
    for x,y in ((4,30),(25,31),(14,20)):
        p.part(lambda d:(G(d,[(x,y+13),(x+4,y+2),(x+16,y+2),(x+20,y+13)],g),G(d,[(x+4,y+2),(x+16,y+2),(x+14,y+5),(x+6,y+5)],gh),R(d,x+1,y+10,18,3,gd),R(d,x+7,y+7,6,2,gh)))
    for x,y in ((33,13),(10,12),(23,5)):
        p.part(lambda d:(R(d,x,y-4,1,9,'#fff8d0'),R(d,x-4,y,9,1,'#fff8d0')),False)
    p.save('gold')
    p=P(48,48)
    p.part(lambda d:(E(d,16,2,16,19,g),E(d,21,7,6,9,(0,0,0,0)),R(d,6,22,36,6,g),R(d,20,19,8,27,g),R(d,17,2,3,10,gh),R(d,7,22,14,2,gh),R(d,21,28,2,17,gh),R(d,26,28,2,17,gd),R(d,6,26,36,2,gd),R(d,21,23,6,3,t)))
    p.save('faith')
    p=P(48,48)
    for src,x in (('s_woman',2),('s_worker',26)):
        im=Image.open(src+'.png'); im=im.crop(im.getbbox()); im=im.resize((im.width*1,im.height),Image.NEAREST); p.im.alpha_composite(im,(x+3,46-im.height))
    p.save('pop')
def enemies():
    p=P(48,48); c='#a8501f'; ch='#e08440'; cd='#6e2f10'
    p.part(lambda d:[L(d,[(x,32),(x-6 if x<24 else x+6,36),(x-8 if x<24 else x+8,45)],cd,2) for x in (15,18,21,28,31,34)])
    p.part(lambda d:L(d,[(14,32),(6,26),(5,14),(11,6),(21,5),(27,10)],c,6))
    p.part(lambda d:(G(d,[(24,7),(30,11),(27,19)],dark),R(d,6,12,2,2,ch),R(d,10,6,2,2,ch),R(d,17,4,2,2,ch)))
    p.part(lambda d:(E(d,12,26,24,14,c),E(d,16,27,12,5,ch),[L(d,[(x,28),(x,38)],cd) for x in (20,25,30)],R(d,33,29,2,2,g)))
    for y in (22,36):
        p.part(lambda d:(L(d,[(32,33),(37,y+4)],c,3),E(d,34,y-4,11,10,c),G(d,[(40,y),(47,y-2),(46,y+2)],(0,0,0,0)),R(d,37,y-2,3,2,ch)))
    p.save('scorpion')
    p=P(48,48); c='#a97a44'; ch='#d2a566'; cd='#6f4a24'
    p.part(lambda d:(L(d,[(10,30),(3,36),(3,44)],cd,5),[R(d,x,34,3,12,cd) for x in (16,31)]))
    p.part(lambda d:(E(d,8,22,28,17,c),E(d,12,23,18,6,ch),[R(d,x,32,4,14,c) for x in (11,27)],[R(d,x,44,6,2,cd) for x in (11,27)]))
    p.part(lambda d:(G(d,[(27,28),(30,13),(40,13),(36,30)],c),G(d,[(29,11),(29,1),(35,10)],c),G(d,[(35,10),(40,1),(41,12)],c),G(d,[(29,10),(37,8),(41,12),(47,17),(46,20),(37,21),(29,18)],c),R(d,31,4,1,6,'#8a4a52'),R(d,38,12,2,2,gh),R(d,45,17,2,2,dark),L(d,[(38,20),(45,19)],dark),R(d,31,11,4,2,ch)))
    p.save('jackal')
    p=P(48,48); c='#3f7d4a'; ch='#78b85a'; cd='#254c34'
    p.part(lambda d:(E(d,4,34,38,12,c),E(d,10,37,26,6,cd),[R(d,x,35,3,2,g) for x in range(9,38,6)]))
    p.part(lambda d:(E(d,9,28,30,10,c),[R(d,x,30,3,2,g) for x in range(13,36,6)]))
    p.part(lambda d:(L(d,[(30,32),(18,26),(17,18),(25,13),(30,9)],c,8),L(d,[(28,29),(19,25),(19,19),(26,14)],'#e6d27a',3)))
    p.part(lambda d:(G(d,[(24,5),(34,3),(43,9),(41,13),(33,15),(26,13)],c),R(d,28,5,6,2,ch),R(d,34,7,3,2,'#ff4a2a'),R(d,35,7,1,2,dark),L(d,[(41,12),(46,15),(47,12)],r),L(d,[(46,15),(46,18)],r),R(d,37,12,1,3,w)))
    p.save('snake')

# ---------- боги: портреты 48×48 ----------
def god(name,bg,head,skin=(sk,skh,skd),crown=None,female=False,collar=(g,t,r),hood=None):
    p=P(48,48); s,sh,sdk=skin
    p.part(lambda d:(d.rectangle([2,2,45,45],fill=bg),[d.point((x,y),ImageDraw.ImageColor.getrgb('#ffffff')) for x in range(5,44,6) for y in range(5,30,6)],d.rectangle([2,2,45,45],outline=g)))
    if hood: p.part(lambda d:(G(d,[(15,14),(31,14),(37,42),(11,42)],hood[0]),[L(d,[(12,y),(36,y)],hood[1]) for y in range(18,42,4)]))
    p.part(lambda d:(G(d,[(7,45),(11,35),(19,31),(29,31),(37,35),(41,45)],s),R(d,20,27,8,7,s),R(d,26,27,2,7,sdk)))
    p.part(lambda d:(d.pieslice([10,24,38,46],0,180,fill=collar[0]),d.pieslice([14,27,34,43],0,180,fill=collar[1]),d.pieslice([18,29,30,39],0,180,fill=collar[2]),[R(d,x,41 if 16<x<32 else 38,1,2,gh) for x in range(13,36,4)]))
    def face(d):
        G(d,[(18,13),(30,13),(32,18),(32,26),(28,30),(21,30),(18,25)],s); R(d,26,16,4,3,sh)
        R(d,21,20,4,2,'#ffffff'); R(d,23,20,2,2,dark); R(d,28,20,4,2,'#ffffff'); R(d,30,20,2,2,dark); R(d,20,19,5,1,dark); R(d,28,19,4,1,dark); R(d,19,21,2,1,dark)
        R(d,27,23,1,3,sdk); R(d,23,27,6,1,r if female else sdk)
    if head=='human':
        p.part(face)
        if female: p.part(lambda d:(G(d,[(16,12),(30,11),(32,16),(21,16),(20,34),(14,36),(14,18)],hair),[R(d,x,18,1,15,'#3d2616') for x in (16,18)],R(d,16,14,16,2,g)))
        else: p.part(lambda d:(R(d,23,30,5,6,hair),R(d,23,32,5,1,g),R(d,17,11,15,4,g),R(d,17,15,3,10,b),R(d,17,18,3,1,g),R(d,17,22,3,1,g)))
    elif head=='jackal':
        p.part(lambda d:(G(d,[(18,15),(16,3),(20,5),(24,13)],s),G(d,[(24,13),(28,4),(31,2),(30,16)],s),R(d,18,7,2,7,'#8a4a52'),R(d,28,7,2,7,'#8a4a52'),G(d,[(17,15),(22,11),(29,13),(32,18),(43,23),(43,26),(34,28),(28,31),(19,30),(17,22)],s),L(d,[(20,14),(27,14)],sh),L(d,[(33,21),(41,24)],sh),R(d,27,18,4,2,g),R(d,29,18,2,2,dark),R(d,21,19,6,1,g),R(d,41,23,3,2,dark),L(d,[(34,26),(42,25)],sdk)))
    elif head=='falcon':
        p.part(lambda d:(E(d,16,11,18,19,w),G(d,[(17,12),(28,10),(33,16),(24,18),(20,24),(16,22)],s),G(d,[(31,18),(40,22),(38,28),(35,25),(31,25)],g),G(d,[(37,22),(40,23),(38,28)],dark),E(d,24,17,7,6,g),E(d,26,18,4,4,dark),R(d,27,18,1,1,'#ffffff'),L(d,[(27,23),(26,28),(23,29)],dark,2),L(d,[(29,23),(33,28)],dark)))
    elif head=='cat':
        p.part(lambda d:(G(d,[(15,17),(15,5),(22,13)],s),G(d,[(27,13),(34,5),(34,17)],s),G(d,[(17,14),(17,9),(20,13)],'#d27a7a'),G(d,[(30,13),(32,9),(32,14)],'#d27a7a'),E(d,15,11,20,20,s),E(d,20,22,11,8,sh),R(d,19,18,5,3,'#d8e84a'),R(d,28,18,5,3,'#d8e84a'),R(d,21,18,1,3,dark),R(d,30,18,1,3,dark),R(d,24,23,4,2,'#d27a7a'),L(d,[(26,25),(26,27)],dark),[L(d,[(22,25),(12,y)],w) for y in (23,27)],[L(d,[(30,25),(40,y)],w) for y in (23,27)],R(d,19,16,5,1,dark),R(d,28,16,5,1,dark)))
    elif head=='ibis':
        p.part(lambda d:(E(d,16,11,16,18,w),G(d,[(17,12),(26,11),(24,16),(18,22)],dark),L(d,[(30,19),(38,21),(43,28),(43,36)],dark,3),E(d,24,16,5,5,g),R(d,26,17,2,2,dark)))
    elif head=='ram':
        p.part(lambda d:(E(d,17,11,15,17,s),G(d,[(22,20),(34,22),(37,30),(33,33),(25,29)],s),R(d,27,17,3,2,g),R(d,29,17,1,2,dark),R(d,34,29,2,2,dark),R(d,25,31,3,5,w)))
        p.part(lambda d:(d.arc([8,10,22,27],40,320,fill='#e6d2a0',width=4),L(d,[(20,12),(33,10),(41,8)],'#e6d2a0',3),L(d,[(20,12),(11,9),(5,7)],'#e6d2a0',3)))
    elif head=='croc':
        p.part(lambda d:(E(d,14,11,19,19,s),E(d,17,9,7,7,s),E(d,26,9,7,7,s),G(d,[(24,17),(45,20),(45,25),(24,25)],s),G(d,[(24,26),(43,27),(40,31),(24,31)],sdk),[G(d,[(x,25),(x+1,28),(x+3,25)],w) for x in range(27,44,4)],R(d,19,11,3,3,g),R(d,20,11,1,3,dark),R(d,28,11,3,3,g),R(d,29,11,1,3,dark),R(d,42,19,2,2,dark),[R(d,x,y,2,2,sh) for x,y in ((18,18),(22,15),(28,20),(36,22),(19,25))]))
    elif head=='set':
        p.part(lambda d:(G(d,[(17,14),(14,2),(21,2),(23,12)],s),G(d,[(26,12),(28,2),(35,2),(31,15)],s),G(d,[(17,13),(30,12),(36,19),(43,27),(42,32),(36,30),(29,30),(19,29),(16,20)],s),R(d,27,18,4,2,'#ff4a2a'),R(d,29,18,2,2,dark),L(d,[(34,28),(41,30)],dark),R(d,18,15,10,1,sh)))
    c=crown
    if c=='sun':
        p.part(lambda d:(E(d,17,1,15,13,'#e0552e'),E(d,20,3,5,4,'#ff9a52'),L(d,[(18,12),(30,12)],g,2),R(d,33,9,2,5,g),R(d,34,7,2,3,g)))
    elif c=='double':
        p.part(lambda d:(E(d,21,0,8,7,w),G(d,[(19,13),(22,3),(28,3),(30,13)],w),G(d,[(15,9),(19,11),(31,11),(31,15),(18,15),(15,15)],r),R(d,16,3,2,9,r),L(d,[(31,10),(36,4),(33,3)],g)))
    elif c=='atef':
        p.part(lambda d:(G(d,[(20,12),(21,2),(25,0),(29,2),(30,12)],w),G(d,[(18,12),(14,4),(18,3),(21,12)],t),G(d,[(29,12),(32,3),(36,4),(32,12)],t),E(d,23,0,4,4,g),R(d,17,11,17,3,g)))
    elif c=='throne':
        p.part(lambda d:(G(d,[(19,13),(19,2),(24,2),(24,7),(31,7),(31,13)],g),R(d,20,3,3,9,gh),R(d,19,12,12,2,t)))
    elif c=='horns':
        p.part(lambda d:(E(d,19,2,11,11,'#e0552e'),d.arc([13,-8,36,14],20,160,fill='#e6d2a0',width=3),R(d,13,1,3,6,'#e6d2a0'),R(d,33,1,3,6,'#e6d2a0')))
    elif c=='disk':
        p.part(lambda d:(E(d,20,1,9,9,'#c9d2e8'),d.arc([17,-1,32,13],20,160,fill='#e8eefc',width=3),R(d,22,3,2,2,'#ffffff')))
    elif c=='plumes':
        p.part(lambda d:(E(d,18,0,6,15,b),E(d,26,0,6,15,t),[R(d,x,y,4,1,g) for x in (19,27) for y in (3,7,11)],R(d,16,12,19,3,g),E(d,22,10,6,6,r)))
    elif c=='lotus':
        p.part(lambda d:([(L(d,[(24,13),(x,y)],green,2),E(d,x-3,y-3,7,6,t),R(d,x-1,y-4,3,3,w)) for x,y in ((15,6),(24,4),(33,6))],R(d,17,12,15,3,g)))
    elif c=='cap':
        p.part(lambda d:(d.pieslice([17,8,33,24],180,360,fill=b),R(d,17,15,5,4,b),R(d,18,15,15,2,g)))
    elif c=='feather':
        p.part(lambda d:(E(d,21,0,8,15,w),L(d,[(25,2),(25,14)],wd),[L(d,[(25,y),(22,y-2)],wd) for y in (6,9,12)],R(d,16,13,17,2,r)))
    p.save(name)
def gods():
    god('anubis','#1d3c66','jackal',(k,kh,'#140f1a'),hood=(g,b))
    god('ra','#a8431f','falcon',(sk,skh,skd),'sun',hood=(g,t))
    god('bastet','#2f6a64','cat',('#2c2434','#4e4060','#16101c'),female=True)
    god('horus','#2a4fa8','falcon',(sk,skh,skd),'double',hood=(g,b))
    god('osiris','#4a2c5e','human',('#5f9a56','#86bd72','#3d6e3a'),'atef',collar=(g,w,t))
    god('isis','#7a2a3c','human',crown='throne',female=True)
    god('thoth','#7a9a62','ibis',(sk,skh,skd),'disk',hood=(t,g))
    god('hapi','#1c6a8a','human',('#3f8fb8','#68b4d4','#2a6488'),'lotus',female=False,collar=(g,green,w))
    god('khnum','#6a4a22','ram',('#8a7a68','#ac9c86','#5e5044'),hood=(g,r))
    god('hathor','#8a3a5a','human',crown='horns',female=True,collar=(g,r,t))
    god('ptah','#3a3a6a','human',('#6aa860','#90c880','#46783f'),'cap')
    god('set','#7a2a1a','set',('#b4502c','#d87448','#7a3018'),hood=(g,r))
    god('montu','#8a5a12','falcon',(sk,skh,skd),'plumes',collar=(g,r,t),hood=(r,g))
    god('sekhmet','#6a1a1a','cat',('#d29a44','#f0c470','#98682a'),'sun',female=True,hood=(g,r))
    god('sobek','#1a4a5a','croc',('#4f8a44','#7cb45e','#305e30'),'plumes',hood=(g,b))
    god('maat','#2a6a7a','human',crown='feather',female=True,collar=(g,w,r))
    god('amun','#1a2a5a','human',('#3a68b0','#5a8cd4','#274a82'),'plumes')

# ---------- земля, вода, кладка ----------
def ground():
    W,H=360,124; im=Image.new('RGBA',(W,H)); d=ImageDraw.Draw(im)
    for base,amp,c,cr in ((6,5,'#d3a066','#eec48a'),(14,4,'#c98f50','#e6b676')):
        for x in range(W):
            y=int(base+amp*math.sin(x/37+base)+2*math.sin(x/13)); R(d,x,y,1,H-y,c); d.point((x,y),cr)
    for x in range(W):
        y0=int(24+3*math.sin(x/29)); R(d,x,y0,1,H-y0,'#dca85c')
        if x%2: d.point((x,y0-1),'#dca85c')
    for _ in range(2600):
        x,y=random.randrange(W),random.randrange(28,H); d.point((x,y),random.choice(['#ecc178','#ecc178','#c38e49']))
    for _ in range(46):
        x,y=random.randrange(W-8),random.randrange(32,H-4); L(d,[(x,y),(x+3,y-1),(x+7,y)],'#cb9853')
    im.save('ground.png',optimize=True)
def tiles():
    for n,off in (('water1',0),('water2',5)):
        im=Image.new('RGBA',(32,32),'#237d9c'); d=ImageDraw.Draw(im); R(d,0,12,32,10,'#1c698e'); R(d,0,22,32,10,'#175a80'); R(d,0,0,32,5,'#2b8fa6')
        for x,y,wi,c in ((2,3,6,'#8fd4d8'),(18,7,4,'#57b0c2'),(9,11,7,'#57b0c2'),(24,15,5,'#4a9cb4'),(1,19,5,'#12466a'),(14,23,6,'#4a9cb4'),(27,27,4,'#12466a'),(6,29,5,'#12466a')):
            for dx in (0,-32): R(d,(x+off)%32+dx,y,wi,1,c)
        im.save(n+'.png',optimize=True)
    im=Image.new('RGBA',(32,32),wall); d=ImageDraw.Draw(im); bricks(d,0,0,32,32,8,4); im.save('brick.png',optimize=True)

def scarab():
    p=P(18,18)
    p.part(lambda d:[L(d,[(5,y),(1,y+dy)],gd) for y,dy in ((6,-3),(10,0),(13,3))]+[L(d,[(12,y),(16,y+dy)],gd) for y,dy in ((6,-3),(10,0),(13,3))])
    p.part(lambda d:(E(d,5,2,8,5,gd),E(d,4,5,10,11,g),R(d,8,8,1,8,gd),R(d,5,8,8,1,gd),R(d,6,10,1,3,gh),R(d,7,3,2,1,gh),R(d,10,5,2,2,t)))
    p.save('scarab')
s_house(); s_granary(); s_market(); s_barracks(); s_temple(); s_altar(); s_farm(); s_stone()
palm('palm',48,64,8); palm('palm2',48,48,-6); column()
s_worker(); s_woman(); s_spear(); s_bow(); s_chariot(); s_elephant(); statue(); sphinx(); ground(); tiles()
gods(); enemies(); i_quarry(); res()
for n,src,sc in (('house','s_house',1),('granary','s_granary',1),('barracks','s_barracks',1),('market','s_market',1),('farm','s_farm',2),('worker','s_worker',1),('woman','s_woman',1),('spear','s_spear',1),('bow','s_bow',1),('chariot','s_chariot',1),('elephant','s_elephant',1)):
    icon(n,src,sc)
for n,src in (('temple','s_temple'),('barracks','s_barracks')):
    im=Image.open(src+'.png'); im=im.crop(im.getbbox()); wi=48; im=im.crop(((im.width-wi)//2,0,(im.width+wi)//2,im.height)) if im.width>wi else im
    c=Image.new('RGBA',(48,48)); c.alpha_composite(im.crop((0,max(0,im.height-48),im.width,im.height)),((48-im.width)//2,max(0,48-im.height))); c.save(n+'.png')
# не используются новой картиной, остаются для старых версий оболочки
Image.open('brick.png').save('brick2.png'); Image.open('ground.png').crop((0,40,32,72)).save('sand1.png')
for n in ('sand2','sand5'): Image.open('sand1.png').save(n+'.png')
for n,src in (('coins','gold'),('amphora','s_house')): Image.open(src+'.png').save(n+'.png')
scarab()
def tab_icons():
    p=P(24,24)
    p.part(lambda d:(G(d,[(1,21),(12,3),(23,21)],wall),G(d,[(12,3),(23,21),(13,21)],sd),[R(d,12-y//2,y+4,y,1,'#b58048') for y in (6,10,14)],G(d,[(9,8),(12,3),(15,8)],g))); p.save('t_pyr')
    p=P(24,24)
    p.part(lambda d:(G(d,[(2,5),(8,3),(8,19),(2,21)],w),G(d,[(8,3),(16,5),(16,21),(8,19)],wd),G(d,[(16,5),(22,3),(22,19),(16,21)],w)))
    p.part(lambda d:(L(d,[(5,17),(8,13),(12,15),(15,10)],r),L(d,[(16,7),(20,11)],r,2),L(d,[(20,7),(16,11)],r,2)),False); p.save('t_map')
    p=P(24,24)
    p.part(lambda d:R(d,5,4,14,16,w))
    p.part(lambda d:(R(d,3,2,18,4,gd),R(d,3,18,18,4,gd),R(d,4,3,16,1,gh),R(d,4,19,16,1,gh)))
    p.part(lambda d:[R(d,7,y,n_,1,wood) for y,n_ in ((8,10),(11,8),(14,10))],False); p.save('t_deeds')
    p=P(24,24)
    p.part(lambda d:(G(d,[(12,1),(15,9),(23,9),(17,14),(19,22),(12,17),(5,22),(7,14),(1,9),(9,9)],g),R(d,11,7,2,6,gh))); p.save('t_skill')
    p=P(24,24)
    def gear(d):
        for x,y in ((10,1),(10,19),(1,10),(19,10),(4,4),(16,4),(4,16),(16,16)): R(d,x,y,4,4,wd)
        E(d,4,4,16,16,wd); E(d,6,6,10,10,w); E(d,9,9,6,6,(0,0,0,0))
    p.part(gear); p.save('t_gear')
tab_icons()

# ---------- 1.5.0: портреты героев кампании и ввозимые ресурсы ----------
god('p_narmer','#7a3a1a','human',crown='double',collar=(g,b,r))
god('p_neith','#2a5a6a','human',crown='lotus',female=True,collar=(g,t,w))
god('p_tjeti','#4a4a2a','human',('#a0603a','#c27c4e','#74431f'),collar=(w,wd,g))
god('p_meru','#5a2a2a','human',('#8e4e2a','#ae6a40','#66351a'),crown='cap',collar=(r,gd,r))
god('p_wash','#3a1a3a','human',crown='horns',collar=(r,dark,r))
god('p_ur','#6a5a2a','human',('#c98a5a','#e4a878','#9a6438'),crown='feather',collar=(green,w,r))
god('p_amani','#1a4a3a','human',('#6a3c24','#8a5436','#482614'),crown='sun',female=True,collar=(g,r,g))
god('p_kane','#4a2a12','human',('#5a321e','#7a4a30','#3a1e10'),crown='plumes',collar=(w,r,green))
def imports():
    p=P(48,48)
    for x,y in ((4,30),(25,31),(14,19)):
        p.part(lambda d:(G(d,[(x,y+13),(x+4,y+2),(x+16,y+2),(x+20,y+13)],'#c0663a'),G(d,[(x+4,y+2),(x+16,y+2),(x+14,y+5),(x+6,y+5)],'#f0a070'),R(d,x+1,y+10,18,3,'#80381c'),R(d,x+7,y+7,6,2,'#f0a070')))
    p.save('copper')
    p=P(48,48)
    for x,y in ((4,31),(10,20),(6,9)):
        p.part(lambda d:(R(d,x,y,32,10,'#8a4f2a'),R(d,x,y,32,3,'#b0703c'),R(d,x+6,y+6,20,1,'#5a3016'),E(d,x+28,y,10,10,'#e0b070'),E(d,x+31,y+3,4,4,'#9a6430')))
    p.save('cedar')
    p=P(48,48)
    for x,y in ((5,28),(22,30),(12,14)):
        p.part(lambda d:(G(d,[(x,y+8),(x+6,y),(x+18,y+2),(x+21,y+11),(x+13,y+16),(x+3,y+15)],'#7c8894'),G(d,[(x+6,y),(x+18,y+2),(x+11,y+6)],'#c4d0da'),G(d,[(x+11,y+6),(x+21,y+11),(x+13,y+16)],'#4c5660')))
    p.save('iron')
    p=P(48,48)
    p.part(lambda d:(G(d,[(24,3),(39,18),(33,42),(15,42),(9,18)],'#2a52c0'),G(d,[(24,3),(39,18),(24,20),(9,18)],'#5a86ee'),G(d,[(24,20),(39,18),(33,42)],'#1a3488'),[R(d,x,y,2,2,gh) for x,y in ((18,24),(27,30),(20,35),(30,13),(15,15))]))
    p.save('lapis')
imports()
