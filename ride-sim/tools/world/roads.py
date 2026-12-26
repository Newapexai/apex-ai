"""Stage 1: ground elevation, road network, longitudinal road profiles, final height map."""
import sys,pickle; sys.path.insert(0,__import__('os').path.dirname(__file__))
from common import *
import numpy as np, cv2, shapely, pyarrow.parquet as pq
from shapely import wkb, box, LineString
from scipy import sparse
from scipy.sparse.linalg import spsolve
from scipy.ndimage import gaussian_filter, map_coordinates
from collections import defaultdict

# ---------- bare earth ----------
def bare_earth():
    dsm=np.load(f'{DATA}/dem_all.npy')                      # 8 m, padded 4096 m each side
    chm=np.load(f'{DATA}/chm_all.npy').astype(np.float32)   # 1 m tree height
    n=dsm.shape[0]; p=512
    c8=cv2.resize(chm,(512,512),interpolation=cv2.INTER_AREA)
    canopy=np.zeros_like(dsm); canopy[p:p+512,p:p+512]=c8
    wc=cv2.resize(np.load(f'{DATA}/wc.npy')[0],(n,n),interpolation=cv2.INTER_NEAREST)
    outside=np.ones_like(dsm,bool); outside[p:p+512,p:p+512]=False
    canopy[outside&(wc==10)]=11.0
    d=dsm-0.72*gaussian_filter(canopy,2.2)
    built=gaussian_filter((wc==50).astype(np.float32),3)
    low=-cv2.dilate(-d.astype(np.float32),np.ones((5,5)))    # roofs up, streets down: lean to local minimum
    d=d*(1-0.7*built)+gaussian_filter(low,2)*(0.7*built)
    s=gaussian_filter(d,3.0); s2=gaussian_filter(d,6.0)
    k=np.clip(built+gaussian_filter((canopy>2).astype(np.float32),2),0,1)
    d=s*(1-k)+s2*k
    np.save(f'{DATA}/dtm8.npy',d.astype(np.float32))
    y,x=np.mgrid[0:SIZE,0:SIZE].astype(np.float32)
    return cv2.remap(d.astype(np.float32),p+(x)/8-0.5,p+(y)/8-0.5,cv2.INTER_CUBIC)

W={'trunk':11.5,'primary':14.0,'secondary':10.0,'tertiary':7.2,'residential':5.6,'living_street':4.6,'unclassified':4.8,
   'service':3.4,'unknown':3.6,'track':2.8,'path':1.1,'footway':1.7}
def load_roads():
    A=box(0,0,SIZE,SIZE); out=[]
    for r in pq.read_table(f'{DATA}/segment.parquet').to_pylist():
        b=r['bbox']
        if b['xmax']<28.72 or b['xmin']>28.78 or b['ymax']<47.013 or b['ymin']>47.054 or r['subtype']!='road': continue
        cls=r['class']; sub=r['subclass']
        if cls not in W: continue
        lv=[l['value'] for l in (r['level_rules'] or [])]; fl=set(v for f in (r['road_flags'] or []) for v in f['values'])
        if any(v<0 for v in lv) or 'is_tunnel' in fl or 'is_covered' in fl: continue
        bridge='is_bridge' in fl
        if bridge and cls in('footway','path'): continue
        xy=np.array(wkb.loads(r['geometry']).coords); x,y=to_local.transform(xy[:,0],xy[:,1])
        g=LineString(np.c_[x,y])
        if not g.intersects(A.buffer(60)): continue
        sf=(r['road_surface'] or [{}])[0].get('value'); link='is_link' in fl
        one=any(a.get('access_type')=='denied' and (a.get('when') or {}).get('heading')=='backward' and not (a.get('when') or {}).get('mode') for a in (r['access_restrictions'] or []))
        w=W[cls]; name=(r['names'] or {}).get('primary')
        if one and cls=='primary': w=7.6
        if one and cls in('trunk',): w=8.0
        if link: w=5.5
        if sub=='driveway': w=2.9
        if sub=='parking_aisle': w=5.6
        if sub=='alley': w=3.2
        if cls=='service' and sub is None: w=4.2 if name else 3.6
        h=hash01(name or r['id'])
        kind={'paved':'paved','asphalt':'paved','paving_stones':'paved','gravel':'gravel','unpaved':'gravel','dirt':'dirt'}.get(sf)
        if kind is None:
            if cls in('track','path'): kind='dirt'
            elif cls in('living_street','unknown'): kind='paved' if h<0.62 else 'gravel'
            elif cls=='footway': kind='paved'
            else: kind='paved'
        q={'trunk':.86,'primary':.74,'secondary':.66,'tertiary':.52,'residential':.30+.35*h,'living_street':.10+.45*h}.get(cls,.2+.35*h)
        out.append(dict(id=r['id'],cls=cls,sub=sub,name=name,w=w,kind=kind,q=q,one=one,link=link,bridge=False,culvert=bridge,xy=np.c_[x,y],paver=sf=='paving_stones'))
    return out

def resample(xy,step):
    d=np.r_[0,np.cumsum(np.hypot(*np.diff(xy,axis=0).T))]
    # keep every original vertex (they carry the junctions)
    s=[0.0]
    for a,b in zip(d[:-1],d[1:]):
        if b-a<1e-6: continue
        n=max(1,int(np.ceil((b-a)/step))); s+=list(a+(b-a)*np.arange(1,n+1)/n)
    s=np.array(s); return np.c_[np.interp(s,d,xy[:,0]),np.interp(s,d,xy[:,1])]

def sample(h,x,y):  # bilinear on local coordinates; row = SIZE-y
    return map_coordinates(h,[np.clip(SIZE-y,0,SIZE-1),np.clip(x,0,SIZE-1)],order=1)

def solve_profiles(roads,h):
    """One sparse least-squares fit over the whole network: follow the land, bend gently, agree at junctions."""
    key={}; nodes=[]; rows=[];
    def nid(p,private=None):
        k=(round(p[0],2),round(p[1],2),private)
        if k not in key: key[k]=len(nodes); nodes.append(p)
        return key[k]
    for r in roads:
        r['pts']=resample(r['xy'],4.0); n=len(r['pts'])
        r['nid']=np.array([nid(p, r['id'] if (r['bridge'] and 0<i<n-1) else None) for i,p in enumerate(r['pts'])])
    N=len(nodes); P=np.array(nodes); target=sample(h,P[:,0],P[:,1])
    I=[];J=[];V=[];b=[];e=0
    wt=np.full(N,1e9)
    LAM={'trunk':8e5,'primary':1.6e5,'secondary':9e4,'tertiary':2.4e4,'residential':2600,'living_street':900,'service':250,'unclassified':700,'unknown':300}
    for r in roads:
        k=r['nid']; lam=LAM.get(r['cls'],12)*(20 if r['bridge'] else 1)
        wd=.02 if r['bridge'] else 1.0
        wt[k[1:-1] if r['bridge'] else k]=np.minimum(wt[k[1:-1] if r['bridge'] else k],wd)
        for a,c,d in zip(k[:-2],k[1:-1],k[2:]):
            la=max(np.hypot(*(P[a]-P[c])),.5); lb=max(np.hypot(*(P[d]-P[c])),.5); s=np.sqrt(lam)
            I+=[e]*3;J+=[a,c,d];V+=[s/la,-s*(1/la+1/lb),s/lb];b.append(0.0);e+=1
    for i in range(N):
        s=np.sqrt(wt[i]) if wt[i]<1e8 else 1; I.append(e);J.append(i);V.append(s);b.append(s*target[i]);e+=1
    A=sparse.csr_matrix((V,(I,J)),shape=(e,N)); z=spsolve((A.T@A).tocsc(),A.T@np.array(b))
    for r in roads: r['z']=z[r['nid']]
    print('network nodes',N,'max cut/fill',np.abs(z-target).max(), 'p99',np.percentile(np.abs(z-target),99))

def carve(roads,h):
    """Pull the land onto the road profiles; the offset decays smoothly away from the carriageway."""
    fix=np.zeros((SIZE,SIZE),np.float32); wsum=np.zeros_like(fix)
    PR={'trunk':60,'primary':40,'secondary':30,'tertiary':20,'residential':9,'living_street':7,'unclassified':7,'service':3,'unknown':4}
    for r in sorted(roads,key=lambda r:PR.get(r['cls'],1)):
        if r['bridge']: continue
        hw=r['w']/2+(1.6 if r['cls'] in('trunk','primary','secondary','tertiary') else .8); pr=float(PR.get(r['cls'],1))
        p,z=r['pts'],r['z']
        s=np.r_[0,np.cumsum(np.hypot(*np.diff(p,axis=0).T))]; t=np.arange(0,s[-1]+.01,.5)
        x=np.interp(t,s,p[:,0]); y=np.interp(t,s,p[:,1]); zz=np.interp(t,s,z)
        R_=int(np.ceil(hw))+1; oy,ox=np.mgrid[-R_:R_+1,-R_:R_+1]
        cx=np.floor(x).astype(int); cy=np.floor(SIZE-y).astype(int)
        gx=(cx[:,None]+ox.ravel()[None]); gy=(cy[:,None]+oy.ravel()[None])
        d=np.hypot(gx-x[:,None],(SIZE-gy)-y[:,None]); w=np.clip(hw-d+.5,0,1)*pr*np.exp(-(d/1.2)**2*.5)
        ok=(w>1e-6)&(gx>=0)&(gx<SIZE)&(gy>=0)&(gy<SIZE)
        np.add.at(fix,(gy[ok],gx[ok]),(w*zz[:,None])[ok]); np.add.at(wsum,(gy[ok],gx[ok]),w[ok])
    M=wsum>1e-5; road=np.where(M,fix/np.maximum(wsum,1e-9),0).astype(np.float32)
    delta=np.where(M,road-h,0).astype(np.float32); D=cv2.GaussianBlur(delta,(0,0),6)/np.maximum(cv2.GaussianBlur(M.astype(np.float32),(0,0),6),.05)
    D[M]=delta[M]; k=np.float32([[.05,.2,.05],[.2,0,.2],[.05,.2,.05]])
    for i in range(260):
        D=cv2.filter2D(D,-1,k,borderType=cv2.BORDER_REPLICATE)*.988; D[M]=delta[M]
    out=h+D
    # light smoothing along the carriageway removes raster steps but keeps the profile
    sm=cv2.GaussianBlur(out,(0,0),1.2); f=cv2.GaussianBlur(M.astype(np.float32),(0,0),1.0); return out*(1-f)+sm*f, M

if __name__=='__main__':
    h=bare_earth(); print('bare earth',h.min(),h.max())
    # natural small relief that the 30 m source cannot hold
    rng=np.random.default_rng(7); rel=np.zeros((SIZE,SIZE),np.float32)
    for cell,amp in((64,.45),(24,.16),(9,.05)):
        g=rng.standard_normal((SIZE//cell+4,SIZE//cell+4)).astype(np.float32); rel+=amp*cv2.resize(g,(SIZE,SIZE),interpolation=cv2.INTER_CUBIC)
    chm=np.load(f'{DATA}/chm_all.npy').astype(np.float32); f=cv2.GaussianBlur((chm>3).astype(np.float32),(0,0),6)
    h=h+rel*(.45+.75*f)
    roads=load_roads(); print(len(roads),'road pieces; bridges:',[(r['cls'],r['name'],r['xy'].mean(0).round()) for r in roads if r['bridge']])
    solve_profiles(roads,h); h,M=carve(roads,h.astype(np.float32))
    np.save(f'{DATA}/height.npy',h.astype(np.float32)); pickle.dump(roads,open(f'{DATA}/roads.pkl','wb'))
    from collections import Counter; print(Counter((r['cls'],r['one']) for r in roads if r['cls'] in('trunk','primary','secondary','tertiary')))
    g=[abs(np.diff(r['z'])/np.maximum(np.hypot(*np.diff(r['pts'],axis=0).T),.5)).max() for r in roads if r['cls'] in('primary','trunk','tertiary','residential','living_street')]
    print('gradients p50/p95/max',np.percentile(g,[50,95,100]).round(3))
