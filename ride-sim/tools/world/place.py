"""Stage 2b: fences with gates and driveways, trees, poles, lamps, signs, bus stops. Runs before tiles.py (driveways change the ground)."""
import sys,pickle; sys.path.insert(0,__import__('os').path.dirname(__file__))
from common import *
from zones import near,local
import numpy as np, cv2, shapely, pyarrow.parquet as pq
from shapely import LineString, Point, box, union_all, STRtree, Polygon
from collections import Counter,defaultdict
rng=np.random.default_rng(5)
SP=dict(oak=0,linden=1,acacia=2,walnut=3,poplar=4,fruit=5,spruce=6,birch=7,bush=8,vine=9)
PROP=dict(pole=0,pole_lamp=1,lamp_city=2,lamp_double=3,sign_give=4,sign_main=5,sign_cross=6,sign_30=7,sign_50=8,sign_90=9,sign_town=10,sign_stop=11,bus_stop=12,bench=13,bin=14,container=15,well=16,cross=17,tower=18,signal=19,km_post=20,sign_curve=21,guard=22,sign_bus=23,delineator=24,street_name=25)
def ang(d): return np.arctan2(d[1],d[0])
def pieces(l,step=4.0):
    c=np.asarray(l.coords)
    for a,b in zip(c[:-1],c[1:]):
        L=np.hypot(*(b-a)); n=max(1,int(np.ceil(L/step)))
        for i in range(n): yield a+(b-a)*i/n,a+(b-a)*(i+1)/n
class Cells:
    """A huge polygon cut into 64 m cells, so local queries touch only local geometry."""
    def __init__(s,g,c=64):
        n=SIZE//c+2; b=[box(i*c-c,j*c-c,i*c,j*c) for i in range(n) for j in range(n)]
        parts=list(getattr(g,'geoms',[g])); t=STRtree(parts); q=t.query(b,'intersects'); by=defaultdict(list)
        for i,j in q.T: by[int(i)].append(parts[int(j)])
        s.g=[]
        for i,l in by.items():
            for p in l:
                x=shapely.intersection(p,b[i])
                if not x.is_empty: s.g.append(x)
        s.t=STRtree(s.g)
    def cut(s,l):
        for i in s.t.query(l,'intersects'): l=l.difference(s.g[i])
        return l
    def dist(s,p,far=9.):
        i=s.t.query(p.buffer(far)); return min([s.g[k].distance(p) for k in i],default=far)
def main():
    d=pickle.load(open(f'{DATA}/zones.pkl','rb')); z=dict(np.load(f'{DATA}/zones.npz')); H=z['height']; roads=d['roads']; B=d['B']
    at=lambda m,x,y:float(m[int(np.clip(SIZE-y,0,SIZE-1)),int(np.clip(x,0,SIZE-1))])
    pav,unp,walk=d['pav'],d['unp'],d['walk']; pc,uc=Cells(pav),Cells(unp); hd=lambda p:min(pc.dist(p),uc.dist(p)); bt=STRtree([b['g'] for b in B]); bu=union_all([b['g'].buffer(.12) for b in B]); bc=Cells(bu); print('cells',flush=True)
    RL=[LineString(r['pts']) for r in roads if r['cls'] not in('path','footway')]; RR=[r for r in roads if r['cls'] not in('path','footway')]; rt=STRtree(RL)
    # ---------------- fences
    F=[]
    for r in pq.read_table(f'{DATA}/infrastructure.parquet').to_pylist():
        if near(r) and r['subtype']=='barrier' and r['class'] in('fence','wall','retaining_wall'):
            g=local(r); g=g.boundary if g.geom_type=='Polygon' else g
            g=bc.cut(uc.cut(pc.cut(g.simplify(.12))))
            for l in getattr(g,'geoms',[g]):
                if l.geom_type=='LineString' and l.length>.8 and l.centroid.within(box(2,2,SIZE-2,SIZE-2)): F.append((l,r['class'],r['id']))
    P=[];
    for i,(l,c,fid) in enumerate(F):
        for a,b in pieces(l):
            m=(a+b)/2; k=rt.nearest(Point(m)); r=RR[k]; ds=RL[k].distance(Point(m))-r['w']/2
            s=RL[k].project(Point(m)); q=np.array(RL[k].interpolate(min(s+1,RL[k].length)).coords[0])-np.array(RL[k].interpolate(max(s-1,0)).coords[0])
            u=(b-a)/max(np.hypot(*(b-a)),1e-6); v=q/max(np.hypot(*q),1e-6)
            P.append([a,b,abs(u@v)>.82 and ds<9.5,k,c,fid,ds])
    fi=[i for i,p in enumerate(P) if p[2]]; ft=STRtree([LineString(P[i][:2]) for i in fi])
    print('fence pieces',len(P),'street-facing',len(fi))
    # ---------------- gates, one per house on its street side
    gates=[]; taken=defaultdict(list); drives=[];dw=[]
    hs=sorted([b for b in B if b['g'].area>48 and (b['fl'] or 1)<4],key=lambda b:-b['g'].area)
    for b in hs:
        c=b['g'].centroid; near_=ft.query(c.buffer(32)); 
        if not len(near_): continue
        ds=[c.distance(ft.geometries[j]) for j in near_]; j=near_[int(np.argmin(ds))]; a,e,_,k,cl,fid,_2=P[fi[j]]
        side=(hash01(b['id'],'gs')-.5)*7; u=(e-a)/max(np.hypot(*(e-a)),1e-6); m=(a+e)/2+u*side
        ln=[ft.geometries[q] for q in near_ if ft.geometries[q].distance(Point(m))<.5]
        if not ln: m=(a+e)/2
        key=(int(m[0]//10),int(m[1]//10))
        if any(np.hypot(*(m-o))<8.5 for i in(-1,0,1) for jj in(-1,0,1) for o in taken[key[0]+i,key[1]+jj]): continue
        rp=RL[k].interpolate(RL[k].project(Point(m))); rd=np.array(rp.coords[0])-m; L=np.hypot(*rd)
        if L<1: continue
        o=rd/L; w=3.4; st=int(hash01(fid,cl)*1e6)
        if LineString([m-o*.5,m-o*3.0]).intersects(b['g']): w=1.3
        taken[key].append(m); gates.append((m,ang(u),w,st,b['id']))
        if w>2:
            p0=m-o*4.0; t=LineString([p0,np.array(rp.coords[0])]).buffer(1.45,cap_style='flat',join_style='mitre'); (drives if hash01(b['id'],'d')<.62 else dw).append(t)
    print('gates',len(gates),'driveways',len(drives),len(dw))
    gt=STRtree([Point(g[0]).buffer(g[2]/2,quad_segs=4) for g in gates])
    out=[]
    for a,b,front,k,c,fid,ds in P:
        l=LineString([a,b]); q=gt.query(l,'intersects')
        if len(q): l=l.difference(union_all([gt.geometries[i] for i in q]))
        for s in getattr(l,'geoms',[l]):
            if s.is_empty or s.length<.25: continue
            cc=np.asarray(s.coords); out.append((cc[0],cc[-1],front,c,int(hash01(fid,c)*1e6),k))
    d['fences']=out; d['gates']=gates
    wk=walk; D1=union_all([bc.cut(pc.cut(g)) for g in drives]); D2=union_all([bc.cut(pc.cut(g)) for g in dw]); poly=lambda g:union_all([p for p in shapely.get_parts(g) if p.geom_type=='Polygon']); print('drives cut',flush=True)
    unp2=poly(unp.union(D1)); walk2=poly(walk.union(D2)); d['unp']=unp2; d['walk']=walk2
    gr=z['gr'].copy(); wm=z['wk'].copy()
    from zones import raster
    gm=raster([union_all(drives).buffer(.8)]); wm=np.maximum(wm,cv2.GaussianBlur(raster([union_all(dw).buffer(.8)]),(0,0),.8)); gr=np.maximum(gr,cv2.GaussianBlur(gm,(0,0),.8))
    # ---------------- trees
    sd=cv2.distanceTransform((raster([unp2,pav,walk2])<.5).astype(np.uint8),cv2.DIST_L2,5); bd=cv2.distanceTransform((raster([bu])<.5).astype(np.uint8),cv2.DIST_L2,5)
    fl=np.zeros((SIZE,SIZE),np.uint8)
    for a,b,*_ in out: cv2.line(fl,(int(a[0]),int(SIZE-a[1])),(int(b[0]),int(SIZE-b[1])),1,1)
    fd=cv2.distanceTransform(1-fl,cv2.DIST_L2,3)
    chm=np.load(f'{DATA}/chm_all.npy').astype(np.float32); s=cv2.GaussianBlur(chm,(0,0),.9); T=[]; occ=np.zeros((SIZE,SIZE),np.uint8)
    def put(x,y,sp,h,clear,r):
        i,j=int(SIZE-y),int(x)
        if not(3<i<SIZE-3 and 3<j<SIZE-3) or occ[i,j] or sd[i,j]<clear or bd[i,j]<clear+.6 or fd[i,j]<.9: return False
        cv2.circle(occ,(j,i),r,1,-1); T.append((x,y,sp,h)); return True
    for r in pq.read_table(f'{DATA}/land.parquet').to_pylist():
        if near(r) and r['class'] in('tree','tree_row'):
            g=local(r)
            for p in ([g] if g.geom_type=='Point' else [g.interpolate(t) for t in np.arange(0,g.length,6)] if g.geom_type=='LineString' else []):
                x,y=p.x,p.y
                if not(5<x<SIZE-5 and 5<y<SIZE-5): continue
                u=rng.random(); ci=at(z['city'],x,y); h=max(chm[int(SIZE-y)-2:int(SIZE-y)+3,int(x)-2:int(x)+3].max(),5+5*rng.random())
                put(x,y,(SP['linden'] if u<.4 else SP['acacia'] if u<.55 else SP['poplar'] if u<.68 else SP['spruce'] if u<.8 else SP['birch'] if u<.9 else SP['walnut']) if ci>.3 else (SP['walnut'] if u<.5 else SP['fruit']),h,.5,2)
    nm=len(T)
    F_=z['forest']>.45; pk=np.argwhere((s==cv2.dilate(s,np.ones((3,3))))&(s>2.5)); order=np.argsort(-s[pk[:,0],pk[:,1]]+rng.random(len(pk))*6); 
    for i,j in pk[order]:
        x,y=j+rng.random(),SIZE-i-rng.random(); h=s[i,j]; u=rng.random()
        if F_[i,j]:
            patch=np.sin(x/140)+np.sin(y/170+1.3)+np.sin((x+y)/90)
            sp=(SP['oak'] if u<.62 else SP['linden'] if u<.9 else SP['acacia']) if patch>-.6 else (SP['acacia'] if u<.7 else SP['oak'])
            put(x,y,sp,max(h*(.93+.22*rng.random()),5),.75,int(2+(h>12)))
        elif h>6: put(x,y,SP['walnut'] if u<.4 else SP['acacia'] if u<.6 else SP['linden'] if u<.8 else SP['poplar'],h*1.05,.6,3)
        else: put(x,y,SP['fruit'] if u<.75 else SP['walnut'],max(h,3),.5,2)
    nf=len(T)
    # gardens: fruit trees behind the houses; walnuts on wide village verges
    for _ in range(60000):
        x,y=rng.random(2)*SIZE; b_=at(z['built'],x,y)
        if b_<.25 or at(z['city'],x,y)>.35 or at(z['green'],x,y)<.30+.5*rng.random(): continue
        put(x,y,SP['fruit'] if rng.random()<.86 else SP['walnut'],2.6+2.6*rng.random(),.9,4)
    for r,l in zip(RR,RL):
        if r['cls'] in('tertiary','residential','living_street') and r['built']>.3 and r['city']<.4:
            for t in np.arange(rng.random()*20,l.length,17):
                if rng.random()<.42:
                    p=np.array(l.interpolate(t).coords[0]); q=np.array(l.interpolate(min(t+.5,l.length)).coords[0])-p; n=np.array([-q[1],q[0]])/max(np.hypot(*q),1e-6)*rng.choice([-1,1]); p=p+n*(r['w']/2+1.7+rng.random())
                    put(*p,SP['walnut'] if rng.random()<.55 else SP['fruit'] if rng.random()<.6 else SP['linden'],5+4*rng.random(),.75,5)
        if r['cls'] in('primary','secondary') and r['city']>.2:
            for t in np.arange(rng.random()*8,l.length,8.5):
                for sg in(-1,1):
                    p=np.array(l.interpolate(t).coords[0]); q=np.array(l.interpolate(min(t+.5,l.length)).coords[0])-p; n=np.array([-q[1],q[0]])/max(np.hypot(*q),1e-6)*sg; p=p+n*(r['w']/2+4.1)
                    if rng.random()<.8: put(*p,SP['linden'],7+4*rng.random(),.55,3)
    ng=len(T)
    # shrubs on the forest edge and along open tracks
    fe=cv2.GaussianBlur(z['forest'],(0,0),3)
    for _ in range(90000):
        x,y=rng.random(2)*SIZE; e=at(fe,x,y); i,j=int(SIZE-y),int(x); nr=sd[i,j]
        pr=.75*np.exp(-((e-.42)/.2)**2)+(.45 if e>.7 and nr<9 else .10 if e>.7 else 0)+(.10 if e<.1 and nr<7 and at(z['built'],x,y)<.1 else 0)
        if rng.random()<pr: put(x,y,SP['bush'],1.0+1.9*rng.random()**1.5,.55,1)
    T=np.array(T,np.float32); print('trees',flush=True); print('trees: mapped',nm,'canopy',nf-nm,'gardens/streets',ng-nf,'shrubs',len(T)-ng, Counter(T[:,2].astype(int)))
    # ---------------- street furniture
    R_=[]; add=lambda k,x,y,a,v=0:R_.append((PROP[k],x,y,a,v)) if 4<x<SIZE-4 and 4<y<SIZE-4 else None
    def side(l,w,t,sg,off):
        p=np.array(l.interpolate(t).coords[0]); q=np.array(l.interpolate(min(t+1,l.length)).coords[0])-np.array(l.interpolate(max(t-1,0)).coords[0]); a=ang(q); n=np.array([-np.sin(a),np.cos(a)])*sg
        return p+n*(w/2+off),a+(np.pi if sg>0 else 0)      # facing the road: local -y toward carriageway
    lamps=[]
    for r in pq.read_table(f'{DATA}/infrastructure.parquet').to_pylist():
        if not near(r): continue
        c=r['class']; g=local(r).centroid; x,y=g.x,g.y; k=rt.nearest(g); l=RL[k]; o=np.array(l.interpolate(l.project(g)).coords[0])-[x,y]; a=ang(o)-np.pi/2
        if c=='street_lamp': 
            if l.distance(g)-RR[k]['w']/2<.35: x,y=side(l,RR[k]['w'],l.project(g),1 if np.cross(np.r_[np.array(l.interpolate(min(l.project(g)+1,l.length)).coords[0])-np.array(l.interpolate(max(l.project(g)-1,0)).coords[0]),0],np.r_[-o,0])[2]>0 else -1,.6)[0]
            add('lamp_city',x,y,a); lamps.append((x,y))
        elif c=='bus_stop':
            if l.distance(g)-RR[k]['w']/2<1.6: x,y=np.array([x,y])-o/max(np.hypot(*o),.1)*max(0,1.9-(l.distance(g)-RR[k]['w']/2))
            add('bus_stop',x,y,a); add('sign_bus',*(np.array([x,y])+np.array([np.cos(a),np.sin(a)])*3.2),a)
        elif c=='waste_disposal': add('container',x,y,a)
        elif c=='power_tower': add('tower',x,y,a)
        elif c=='traffic_signals': p_,a_=side(l,RR[k]['w'],l.project(g),-1,.7); add('signal',*p_,a_)
    lt=STRtree([Point(p) for p in lamps]); wires=[]; J=defaultdict(list)
    for k,r in enumerate(RR):
        for i in set((0,len(r['nid'])-1)): J[int(r['nid'][i])].append((k,i))
        for i in range(1,len(r['nid'])-1): J[int(r['nid'][i])].append((k,i))
    poles=[]; pocc=[]
    for k,(r,l) in enumerate(zip(RR,RL)):
        if r['cls'] in('living_street','residential','tertiary','unclassified') and r['built']>.3 and l.length>25:
            sg=1 if hash01(r['name'] or r['id'],'side')<.5 else -1; sp=34; n=max(1,int(round(l.length/sp))); prev=None
            for i in range(n+1):
                t=min(max(l.length*i/n,3.5),l.length-3.5); p,a=side(l,r['w'],t,sg,.95+.25*hash01(r['id'],i))
                if hd(Point(p))<.35 or (len(bt.query(Point(p).buffer(.5),'intersects'))): prev=None; continue
                c=[o for o in pocc[-4000:] if abs(o[0]-p[0])<9 and abs(o[1]-p[1])<9]
                if c: p=np.array(c[0][:2]); 
                else:
                    lamp=i%2==0 and (r['cls']!='living_street' or hash01(r['id'],i,'l')<.6) and not len(lt.query(Point(p).buffer(14)))
                    add('pole_lamp' if lamp else 'pole',*p,a); pocc.append((p[0],p[1],a))
                if prev is not None and 4<np.hypot(*(p-prev))<55: wires.append((*prev,*p))
                prev=p
                # drop line to the nearest house
                if hash01(r['id'],i,'w')<.8:
                    q=bt.query(Point(p).buffer(16)); q=[b for b in q if B[b]['g'].area>50]
                    if q:
                        b=min(q,key=lambda b:B[b]['g'].distance(Point(p))); e=np.array(shapely.shortest_line(Point(p),B[b]['g']).coords[1]); wires.append((*p,*e,1))
        if r['cls'] in('primary','secondary','trunk') :
            st=32; 
            for t in np.arange(st/2,l.length,st):
                if r['cls']=='trunk' and r['built']<.3: continue
                p,a=side(l,r['w'],t,1 if int(t/st)%2 or r['one'] else -1,.75)
                if not len(lt.query(Point(p).buffer(24))) and hd(Point(p))>.4: add('lamp_city',*p,a); 
        if r['cls']=='trunk':
            for t in np.arange(25,l.length,50):
                for sg in(-1,1):
                    p,a=side(l,r['w'],t,sg,1.0)
                    if hd(Point(p))>.6: add('delineator',*p,a)
    # signs from the network itself
    rank={'trunk':5,'primary':4,'secondary':3,'tertiary':2,'residential':1,'living_street':1,'unclassified':1,'service':0,'unknown':0,'track':0}
    done=set()
    for nd,ar in J.items():
        ks=set(k for k,_ in ar)
        if len(ks)<2: continue
        top=max(rank.get(RR[k]['cls'],0) for k in ks)
        for k,i in ar:
            r=RR[k]; l=RL[k]; rk=rank.get(r['cls'],0); end=i in(0,len(r['nid'])-1)
            if not end or l.length<22: continue
            t=l.project(Point(r['pts'][i])); fw=t<l.length/2; tt=t+(9 if fw else -9); sg=1 if fw else -1        # right-hand side for traffic reaching the junction
            if rk>=1 and top>=2 and rk<top:
                p,a=side(l,r['w'],tt,sg,.8); a=ang(np.array(l.interpolate(tt).coords[0])-r['pts'][i])
                if hd(Point(p))>.3: add('sign_give' if hash01(r['id'],nd)<.8 else 'sign_stop',*p,a)
            if rk>=1 and r['name'] and (r['name'],nd) not in done and hash01(r['id'],nd,'n')<.55:
                done.add((r['name'],nd)); p,a=side(l,r['w'],tt+(4 if fw else -4),-sg,1.2)
                if hd(Point(p))>.3: add('street_name',*p,ang(np.array(l.interpolate(tt).coords[0])-np.array(l.interpolate(tt+(2 if fw else -2)).coords[0])),names_id(r['name']))
    for r in pq.read_table(f'{DATA}/segment.parquet').to_pylist():
        if near(r) and r['subclass']=='crosswalk':
            g=local(r); c=g.interpolate(.5,normalized=True); k=rt.nearest(c); l=RL[k]; r2=RR[k]
            if r2['cls'] in('primary','secondary','tertiary','residential','trunk') and l.distance(c)<4:
                t=l.project(c); d.setdefault('zebra',[]).append((k,t))
                for sg in(1,-1):
                    p,a=side(l,r2['w'],t+2.4*(-1 if sg<0 else 1),-1 if sg<0 else 1,.6); q=np.array(l.interpolate(min(t+1,l.length)).coords[0])-np.array(l.interpolate(max(t-1,0)).coords[0]); add('sign_cross',*p,ang(q)+(np.pi if sg<0 else 0))
    for i in range(26):       # wells and wayside crosses, a fixture of Moldovan villages
        for _ in range(60):
            k=int(rng.integers(len(RR))); r,l=RR[k],RL[k]
            if r['cls'] not in('living_street','residential') or r['built']<.4 or r['city']>.2 or l.length<40: continue
            p,a=side(l,r['w'],rng.uniform(8,l.length-8),rng.choice([-1,1]),1.9)
            if hd(Point(p))>1.2 and at(bd,*p)>1.5 and at(fd,*p)>1.2: add('well' if i%4 else 'cross',*p,a); break
    print('props',Counter({k:sum(1 for r in R_ if r[0]==v) for k,v in PROP.items()}),'wires',len(wires),'zebra',len(d.get('zebra',[])))
    # keep trees off poles and signs
    pt=STRtree([Point(r[1],r[2]) for r in R_]); ok=np.ones(len(T),bool); q=pt.query(shapely.points(T[:,:2]),'dwithin',1.2); ok[q[0]]=False; T=T[ok]
    d['trees']=T; d['props']=R_; d['wires']=wires; d['names']=NAMES; d['RRi']=[roads.index(r) for r in RR]
    pickle.dump(d,open(f'{DATA}/placed.pkl','wb')); np.savez_compressed(f'{DATA}/zones2.npz',gr=gr,wk=wm)
NAMES=[]
def names_id(n):
    if n not in NAMES: NAMES.append(n)
    return NAMES.index(n)
if __name__=='__main__': main()
