from PyQt5.QtWidgets import *
from PyQt5.QtGui import *
from PyQt5.QtCore import *
import socket,time,secrets,ipaddress,os,json,subprocess
from pathlib import Path

class PeerDialog(QDialog):
 def __init__(self,parent):
  super().__init__(parent);self.setWindowTitle('iDevices • локальная сеть');self.resize(560,360)
  box=QVBoxLayout(self);box.addWidget(QLabel('Поиск активен, пока это окно открыто на обоих ПК.\nВ локальную сеть отправляется только случайный идентификатор.'))
  self.list=QListWidget();box.addWidget(self.list);self.peers={};self.uid=secrets.token_hex(5)
  self.sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);self.sock.setsockopt(socket.SOL_SOCKET,socket.SO_BROADCAST,1);self.sock.bind(('',48764));self.sock.setblocking(False)
  self.timer=QTimer(self);self.timer.timeout.connect(self.tick);self.timer.start(350);self.last=0
  self.finished.connect(lambda *_:(self.timer.stop(),self.sock.close()))
  self.msg=QLabel('Мой ID   '+self.uid);box.addWidget(self.msg)
 def tick(self):
  now=time.monotonic()
  if now-self.last>3:
   self.last=now
   try:self.sock.sendto(('iDevices/1 '+self.uid).encode(),('255.255.255.255',48764))
   except OSError as e:self.msg.setText(str(e))
  for _ in range(32):
   try:data,(addr,port)=self.sock.recvfrom(128)
   except OSError:break
   import re
   if port==48764 and ipaddress.ip_address(addr).is_private and re.fullmatch(b'iDevices/1 [a-f0-9]{10}',data) and data[11:].decode()!=self.uid:self.peers[addr]=(data[11:].decode(),now)
  self.list.clear();self.peers={k:v for k,v in self.peers.items() if now-v[1]<12}
  for addr,(uid,_) in self.peers.items():self.list.addItem(addr+'   •   '+uid+'   •   личность не проверена')

def automation(title,name,invoke):
 if os.name!='nt':raise RuntimeError('Требуется Windows')
 script="""$ErrorActionPreference='Stop'
 Add-Type -AssemblyName UIAutomationClient
 Add-Type -AssemblyName UIAutomationTypes
 $u=[System.Windows.Automation.AutomationElement]
 $scope=[System.Windows.Automation.TreeScope]
 $c=[System.Windows.Automation.PropertyCondition]::new($u::NameProperty,$env:FD_WINDOW)
 $wins=$u::RootElement.FindAll($scope::Children,$c)
 if($wins.Count -ne 1){throw 'Expected exactly one matching window'}
 $c=[System.Windows.Automation.PropertyCondition]::new($u::NameProperty,$env:FD_BUTTON)
 $all=$wins[0].FindAll($scope::Descendants,$c)
 $buttons=@($all | Where-Object {$_.Current.ControlType -eq [System.Windows.Automation.ControlType]::Button -and $_.Current.IsEnabled -and !$_.Current.IsOffscreen})
 if($buttons.Count -ne 1){throw 'Expected one visible enabled button'}
 if($env:FD_RUN -eq '1'){$buttons[0].GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()}
 'OK'
 """
 exe=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
 r=subprocess.run([str(exe),'-NoProfile','-NonInteractive','-Command',script],env=dict(os.environ,FD_WINDOW=title,FD_BUTTON=name,FD_RUN=str(int(invoke))),capture_output=True,timeout=20,creationflags=0x08000000)
 if r.returncode:raise RuntimeError(r.stderr.decode('utf8','replace')[:450])
 return 'Команда нажатия отправлена' if invoke else 'Кнопка найдена и доступна'

def test_window(parent):
 d=QDialog(parent);d.setWindowTitle('Windows UI Automation');box=QVBoxLayout(d);title=QLineEdit();button=QLineEdit()
 for t,e in [('Точный заголовок тестового окна',title),('Доступное имя кнопки',button)]:box.addWidget(QLabel(t));box.addWidget(e)
 def run(invoke):
  a,b=title.text().strip(),button.text().strip()
  if not a or not b:return
  if invoke and QMessageBox.question(d,'Подтверди действие',f'Нажать «{b}» в окне «{a}»?',QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:return
  d.accept();parent.job(lambda:automation(a,b,invoke),parent.status.setText)
 for t,v in [('Проверить наличие',False),('Нажать один раз…',True)]:
  btn=QPushButton(t);box.addWidget(btn);btn.clicked.connect(lambda _,i=v:run(i))
 d.resize(470,190);d.exec()

FRAG="""
#ifdef GL_ES
precision highp float;
#endif
varying vec2 uv;
uniform sampler2D baseTex,normalTex,roughTex;
uniform float yaw,pitch,aspect,zoom,shape,tiles;
void main(){
 vec2 p=uv*vec2(aspect,1.)/zoom;
 vec3 ro=vec3(0.,0.,3.4),rd=normalize(vec3(p,-2.65));
 float a=cos(yaw),b=sin(yaw),c=cos(pitch),d=sin(pitch);
 mat3 rot=mat3(a,0.,b,0.,1.,0.,-b,0.,a)*mat3(1.,0.,0.,0.,c,d,0.,-d,c);
 ro=rot*ro;rd=rot*rd;
 vec3 n,pos;vec2 st;
 if(shape<.5){
 float h=dot(ro,rd);float disc=h*h-dot(ro,ro)+1.;
 if(disc<0.)discard;
 pos=ro+rd*(-h-sqrt(disc));n=normalize(pos);
 st=vec2(atan(n.x,n.z)/6.2831853+.5,asin(n.y)/3.14159265+.5);
 }else{
 vec3 inv=1./(rd+vec3(.000001));vec3 l=(-vec3(.72)-ro)*inv;vec3 r=(vec3(.72)-ro)*inv;
 vec3 s=min(l,r),e=max(l,r);float t=max(max(s.x,s.y),s.z);
 if(t>min(min(e.x,e.y),e.z))discard;
 pos=ro+rd*t;n=-sign(rd)*step(vec3(t),s);
 st=(abs(n.x)>.5?pos.zy:abs(n.y)>.5?pos.xz:pos.xy)/1.44+.5;
 }
 st=fract(st*tiles);
 vec3 tangent=normalize(cross(abs(n.y)>.995?vec3(1.,0.,0.):vec3(0.,1.,0.),n));
 vec3 nm=texture2D(normalTex,st).rgb*2.-1.;
 n=normalize(n+nm.x*tangent+nm.y*cross(n,tangent));
 vec3 light=rot*normalize(vec3(-.6,.8,.65));
 float rough=texture2D(roughTex,st).r;
 float spec=pow(max(dot(normalize(light-rd),n),0.),mix(90.,5.,rough))*(1.-rough);
 gl_FragColor=vec4(texture2D(baseTex,st).rgb*(.27+.84*max(dot(n,light),0.))+vec3(spec*.6),1.);
}
"""
class Surface(QOpenGLWidget):
 def __init__(self,m):
  super().__init__();self.m=m;self.x=.4;self.y=.25;self.zoom=1.;self.shape=0.;self.tiles=1.;self.error='';self.setMinimumSize(500,390)
  fmt=QSurfaceFormat();fmt.setVersion(2,1);fmt.setProfile(QSurfaceFormat.NoProfile);self.setFormat(fmt)
 def initializeGL(self):
  try:
   import struct
   p=self.program=QOpenGLShaderProgram()
   for typ,code in [(QOpenGLShader.Vertex,'attribute vec2 vertex; varying vec2 uv; void main(){uv=vertex;gl_Position=vec4(vertex,0.,1.);}'),(QOpenGLShader.Fragment,FRAG)]:
    if not p.addShaderFromSourceCode(typ,code):raise RuntimeError(p.log())
   if not p.link():raise RuntimeError(p.log())
   self.buf=QOpenGLBuffer();self.buf.create();self.buf.bind();self.buf.allocate(struct.pack('6f',-1,-1,3,-1,-1,3),24)
   self.tex=[]
   for k in ['BaseColor','Normal','Roughness']:
    im=self.m[k].convert('RGBA');im.thumbnail((1536,1536));raw=im.tobytes()
    self.tex.append(QOpenGLTexture(QImage(raw,*im.size,QImage.Format_RGBA8888).mirrored()))
   profile=QOpenGLVersionProfile();profile.setVersion(2,1);self.gl=self.context().versionFunctions(profile);self.gl.initializeOpenGLFunctions()
  except Exception as e:self.error=str(e)
 def paintGL(self):
  if self.error:
   painter=QPainter(self);painter.setPen(Qt.white);painter.drawText(self.rect(),Qt.TextWordWrap,self.error);painter.end();return
  try:
   self.gl.glClearColor(.09,.11,.15,1.);self.gl.glClear(16384)
   p=self.program;p.bind();self.buf.bind();p.enableAttributeArray('vertex');p.setAttributeBuffer('vertex',5126,0,2)
   for i,n in enumerate(['baseTex','normalTex','roughTex']):self.tex[i].bind(i);p.setUniformValue(n,i)
   for k,v in dict(yaw=self.x,pitch=self.y,zoom=self.zoom,aspect=self.width()/max(1,self.height()),shape=self.shape,tiles=self.tiles).items():p.setUniformValue(k,float(v))
   self.gl.glDrawArrays(4,0,3);p.release()
  except Exception as e:self.error=str(e);self.update()
 def mousePressEvent(self,e):self.pt=e.pos()
 def mouseMoveEvent(self,e):
  if e.buttons() and hasattr(self,'pt'):
   delta=e.pos()-self.pt;self.pt=e.pos();self.x+=delta.x()*.012;self.y+=delta.y()*.012;self.update()
 def wheelEvent(self,e):self.zoom=max(.35,min(2.4,self.zoom+e.angleDelta().y()/1200));self.update()
def preview(parent):
 if not parent.maps:raise ValueError('Сначала открой текстуру')
 dlg=QDialog(parent);dlg.setWindowTitle('3D  •  Вращение мышью, масштаб колесом');dlg.resize(840,630);layout=QVBoxLayout(dlg);v=Surface(parent.maps);layout.addWidget(v)
 def change(i):v.shape=float(i);v.update()
 cb=QComboBox();cb.addItems(['Сфера','Куб']);cb.currentIndexChanged.connect(change);layout.addWidget(cb)
 spin=QSpinBox();spin.setPrefix('Повторы   ');spin.setRange(1,12);spin.valueChanged.connect(lambda i:(setattr(v,'tiles',float(i)),v.update()));layout.addWidget(spin)
 dlg.exec()
