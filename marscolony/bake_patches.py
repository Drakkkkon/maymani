# Splits the baked planet mesh and the grid lines into 96 patches (6 faces x 4 x 4) so that
# the game can hide the patches that are on the far side of the planet (less GPU work on phones).
import numpy as np, sys
sys.argv=[sys.argv[0],'/tmp/_x']+sys.argv[1:]
d=sys.argv[2]
R=24.0;N=64;SUB=2;P=16
FACES=np.array([[[1,0,0],[0,0,-1],[0,1,0]],[[-1,0,0],[0,0,1],[0,1,0]],[[0,1,0],[1,0,0],[0,0,-1]],[[0,-1,0],[1,0,0],[0,0,1]],[[0,0,1],[1,0,0],[0,1,0]],[[0,0,-1],[-1,0,0],[0,1,0]]],float)
def cdir(f,fi,fj):
    n,u,v=FACES[f]; a=np.tan((np.asarray(fi,float)/N*2-1)*np.pi/4); b=np.tan((np.asarray(fj,float)/N*2-1)*np.pi/4)
    dd=n+u*a[...,None]+v*b[...,None]; return dd/np.linalg.norm(dd,axis=-1,keepdims=True)
def cellOf(dv):
    ax,ay,az=np.abs(dv[...,0]),np.abs(dv[...,1]),np.abs(dv[...,2])
    f=np.where((ax>=ay)&(ax>=az),np.where(dv[...,0]>0,0,1),np.where(ay>=az,np.where(dv[...,1]>0,2,3),np.where(dv[...,2]>0,4,5)))
    res=np.zeros(dv.shape[:-1],int)
    for k in range(6):
        mk=f==k
        if not mk.any(): continue
        n,u,v=FACES[k];dd=dv[mk];dn=dd@n
        a=np.arctan((dd@u)/dn)*4/np.pi;b=np.arctan((dd@v)/dn)*4/np.pi
        i=np.clip(np.floor((a+1)/2*N),0,N-1).astype(int);j=np.clip(np.floor((b+1)/2*N),0,N-1).astype(int)
        res[mk]=k*N*N+j*N+i
    return res
def center(pid):
    f,r=divmod(pid,16);pi,pj=divmod(r,4)
    return cdir(f,pi*P+P/2,pj*P+P/2)
def ang(c,pts):
    u=pts/np.linalg.norm(pts,axis=1,keepdims=True)
    return float(np.arccos(np.clip(u@c,-1,1).max()*0+np.clip((u@c).min(),-1,1)))
pos=np.fromfile(d+'/pos.bin',np.float32).reshape(-1,3);nor=np.fromfile(d+'/nor.bin',np.float32).reshape(-1,3)
col=np.fromfile(d+'/col.bin',np.float32).reshape(-1,4);T=np.fromfile(d+'/idx.bin',np.int32).reshape(-1,3)
cen=pos[T].mean(1);cell=cellOf(cen/np.linalg.norm(cen,axis=1,keepdims=True))
k=cell//(N*N);r=cell%(N*N);j=r//N;i=r%N;pid=k*16+(i//P)*4+(j//P)
pv=[];pn=[];pc=[];pi_=[];tab=[];vs=0;is_=0
for q in range(96):
    t=T[pid==q]
    if len(t)==0:
        tab.append([vs,0,is_,0,0,0,1,0]);continue
    used,inv=np.unique(t.ravel(),return_inverse=True)
    c=center(q);a=ang(c,pos[used])
    pv.append(pos[used]);pn.append(nor[used]);pc.append(col[used]);pi_.append(inv.astype(np.int32))
    tab.append([vs,len(used),is_,len(inv),c[0],c[1],c[2],a]);vs+=len(used);is_+=len(inv)
np.concatenate(pv).astype(np.float32).tofile(d+'/ppv.bin');np.concatenate(pn).astype(np.float32).tofile(d+'/ppn.bin')
np.concatenate(pc).astype(np.float32).tofile(d+'/ppc.bin');np.concatenate(pi_).astype(np.int32).tofile(d+'/ppi.bin')
np.array(tab,np.float32).tofile(d+'/ppt.bin');print('planet patches verts',vs,'idx',is_)
# ---- grid
gv=np.fromfile(d+'/gv.bin',np.float32).reshape(-1,3);L=N*SUB+1
segs=[[] for _ in range(96)]
for f in range(6):
    for tt in range(N+1):
        for kind in (0,1):
            b0=((f*(N+1)+tt)*2+kind)*L
            rows=[tt//P]
            if tt%P==0 and tt>0: rows.append(tt//P-1)
            rows=[min(x,3) for x in rows]
            for s in range(L-1):
                col_=min(s//(SUB*P),3)
                for rw in rows:
                    pi,pj=(rw,col_) if kind==0 else (col_,rw)
                    segs[f*16+pi*4+pj].append((b0+s,b0+s+1))
gvv=[];gii=[];gt=[];vs=0;is_=0
for q in range(96):
    s=np.array(segs[q],np.int32).ravel()
    used,inv=np.unique(s,return_inverse=True)
    c=center(q);a=ang(c,gv[used])
    gvv.append(gv[used]);gii.append(inv.astype(np.int32))
    gt.append([vs,len(used),is_,len(inv),c[0],c[1],c[2],a]);vs+=len(used);is_+=len(inv)
np.concatenate(gvv).astype(np.float32).tofile(d+'/gpv.bin');np.concatenate(gii).astype(np.int32).tofile(d+'/gpi.bin')
np.array(gt,np.float32).tofile(d+'/gpt.bin');print('grid patches verts',vs,'idx',is_)
print('max patch angle planet',max(r[7] for r in tab),'grid',max(r[7] for r in gt))
