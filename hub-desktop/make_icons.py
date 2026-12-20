from PIL import Image,ImageDraw,ImageFilter
from pathlib import Path
S=4;N=128
def xy(seq):return tuple(round(a*S) for a in seq)
def points(p):return [xy(q) for q in p]
def new():return Image.new('RGBA',(N*S,N*S))
def rect(im,b,c,r=0,outline=None,w=1):ImageDraw.Draw(im).rounded_rectangle(xy(b),radius=r*S,fill=c,outline=outline,width=w*S)
def ell(im,b,c,outline=None,w=1):ImageDraw.Draw(im).ellipse(xy(b),fill=c,outline=outline,width=w*S)
def poly(im,ps,c):ImageDraw.Draw(im).polygon(points(ps),fill=c)
def line(im,ps,c,w=2):ImageDraw.Draw(im).line(points(ps),fill=c,width=w*S,joint='curve')
def grad(im,b,c1,c2,r=0,ellipse=False):
 mask=Image.new('L',im.size);d=ImageDraw.Draw(mask);(d.ellipse if ellipse else d.rounded_rectangle)(xy(b),fill=255,**({} if ellipse else {'radius':r*S}))
 from PIL.ImageColor import getrgb
 c1=getrgb(c1);c2=getrgb(c2);g=new();d=ImageDraw.Draw(g)
 for y in range(im.height):
  t=min(1,max(0,(y-b[1]*S)/max(1,(b[3]-b[1])*S)));c=tuple(round(a+(b-a)*t) for a,b in zip(c1,c2));d.line((0,y,N*S,y),fill=c+(255,))
 im.paste(g,(0,0),mask)
def shadow(im):
 a=im.getchannel('A').filter(ImageFilter.GaussianBlur(3*S));out=new();b=Image.new('RGBA',out.size,(8,15,25,75));b.putalpha(a.point(lambda p:p//3));out.alpha_composite(b,(0,3*S));out.alpha_composite(im);return out
def save(im,n):
 out=shadow(im).resize((128,128),Image.Resampling.LANCZOS);out.save(Path('icons')/(n+'.png'))
# archival case and sheets
im=new();rect(im,(15,18,106,101),'#e5c48b',8);poly(im,[(16,18),(54,18),(65,29),(106,29),(106,44),(16,44)],'#dda85b');rect(im,(33,12,92,68),'#fcf9ef',5);line(im,[(43,25),(81,25)],'#b9a27c',3);line(im,[(43,34),(78,34)],'#d9ccaf',2);grad(im,(10,43,116,113),'#e5b878','#ad733a',8);rect(im,(36,60,89,87),'#fdf1cc',4);line(im,[(45,71),(80,71)],'#936a3a',2);rect(im,(54,96,74,102),'#805423',3);save(im,'iArchive')
# computer and phone
im=new();grad(im,(9,23,98,87),'#557eab','#163e5d',8);rect(im,(15,30,92,80),'#132b3d',3);grad(im,(18,34,89,76),'#85cfe9','#3479a1',2);poly(im,[(6,87),(100,87),(119,101),(3,101)],'#7895b0');poly(im,[(3,101),(119,101),(112,108),(11,108)],'#465d73');rect(im,(74,48,115,114),'#182d43',8);grad(im,(79,55,110,104),'#8be2df','#2782a7',5);rect(im,(89,51,100,53),'#8297a5',1);rect(im,(88,108,103,110),'#8196a9',1);save(im,'iDevices')
# Material: shaded 3d sphere over two diamond swatches
im=new();poly(im,[(12,83),(66,62),(114,83),(62,109)],'#e1b181');poly(im,[(12,83),(62,109),(62,118),(12,94)],'#935a34');poly(im,[(62,109),(114,83),(114,94),(62,118)],'#b87b46');poly(im,[(18,73),(69,55),(113,76),(64,99)],'#646c85');poly(im,[(18,73),(64,99),(64,106),(18,80)],'#4a526c');poly(im,[(64,99),(113,76),(113,82),(64,106)],'#39425a')
# shaded sphere raster with radial lighting
sphere=new();pix=sphere.load();import math
cx,cy,rad=65*S,43*S,37*S
for y in range(max(0,cy-rad),min(N*S,cy+rad)):
 for x in range(cx-rad,cx+rad):
  nx=(x-cx)/rad;ny=(y-cy)/rad;rr=1-nx*nx-ny*ny
  if rr<=0:continue
  z=math.sqrt(rr);light=max(0,(-nx*.48-ny*.55+z*.68));v=.25+.75*light;spec=70*(max(0,(-nx*.35-ny*.42+z*.83))**24)
  pix[x,y]=(min(255,int(222*v+spec)),min(255,int(203*v+spec)),min(255,int(169*v+spec)),255)
im.alpha_composite(sphere);save(im,'iMaterial')
# cinema clapper with separate tilted slate
im=new();grad(im,(16,44,113,112),'#454b59','#161c29',9);rect(im,(25,71,104,104),'#252e3d',5);line(im,[(32,80),(96,80)],'#aab3be',2);line(im,[(33,92),(67,92)],'#708297',2)
poly(im,[(13,39),(107,13),(113,36),(19,62)],'#313843')
for x in range(24,96,21):poly(im,[(x,36-(x-24)*.276),(x+12,33-(x-24)*.276),(x+25,51-(x-24)*.276),(x+13,54-(x-24)*.276)],'#dce1e7')
rect(im,(16,59,113,66),'#edb08f',2);save(im,'iDirector')
# AI council: cluster of meaningful nodes with orbital links
im=new();ps=[(63,18),(105,46),(88,104),(35,104),(20,46)]
for x,y in ps:line(im,[(64,62),(x,y)],'#7392d6',7);line(im,[(64,62),(x,y)],'#b8caef',2)
for x,y in ps:
 grad(im,(x-15,y-15,x+15,y+15),'#8db5ff','#3456a7',ellipse=True);ell(im,(x-5,y-5,x+5,y+5),'#e9f3ff')
grad(im,(37,35,91,89),'#a1c9ff','#5345b1',ellipse=True);ell(im,(50,48,78,76),'#e2ecff');ell(im,(57,55,71,69),'#715bc7');save(im,'iCouncil')
# Test checklist and check seal
im=new();grad(im,(22,18,100,116),'#5c9891','#28675f',8);rect(im,(29,24,93,108),'#f7faf7',5);rect(im,(45,12,78,31),'#4d7772',6);rect(im,(55,12,68,20),'#c9d9d0',4)
for y in (46,65,84):rect(im,(37,y-6,49,y+6),'#e2eee7',2,outline='#87a59a');line(im,[(39,y),(43,y+4),(48,y-4)],'#278773',2);line(im,[(55,y),(82,y)],'#a3b1b0',2)
grad(im,(78,78,120,120),'#5bd3a2','#16856a',ellipse=True);line(im,[(88,99),(96,107),(110,90)],'#fff',5);save(im,'iTester')
# Epoch: blue/green globe with brass stand and orbit
im=new();ell(im,(18,10,109,103),'#bea471',outline='#8d6730',w=3);grad(im,(25,17,103,95),'#76b7bd','#285a79',ellipse=True)
poly(im,[(32,34),(49,26),(63,35),(61,43),(69,51),(58,60),(48,56),(45,45),(33,44)],'#b2c599')
poly(im,[(72,24),(93,37),(91,47),(79,43),(74,51),(65,46),(67,36)],'#d0d9ac')
poly(im,[(49,64),(65,63),(72,74),(66,87),(58,94),(54,82)],'#b5c99d')
poly(im,[(82,68),(95,74),(91,83),(79,82)],'#c6d3a6')
line(im,[(64,20),(58,35),(57,60),(64,93)],'#aac9ca',1);line(im,[(28,56),(100,56)],'#a4c4c6',1);line(im,[(64,102),(64,113)],'#8a6231',7);grad(im,(34,110,95,119),'#d4b57a','#8c642c',6);save(im,'iEpoch')
# Additional catalogue artwork; distinct silhouettes, colors and objects.
def book(im,b,base,edge,mark=None):
 x,y,x2,y2=b
 grad(im,(x,y,x2,y2),base,edge,6)
 rect(im,(x+8,y+4,x2-3,y2-5),'#faf2da',3)
 grad(im,(x,y,x2-5,y2-9),base,edge,5)
 line(im,[(x+9,y+3),(x+9,y2-10)],'#f9e1af',1)
 if mark:line(im,[(x+15,y+18),(x2-15,y+18)],mark,3)
def coin(im,cx,cy,r,fg='#d1a856'):
 grad(im,(cx-r,cy-r,cx+r,cy+r),'#ffe6a1',fg,ellipse=True)
 ell(im,(cx-r+4,cy-r+4,cx+r-4,cy+r-4),None,outline='#aa7935',w=2)
 line(im,[(cx,cy-9),(cx,cy+9)],'#a5783b',3)
def monitor(im,b,a,bg):
 x,y,x2,y2=b;grad(im,(x,y,x2,y2),'#607482','#22364b',7);grad(im,(x+5,y+5,x2-5,y2-7),a,bg,3)
 rect(im,((x+x2)//2-7,y2,(x+x2)//2+7,y2+10),'#4a6174',2)
 rect(im,((x+x2)//2-26,y2+10,(x+x2)//2+26,y2+15),'#5b7289',3)
def arrow(im,points_,color='#ffffff',w=5):line(im,points_,color,w)
# Finance: leather wallet with coins
im=new();grad(im,(12,37,113,110),'#48734f','#1d4934',10);rect(im,(17,42,108,104),None,8,outline='#9fb88c',w=2);grad(im,(36,16,101,54),'#bce0ac','#63985c',4);rect(im,(42,23,95,47),None,3,outline='#3f885a');coin(im,89,33,21);rect(im,(70,60,117,88),'#305b3b',5);ell(im,(91,69,102,80),'#e4c579');save(im,'money')
# Shelves: timber and individually colored book spines
im=new();grad(im,(10,12,118,116),'#c4a57c','#765438',6)
for y in (17,69):
 rect(im,(18,y,110,y+43),'#493729',2)
 for i,(x,c) in enumerate([(22,'#a34e46'),(36,'#769d90'),(50,'#cbae66'),(64,'#526c92'),(82,'#af8369'),(95,'#84935a')]):
  rect(im,(x,y+6+(i%3)*3,x+10,y+40),c,2);line(im,[(x+3,y+32),(x+7,y+32)],'#f7e8c1',1)
save(im,'polka')
# Secret comics: violet dossier and seal
im=new();book(im,(18,12,106,115),'#58477f','#25243e','#d6c9ed');poly(im,[(30,53),(66,42),(94,65),(80,86),(93,99),(56,92),(30,86)],'#d8bded');rect(im,(51,65,79,91),'#e9b76a',5);ell(im,(57,54,73,76),None,outline='#e9b76a',w=4);save(im,'topsecret')
# Oldbook: open book and vintage monitor
im=new();monitor(im,(12,12,116,89),'#82c5ae','#315765');poly(im,[(24,27),(61,36),(64,71),(26,63)],'#f6eed7');poly(im,[(61,36),(101,27),(101,63),(64,71)],'#e6d4ac')
for x,y in [(31,43),(31,50),(70,44),(70,51)]:line(im,[(x,y),(x+21,y-1)],'#a38764',2)
save(im,'oldbook')
# Cow head with milk can
im=new();ell(im,(9,22,45,52),'#f2e3cc');ell(im,(83,22,119,52),'#eee1ca');ell(im,(27,12,45,37),'#cab69b');ell(im,(82,12,100,37),'#cab69b');ell(im,(25,21,103,103),'#fff7e1');ell(im,(28,26,57,60),'#5d4a40');ell(im,(81,37,99,62),'#675343');ell(im,(41,47,48,56),'#33271e');ell(im,(80,47,87,56),'#33271e');ell(im,(28,66,100,109),'#e9aca8');ell(im,(44,81,52,88),'#8c5357');ell(im,(76,81,84,88),'#8c5357');save(im,'cows')
# Grabber: camera with down-arrow
im=new();grad(im,(10,31,111,101),'#6ba8bc','#285970',10);rect(im,(24,19,60,37),'#456c82',6);ell(im,(34,37,91,94),'#152e4e');grad(im,(42,45,83,86),'#b9effa','#32619c',ellipse=True);ell(im,(49,51,69,71),'#6dc6ea');grad(im,(82,76,121,115),'#7dcdbe','#21795c',ellipse=True);arrow(im,[(102,84),(102,104),(92,95),(102,104),(112,95)],'#fff',4);save(im,'grabber')
# Printer and label
im=new();rect(im,(34,9,94,54),'#faf7e6',5);rect(im,(11,39,116,96),'#658c9e',9);grad(im,(14,46,113,91),'#a2c0cc','#506978',7);rect(im,(30,65,99,77),'#253b48',4);rect(im,(34,75,95,118),'#f3e7c8',2)
for x in range(40,88,5):line(im,[(x,82),(x,105)],'#314651',1+(x%3==0))
save(im,'nakleyki')
# City: Art Nouveau townhouse
im=new();poly(im,[(15,48),(64,19),(113,48)],'#577a80');rect(im,(20,47,108,114),'#d9b78b',3);rect(im,(28,56,100,109),'#f1d8aa',1)
for x in (35,57,79):
 for y in (61,82):rect(im,(x,y,x+14,y+18),'#4b7883',2);line(im,[(x+7,y),(x+7,y+18)],'#cfb58f',1);line(im,[(x,y+9),(x+14,y+9)],'#cfb58f',1)
poly(im,[(49,114),(49,95),(64,87),(79,95),(79,114)],'#80694f');line(im,[(13,114),(115,114)],'#648a66',5);save(im,'gorod')
# Limits: gauge with needle and progress strip
im=new();grad(im,(12,12,116,116),'#e2ab75','#98603b',13);ell(im,(24,25,104,105),'#fff1d9');d=ImageDraw.Draw(im);d.arc(xy((32,33,96,97)),180,360,fill='#b98251',width=7*S);d.arc(xy((32,33,96,97)),180,280,fill='#669d79',width=7*S);line(im,[(64,65),(86,49)],'#6c5143',5);ell(im,(59,60,69,70),'#7b4b39');rect(im,(40,79,88,88),'#d9c4a1',3);rect(im,(40,79,73,88),'#d19b68',3);save(im,'limity')
# Memes: stacked snapshots with laughing face
im=new();rect(im,(8,23,87,100),'#aa7da7',8);rect(im,(24,13,111,110),'#f3e6d9',7);grad(im,(30,21,105,100),'#f0c86b','#d18b3f',5);ell(im,(42,37,93,85),'#ffe8a0');line(im,[(48,51),(56,47),(61,51)],'#6c4431',3);line(im,[(74,51),(81,47),(87,51)],'#6c4431',3);poly(im,[(51,62),(84,62),(79,74),(66,79),(56,74)],'#84523c');save(im,'memy')
# Feed: folded newspaper and RSS rings
im=new();rect(im,(13,15,108,111),'#dddcd1',5);rect(im,(21,22,100,105),'#fbf5e8',4);rect(im,(29,30,67,56),'#617d91',3)
for y in (34,43,52,65,75,85,95):line(im,[(74 if y<60 else 29,y),(96,y)],'#9babae',2)
grad(im,(75,70,121,116),'#f0ac60','#c16737',ellipse=True);d=ImageDraw.Draw(im);ell(im,(84,99,91,106),'#fff3dc');d.arc(xy((81,80,106,108)),270,360,fill='#fff3dc',width=3*S);d.arc(xy((81,74,114,108)),270,360,fill='#fff3dc',width=3*S);save(im,'lenta')
# Novels: quill and violet book
im=new();book(im,(16,23,90,115),'#8265a0','#4c365f','#eee1be');poly(im,[(43,90),(59,42),(83,16),(112,9),(105,38),(84,63),(59,71)],'#e7dfcc');poly(im,[(59,71),(105,38),(94,60),(70,80)],'#b7a9d0');line(im,[(42,103),(87,33)],'#6b577c',3);save(im,'novelly')
# Anubis: pyramid silhouette and gold ankh
im=new();grad(im,(14,10,114,115),'#eaba69','#8d5d3e',10);ell(im,(74,19,103,48),'#fcdfa1');poly(im,[(16,94),(63,31),(111,94)],'#f2d08b');poly(im,[(63,31),(111,94),(72,94)],'#b88049');poly(im,[(14,94),(114,94),(114,109),(14,109)],'#d19655');ell(im,(50,49,76,75),None,outline='#5d5049',w=5);line(im,[(63,75),(63,94)],'#5d5049',5);line(im,[(48,80),(78,80)],'#5d5049',5);save(im,'anubis')
# Subscriptions: calendar/recurring symbol 
im=new();grad(im,(17,17,111,115),'#afa3d0','#635589',8);rect(im,(22,39,106,109),'#f6f2e9',4);rect(im,(32,10,44,31),'#57536c',4);rect(im,(82,10,94,31),'#57536c',4)
for y in (51,64):
 for x in (34,51,68,85):rect(im,(x,y,x+9,y+7),'#a5a6b5',2)
d=ImageDraw.Draw(im);d.arc(xy((47,77,82,105)),40,300,fill='#7b6ab4',width=4*S);poly(im,[(82,78),(88,90),(74,88)],'#7b6ab4');save(im,'podpiski')
# Cleaner: broom and dust particles
im=new();line(im,[(93,13),(57,78)],'#8d6546',9);line(im,[(90,13),(55,77)],'#e9c18c',5);poly(im,[(41,64),(67,76),(76,111),(14,101)],'#d6ad61');poly(im,[(41,64),(67,76),(71,87),(34,77)],'#647f77')
for x in range(24,70,9):line(im,[(43+(x-24)*.36,80),(x,101+(x-24)*.2)],'#f8db9b',2)
for x,y in [(14,33),(26,44),(111,68)]:line(im,[(x-5,y),(x+5,y)],'#83baa6',2);line(im,[(x,y-5),(x,y+5)],'#83baa6',2)
save(im,'ochistka')
# Cloud storage: cloud with document tucked inside
im=new();ell(im,(15,35,64,86),'#a1cbdb');ell(im,(39,15,90,84),'#c1e2e8');ell(im,(73,36,117,86),'#b0d6e1');grad(im,(15,59,117,91),'#b9dce4','#568ba7',12);rect(im,(43,52,86,113),'#f7f3dd',4);poly(im,[(73,52),(86,65),(73,65)],'#c4c6bd')
for y in (76,86,96):line(im,[(50,y),(77,y)],'#7995a5',2)
save(im,'oblako')
# My Sites: layered browser windows with grid
im=new();grad(im,(9,21,103,101),'#7ca9a9','#375b74',9);grad(im,(24,12,119,107),'#9cb7d5','#4a7098',9);rect(im,(29,29,114,102),'#f2f4f3',4)
for x,y,c in [(38,39,'#658e88'),(77,39,'#8d81b1'),(38,72,'#c59465'),(77,72,'#6f97bb')]:rect(im,(x,y,x+28,y+24),c,5)
for x in (35,43,51):ell(im,(x,19,x+4,23),'#f8ddc5')
save(im,'hub')
# Horror: ominous haunted door (non-graphic)
im=new();grad(im,(21,10,107,115),'#6c4d60','#262436',8);rect(im,(30,20,99,112),'#2a2839',4);poly(im,[(43,25),(89,15),(89,106),(43,113)],'#705062');rect(im,(52,36,77,67),'#402e41',3);ell(im,(77,75,83,81),'#d5a56f');poly(im,[(35,111),(92,111),(111,120),(10,120)],'#24525c');save(im,'godot')
# Terminal quest: green CRT with >_ prompt
im=new();monitor(im,(9,17,119,96),'#263c36','#111f21');arrow(im,[(31,43),(47,56),(31,69)],'#92d18f',5);line(im,[(58,69),(85,69)],'#92d18f',4);save(im,'terminalkvest')
# Allegro: grand piano keyboard with musical notes
im=new();grad(im,(11,19,116,112),'#51445d','#282839',9);rect(im,(18,64,109,105),'#f2ead4',3)
for x in range(31,109,12):line(im,[(x,65),(x,105)],'#615d65',1)
for x in (26,38,62,74,86):rect(im,(x,64,x+7,86),'#323340',2)
line(im,[(59,22),(59,53),(87,45),(87,17)],'#dbb775',5);line(im,[(59,22),(87,17)],'#dbb775',6);ell(im,(44,48,62,61),'#dbb775');ell(im,(72,40,90,53),'#dbb775');save(im,'allegro')
# Medieval: embossed shield and sword
im=new();poly(im,[(23,27),(64,12),(105,27),(98,76),(64,115),(30,76)],'#9d7955');poly(im,[(29,31),(64,18),(99,31),(92,74),(64,106),(36,74)],'#66807e');poly(im,[(64,18),(99,31),(92,74),(64,106)],'#3f5d60');poly(im,[(41,84),(80,38),(96,26),(88,46),(48,91)],'#e8d9ac');line(im,[(36,77),(58,96)],'#bd8c51',5);line(im,[(42,88),(31,100)],'#986543',8);save(im,'medieval')
# Mars: shaded planet and rover
im=new();grad(im,(14,14,114,114),'#e8a071','#9c493d',ellipse=True);ell(im,(30,32,60,42),'#c07151');ell(im,(73,62,108,76),'#b55b47');ell(im,(32,76,50,83),'#b96a50');rect(im,(39,60,93,88),'#e8d8b0',5);rect(im,(54,47,79,62),'#667f87',3);line(im,[(71,46),(71,34)],'#ebdda3',3);ell(im,(69,31,74,36),'#ead8a9');forw=[43,65,86]
for x in forw:ell(im,(x-9,81,x+9,102),'#343940');ell(im,(x-4,87,x+4,96),'#849194')
save(im,'marscolony')
# Unlimited: interlocking ribbon
im=new();d=ImageDraw.Draw(im);d.arc(xy((12,35,68,92)),40,320,fill='#85b6a2',width=16*S);d.arc(xy((60,35,116,92)),220,140,fill='#4b948c',width=16*S);line(im,[(50,46),(78,80)],'#a0d1bb',12);line(im,[(50,80),(78,46)],'#4a8c89',12);save(im,'anlimited')
# Retro: gamepad with d-pad and buttons
im=new();grad(im,(9,35,119,100),'#d1d1d4','#787b8e',18);rect(im,(23,52,55,78),'#303b51',7);rect(im,(34,43,45,87),'#303b51',3);rect(im,(18,59,60,70),'#303b51',3)
for x,y,c in ((91,46,'#8ba5bc'),(105,60,'#c78a86'),(91,74,'#9eb987'),(77,60,'#bca0c2')):ell(im,(x-7,y-7,x+7,y+7),c)
save(im,'retro')
# Comics: open illustrated page, speech balloon
im=new();poly(im,[(10,22),(63,32),(118,22),(118,106),(64,116),(10,106)],'#a984ae');poly(im,[(15,25),(62,35),(62,109),(15,101)],'#fff3d9');poly(im,[(66,35),(113,25),(113,101),(66,109)],'#e7d4ec');rect(im,(21,42,56,66),'#83b1b3',2);rect(im,(21,72,56,93),'#cba372',2);rect(im,(73,45,107,87),'#7f8bab',2);ell(im,(74,39,104,62),'#fff6e5');poly(im,[(80,59),(81,69),(91,59)],'#fff6e5');save(im,'comics')
# Video client: red projector, triangular lens
im=new();grad(im,(12,29,112,102),'#b96a66','#713d50',10);rect(im,(19,37,105,94),'#e0b2a0',5);poly(im,[(51,48),(51,83),(82,66)],'#9d454d');ell(im,(19,12,56,49),'#647082');ell(im,(24,17,51,44),'#b4b9c2');ell(im,(64,13,99,48),'#647082');ell(im,(69,18,94,43),'#b4b9c2');save(im,'youtube')
# Click: sculptural numbered-bead progression
im=new()
for x,y,r,c in [(29,87,17,'#467fbc'),(65,91,18,'#5269b1'),(100,87,17,'#7765b7'),(47,53,19,'#447dbe'),(83,53,20,'#6575c7'),(65,20,17,'#628ecf')]:grad(im,(x-r,y-r,x+r,y+r),'#c4e3ff',c,ellipse=True)
save(im,'klik')
# Book+: book spine plus bookmark
im=new();book(im,(15,17,103,115),'#57899c','#2b5369','#e6d7ae');rect(im,(35,39,79,74),'#d3e9e4',4);line(im,[(43,51),(71,51)],'#75959c',3);line(im,[(43,62),(66,62)],'#75959c',2);grad(im,(77,16,121,60),'#d9bf65','#a7803c',ellipse=True);line(im,[(99,25),(99,51)],'#fff8dc',5);line(im,[(86,38),(112,38)],'#fff8dc',5);save(im,'bookplus')
# AI Center: processor with a luminous lens
im=new();grad(im,(24,24,104,104),'#557baf','#31445e',10)
for i in range(36,101,15):
 for p in [[(i,12),(i,24)],[(i,104),(i,116)],[(12,i),(24,i)],[(104,i),(116,i)]]:line(im,p,'#9cb4bf',4)
grad(im,(39,39,89,89),'#b1d8e7','#574d9e',ellipse=True);ell(im,(50,50,78,78),'#deeaf5');ell(im,(59,59,69,69),'#6995c5');save(im,'ai-center')
# Bridge: two connected devices with an arched link
im=new();rect(im,(11,45,44,111),'#4b6575',6);grad(im,(16,50,39,101),'#9ee2c3','#398c9f',3);rect(im,(84,45,117,111),'#584c7d',6);grad(im,(89,50,112,101),'#b6bde8','#7268b0',3);d=ImageDraw.Draw(im);d.arc(xy((26,15,103,81)),180,360,fill='#7eb6c5',width=9*S);line(im,[(44,81),(84,81)],'#88bdb5',5);save(im,'ai-bridge')
# ToadMeet: green frog on kart
im=new();ell(im,(25,28,51,54),'#8ab476');ell(im,(77,28,103,54),'#8ab476');grad(im,(24,40,105,91),'#a4cf82','#4d8a58',ellipse=True);ell(im,(30,33,46,49),'#f5eac9');ell(im,(82,33,98,49),'#f5eac9');ell(im,(35,37,42,45),'#344941');ell(im,(87,37,94,45),'#344941');line(im,[(45,67),(64,74),(85,67)],'#3b6b46',3);grad(im,(11,80,117,105),'#bb9c7e','#704d4b',8);ell(im,(15,91,42,119),'#3c4050');ell(im,(86,91,113,119),'#3c4050');save(im,'toadmeet')
# Hub product mark: light blue window and golden collection tray
im=new();grad(im,(16,17,112,99),'#6599d4','#315f9c',12)
for x,y,c in [(29,30,'#e4effb'),(67,30,'#bedbe9'),(29,63,'#c7e2dd'),(67,63,'#f3d29b')]:rect(im,(x,y,x+31,y+26),c,6)
grad(im,(9,95,119,115),'#b5c5d3','#647f9a',7);save(im,'Hub')
