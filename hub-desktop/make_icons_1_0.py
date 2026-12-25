"""Объёмные значки в стиле набора Hub: python icons3d.py имя папка"""
import bpy,sys,math
from mathutils import Vector
name,out=sys.argv[-2:]
bpy.ops.wm.read_factory_settings(use_empty=True);S=bpy.context.scene
def mat(n,c,rough=.45,metal=0,trans=0,emit=None,coat=0):
    m=bpy.data.materials.new(n);m.use_nodes=True;b=m.node_tree.nodes['Principled BSDF'];h=c.lstrip('#');rgb=[(int(h[i:i+2],16)/255)**2.2 for i in(0,2,4)]
    b.inputs['Base Color'].default_value=(*rgb,1);b.inputs['Roughness'].default_value=rough;b.inputs['Metallic'].default_value=metal;b.inputs['Transmission Weight'].default_value=trans;b.inputs['Coat Weight'].default_value=coat
    if emit:b.inputs['Emission Color'].default_value=(*rgb,1);b.inputs['Emission Strength'].default_value=emit
    return m
def finish(o,m,bevel=.03,seg=4):
    o.data.materials.append(m)
    if bevel:x=o.modifiers.new('b','BEVEL');x.width=bevel;x.segments=seg;x.limit_method='ANGLE'
    for p in o.data.polygons:p.use_smooth=True
    w=o.modifiers.new('n','WEIGHTED_NORMAL');return o
def box(x,y,z,sx,sy,sz,m,bevel=.04,rot=(0,0,0)):
    bpy.ops.mesh.primitive_cube_add(size=1,location=(x,y,z),rotation=rot);o=bpy.context.object;o.scale=(sx,sy,sz);bpy.ops.object.transform_apply(location=False,rotation=False);return finish(o,m,bevel)
def cyl(x,y,z,r,d,m,rot=(0,0,0),bevel=.01,v=64):
    bpy.ops.mesh.primitive_cylinder_add(radius=r,depth=d,location=(x,y,z),rotation=rot,vertices=v);return finish(bpy.context.object,m,bevel,3)
def ball(x,y,z,r,m,scale=(1,1,1)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r,location=(x,y,z),segments=64,ring_count=32);o=bpy.context.object;o.scale=scale;return finish(o,m,0)
def text(t,x,y,z,size,m,rot):
    bpy.ops.object.text_add(location=(x,y,z),rotation=rot);o=bpy.context.object;o.data.body=t;o.data.size=size;o.data.extrude=.008;o.data.align_x='CENTER';o.data.align_y='CENTER';o.data.materials.append(m);return o
black=mat('black','#23262c',.35,.1,coat=.4);steel=mat('steel','#aab4c0',.25,.95);dark=mat('dark','#3b4450',.35,.6);paper=mat('paper','#f3eddf',.8);ivory=mat('ivory','#efe9db',.35,coat=.5);gold=mat('gold','#c89a3c',.25,.95);ink=mat('ink','#55585e',.8)
R=math.radians
if name=='mashinka':
    body=mat('body','#1f5b53',.3,.15,coat=.8)
    box(0,0,.16,1.9,1.5,.32,body,.12);box(0,.35,.5,1.8,.72,.5,body,.14)
    for r in range(4):
        for k in range(9 if r else 8):
            x=-.72+k*.18+(0 if r%2 else .05);y=-.62+r*.2;z=.4+r*.075
            cyl(x,y,z-.05,.022,.1,steel,bevel=0,v=16);cyl(x,y,z,.072,.045,ivory,bevel=.012,v=32)
    box(0,-.66,.35,.9,.09,.06,ivory,.03)
    cyl(0,.42,.92,.16,2.15,black,(0,R(90),0),.03)
    for s in(-1,1):cyl(s*1.12,.42,.92,.2,.1,steel,(0,R(90),0),.03)
    box(-1.24,.3,1.06,.05,.05,.36,steel,.02,(R(35),0,0))
    box(0,.56,1.42,1.25,.02,1.05,paper,.005,(R(-10),0,0))
    for i,w in enumerate((.8,.95,.62)):box(-(.95-w)/2,.525+(.02*i),1.72-i*.17,w,.012,.035,ink,.002,(R(-10),0,0))
    for s in(-.45,.45):cyl(s,.36,.79,.15,.05,steel,bevel=.02)
elif name=='mira':
    wood=mat('base','#34506a',.3,.5,coat=.5);glass=mat('glass','#9fe8cf',.05,0,.75,coat=1);glow=mat('glow','#d8fff0',.4,emit=3)
    cyl(0,0,.1,.95,.2,dark,bevel=.06);cyl(0,0,.26,.78,.14,wood,bevel=.05);cyl(0,0,.35,.6,.05,gold,bevel=.02)
    ball(0,0,1.12,.78,glass)
    def star(r,d,m,z):
        P=[];n=8
        for i in range(n):
            a=i*math.pi*2/n;q=r if i%2==0 else r*.3;P.append((q*math.sin(a),q*math.cos(a)))
        v=[(0,-d,0),(0,d,0)]+[(x,0,y) for x,y in P];f=[]
        for i in range(n):a=2+i;b=2+(i+1)%n;f+=[(0,b,a),(1,a,b)]
        me=bpy.data.meshes.new('s');me.from_pydata(v,[],f);o=bpy.data.objects.new('s',me);S.collection.objects.link(o);o.location=(0,0,z);o.rotation_euler=(0,0,R(38));me.materials.append(m);return o
    star(.52,.16,glow,1.12);ball(.62,-.55,1.86,.1,mat('dot','#7fe0bf',.2,coat=1))
elif name=='classic-studio':
    case=mat('case','#e9ecef',.3,.1,coat=.6);glassy=mat('screen','#1c5fb8',.12,coat=1);blue=mat('blue','#7db7ff',.3,emit=.6);cut=mat('cut','#f2f6fb',.35)
    box(-.18,.1,1.0,1.5,.16,2.0,black,.16,(R(-12),0,0));box(-.18,.005,1.02,1.24,.03,1.52,glassy,.02,(R(-12),0,0));cyl(-.18,-.1,.2,.075,.03,dark,(R(78),0,0),.01)
    for i,(w,m) in enumerate(((.7,cut),(.45,blue),(.82,cut),(.55,blue),(.3,cut))):box(-.18-(.95-w)/2,-.02+i*-.045+.12-.02,1.5-i*.21,w,.03,.07,m,.015,(R(-12),0,0))
    def rod(a,b,r,m):
        a=Vector(a);b=Vector(b);d=b-a;bpy.ops.mesh.primitive_cylinder_add(radius=r,depth=d.length,location=(a+b)/2,vertices=48);o=bpy.context.object;o.rotation_euler=d.to_track_quat('Z','Y').to_euler();return finish(o,m,.02)
    rod((.5,-.75,.12),(1.02,-.2,1.3),.1,mat('grip','#c8552f',.4,coat=.6));rod((1.02,-.2,1.3),(1.16,-.05,1.62),.05,steel);h=box(1.18,-.03,1.68,.62,.2,.22,steel,.05,(R(-20),R(-23),R(35)))
    box(-.18,.3,.06,1.7,.9,.12,case,.05)
elif name=='photopost':
    red=mat('red','#b8402f',.35,.1,coat=.6);lens=mat('lens','#16283c',.05,coat=1)
    box(0,.1,.62,1.9,.75,1.05,red,.12);box(0,.1,1.2,1.9,.77,.12,steel,.04);box(-.45,.1,1.34,.55,.5,.22,black,.06);cyl(.62,.1,1.32,.12,.14,gold,bevel=.03)
    for r,d,m in((.46,.3,steel),(.38,.42,black),(.29,.48,lens)):cyl(.1,-.35,.62,r,d,m,(R(90),0,0),.03)
    ball(.1,-.56,.62,.24,lens,(1,.35,1));box(.85,-.55,.36,1.0,.05,.66,paper,.03,(R(-14),0,R(14)));box(.85,-.585,.42,.78,.03,.44,mat('sky','#5aa7d8',.4),.01,(R(-14),0,R(14)))
S.render.engine='CYCLES';S.cycles.samples=160;S.cycles.use_denoising=True;S.render.film_transparent=True;S.render.resolution_x=S.render.resolution_y=512;S.view_settings.view_transform='Standard'
W=bpy.data.worlds.new('w');S.world=W;W.use_nodes=True;W.node_tree.nodes['Background'].inputs[0].default_value=(.75,.85,1,1);W.node_tree.nodes['Background'].inputs[1].default_value=.55
def area(loc,e,size,c=(1,1,1)):
    l=bpy.data.lights.new('a','AREA');l.energy=e;l.size=size;l.color=c;o=bpy.data.objects.new('a',l);S.collection.objects.link(o);o.location=loc;o.rotation_euler=(Vector((0,0,.7))-Vector(loc)).to_track_quat('-Z','Y').to_euler()
area((-3.5,-4,6),420,3,(1,.96,.9));area((5,-2,3.5),160,3,(.8,.9,1));area((1,5,4),220,2.5)
bpy.context.view_layer.update();P=[o.matrix_world@Vector(c) for o in S.objects if o.type in('MESH','FONT') for c in o.bound_box]
cam=bpy.data.cameras.new('c');cam.type='ORTHO';o=bpy.data.objects.new('c',cam);S.collection.objects.link(o);S.camera=o
d=Vector((.62 if name!='mashinka' else .55,-1,.62)).normalized();q=(-d).to_track_quat('-Z','Y');o.rotation_euler=q.to_euler();inv=q.to_matrix().inverted();X=[(inv@p) for p in P];cx=(max(p.x for p in X)+min(p.x for p in X))/2;cy=(max(p.y for p in X)+min(p.y for p in X))/2
o.location=q.to_matrix()@Vector((cx,cy,20));cam.clip_end=100;cam.ortho_scale=max(max(p.x for p in X)-min(p.x for p in X),max(p.y for p in X)-min(p.y for p in X))*1.12
S.render.image_settings.file_format='PNG';S.render.image_settings.color_mode='RGBA';S.render.filepath=out+'/'+name+'.png';bpy.ops.render.render(write_still=True)
