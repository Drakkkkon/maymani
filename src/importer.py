import io
from pathlib import Path
from features import Surface
from PyQt5.QtWidgets import *
from PyQt5.QtGui import *
from PyQt5.QtCore import *
from PIL import Image

def load(path):
 import numpy as np,trimesh
 path=Path(path);kind=path.suffix.lower()[1:]
 if kind not in ('obj','glb','stl','ply') or path.stat().st_size>64*1024**2:raise ValueError('Поддерживаются OBJ, GLB, STL и PLY до 64 МиБ')
 scene=trimesh.load_scene(io.BytesIO(path.read_bytes()),file_type=kind,process=False,skip_materials=True,allow_remote=False)
 nodes=scene.graph.nodes_geometry
 if len(nodes)>2048 or sum(len(scene.geometry[scene.graph[n][1]].faces) for n in nodes)>300000:raise ValueError('Лимит 300 000 треугольников')
 m=scene.to_mesh()
 if not len(m.faces) or not np.isfinite(m.vertices).all() or m.scale<1e-10:raise ValueError('Нет корректной поверхности')
 v=m.vertices.copy();xyz=(v-m.bounds.mean(axis=0))*2/m.extents.max()
 uv=getattr(m.visual,'uv',None)
 if uv is None or len(uv)!=len(v) or not np.isfinite(uv).all():
  uv=xyz[:,np.argsort(m.extents)[-2:]]*.5+.5
 faces=m.faces.copy()
 normals=vertex_normals(v,faces)
 return v,faces,np.column_stack((xyz,normals,uv)).astype('f4')

def vertex_normals(v,faces):
 import numpy as np
 normals=np.zeros_like(v,dtype=np.float64)
 tri=v[faces]
 cross=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
 for i in range(3):np.add.at(normals,faces[:,i],cross)
 lengths=np.linalg.norm(normals,axis=1)
 good=lengths>1e-20
 normals[good]/=lengths[good,None]
 normals[~good]=(0,0,1)
 return normals

def export(data,maps,tiles):
 import trimesh
 from trimesh.visual.material import PBRMaterial
 v,faces,arr=data
 m=trimesh.Trimesh(v,faces,vertex_normals=arr[:,3:6],process=False)
 r=maps['Roughness'].convert('L');white=Image.new('L',r.size,255)
 mat=PBRMaterial(baseColorTexture=maps['BaseColor'],normalTexture=maps['Normal'],metallicRoughnessTexture=Image.merge('RGB',(white,r,white)),metallicFactor=0.,roughnessFactor=1.,doubleSided=True)
 m.visual=trimesh.visual.TextureVisuals(uv=arr[:,6:]*tiles,material=mat)
 return m.export(file_type='glb')

VS="""attribute vec3 vertex,normal;attribute vec2 tex;
uniform float yaw,pitch,zoom,aspect;varying vec3 N;varying vec2 U;
void main(){
 float a=cos(yaw),b=sin(yaw),c=cos(pitch),d=sin(pitch);
 mat3 R=mat3(1.,0.,0.,0.,c,d,0.,-d,c)*mat3(a,0.,b,0.,1.,0.,-b,0.,a);
 vec3 p=R*vertex;N=R*normal;U=tex;
 gl_Position=vec4(p.x*zoom*.65/aspect,p.y*zoom*.65,-p.z*.45,1.);
}"""
FS="""uniform sampler2D colorMap;uniform float tiles;varying vec3 N;varying vec2 U;
void main(){vec3 n=normalize(N);float l=.23+.77*abs(dot(n,normalize(vec3(.5,.7,.8))));
gl_FragColor=vec4(texture2D(colorMap,fract(U*tiles)).rgb*l,1.);}"""

class Viewer(Surface):
 def initializeGL(self):
  try:
   p=self.program=QOpenGLShaderProgram()
   for stage,code in [(QOpenGLShader.Vertex,VS),(QOpenGLShader.Fragment,FS)]:
    if not p.addShaderFromSourceCode(stage,code):raise RuntimeError(p.log())
   if not p.link():raise RuntimeError(p.log())
   raw=self.data[2][self.data[1]].tobytes()
   self.buf=QOpenGLBuffer();self.buf.create();self.buf.bind();self.buf.allocate(raw,len(raw))
   im=self.m['BaseColor'].convert('RGBA');im.thumbnail((2048,2048));self.texture=QOpenGLTexture(QImage(im.tobytes(),*im.size,QImage.Format_RGBA8888).mirrored())
   profile=QOpenGLVersionProfile();profile.setVersion(2,1);self.gl=self.context().versionFunctions(profile);self.gl.initializeOpenGLFunctions()
  except Exception as e:self.error=str(e)
 def paintGL(self):
  if self.error:return super().paintGL()
  try:
   g=self.gl;g.glEnable(2929);g.glClearColor(.08,.1,.13,1.);g.glClear(16640)
   p=self.program;p.bind();self.buf.bind()
   for k,o,n in [('vertex',0,3),('normal',12,3),('tex',24,2)]:
    p.enableAttributeArray(k);p.setAttributeBuffer(k,5126,o,n,32)
   self.texture.bind(0);p.setUniformValue('colorMap',0)
   for k,v in dict(yaw=self.x,pitch=self.y,zoom=self.zoom,aspect=self.width()/max(1,self.height()),tiles=self.tiles).items():p.setUniformValue(k,float(v))
   g.glDrawArrays(4,0,len(self.data[1])*3);p.release()
  except Exception as e:self.error=str(e);self.update()

def browse(w):
 f=QFileDialog.getOpenFileName(w,'Импорт геометрии','','Модели (*.obj *.stl *.ply *.glb)')[0]
 if not f:return
 maps=w.maps or {k:Image.new('RGB',(4,4),c) for k,c in [('BaseColor','#cccccc'),('Normal','#8080ff'),('Roughness','#aaaaaa')]}
 def show(data):
  dlg=QDialog(w);dlg.resize(880,650);dlg.setWindowTitle(Path(f).name+' • '+str(len(data[1]))+' треугольников')
  box=QVBoxLayout(dlg);view=Viewer(maps);fmt=view.format();fmt.setDepthBufferSize(24);view.setFormat(fmt);view.data=data;box.addWidget(view,1)
  box.addWidget(QLabel('Поворот мышью • масштаб колесом • просмотр базового цвета • экспорт с картами материала'))
  count=QSpinBox();count.setRange(1,32);count.setPrefix('Повторы • ');box.addWidget(count)
  count.valueChanged.connect(lambda i:(setattr(view,'tiles',float(i)),view.update()))
  def save():
   out=QFileDialog.getSaveFileName(dlg,'Сохранить копию','export.glb','GLB (*.glb)')[0]
   if not out:return
   if Path(out).resolve()==Path(f).resolve():raise ValueError('Укажи другое имя')
   b=export(data,maps,count.value());file=QSaveFile(out)
   if not file.open(QIODevice.WriteOnly) or file.write(b)!=len(b) or not file.commit():raise IOError(file.errorString())
   w.status.setText(out)
  w.btn('Сохранить модель GLB',save,box);dlg.exec()
 w.job(lambda:load(f),show)
