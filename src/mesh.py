"""Portable glTF 2.0 geometry and embedded PBR maps."""
import math,json,struct,io
from PIL import Image

def model(maps,cube,tiles,metal):
 pos=[];norm=[];uv=[];faces=[]
 if cube:
  for axis in range(3):
   for sign in (-1,1):
    first=len(pos)
    for a,b in ((0,0),(1,0),(1,1),(0,1)):
     p=[sign,sign*(2*a-1),2*b-1];n=[sign,0,0]
     pos.append(p[-axis:]+p[:-axis]);norm.append(n[-axis:]+n[:-axis]);uv.append((a*tiles,(1-b)*tiles))
    faces.extend(first+i for i in (0,1,2,0,2,3))
 else:
  for j in range(33):
   v=j/32;lat=(.5-v)*math.pi
   for i in range(65):
    u=i/64;t=(u-.5)*math.tau
    p=(math.cos(lat)*math.sin(t),math.sin(lat),math.cos(lat)*math.cos(t))
    pos.append(p);norm.append(p);uv.append((u*tiles,v*tiles))
    if j and i:
     k=len(pos)-1
     if j>1:faces.extend([k-66,k-1,k-65])
     if j<32:faces.extend([k-65,k-1,k])
 data=bytearray();views=[];access=[];images=[]
 def view(raw):
  views.append(dict(buffer=0,byteOffset=len(data),byteLength=len(raw)))
  data.extend(raw);data.extend(bytes(-len(data)%4));return len(views)-1
 for seq,size in ((pos,3),(norm,3),(uv,2)):
  idx=view(b''.join(struct.pack('<%df'%size,*p) for p in seq))
  access.append(dict(bufferView=idx,componentType=5126,count=len(seq),type='VEC%d'%size))
 access[0].update(min=[-1]*3,max=[1]*3)
 access.append(dict(bufferView=view(struct.pack('<%dH'%len(faces),*faces)),componentType=5123,count=len(faces),type='SCALAR'))
 rough=maps['Roughness'].convert('L')
 for im in (maps['BaseColor'],maps['Normal'],Image.merge('RGB',(Image.new('L',rough.size,255),rough,Image.new('L',rough.size,255)))):
  f=io.BytesIO();im.save(f,'PNG');images.append(dict(bufferView=view(f.getvalue()),mimeType='image/png'))
 mat=dict(normalTexture=dict(index=1),pbrMetallicRoughness=dict(baseColorTexture=dict(index=0),metallicRoughnessTexture=dict(index=2),metallicFactor=metal))
 prim=dict(attributes=dict(POSITION=0,NORMAL=1,TEXCOORD_0=2),indices=3,material=0)
 doc=dict(asset=dict(version='2.0'),scene=0,scenes=[dict(nodes=[0])],nodes=[dict(mesh=0)],meshes=[dict(primitives=[prim])],materials=[mat],textures=[dict(source=i) for i in range(3)],images=images,buffers=[dict(byteLength=len(data))],bufferViews=views,accessors=access)
 j=json.dumps(doc).encode();j+=b' '*(-len(j)%4)
 return struct.pack('<4sIII4s',b'glTF',2,28+len(j)+len(data),len(j),b'JSON')+j+struct.pack('<I4s',len(data),b'BIN\0')+data
