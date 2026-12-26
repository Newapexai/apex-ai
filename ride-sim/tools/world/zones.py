"""Stage 2: road polygons, zones (city / village / open land), land cover, ditches."""
import sys,pickle; sys.path.insert(0,__import__('os').path.dirname(__file__))
from common import *
import numpy as np, cv2, shapely, pyarrow.parquet as pq
from shapely import wkb, box, LineString, Point, union_all, STRtree
from scipy.ndimage import gaussian_filter
from collections import Counter
AREA=box(-40,-40,SIZE+40,SIZE+40)
def local(r):
    return shapely.transform(wkb.loads(r['geometry']),lambda c:np.c_[to_local.transform(c[:,0],c[:,1])])
def near(r):
    b=r['bbox']; return not(b['xmax']<28.721 or b['xmin']>28.779 or b['ymax']<47.0135 or b['ymin']>47.0535)
def raster(geoms,val=1.0,res=1,dtype=np.float32,sub=4):
    n=int(SIZE/res); im=np.zeros((n,n),dtype); s=1<<sub
    for g in geoms:
        for p in getattr(g,'geoms',[g]):
            if p.geom_type!='Polygon' or p.is_empty: continue
            f=lambda c:(np.c_[np.asarray(c)[:,0]/res-.5,(SIZE-np.asarray(c)[:,1])/res-.5]*s).round().astype(np.int32)
            cv2.fillPoly(im,[f(p.exterior.coords)]+[f(i.coords) for i in p.interiors],val,lineType=cv2.LINE_AA if dtype==np.uint8 else 8,shift=sub)
    return im
def main():
    roads=pickle.load(open(f'{DATA}/roads.pkl','rb')); h=np.load(f'{DATA}/height.npy')
    # buildings
    B=[]
    for r in pq.read_table(f'{DATA}/building.parquet').to_pylist():
        if not near(r) or (r['level'] or 0)<0 or r['is_underground']: continue
        g=local(r)
        if g.geom_type!='Polygon' or g.area<9 or not g.centroid.within(box(3,3,SIZE-3,SIZE-3)): continue
        B.append(dict(id=r['id'],g=g,cls=r['class'],sub=r['subtype'],fl=r['num_floors'],h=r['height'],roof=r['roof_shape'],name=(r['names'] or {}).get('primary')))
    print('buildings',len(B))
    apt=np.zeros((512,512),np.float32); dens=np.zeros((512,512),np.float32)
    for b in B:
        c=b['g'].centroid; i,j=int((SIZE-c.y)/8),int(c.x/8); dens[i,j]+=b['g'].area
        if (b['fl'] or 0)>=4: apt[i,j]+=b['g'].area
    apt=gaussian_filter(apt,8)*64; dens=gaussian_filter(dens,7)*64
    city=np.clip((apt-450)/500,0,1); built=np.clip((dens-90)/260,0,1)
    city=cv2.resize(city.astype(np.float32),(SIZE,SIZE)); built=cv2.resize(built.astype(np.float32),(SIZE,SIZE))
    at=lambda m,x,y:m[int(np.clip(SIZE-y,0,SIZE-1)),int(np.clip(x,0,SIZE-1))]
    for r in roads:
        c=r['pts'][len(r['pts'])//2]; r['city']=float(at(city,*c)); r['built']=float(at(built,*c))
        r['kerb']=r['kind']=='paved' and (r['cls'] in('primary','secondary') or (r['cls']=='tertiary' and r['built']>.25) or (r['cls'] in('residential','living_street','service','unclassified') and r['city']>.5 and r['sub']!='driveway'))
        if r['kind']=='paved' and r['cls'] in('footway','path','track') : r['kind']='walk' if r['city']>.3 or r['built']>.5 else 'dirt'
        if r['cls']=='service' and r['kind']=='paved' and r['city']<.4 and hash01(r['id'],'s')<.6: r['kind']='gravel'
        if r['cls'] in('trunk','primary','secondary'): r['kind']='paved'
    # carriageway polygons
    deg=Counter(int(n) for r in roads for n in set((r['nid'][0],r['nid'][-1]))|set(r['nid']))
    J=[Point(*r['pts'][i]) for r in roads for i in (0,-1) if deg[int(r['nid'][i])]>=2]
    def poly(sel,fil):
        u=union_all([LineString(r['pts']).simplify(.05).buffer(r['w']/2,cap_style='round',quad_segs=6) for r in sel])
        if fil:
            c=u.buffer(fil,quad_segs=5).buffer(-fil,quad_segs=5); disc=union_all([p.buffer(fil*3.2,quad_segs=4) for p in J]); u=u.union(c.intersection(disc))
        return u.buffer(0)
    major=[r for r in roads if r['kind']=='paved' and r['cls'] not in('service',)]
    pav=poly([r for r in roads if r['kind']=='paved'],1.2).union(poly(major,4.0))
    park=[]
    for f in('land_use','infrastructure'):
        for r in pq.read_table(f'{DATA}/{f}.parquet').to_pylist():
            if near(r) and r['class']=='parking':
                g=local(r)
                if g.geom_type=='Polygon' and 60<g.area<9000: park.append(g.buffer(.5).buffer(-.5))
    bu=union_all([b['g'].buffer(.4) for b in B]); park=[p.difference(bu) for p in park]
    pav=pav.union(union_all(park)).intersection(AREA)
    unp=poly([r for r in roads if r['kind'] in('gravel','dirt')],1.5).intersection(AREA)
    walk=poly([r for r in roads if r['kind']=='walk'],.6)
    kerb=poly([r for r in roads if r['kerb']],4.0).union(union_all([p for p in park if at(city,p.centroid.x,p.centroid.y)>.4 and not p.is_empty])).intersection(AREA)
    # pavements beside kerbed streets
    side=[]
    for r in roads:
        if r['kerb'] and r['cls'] in('primary','secondary','tertiary') : side.append(LineString(r['pts']).buffer(r['w']/2+(2.3 if r['cls']=='primary' else 1.7),cap_style='flat'))
    walk=walk.union(union_all(side)).difference(pav.buffer(.02)).difference(bu).intersection(AREA)
    # driveways: every village house gets a short earth or gravel link to its street
    print('areas m2: paved',round(pav.area),'unpaved',round(unp.area),'walk',round(walk.area),'kerb line m',round(kerb.length))
    # land cover, 1 m: R forest floor, G bare soil, B yard/trampled, A road quality
    lu={'forest':[], 'farmland':[], 'vineyard':[], 'orchard':[],'residential':[],'cemetery':[],'industrial':[],'construction':[],'grass':[],'allotments':[]}
    for f in('land_use','land'):
        for r in pq.read_table(f'{DATA}/{f}.parquet').to_pylist():
            if not near(r): continue
            c='forest' if (r['subtype']=='forest' or r['class'] in('forest','wood')) else r['class']
            if c in('meadow','grassland'): c='grass'
            if c in lu:
                g=local(r)
                if g.geom_type in('Polygon','MultiPolygon'): lu[c].append(g)
    print({k:(len(v),round(sum(g.area for g in v)/1e4)) for k,v in lu.items()},'ha')
    chm=np.load(f'{DATA}/chm_all.npy').astype(np.float32)
    forest=np.clip(cv2.GaussianBlur((chm>2.5).astype(np.float32),(0,0),5)*1.6-.35,0,1)
    s2=np.load(f'{DATA}/s2_0.npy').astype(np.float32).transpose(1,2,0)/255
    i0=4096/5; yy,xx=np.mgrid[0:SIZE,0:SIZE].astype(np.float32); sat=cv2.remap(s2,(i0+xx/5-.5),(i0+yy/5-.5),cv2.INTER_CUBIC)
    lum=sat.mean(2); green=np.clip((sat[...,1]-sat[...,0])/(lum+.05)*3+.35,0,1)   # vigour of vegetation
    soil=np.clip((lum-.16)*3.0,0,1)*(1-green)
    farm=raster(lu['farmland']+lu['vineyard'])
    soil=np.clip(soil*.9+farm*.25*(1-green),0,1)*(1-forest)*(1-built)
    B1=raster([b['g'].buffer(2.2) for b in B]); yard=np.clip(cv2.GaussianBlur(B1,(0,0),2.5)*.8+built*.35,0,1)*(1-forest)
    q=np.zeros((SIZE,SIZE),np.float32); gr=np.zeros_like(q); wk=np.zeros_like(q); kb=np.zeros_like(q)
    order=sorted(roads,key=lambda r:r['w'])
    for r in order:
        l=(np.c_[r['pts'][:,0]-.5,SIZE-r['pts'][:,1]-.5]*16).round().astype(np.int32); t=int(r['w']+5)
        if r['kind']=='paved': cv2.polylines(q,[l],False,r['q'],t,8,4)
        if r['kind']=='gravel': cv2.polylines(gr,[l],False,1.0,t,8,4)
        if r['kind']=='dirt': cv2.polylines(gr,[l],False,0.0,t,8,4)
    for g in park:
        if not g.is_empty: cv2.polylines(q,[(np.c_[np.array(g.envelope.exterior.coords)[:,0],SIZE-np.array(g.envelope.exterior.coords)[:,1]]).astype(np.int32)],True,.35,2)
    wk=raster([walk.buffer(1.0)]); kb=raster([kerb.buffer(1.5)])
    b3=lambda m,s=1.2:cv2.GaussianBlur(m,(0,0),s)
    # ditches beside open-country roads
    rur=[LineString(r['pts']).buffer(r['w']/2,cap_style='flat') for r in roads if r['cls'] in('trunk','tertiary') and r['built']<.35]
    m=raster(rur); d=cv2.distanceTransform((m<.5).astype(np.uint8),cv2.DIST_L2,5); alln=raster([pav,unp]); d2=cv2.distanceTransform((alln<.5).astype(np.uint8),cv2.DIST_L2,5)
    h=h-.42*np.exp(-((d-3.6)/1.15)**2)*np.clip((d2-1.2)/1.5,0,1)
    np.savez_compressed(f'{DATA}/zones.npz',height=h.astype(np.float32),city=city,built=built,forest=forest,soil=soil,yard=yard,q=b3(q),gr=b3(gr),wk=b3(wk,.8),kb=b3(kb,.8),green=green,sat=(np.clip(sat,0,1)*255).astype(np.uint8))
    pickle.dump(dict(roads=roads,B=B,pav=pav,unp=unp,walk=walk,kerb=kerb,park=park,lu=lu),open(f'{DATA}/zones.pkl','wb'))
if __name__=='__main__': main()
