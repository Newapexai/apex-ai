"""Stage 4b: per 128 m chunk meshes (near + far), road paint and repairs, kerbs, fences, wires, collision lines -> chunks.bin
Also writes trees.bin, props.bin, height.bin, cover maps and world.json."""
import sys,pickle,io,struct,json,time; sys.path.insert(0,__import__('os').path.dirname(__file__))
from common import *; from mesher import *; import buildings as BD
from buildings import hash01,pick,jit,SHEET
import numpy as np, cv2, shapely, zstandard
from PIL import Image
from shapely import box, LineString, STRtree, Point
from collections import defaultdict
from multiprocessing import Pool
C=128; NC=32; G={}
DEC=dict(line=0,zebra=1,crack=2,patch=3,manhole=4,oil=5,seal=6,arrow=7,stop=8,drain=9)
def cz(b): return zstandard.ZstdCompressor(level=10).compress(b)
class Ground:
    """same surface the game uses: 1 m heights plus the 25 cm layer"""
    def __init__(s):
        s.h=np.load(f'{DATA}/zones.npz')['height']; s.f=open(f'{GAME}/world/ground.bin','rb'); s.i=np.frombuffer(s.f.read(8192),'<u4').reshape(32,32,2); s.c={}
    def tile(s,tx,tz):
        if (tx,tz) not in s.c:
            o,l=s.i[tz,tx] if 0<=tx<32 and 0<=tz<32 else (0,0)
            if l: s.c[tx,tz]=np.asarray(Image.open(io.BytesIO(os.pread(s.f.fileno(),int(l),int(o)))))[...,2].astype(np.float32)/255*.30-.13
            else: s.c[tx,tz]=None
            if len(s.c)>40: s.c.pop(next(iter(s.c)))
        return s.c[tx,tz]
    def base(s,x,z):
        u=np.clip(x+SIZE/2,0,SIZE-1.001); v=np.clip(z+SIZE/2,0,SIZE-1.001); i,j=int(u),int(v); a,b=u-i,v-j; h=s.h
        return float((h[j,i]*(1-a)+h[j,i+1]*a)*(1-b)+(h[j+1,i]*(1-a)+h[j+1,i+1]*a)*b)
    def full(s,x,z):
        u,v=x+SIZE/2,z+SIZE/2; t=s.tile(int(u//C),int(v//C)); m=0.
        if t is not None:
            p=(u%C)*508/C+1.5; q=(v%C)*508/C+1.5; i,j=int(p),int(q); a,b=p-i,q-j; m=float((t[j,i]*(1-a)+t[j,i+1]*a)*(1-b)+(t[j+1,i]*(1-a)+t[j+1,i+1]*a)*b)
        return s.base(x,z)+m
g2=lambda p:np.array([p[0]-SIZE/2,SIZE/2-p[1]])
FST=['sheet','fence_concrete','limestone','railing','chainlink','picket','sheet_low']
def fence(m,a,b,front,cls,st,gr,far,seg):
    h=lambda k:hash01(st,k); a,b=g2(a),g2(b); w=np.hypot(*(b-a)); u=(b-a)/w; n=np.array([-u[1],u[0]]); ya,yb=gr.base(*a),gr.base(*b)
    if front: s=pick(['sheet']*7+['fence_concrete']*3+['limestone']*4+['railing']*3+['sheet_low']*4+['picket'],h('s')) if cls=='fence' else pick(['limestone']*4+['fence_concrete']*4+['sheet']*4+['railing']*2+['sheet_low']*2,h('s'))
    else: s=pick(['chainlink']*6+['sheet']*3+['picket']*2+['fence_concrete'],h('s')) if cls=='fence' else pick(['chainlink']*3+['fence_concrete']*3+['limestone']*3+['sheet']*2,h('s'))
    H=dict(sheet=1.85,fence_concrete=1.9,limestone=1.7,railing=1.6,chainlink=1.45,picket=1.25,sheet_low=1.35)[s]*(.94+.14*h('h')); col=jit(pick(SHEET,h('c')),h('j'),8); seg.append((*a,*b,H,max(ya,yb)))
    def strip(p,q,y0a,y0b,y1a,y1b,lay,tint,buf=0,a0=.6): m.wall(p,q,y0a,y1a,L[lay],tint,a0,1.,buf=buf,v0=y0a,y0b=y0b,y1b=y1b,u0=0)
    two=lambda t,*k,**kw:(strip(a+n*t,b+n*t,*k,**kw),strip(b-n*t,a-n*t,k[1],k[0],k[3],k[2],*k[4:],**kw))
    def cap(t,y,lay,tint): m.b[0].quad([(a[0]+n[0]*t,ya+y,a[1]+n[1]*t),(b[0]+n[0]*t,yb+y,b[1]+n[1]*t),(b[0]-n[0]*t,yb+y,b[1]-n[1]*t),(a[0]-n[0]*t,ya+y,a[1]-n[1]*t)],[(0,0),(w,0),(w,2*t),(0,2*t)],L[lay],tint)
    if s in('sheet','sheet_low'):
        if s=='sheet_low': col=jit(pick([(96,150,150),(110,140,96),(150,160,170),(170,130,80),(90,120,150)],h('c2')),h('j'),12)
        two(.09,ya-.4,yb-.4,ya+.22,yb+.22,'concrete',(168,164,156)); 
        if not far: cap(.09,.22,'concrete',(168,164,156))
        two(.012,ya+.24,yb+.24,ya+H,yb+H,'sheet' if s=='sheet' else 'metal_paint',col,a0=.8)
        if not far:
            m.box(a,u,.03,.03,ya,ya+H+.02,L['metal_paint'],col); 
            for k in(.35,H-.12): two(.028,ya+k,yb+k,ya+k+.04,yb+k+.04,'metal_paint',col)
    elif s in('fence_concrete','limestone'):
        t=.045 if s=='fence_concrete' else .11; c=(186,182,172) if s=='fence_concrete' else (212,202,182); c=jit(c,h('j'),12)
        two(t,ya-.4,yb-.4,ya+H,yb+H,s,c)
        cap(t,H,'concrete',c)
        if not far:
            if s=='fence_concrete': m.box(a,u,.07,.07,ya-.3,ya+H+.06,L['concrete'],c)
            elif h('pil')<.5: m.box(a,u,.19,.19,ya-.3,ya+H+.12,L['limestone'],c); m.box(a,u,.23,.23,ya+H+.12,ya+H+.19,L['concrete'],(180,176,168),bottom=True)
    elif s=='railing':
        two(.12,ya-.4,yb-.4,ya+.45,yb+.45,'limestone' if h('b')<.5 else 'rubble',(206,198,182)); cap(.12,.45,'concrete',(180,176,168)); strip(a,b,ya+.45,yb+.45,ya+H,yb+H,'railing',pick([(40,40,42),(60,50,44),(70,110,100)],h('rc')),CUT,1.)
        if not far: m.box(a,u,.15,.15,ya-.3,ya+H+.1,L['limestone'],(206,198,182))
    else:
        strip(a,b,ya+.03,yb+.03,ya+H,yb+H,s,(170,170,166) if s=='chainlink' else jit((140,120,98),h('j'),24),CUT,.8)
        if not far: m.box(a,u,.028 if s=='chainlink' else .045,.028 if s=='chainlink' else .045,ya-.2,ya+H+.03,L['metal_rust' if s=='chainlink' else 'planks_raw'],(150,140,132))
def gate(m,gt,gr,far,seg):
    p,a,w,st,bid=gt; h=lambda k:hash01(st,k); c=g2(p); u=np.array([np.cos(a),-np.sin(a)]); y=gr.base(*c); H=1.95; col=jit(pick(SHEET+[(96,150,150),(90,120,150)],h('c')),h('j'),8); n=np.array([-u[1],u[0]])
    for s in(-1,1): m.box(c+u*s*w/2,u,.17,.17,y-.4,y+H+.05,L['limestone' if h('pl')<.6 else 'brick_red'],(208,200,184)); m.box(c+u*s*w/2,u,.21,.21,y+H+.05,y+H+.12,L['concrete'],(180,176,168),bottom=True)
    A,B=c-u*(w/2-.18),c+u*(w/2-.18)
    lay='metal_paint' if h('g')<.5 else 'sheet'
    m.wall(A+n*.02,B+n*.02,y+.08,y+H,L[lay],col,.8,1.); m.wall(B-n*.02,A-n*.02,y+.08,y+H,L[lay],col,.8,1.); seg.append((*A,*B,H,y))
    if not far:
        for t in(.35,1.0,H-.1): m.wall(A+n*.035,B+n*.035,y+t,y+t+.05,L['metal_paint'],col)
        if w>2: m.box(c,u,.03,.04,y+.05,y+H,L['metal_paint'],col)
def kerbs(m,l,gr):
    c=np.asarray(l.coords); 
    for a,b in zip(c[:-1],c[1:]):
        w0=np.hypot(*(b-a)); k=max(1,int(np.ceil(w0/3)))
        for i in range(k):
            p,q=g2(a+(b-a)*i/k),g2(a+(b-a)*(i+1)/k); w=np.hypot(*(q-p))
            if w<.03: continue
            u=(q-p)/w; n=np.array([-u[1],u[0]])                         # polygon exterior is ccw: n points away from the carriageway
            yp,yq=gr.base(*p),gr.base(*q); t=(206,204,198); v=.125; I0,I1=p,q; O0,O1=p+n*.15,q+n*.15
            m.b[0].quad([(I1[0],yq-.12,I1[1]),(I0[0],yp-.12,I0[1]),(I0[0],yp+v,I0[1]),(I1[0],yq+v,I1[1])],[(w,.24),(0,.24),(0,0),(w,0)],L['kerb'],t,(.55,.55,1,1))
            m.b[0].quad([(I1[0],yq+v,I1[1]),(I0[0],yp+v,I0[1]),(O0[0],yp+v,O0[1]),(O1[0],yq+v,O1[1])],[(w,0),(0,0),(0,.15),(w,.15)],L['kerb'],t)
            m.b[0].quad([(O0[0],yp-.05,O0[1]),(O1[0],yq-.05,O1[1]),(O1[0],yq+v,O1[1]),(O0[0],yp+v,O0[1])],[(0,.2),(w,.2),(w,0),(0,0)],L['kerb'],t,(.6,.6,1,1))
class Deco(Buf): pass
def strip(d,pts,nrm,w,off,kind,gr,s0,var=0,ends=(1,1)):
    """painted line that follows the road surface"""
    P=[]
    for p,n in zip(pts,nrm):
        for t in(off+w/2,off-w/2): q=g2(p+n*t); P.append((q[0],gr.full(*q)+.004,q[1]))
    s=s0
    for i in range(len(pts)-1):
        l=np.hypot(*(pts[i+1]-pts[i])); a,b,c,e=P[2*i+1],P[2*i+3],P[2*i+2],P[2*i]; d.quad([a,b,c,e],[(s,0),(s+l,0),(s+l,1),(s,1)],kind,(255,255,255),n=(0,1,0),d1=var); s+=l
def pad(d,p,u,w,h,kind,var,gr,n=3,tint=(255,255,255)):
    v=np.array([-u[1],u[0]]); X=np.linspace(-.5,.5,n+1); Q={}
    for i,a in enumerate(X):
        for j,b in enumerate(X): q=g2(p+u*a*w+v*b*h); Q[i,j]=(q[0],gr.full(*q)+.004,q[1])
    for i in range(n):
        for j in range(n): d.quad([Q[i,j],Q[i+1,j],Q[i+1,j+1],Q[i,j+1]],[(X[i]+.5,.5-X[j]),(X[i+1]+.5,.5-X[j]),(X[i+1]+.5,.5-X[j+1]),(X[i]+.5,.5-X[j+1])],kind,tint,n=(0,1,0),d1=var)
def road_deco(k):
    """all paint and repairs, split into chunks by position"""
    gr=G['gr']; out=defaultdict(Buf); D=G['d']; RR=[D['roads'][i] for i in D['RRi']]; rt=G['rt']; rl=G['rl']; rng=np.random.default_rng(100+k)
    ck=lambda p:(int(np.clip(p[0]//C,0,31)),int(np.clip((SIZE-p[1])//C,0,31)))
    rank={'trunk':5,'primary':4,'secondary':3,'tertiary':2,'residential':1,'living_street':1,'unclassified':1}
    ze=defaultdict(list); [ze[a].append(t) for a,t in D.get('zebra',[])]
    for i,r in enumerate(RR):
        if i%8!=k or r['kind']!='paved': continue
        l=rl[i]; Ln=l.length; rk=rank.get(r['cls'],0); step=2.0; n=max(2,int(Ln/step)+1); T=np.linspace(0,Ln,n); P=shapely.get_coordinates(shapely.line_interpolate_point(l,T)); d=np.gradient(P,axis=0); d/=np.maximum(np.hypot(*d.T),1e-6)[:,None]; N=np.c_[-d[:,1],d[:,0]]; w=r['w']
        inside=(P>2).all(1)&(P<SIZE-2).all(1)
        # junction mask: another carriageway of real width covers this spot
        cut=~inside
        for j in rt.query(l.buffer(w/2+2)):
            o=RR[j]
            if j==i or (o['kind']!='paved') or rank.get(o['cls'],0)<1: continue
            di=shapely.distance(shapely.points(P),rl[j]); touch=di<o['w']/2+(1.2 if rk>rank.get(o['cls'],0) else 2.5)
            same=o['name']==r['name'] and o['name'] and not o['link']      # straight continuation of the same street keeps its line
            if same:
                e=np.array([0,-1]); 
                if min(shapely.distance(Point(P[0]),rl[j]),shapely.distance(Point(P[-1]),rl[j]))<.1: continue
            if rank.get(o['cls'],0)>=rk or di.min()<.5: cut|=touch
        zz=[t for t in ze[i]]; 
        for t in zz: cut|=np.abs(T-t)<3.2
        def run(off,wd,dash,var=0):
            on=~cut
            if dash:
                on_=on[:-1]&on[1:]; per=dash[0]+dash[1]
                for s in np.arange(1,Ln-dash[0],per):
                    a,b=int(s/Ln*(n-1)),int((s+dash[0])/Ln*(n-1))
                    if on[a:b+2].all():
                        tt=np.linspace(s,s+dash[0],max(2,int(dash[0]/1.5)+1)); pp=shapely.get_coordinates(shapely.line_interpolate_point(l,tt)); q=d[a]; strip(out[ck(pp[0])],pp,[N[a]]*len(pp),wd,off,DEC['line'],gr,s,var)
            else:
                a=0
                while a<n-1:
                    if not on[a]: a+=1; continue
                    b=a
                    while b<n-1 and on[b+1] and b-a<20: b+=1
                    if b>a: strip(out[ck(P[a])],P[a:b+1],N[a:b+1],wd,off,DEC['line'],gr,T[a],var)
                    a=b if b>a else a+1
        if r['cls']=='trunk' and not r['link']:
            if r['one']: run(0,.12,(3,9))
            else: run(0,.12,(6,3) if hash01(r['id'])<.5 else None)
            run(w/2-.75,.15,None); run(-w/2+.75,.15,None)
        elif r['cls']=='primary':
            if r['one']: run(0,.12,(2,4))
            else: run(.13,.11,None); run(-.13,.11,None); run(w/4,.11,(2,4)); run(-w/4,.11,(2,4))
            if not r['one']: pass
        elif r['cls']=='secondary': run(0,.12,None if hash01(r['id'])<.4 else (3,3))
        elif r['cls']=='tertiary': run(0,.11,(2,4),1)
        elif r['cls']=='residential' and r['city']>.4: run(0,.10,(1.5,4.5),2)
        for t in zz:                                   # pedestrian crossing: 40 cm bars across the street
            p=np.array(l.interpolate(t).coords[0]); a=int(np.clip(t/Ln*(n-1),0,n-1)); nb=int((w-.4)/.9)
            for b in range(nb): o=(b-(nb-1)/2)*.9; q=p+N[a]*o; strip(out[ck(q)],[q-d[a]*1.6,q-d[a]*.5,q+d[a]*.5,q+d[a]*1.6],[N[a]]*4,.42,0,DEC['zebra'],gr,0)
        # repairs and damage
        ruf=1-r['q']; dn=lambda x:rng.poisson(max(0,x)*Ln)
        def at():
            t=rng.uniform(1,max(Ln-1,1.1)); a=int(np.clip(t/Ln*(n-1),0,n-1)); return P[a],d[a],N[a],inside[a]
        if r['sub'] in('driveway',): continue
        for _ in range(dn(.020*max(ruf-.12,0)*2)):
            p,e,nn,ok=at(); 
            if ok: pw,ph=rng.uniform(1.2,4.5),rng.uniform(.8,min(2.6,w*.42)); q=p+nn*rng.uniform(-1,1)*(w/2-ph/2-.15); pad(out[ck(q)],q,e,pw,ph,DEC['patch'],int(rng.integers(4)),gr,max(2,int(pw/.8)))
        for _ in range(dn(.060*max(ruf-.10,.02))):
            p,e,nn,ok=at()
            if ok: s=rng.uniform(1.6,3.4); q=p+nn*rng.uniform(-1,1)*max(w/2-s/2,.1); th=rng.choice([0,1.5708])+rng.normal(0,.2); e2=np.array([e[0]*np.cos(th)-e[1]*np.sin(th),e[0]*np.sin(th)+e[1]*np.cos(th)]); pad(out[ck(q)],q,e2,s*1.5,s,DEC['crack'],int(rng.integers(4)),gr,4)
        for _ in range(dn(.012 if rk>=2 else .004)):
            p,e,nn,ok=at()
            if ok: s=rng.uniform(4,9); q=p+nn*rng.uniform(-.8,.8)*(w/2); pad(out[ck(q)],q,e,s,.5,DEC['seal'],int(rng.integers(4)),gr,int(s/1.5)+1)
        if r['built']>.3 and rk>=1:
            for _ in range(dn(.018 if r['city']>.3 else .006)):
                p,e,nn,ok=at()
                if ok: q=p+nn*rng.uniform(-1,1)*(w/2-.7); pad(out[ck(q)],q,e,.78,.78,DEC['manhole'],int(rng.integers(4)),gr,2)
        for _ in range(dn(.012)):
            p,e,nn,ok=at()
            if ok: q=p+nn*rng.uniform(-1,1)*(w/2-.6); s=rng.uniform(.5,1.4); pad(out[ck(q)],q,e,s,s*.8,DEC['oil'],int(rng.integers(4)),gr,2)
    return {k_:v for k_,v in out.items()}
def chunk(k):
    cx,cz_=k; gr=G['gr']; near_,far_=Mesh(),Mesh(); seg=[]
    for b in G['cb'].get(k,[]):
        x,y=b['g'].centroid.coords[0]; red=G['red'](x,y); ci=G['city'](x,y); BD.build(near_,b,gr.base,False,red,ci); BD.build(far_,b,gr.base,True,red,ci)
        g=BD.game(BD.ring(b['g'].simplify(.35))); h0=gr.base(*g[0])
        for a,q in BD.edges(g): seg.append((*a,*q,9.,h0))
    dummy=[]
    for f in G['cf'].get(k,[]): fence(near_,f[0],f[1],f[2],f[3],f[4],gr,False,seg); 
    for f in G['cf'].get(k,[]):
        if f[2] or f[3]=='wall': fence(far_,f[0],f[1],f[2],f[3],f[4],gr,True,dummy)
    for g in G['cg'].get(k,[]): gate(near_,g,gr,False,seg); gate(far_,g,gr,True,dummy)
    x0,z0=cx*C,cz_*C; b=box(x0,SIZE-z0-C,x0+C,SIZE-z0); kl=G['kt'].query(b)
    for i in kl:
        l=shapely.intersection(G['kl'][i],b)
        for s in getattr(l,'geoms',[l]):
            if s.geom_type=='LineString': kerbs(near_,s,gr)
    return k,[near_.b[i].arrays() for i in range(3)]+[far_.b[i].arrays() for i in range(3)],np.asarray(seg,'<f4').reshape(-1,6)
def init():
    d=pickle.load(open(f'{DATA}/placed.pkl','rb')); z=np.load(f'{DATA}/zones.npz'); G['d']=d; G['gr']=Ground(); city,sat=z['city'],z['sat'].astype(np.float32)
    ij=lambda x,y:(int(np.clip(SIZE-y,0,SIZE-1)),int(np.clip(x,0,SIZE-1)))
    G['city']=lambda x,y:float(city[ij(x,y)]); G['red']=lambda x,y:(lambda s:s[0]>s[2]*1.30 and s[0]>s[1]*1.10)(sat[ij(x,y)])
    key=lambda x,y:(int(np.clip(x//C,0,31)),int(np.clip((SIZE-y)//C,0,31)))
    cb,cf,cg=defaultdict(list),defaultdict(list),defaultdict(list)
    RR=[d['roads'][i] for i in d['RRi']]; G['rl']=[LineString(r['pts']) for r in RR]; G['rt']=STRtree(G['rl'])
    big=[i for i,r in enumerate(RR) if r['cls'] in('primary','secondary')]; bt=STRtree([G['rl'][i] for i in big])
    for b in d['B']:
        c=b['g'].centroid; b['shop']=(b['fl'] or 0)>=4 and len(bt.query(b['g'].buffer(34),'intersects'))>0; cb[key(c.x,c.y)].append(b)
    for f in d['fences']: cf[key(*((f[0]+f[1])/2))].append(f)
    for g in d['gates']: cg[key(*g[0])].append(g)
    G.update(cb=cb,cf=cf,cg=cg)
    if 'kl' not in G:
        minor=STRtree([g for g in shapely.get_parts(shapely.union_all([LineString(r['pts']).buffer(r['w']/2+.15,cap_style='flat') for r in d['roads'] if not r['kerb'] and r['kind'] in('paved','gravel','dirt')]))]); K=[]
        for p in shapely.get_parts(d['kerb']):
            p=shapely.geometry.polygon.orient(p,1.0)
            for rg in [p.exterior]+list(p.interiors):
                l=LineString(rg.simplify(.03))
                for i in range(0,len(l.coords)-1,12):
                    s=LineString(l.coords[i:i+13])
                    for j in minor.query(s,'intersects'): s=s.difference(minor.geometries[j])
                    K+= [q for q in shapely.get_parts(s) if q.geom_type=='LineString' and q.length>.2]
        G['kl']=K; G['kt']=STRtree(K)
def pk(a):
    if a is None: return struct.pack('<ii',0,0)
    p,n,u,c,d,i=a; return struct.pack('<ii',len(p),len(i))+p.tobytes()+n.tobytes()+u.tobytes()+c.tobytes()+d.tobytes()+i.tobytes()
def main():
    t=time.time(); cv2.setNumThreads(1); init(); d=G['d']; print('init',round(time.time()-t),'kerb pieces',len(G['kl']),flush=True)
    with Pool(4) as p: 
        dec=p.map_async(road_deco,range(8),chunksize=1); ch=dict((k,(a,s)) for k,a,s in p.imap_unordered(chunk,[(x,z) for x in range(32) for z in range(32)],chunksize=4)); dec=dec.get()
    D=defaultdict(Buf)
    for r in dec:
        for k,v in r.items():
            o=D[k]; o.idx+=[i+o.cnt for i in v.idx]; o.p+=v.p;o.n+=v.n;o.uv+=v.uv;o.c+=v.c;o.d+=v.d;o.cnt+=v.cnt
    off=1024*12; idx=b''; blob=[]; tot=0; raw=0; vn=vf=0
    for z in range(32):
        for x in range(32):
            a,s=ch[x,z]; dd=D[x,z].arrays() if (x,z) in D else None; b=struct.pack('<i',len(s))+s.tobytes()+pk(dd)+b''.join(pk(q) for q in a); raw+=len(b); q=cz(b); idx+=struct.pack('<III',off+tot,len(q),len(b)); blob.append(q); tot+=len(q)
            vn+=sum(len(q[0]) for q in a[:3] if q); vf+=sum(len(q[0]) for q in a[3:] if q)
    open(f'{GAME}/world/chunks.bin','wb').write(idx+b''.join(blob)); print('chunks MB',round(tot/1e6,1),'raw',round(raw/1e6),'near verts',vn,'far verts',vf,'deco',sum(b.cnt for b in D.values()),round(time.time()-t),flush=True)
if __name__=='__main__': main()
