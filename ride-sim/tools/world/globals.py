"""Stage 5: height map, cover maps, horizon, trees, props, wires, road graph -> game/world"""
import sys,pickle,struct,json; sys.path.insert(0,__import__('os').path.dirname(__file__))
from common import *; import numpy as np, cv2, zstandard, shapely, pyarrow.parquet as pq
from shapely import wkb
Z=lambda b:zstandard.ZstdCompressor(level=15).compress(b); OUT=f'{GAME}/world'
def main():
    d=pickle.load(open(f'{DATA}/placed.pkl','rb')); z=dict(np.load(f'{DATA}/zones.npz')); z2=dict(np.load(f'{DATA}/zones2.npz')); h=z['height']; H0,H1=float(np.floor(h.min()-1)),float(np.ceil(h.max()+1))
    q=np.round((h-H0)/(H1-H0)*65535).astype('<u2'); q_=q.copy(); q_[1:]=q[1:]-q[:-1]
    open(f'{OUT}/height.bin','wb').write(Z(q.tobytes()))
    b32=h.reshape(128,32,128,32); open(f'{OUT}/minmax.bin','wb').write(np.dstack([b32.min((1,3)),b32.max((1,3))]).astype('<f4').tobytes())
    u8=lambda m:np.clip(np.round(m*255),0,255).astype(np.uint8); hf=lambda m:cv2.resize(m,(2048,2048),interpolation=cv2.INTER_AREA)
    save=lambda n,ch:cv2.imwrite(f'{OUT}/{n}.png',np.dstack([u8(ch[2]),u8(ch[1]),u8(ch[0])]+([u8(ch[3])] if len(ch)>3 else [])))
    save('cover',[hf(z['forest']),hf(z['soil']),hf(z['yard']),hf(z['green'])]); save('info',[hf(z['q']),hf(z2['gr']),hf(z2['wk']),hf(z['city'])])
    from zones import raster
    fine=lambda g:cv2.resize(raster([g],1.0,.5,np.uint8)*1.0,(SIZE,SIZE),interpolation=cv2.INTER_AREA)
    cov=[fine(d[k]) for k in('pav','unp','walk')]; save('roads',cov)
    # satellite colour with the road/roof brightness removed, used only as a large-scale tint
    s=z['sat'].astype(np.float32)/255; hard=np.clip(cov[0]+cov[1]+cov[2]+z['yard']*1.2,0,1)[...,None]; w=1-hard; b=lambda m,k:cv2.GaussianBlur(m,(0,0),k)
    t=b(s*w,6)/np.maximum(b(np.repeat(w,3,2).astype(np.float32),6),.02); t=cv2.resize(t,(1024,1024),interpolation=cv2.INTER_AREA); cv2.imwrite(f'{OUT}/tint.png',u8(np.clip(t*1.5,0,1))[...,::-1])
    # horizon: 12.3 km square, 8 m land and satellite image
    dt=np.load(f'{DATA}/dtm8.npy'); core=cv2.resize(h,(512,512),interpolation=cv2.INTER_AREA); m=np.zeros_like(dt); m[512:1024,512:1024]=1; m=cv2.GaussianBlur(cv2.erode(m,np.ones((9,9))),(0,0),3); dd=dt.copy(); dd[512:1024,512:1024]=core; dt=dt*(1-m)+dd*m
    fd=cv2.resize(dt.astype(np.float32),(768,768),interpolation=cv2.INTER_AREA); open(f'{OUT}/horizon.bin','wb').write(Z(fd.astype('<f4').tobytes()))
    cv2.imwrite(f'{OUT}/horizon.jpg',cv2.resize(np.clip(np.load(f'{DATA}/s2_0.npy').transpose(1,2,0)[...,::-1].astype(np.float32)*1.5,0,255).astype(np.uint8),(2048,2048),interpolation=cv2.INTER_AREA),[cv2.IMWRITE_JPEG_QUALITY,90])
    from scipy.ndimage import map_coordinates
    hb=[]
    t_=pq.read_table(f'{DATA}/building.parquet',columns=['geometry','num_floors','height']).to_pylist()
    for r in t_:
        g=wkb.loads(r['geometry']); 
        if g.geom_type!='Polygon': continue
        c=g.centroid; x,y=to_local.transform(c.x,c.y); x-=SIZE/2; y=SIZE/2-y
        if max(abs(x),abs(y))<SIZE/2 or max(abs(x),abs(y))>6100: continue
        fl=r['num_floors'] or ((r['height'] or 0)/3); near_=max(abs(x),abs(y))<SIZE/2+900
        if fl<4 and not near_: continue
        p=shapely.transform(g,lambda q_:np.c_[to_local.transform(q_[:,0],q_[:,1])]); 
        if p.area<(60 if fl<4 else 120): continue
        e=np.asarray(p.minimum_rotated_rectangle.exterior.coords)[:4]; a=e[1]-e[0]; b_=e[2]-e[1]; hh=fl*2.85+1 if fl else 4.5
        yy=map_coordinates(dt,[[ (y+6144)/8-.5],[(x+6144)/8-.5]],order=1)[0]; hb.append((x,yy-1,y,np.hypot(*a),hh+1,np.hypot(*b_),np.arctan2(a[1],a[0]),(hash01(x)*.999)))
    open(f'{OUT}/far_buildings.bin','wb').write(Z(np.asarray(hb,'<f4').tobytes())); print('horizon buildings',len(hb))
    def Hs(x,y): return map_coordinates(h,[np.clip(SIZE-np.asarray(y),0,SIZE-1),np.clip(x,0,SIZE-1)],order=1)
    T=d['trees']; rng=np.random.default_rng(3); cx=(T[:,0]//64).astype(int); cz=((SIZE-T[:,1])//64).astype(int); o=np.lexsort((cx,cz)); T=T[o]; key=(cz*64+cx)[o]
    A=np.c_[T[:,0]-SIZE/2,Hs(T[:,0],T[:,1]),SIZE/2-T[:,1],T[:,3],rng.random(len(T))*6.283,T[:,2]].astype('<f4'); start=np.searchsorted(key,np.arange(64*64+1)).astype('<i4')
    open(f'{OUT}/trees.bin','wb').write(struct.pack('<i',len(A))+start.tobytes()+A.tobytes())
    P=np.array([(k,x-SIZE/2,0,SIZE/2-y,-a,v) for k,x,y,a,v in d['props']],np.float64); 
    from chunks import Ground; g=Ground()
    P[:,2]=[g.full(p[1],p[3]) for p in P]; open(f'{OUT}/props.bin','wb').write(struct.pack('<i',len(P))+P.astype('<f4').tobytes())
    W=[]; 
    for w_ in d['wires']:
        x1,y1,x2,y2=w_[:4]; drop=len(w_)>4; W.append((x1-SIZE/2,Hs([x1],[y1])[0]+7.6,SIZE/2-y1,x2-SIZE/2,Hs([x2],[y2])[0]+(3.4 if drop else 7.6),SIZE/2-y2,1. if drop else 4.))
    open(f'{OUT}/wires.bin','wb').write(struct.pack('<i',len(W))+np.asarray(W,'<f4').tobytes())
    names=sorted(set(r['name'] for r in d['roads'] if r['name'])); CL=['trunk','primary','secondary','tertiary','residential','living_street','unclassified','service','unknown','track','path','footway']; KI=['paved','gravel','dirt','walk']; blob=b''; n=0
    for r in d['roads']:
        p=shapely.LineString(np.c_[r['pts'],r['z']]).simplify(.25); c=np.asarray(p.coords); blob+=struct.pack('<4i2f',len(c),names.index(r['name']) if r['name'] else -1,CL.index(r['cls']),KI.index(r['kind']),r['w'],r['city'])+np.c_[c[:,0]-SIZE/2,SIZE/2-c[:,1]].astype('<f4').tobytes(); n+=1
    open(f'{OUT}/roads.bin','wb').write(struct.pack('<i',n)+blob)
    json.dump(dict(size=SIZE,h0=H0,h1=H1,lat=LAT0,lon=LON0,street_names=names,sign_names=d['names'],classes=CL,kinds=KI,far_buildings=len(hb),credits='Map data © OpenStreetMap contributors, Overture Maps Foundation (ODbL). Elevation: Copernicus DEM GLO-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA. Canopy height: Meta and World Resources Institute (CC BY 4.0). Land cover: ESA WorldCover 2021 (CC BY 4.0). Contains modified Copernicus Sentinel data 2025.'),open(f'{OUT}/world.json','w'),ensure_ascii=False)
    print('height',H0,H1,'trees',len(A),'props',len(P),'names',len(names))
main()
