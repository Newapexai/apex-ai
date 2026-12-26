"""Stage 3: 25 cm ground tiles (128 m each, 508 texels + 2 texel border).
R signed distance to the paved edge, G signed distance to the unpaved/walk surface edge (128 = edge, + inside, 2.5 cm steps)
B small-scale height (kerb steps, potholes, ruts): h = B/255*0.30-0.13 m
A distance to the nearest road centre line, 3.2 cm steps"""
import sys,pickle; sys.path.insert(0,__import__('os').path.dirname(__file__))
from common import *
import io, numpy as np, cv2, shapely
from PIL import Image
from shapely import box, LineString, STRtree
from multiprocessing import Pool
T=128; N=512; PX=T/508; M=40                 # margin texels for distances
G={}
def rast(g,x0,y1,n,ss=2):
    im=np.zeros((n*ss,n*ss),np.uint8); k=ss/PX
    for p in getattr(g,'geoms',[g]):
        if p.geom_type!='Polygon' or p.is_empty: continue
        f=lambda c:(np.c_[(np.asarray(c)[:,0]-x0)*k-.5,(y1-np.asarray(c)[:,1])*k-.5]*16).round().astype(np.int32)
        cv2.fillPoly(im,[f(p.exterior.coords)]+[f(i.coords) for i in p.interiors],1,8,4)
    return im
def sdf(g,x0,y1,n):
    m=rast(g,x0,y1,n)
    if not m.any(): return np.full((n,n),-9.,np.float32)
    if m.all(): return np.full((n,n),9.,np.float32)
    s=(cv2.distanceTransform(m,cv2.DIST_L2,5)-cv2.distanceTransform(1-m,cv2.DIST_L2,5))*(PX/2)
    return cv2.resize(s,(n,n),interpolation=cv2.INTER_AREA)
def noise(x,y,cell,seed):
    """value noise continuous across tiles"""
    u,v=x/cell,y/cell; i=np.floor(u).astype(np.int64); j=np.floor(v).astype(np.int64); a=u-i; b=v-j; a=a*a*(3-2*a); b=b*b*(3-2*b)
    def hs(i,j):
        k=(i*73856093 ^ j*19349663 ^ seed*83492791)&0xffffffff; k=(k^(k>>15))*2246822519&0xffffffff; k=(k^(k>>13))*3266489917&0xffffffff; return ((k^(k>>16))&0xffff)/65535.*2-1
    return ((hs(i,j)*(1-a)+hs(i+1,j)*a)*(1-b)+(hs(i,j+1)*(1-a)+hs(i+1,j+1)*a)*b).astype(np.float32)
def sm(a,b,x): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def tile(k):
    tx,tz=k; n=N+2*M; x0=tx*T-(2+M)*PX; y1=SIZE-(tz*T-(2+M)*PX); b=box(x0-2,y1-n*PX-2,x0+n*PX+2,y1+2)
    c=lambda name:shapely.intersection(G[name],b)
    dp=sdf(c('pav'),x0,y1,n); dk=sdf(c('kerb'),x0,y1,n); dw=sdf(c('walk'),x0,y1,n); du=sdf(c('unp'),x0,y1,n)
    X=x0+(np.arange(n)+.5)*PX; Y=y1-(np.arange(n)+.5)*PX; XX,YY=np.meshgrid(X,Y)
    g2=np.maximum(du,dw)
    cen=np.full((n,n),8.,np.float32); q=np.full((n,n),.5,np.float32); best=np.full((n,n),1e9,np.float32)
    hits=G['tree'].query(b.buffer(8)); rs=[G['roads'][i] for i in hits]
    for r in rs:
        l=np.c_[(r['pts'][:,0]-x0)/PX-.5,(y1-r['pts'][:,1])/PX-.5]; w=int((r['w']/2+4)/PX*2)
        m=np.ones((n,n),np.uint8); cv2.polylines(m,[(l*16).round().astype(np.int32)],False,0,1,8,4)
        if m.all(): continue
        d=cv2.distanceTransform(m,cv2.DIST_L2,5)*PX; e=d-r['w']/2; u=e<best; best[u]=e[u]; cen[u]=d[u]; q[u]=r['q']
    ruf=1-q; h=np.zeros((n,n),np.float32)
    # paved: settling, frost heave, patches
    pv=sm(0,.35,dp); h+=pv*ruf*(.010*noise(XX,YY,3.1,1)+.007*noise(XX,YY,1.15,2)+.012*noise(XX,YY,7.,3))
    un=sm(-.1,.5,du)*(1-pv); dirt=G['dirt'](XX,YY)
    h+=un*(.018*noise(XX,YY,1.3,4)+.022*noise(XX,YY,4.2,6))
    rut=np.exp(-((cen-.78)/.24)**2); wide=sm(.9,1.25,du+cen)          # tracks wide enough for two wheel lines
    h+=un*wide*(-(.030+.042*dirt)*rut*(.65+.35*noise(XX,YY,9.,8))+(.012+.03*dirt)*np.exp(-(cen/.38)**2))
    # broken edges: verge sits a little lower than the asphalt where there is no kerb
    h-=(1-pv)*(1-un)*sm(-1.4,-.05,dp)*sm(0,.3,-dp)*.045*(dk<-1)*(.6+.5*noise(XX,YY,2.0,11))
    # potholes
    for px,py,pr,pd,sd in G['holes'][k]:
        i0=int((px-x0)/PX);j0=int((y1-py)/PX);R=int(pr*2.2/PX)+2
        sl=(slice(max(j0-R,0),min(j0+R,n)),slice(max(i0-R,0),min(i0+R,n)))
        if sl[0].start>=sl[0].stop or sl[1].start>=sl[1].stop: continue
        dx=XX[sl]-px;dy=YY[sl]-py; an=np.arctan2(dy,dx); rr=pr*(1+.22*np.sin(2*an+sd)+.13*np.sin(3*an+2.1*sd)+.07*np.sin(5*an+4*sd))
        h[sl]-=pd*(1-sm(.62,1.03,np.hypot(dx,dy*1.15)/rr))
    # kerbs and raised pavements
    up=sm(.02,.24,-dk)*(1-sm(5.5,8.5,-dk)); minor=np.maximum(dp,du); ramp=sm(.0,2.2,-dk)*(1-sm(5.5,8.5,-dk))
    h+=.125*np.where((minor>-.25)&(dk<0),ramp,up)
    s=slice(M,M+N); out=np.empty((N,N,4),np.uint8)
    enc=lambda d:np.clip(np.round(128+d/.025),0,255).astype(np.uint8)
    out[...,0]=enc(dp[s,s]);out[...,1]=enc(g2[s,s]);out[...,2]=np.clip(np.round((h[s,s]+.13)/.30*127.5)*2,0,255);out[...,3]=np.clip(np.round(cen[s,s]/.032),0,255)
    empty=out[...,0].max()==0 and out[...,1].max()==0 and dk[s,s].max()<-8.4
    return k,(None if empty else pack(out))
def pack(a):
    b=io.BytesIO(); Image.fromarray(a,'RGBA').save(b,'WEBP',lossless=True,exact=True,quality=60,method=3); return b.getvalue()
def init():
    d=pickle.load(open(f'{DATA}/placed.pkl','rb')); G.update({k:d[k] for k in('pav','unp','walk','kerb','roads')})
    for k in('pav','unp','walk','kerb'): shapely.prepare(G[k])
    G['tree']=STRtree([LineString(r['pts']).buffer(r['w']/2+3,quad_segs=2) for r in d['roads']])
    z=np.load(f'{DATA}/zones2.npz')['gr']
    G['dirt']=lambda X,Y:1-cv2.remap(z,X.astype(np.float32)-.5,(SIZE-Y).astype(np.float32)-.5,cv2.INTER_LINEAR)
    H={(i,j):[] for i in range(32) for j in range(32)}; rng=np.random.default_rng(11); cnt=0; allh=[]
    for r in d['roads']:
        L=LineString(r['pts']).length; ruf=1-r['q']
        den={'paved':.10*max(ruf-.30,0)**1.6,'gravel':.075,'dirt':.05}.get(r['kind'],0)*(0 if r['cls'] in('trunk','path') else 1)
        s=np.r_[0,np.cumsum(np.hypot(*np.diff(r['pts'],axis=0).T))]; k=rng.poisson(L*den)
        while k>0:                                   # potholes come in clusters
            c=rng.uniform(0,L); m=min(k,1+rng.poisson(1.6)); k-=m
            for _ in range(m):
                t=np.clip(c+rng.normal(0,1.6),0,L); i=min(np.searchsorted(s,t),len(s)-1); a,b=r['pts'][max(i-1,0)],r['pts'][i]; e=(b-a)/max(np.hypot(*(b-a)),1e-6); f=(t-s[max(i-1,0)])/max(s[i]-s[max(i-1,0)],1e-6)
                lat=rng.choice([-1,1])*r['w']*rng.uniform(.08,.44); p=a+(b-a)*f+np.array([-e[1],e[0]])*lat
                pr=rng.uniform(.18,.52)*(1.2 if r['kind']!='paved' else 1); o=(p[0],p[1],pr,rng.uniform(.028,.062)*min(1,pr/.3),rng.uniform(0,6.28)); allh.append(o+(0 if r['kind']=='paved' else 1,)); cnt+=1
                for ii in range(int((p[0]-3)//T),int((p[0]+3)//T)+1):
                    for jj in range(int((SIZE-p[1]-3)//T),int((SIZE-p[1]+3)//T)+1):
                        if (ii,jj) in H: H[ii,jj].append(o)
    G['holes']=H; G['nh']=cnt; G['allh']=np.array(allh,np.float32)
TODO=[(x,z) for x in range(32) for z in range(32)]
if __name__=='__main__':
    import struct,time; t=time.time(); cv2.setNumThreads(1); init(); print('potholes',G['nh'],round(time.time()-t))
    np.save(f'{DATA}/holes.npy',G['allh'])
    with Pool(4) as p: res=dict(p.imap_unordered(tile,TODO,chunksize=8))
    # container: 1024 (offset,length) pairs, then lossless WebP blobs
    off=1024*8; idx=b''; blob=b''
    for z in range(32):
        for x in range(32):
            b=res[x,z] or b''; idx+=struct.pack('<II',off if b else 0,len(b)); blob+=b; off+=len(b)
    os.makedirs(f'{GAME}/world',exist_ok=True); open(f'{GAME}/world/ground.bin','wb').write(idx+blob)
    print('tiles',sum(v is not None for v in res.values()),'MB',round(off/1e6,1),'s',round(time.time()-t))
