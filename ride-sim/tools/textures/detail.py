"""Small surface detail for machines and clothing: rg normal, b height, a roughness. Six 512 px layers."""
from lib import *; import cv2
M=512
def pk(h,ro,d): n=normal(h,d); return np.dstack([n[...,:2] if n.ndim==3 else n,h,ro]).astype(np.float32)
def r_(a): return cv2.resize(a.astype(np.float32),(M,M),interpolation=cv2.INTER_AREA)
def layers():
    N_=1024; y,x=np.mgrid[0:N_,0:N_].astype(np.float32)/N_; L=[]
    g=fbm(N_,1,.6,40,500); L.append((g,.5+.25*(fbm(N_,2,1.8,2,60)-.5),3.0))                                             # moulded plastic / powder coat
    s=np.zeros((N_,N_),np.float32); r=rng(3)
    for i in range(900): p=r.random(2)*N_; a=r.uniform(-.5,.5)+(1.57 if r.random()<.2 else 0); l=r.uniform(20,240); cv2.line(s,(int(p[0]),int(p[1])),(int(p[0]+np.cos(a)*l),int(p[1]+np.sin(a)*l)),float(r.uniform(.1,.7)),1,cv2.LINE_AA)
    h=.75-.5*s+.15*(fbm(N_,4,1.2,8,400)-.5); L.append((h,np.clip(.45+.55*s+.35*(fbm(N_,5,1.9,1,40)-.5),0,1),1.5))      # fine scratches
    L.append((np.clip(.6*fbm(N_,6,1.0,20,500)+.4*fbm(N_,7,1.8,3,60),0,1),.5+.3*(fbm(N_,8,1.8,2,60)-.5),3.5))             # rubber
    d1,d2,_=cells(N_,2600,9,relax=1); h=ss(0,.028,d2-d1)*.8+.2*fbm(N_,10,1.2,20,400); L.append((h,.5+.2*(1-h),4.0))      # leather / seat vinyl
    u=(x*16)%1-.5; v=(y*16)%1-.5; q=np.abs(u)+np.abs(v); h=np.clip((.42-q)*6,0,1)*.7+.3*fbm(N_,11,.7,40,500); L.append((h,np.full((N_,N_),.55,np.float32),7.0))   # grip tape with raised diamonds
    w=np.sin(x*64*2*np.pi)*.5+.5; z=np.sin(y*64*2*np.pi)*.5+.5; k=((np.floor(x*64)+np.floor(y*64))%2); h=(w*k+z*(1-k))*.75+.25*fbm(N_,12,1.6,3,300); L.append((h,np.full((N_,N_),.6,np.float32),4.0))   # woven cloth
    return L
if __name__=='__main__':
    o=[]
    for h,ro,d in layers(): n=normal(h.astype(np.float32),d); n=np.asarray(n); o.append(np.dstack([r_(n[...,0]),r_(n[...,1]),r_(h),r_(np.asarray(ro))]))
    A=np.vstack([np.hstack(o[:3]),np.hstack(o[3:])]); from PIL import Image; Image.fromarray((np.clip(A,0,1)*255+.5).astype(np.uint8),'RGBA').save(f'{TEX}/detail.webp',lossless=True,exact=True); imp('detail.webp',3,2); print(A.shape)
