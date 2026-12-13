# Bakes planet data (same formulas as the web prototype) into binary files for Godot
import numpy as np, sys
R=24.0;N=64;M=256
out=sys.argv[1]
def hsh(x,y,z):
    h=np.sin(x*127.1+y*311.7+z*74.7)*43758.5453; return h-np.floor(h)
def vnoise(x,y,z):
    xi=np.floor(x);yi=np.floor(y);zi=np.floor(z);xf=x-xi;yf=y-yi;zf=z-zi
    u=xf*xf*(3-2*xf);v=yf*yf*(3-2*yf);w=zf*zf*(3-2*zf)
    L=lambda a,b,t:a+(b-a)*t
    return L(L(L(hsh(xi,yi,zi),hsh(xi+1,yi,zi),u),L(hsh(xi,yi+1,zi),hsh(xi+1,yi+1,zi),u),v),L(L(hsh(xi,yi,zi+1),hsh(xi+1,yi,zi+1),u),L(hsh(xi,yi+1,zi+1),hsh(xi+1,yi+1,zi+1),u),v),w)
def fbm(x,y,z): return vnoise(x,y,z)*.55+vnoise(x*2.1,y*2.1,z*2.1)*.3+vnoise(x*4.3,y*4.3,z*4.3)*.15
def sstep(a,b,x):
    t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def height(d):
    x,y,z=d[...,0],d[...,1],d[...,2]
    ang=np.arccos(np.clip(-z,-1,1)); m=sstep(.14,.4,ang)
    h=(fbm(x*2.2+5,y*2.2+5,z*2.2+5)-.5)*.3*(.3+.7*m)
    mm=sstep(.5,.62,fbm(x*1.3+40,y*1.3+40,z*1.3+40))
    r1=1-np.abs(vnoise(x*5.5+3,y*5.5+3,z*5.5+3)*2-1)
    h=h+np.where(mm>0,mm*m*np.power(r1,5)*1.1,0)
    cm=sstep(.44,.56,fbm(x*1.0+90,y*1.0+90,z*1.0+90))
    r2=1-np.abs(vnoise(x*2.6+70,y*2.6+70,z*2.6+70)*2-1)
    h=h-np.where(cm>0,cm*m*sstep(.955,.992,r2)*.5,0)
    return h*2
FACES=np.array([[[1,0,0],[0,0,-1],[0,1,0]],[[-1,0,0],[0,0,1],[0,1,0]],[[0,1,0],[1,0,0],[0,0,-1]],[[0,-1,0],[1,0,0],[0,0,1]],[[0,0,1],[1,0,0],[0,1,0]],[[0,0,-1],[-1,0,0],[0,1,0]]],float)
def cdir(f,fi,fj):
    n,u,v=FACES[f]; a=np.tan((np.asarray(fi,float)/N*2-1)*np.pi/4); b=np.tan((np.asarray(fj,float)/N*2-1)*np.pi/4)
    d=n+u*a[...,None]+v*b[...,None]; return d/np.linalg.norm(d,axis=-1,keepdims=True)
def cellOf(d):
    ax,ay,az=np.abs(d[...,0]),np.abs(d[...,1]),np.abs(d[...,2])
    f=np.where((ax>=ay)&(ax>=az),np.where(d[...,0]>0,0,1),np.where(ay>=az,np.where(d[...,1]>0,2,3),np.where(d[...,2]>0,4,5)))
    res=np.zeros(d.shape[:-1],int)
    for k in range(6):
        mk=f==k
        if not mk.any(): continue
        n,u,v=FACES[k];dd=d[mk];dn=dd@n
        a=np.arctan((dd@u)/dn)*4/np.pi;b=np.arctan((dd@v)/dn)*4/np.pi
        i=np.clip(np.floor((a+1)/2*N),0,N-1).astype(int);j=np.clip(np.floor((b+1)/2*N),0,N-1).astype(int)
        res[mk]=k*N*N+j*N+i
    return res
# ---- icosphere (frequency 64)
t=(1+5**.5)/2
V=np.array([[-1,t,0],[1,t,0],[-1,-t,0],[1,-t,0],[0,-1,t],[0,1,t],[0,-1,-t],[0,1,-t],[t,0,-1],[t,0,1],[-t,0,-1],[-t,0,1]],float)
V/=np.linalg.norm(V,axis=1,keepdims=True)
F=[[0,11,5],[0,5,1],[0,1,7],[0,7,10],[0,10,11],[1,5,9],[5,11,4],[11,10,2],[10,7,6],[7,1,8],[3,9,4],[3,4,2],[3,2,6],[3,6,8],[3,8,9],[4,9,5],[2,4,11],[6,2,10],[8,6,7],[9,8,1]]
n=64
pts=[];tris=[]
base=0
for fa,fb,fc in F:
    a,b,c=V[fa],V[fb],V[fc]; idx={}
    for i in range(n+1):
        for j in range(n+1-i):
            p=a+(b-a)*i/n+(c-a)*j/n; pts.append(p/np.linalg.norm(p)); idx[(i,j)]=base; base+=1
    for i in range(n):
        for j in range(n-i):
            tris.append((idx[(i,j)],idx[(i+1,j)],idx[(i,j+1)]))
            if i+j<n-1: tris.append((idx[(i+1,j)],idx[(i+1,j+1)],idx[(i,j+1)]))
pts=np.array(pts);tris=np.array(tris)
key=np.round(pts*1e5).astype(np.int64)
_,uidx,inv=np.unique(key,axis=0,return_index=True,return_inverse=True)
P=pts[uidx];T=inv[tris].reshape(-1,3);nu=len(P);print('verts',nu,'tris',len(T))
h=height(P)
f=fbm(P[:,0]*3.1,P[:,1]*3.1,P[:,2]*3.1);g=fbm(P[:,0]*7+9,P[:,1]*7+9,P[:,2]*7+9);dk=fbm(P[:,0]*1.6+20,P[:,1]*1.6+20,P[:,2]*1.6+20)
a1=np.ones(nu);a2=sstep(.45,.62,dk)*2.2;a3=sstep(-.2,-.8,h)*4+sstep(.64,.76,f)*.7;a4=sstep(.3,1.0,h)*4
s=a1+a2+a3+a4
col=np.stack([a1/s,a2/s,a3/s,.82+(g-.5)*.5],1).astype(np.float32)
pos=P*(R+h)[:,None]
# normals
a,b,c=pos[T[:,0]],pos[T[:,1]],pos[T[:,2]]
fn=np.cross(b-a,c-a)
# winding: make cross(b-a,c-a) point INWARD (Godot front face = clockwise)
cen=(a+b+c)/3; flip=(fn*cen).sum(1)>0
T[flip]=T[flip][:,[0,2,1]]
fn[flip]*=-1
acc=np.zeros((nu,3))
for k in range(3): np.add.at(acc,T[:,k],-fn)   # outward normals
nor=acc/np.linalg.norm(acc,axis=1,keepdims=True)
nor=np.where(((nor*pos).sum(1)<0)[:,None],-nor,nor)
pos.astype(np.float32).tofile(out+'/pos.bin');nor.astype(np.float32).tofile(out+'/nor.bin');col.tofile(out+'/col.bin');T.astype(np.int32).tofile(out+'/idx.bin')
# ---- height table (cube faces, M+1 samples per axis)
tab=np.zeros((6,M+1,M+1),np.float32)
ii=np.arange(M+1)*N/M
for fc in range(6):
    FI,FJ=np.meshgrid(ii,ii,indexing='ij')   # [i][j]
    d=cdir(fc,FI.ravel(),FJ.ravel()).reshape(M+1,M+1,3); tab[fc]=height(d)
tab.tofile(out+'/htab.bin')
# ---- per cell data
cells=np.arange(6*N*N); fc=cells//(N*N); r=cells%(N*N); ci=r%N; cj=r//N
cd=np.zeros((6*N*N,3));flat=np.zeros(6*N*N,np.uint8);ch=np.zeros(6*N*N,np.float32)
for k in range(6):
    mk=fc==k;i=ci[mk];j=cj[mk]
    cd[mk]=cdir(k,i+.5,j+.5);hs=[height(cdir(k,i+.5,j+.5))]
    for p in [(0,.5),(1,.5),(.5,0),(.5,1)]: hs.append(height(cdir(k,i+p[0],j+p[1])))
    hs=np.stack(hs);mn=hs.min(0);mx=hs.max(0);flat[mk]=((mx-mn)<.2)&(mn>-.6)&(mx<1.2);ch[mk]=hs[0]
cd.astype(np.float32).tofile(out+'/cdir.bin');flat.tofile(out+'/flat.bin');ch.tofile(out+'/ch.bin')
# neighbors: 4 orth then 4 diagonal; order [(1,0),(-1,0),(0,1),(0,-1)] then [(1,1),(1,-1),(-1,1),(-1,-1)]
offs=[(1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)]
nb=np.zeros((6*N*N,8),np.int32)
for q,(di,dj) in enumerate(offs):
    for k in range(6):
        mk=fc==k;nb[mk,q]=cellOf(cdir(k,ci[mk]+.5+di,cj[mk]+.5+dj))
nb.tofile(out+'/nb.bin')
# ---- grid lines (vertices, line index pairs)
SUB=2;verts=[];ids=[]
for fcc in range(6):
    for tt in range(N+1):
        for kind in (0,1):
            q=np.arange(N*SUB+1)/SUB;tv=np.full_like(q,tt)
            d=cdir(fcc,tv,q) if kind==0 else cdir(fcc,q,tv)
            pnt=d*(R+height(d)+.09)[:,None];b0=len(verts);verts.extend(pnt)
            for s_ in range(len(q)-1): ids+= [b0+s_,b0+s_+1]
np.array(verts,np.float32).tofile(out+'/gv.bin');np.array(ids,np.int32).tofile(out+'/gi.bin')
print('done',tab.shape,len(verts),len(ids)//2)
