"""Stage 4a: buildings from real footprints. Plan coordinates here are game coordinates: x east, z south, origin in the map centre."""
import sys; sys.path.insert(0,__import__('os').path.dirname(__file__))
from common import *; from mesher import *
import numpy as np, shapely, mapbox_earcut as earcut
from shapely import Polygon
PAL_OLD=[(222,214,198),(205,200,182),(188,200,205),(176,196,190),(214,196,160),(226,222,212),(196,182,160),(205,188,170)]
PAL_NEW=[(228,216,192),(236,232,222),(214,190,150),(206,180,140),(222,204,176),(196,170,132),(210,206,198),(182,160,134)]
ROOF_T=[(100,64,55),(112,64,53),(86,74,68),(88,60,54),(80,92,80),(78,82,88),(120,80,64)]
SHEET=[(74,58,50),(60,82,62),(96,40,38),(150,150,146),(58,66,84),(196,190,176),(110,78,56)]
def pick(l,h): return l[int(h*len(l))%len(l)]
def jit(c,h,a=10): return tuple(int(np.clip(v+(h-.5)*2*a,0,255)) for v in c)
def ring(p):
    c=np.asarray(shapely.geometry.polygon.orient(p,1.0).exterior.coords)[:-1]; return c      # counter-clockwise in (x,y north)
def game(c): return np.c_[c[:,0]-SIZE/2,SIZE/2-c[:,1]]
def frame(p):
    r=np.asarray(p.minimum_rotated_rectangle.exterior.coords)[:4]; e=r[1]-r[0]; f=r[2]-r[1]; e=e if np.hypot(*e)>=np.hypot(*f) else f; return e/np.hypot(*e)
def rects(p,ax,maxn=4):
    """cover a mostly right-angled footprint with few maximal rectangles in the frame of its long axis"""
    R=np.array([[ax[0],ax[1]],[-ax[1],ax[0]]]); c=ring(p)@R.T; q=Polygon(c); mn,mx=c.min(0),c.max(0)
    if q.area/np.prod(mx-mn)>.88: return [(mn,mx)],R
    def lv(v):
        v=np.sort(v); o=[v[0]]
        for a in v[1:]:
            if a-o[-1]>.8: o.append(a)
        return o
    X,Y=lv(c[:,0]),lv(c[:,1]); 
    if len(X)>9 or len(Y)>9: return [(mn,mx)],R
    I=np.array([[shapely.intersection(q,shapely.box(X[i],Y[j],X[i+1],Y[j+1])).area/((X[i+1]-X[i])*(Y[j+1]-Y[j]))>.55 for j in range(len(Y)-1)] for i in range(len(X)-1)]).reshape(len(X)-1,len(Y)-1)
    left=I.copy(); out=[]
    while left.any() and len(out)<maxn:
        best=(0,)
        for i0 in range(I.shape[0]):
            for i1 in range(i0+1,I.shape[0]+1):
                for j0 in range(I.shape[1]):
                    for j1 in range(j0+1,I.shape[1]+1):
                        if I[i0:i1,j0:j1].all():
                            new=sum((X[i+1]-X[i])*(Y[j+1]-Y[j]) for i in range(i0,i1) for j in range(j0,j1) if left[i,j]); a=(X[i1]-X[i0])*(Y[j1]-Y[j0]); s=new+.15*a
                            if new>0 and s>best[0]: best=(s,i0,i1,j0,j1)
        if best[0]==0: break
        _,i0,i1,j0,j1=best; left[i0:i1,j0:j1]=False; out.append((np.array([X[i0],Y[j0]]),np.array([X[i1],Y[j1]])))
    return out or [(mn,mx)],R
def slope_quad(m,P,layer,tint,ao=(1,1,1,1),buf=0):
    """roof face: P[0]->P[1] is the eave; uv.x along the eave, uv.y up the slope, metres"""
    P=np.asarray(P,float); u=P[1]-P[0]; u/=np.linalg.norm(u); n=np.cross(u,P[-1]-P[0]); n/=np.linalg.norm(n); v=np.cross(n,u); o=P[0]; w=[((p-o)@u+o[0]*u[0]+o[2]*u[2],-((p-o)@v)) for p in P]
    if len(P)==4: m.b[buf].quad(P,w,layer,tint,ao)
    else: m.b[buf].tri(P,w,layer,tint,ao[:3])
def pitched(m,rc,R,y,pitch,ov,layer,tint,hip,wall,far=False):
    """hip or gable roof over one rectangle; returns ridge height"""
    mn,mx=rc; d=mx-mn; flip=d[1]>d[0]
    def W(u,v): p=(np.array([mn[0]+u,mn[1]+v]) if not flip else np.array([mx[0]-v,mn[1]+u]))@R; return p[0]-SIZE/2,SIZE/2-p[1]
    A,B=(d[0],d[1]) if not flip else (d[1],d[0]); t=np.tan(pitch); r=y+t*B/2; e=y-t*ov; hy=B/2 if hip else 0
    P=lambda u,v,h:(W(u,v)[0],h,W(u,v)[1])
    e0,e1,e2,e3=P(-ov,-ov,e),P(A+ov,-ov,e),P(A+ov,B+ov,e),P(-ov,B+ov,e); k=ov if not hip else 0; r0,r1=P(min(hy,A/2)-k,B/2,r),P(max(A-hy,A/2)+k,B/2,r)
    slope_quad(m,[e0,e1,r1,r0],layer,tint,(.9,.9,1,1)); slope_quad(m,[e2,e3,r0,r1],layer,tint,(.9,.9,1,1))
    if hip: slope_quad(m,[e1,e2,r1],layer,tint,(.9,.9,1)); slope_quad(m,[e3,e0,r0],layer,tint,(.9,.9,1))
    else:
        for u,s in((0,-1),(A,1)):
            a,b,c=P(u,0 if s>0 else B,y),P(u,B if s>0 else 0,y),P(u,B/2,r); m.b[0].tri([a,b,c],[(0,0),(B,0),(B/2,-(r-y))],wall[0],wall[1],(.8,.8,.7))
    if far: return r
    # fascia and soffit
    f=.15; lo=lambda p:(p[0],p[1]-f,p[2]); wood=(L['planks_paint'],jit((120,96,74),.5))
    ed=[(e0,e1),(e1,e2),(e2,e3),(e3,e0)] if hip else [(e0,e1),(e2,e3)]
    for a,b in ed: 
        w=np.hypot(b[0]-a[0],b[2]-a[2]); m.b[0].quad([lo(a),lo(b),b,a],[(0,0),(w,0),(w,-f),(0,-f)],*wood,(.7,.7,.95,.95))
    if not hip:
        for a,b in((e1,r1),(r1,e2),(e3,r0),(r0,e0)):
            w=np.linalg.norm(np.subtract(b,a)); m.b[0].quad([lo(a),lo(b),b,a],[(0,0),(w,0),(w,-f),(0,-f)],*wood)
        s0,s1,s2,s3=lo(e0),lo(e1),lo(e2),lo(e3); q0,q1=lo(r0),lo(r1); m.b[0].quad([s1,s0,q0,q1],[(0,0),(A,0),(A,B/2),(0,B/2)],*wood,(.42,)*4); m.b[0].quad([s3,s2,q1,q0],[(0,0),(A,0),(A,B/2),(0,B/2)],*wood,(.42,)*4)
    else: m.b[0].quad([lo(e3),lo(e2),lo(e1),lo(e0)],[(0,0),(A,0),(A,B),(0,B)],*wood,(.42,)*4)
    # ridge and hip caps
    cap=.11
    def ridge(a,b):
        a,b=np.array(a),np.array(b); u=b-a; l=np.linalg.norm(u)
        if l<.4: return
        s=np.cross(u/l,[0,1,0]); s/=max(np.linalg.norm(s),1e-6); up=np.array([0,.05,0]); dn=np.array([0,-.035,0])
        m.b[0].quad([a+s*cap+dn,b+s*cap+dn,b+up,a+up],[(0,0),(l,0),(l,-.12),(0,-.12)],L['metal_paint'],tint); m.b[0].quad([b-s*cap+dn,a-s*cap+dn,a+up,b+up],[(0,0),(l,0),(l,-.12),(0,-.12)],L['metal_paint'],tint)
    ridge(r0,r1)
    if hip:
        for a,b in((e0,r0),(e3,r0),(e1,r1),(e2,r1)): ridge(a,b)
    # gutters
    g=(L['metal_paint'],(150,146,140) if layer==L['slate'] else jit(tint,.6))
    for a,b in(((e0,e1),(e2,e3)) if not hip else ed):
        a,b=np.array(a),np.array(b); u=b-a; l=np.linalg.norm(u); u/=l; o=np.cross([0,1,0],u)*-1.; o=np.cross(u,[0,1,0]); a=a-[0,.05,0]; b=b-[0,.05,0]
        c=[(0,-.0),(.03,-.09),(.10,-.10),(.13,-.02)]
        for (o0,h0),(o1,h1) in zip(c[:-1],c[1:]): m.b[0].quad([a+o*o0+[0,h0,0],a+o*o1+[0,h1,0],b+o*o1+[0,h1,0],b+o*o0+[0,h0,0]][::-1],[(0,0),(l,0),(l,.1),(0,.1)],*g)
    for p,q in((e0,(0,0)),(e2,(A,B))):
        x,z=W(*q); m.box(((x*.9+p[0]*.1),(z*.9+p[2]*.1)),(1,0),.04,.04,y-3.2,e-.05,*g,top=False)
    return r
def windows_on(m,a,b,ybase,rows,spec,seed,blind=None,skip=()):
    """window quads slightly proud of the wall; the shader pushes the glass back into the reveal"""
    a,b=np.array(a),np.array(b); Lw=np.hypot(*(b-a)); u=(b-a)/Lw; o=np.array([-u[1],u[0]])*-1; o=np.array([u[1]*-1,u[0]]); 
    w,h,sill,sp,kind,mar=spec; n=int((Lw-2*mar+(sp-w))//sp)
    if n<1:
        if Lw>w+.8: n=1
        else: return
    s0=Lw/2-(n-1)*sp/2
    for i in range(n):
        c=s0+i*sp
        if any(abs(c-k)<(w/2+t) for k,t in skip): continue
        for j,yb in enumerate(rows): put_win(m,a+u*(c-w/2),a+u*(c+w/2),yb+sill,h,kind,hash01(seed,i,j))
def put_win(m,p,q,y,h,kind,rnd,tint=(255,255,255),out=.012):
    p,q=np.asarray(p,float),np.asarray(q,float); u=(q-p)/np.hypot(*(q-p)); n=np.array([-u[1],u[0]]); 
    # outward normal in plan for a->b seen left to right from outside
    p=p+n*out; q=q+n*out; w=np.hypot(*(q-p))
    m.b[WIN].quad([(p[0],y,p[1]),(q[0],y,q[1]),(q[0],y+h,q[1]),(p[0],y+h,p[1])],[(0,1),(1,1),(1,0),(0,0)],kind,tint,(1,1,1,1),d1=int(np.clip(w*40,0,255)),d2=int(np.clip(h*40,0,255)),d3=int(rnd*255))
W_PVC,W_PVC3,W_WOOD,W_SHOP,W_STAIR,W_OLD3=0,1,2,3,4,5
def edges(g): 
    n=len(g)
    for i in range(n): yield g[i],g[(i+1)%n]
def poly_top(m,c,y,layer,tint):
    v=np.asarray(c,np.float64); t=earcut.triangulate_float64(v,np.array([len(v)],np.uint32)).reshape(-1,3)
    for a,b,d in t:
        P=[(v[a][0],y,v[a][1]),(v[b][0],y,v[b][1]),(v[d][0],y,v[d][1])]
        if np.cross(np.subtract(P[1],P[0]),np.subtract(P[2],P[0]))[1]<0: P=[P[0],P[2],P[1]]
        m.b[0].tri(P,[(p[0],p[2]) for p in P],layer,tint)
def house(m,b,Hf,far,red,city):
    p=b['g'].simplify(.35); p=p if p.geom_type=='Polygon' and p.area>8 else b['g']; id=b['id']; h=lambda k:hash01(id,k); area=p.area
    ax=frame(p); rc,R=rects(p,ax); g=game(ring(p)); hs=[Hf(x,z) for x,z in g]; y0=min(hs); yf=np.median(hs)
    shed=area<42 or b['cls'] in('garage','farm_auxiliary','shelter'); old=h('old')<(.55 if not red else .42)
    fl=b['fl'] or (1 if shed or old or h('fl')<.62 else 2); fh=2.15 if shed else 2.75 if old else 2.95; base=yf+(.12 if shed else .45); yt=base+fl*fh+(0 if shed else .25)
    if shed: wl,wt=pick([('limestone',(214,204,184)),('plaster_old',(200,194,180)),('planks_raw',(170,160,148)),('brick_red',(200,190,184)),('sheet',pick(SHEET,h('c')))],h('w'))
    elif old: wl,wt=pick([('plaster',pick(PAL_OLD,h('c')))]*5+[('plaster_old',pick(PAL_OLD,h('c')))]*2+[('limestone',(220,208,186))],h('w'))
    else: wl,wt=pick([('plaster_fine',pick(PAL_NEW,h('c')))]*6+[('limestone',(224,212,190)),('brick_red',(206,196,190)),('cladding',(214,204,190))],h('w'))
    wt=jit(wt,h('j'),8); wl=L[wl]
    pl,pt=(L['rubble'],(190,184,176)) if h('p')<.4 else (L['plaster'],jit((132,126,120),h('q'),14)); u=0.
    if far:
        for a,q in edges(g): m.wall(a,q,y0-.3,yt,wl,wt,.8,.9,v0=base)
    else:
        for a,q in edges(g):
            w=np.hypot(*(q-a))
            if not shed:
                m.wall(a,q,y0-.4,base,pl,pt,.55,.95,u0=u,v0=base); m.wall(a,q,base,yt-.5,wl,wt,.88,1.,u0=u,v0=base); m.wall(a,q,yt-.5,yt,wl,wt,1.,.55,u0=u,v0=base)
            else: m.wall(a,q,y0-.4,yt,wl,wt,.65,.85,u0=u,v0=base)
            u+=w
    # roof
    if red: rl,rt=(L['clay_tile'],jit((182,134,114),h('r'),16)) if h('rt')<.35 else (L['metal_tile'],jit(pick(ROOF_T[:2]+ROOF_T[-1:],h('rc')),h('r'),8))
    elif old or shed: rl,rt=(L['slate'],jit((176,172,166),h('r'),16)) if h('rt')<.78 else (L['sheet'],jit(pick(SHEET,h('rc')),h('r'),8))
    else: rl,rt=(L['metal_tile'],jit(pick(ROOF_T,h('rc')),h('r'),8)) if h('rt')<.52 else (L['slate'],jit((170,168,164),h('r'),14))
    pitch=np.radians(14 if shed else 27+9*h('pi')); hip=(h('hip')<.55) and not shed; top=yt
    for r_ in rc:
        d=r_[1]-r_[0]; top=max(top,pitched(m,r_,R,yt,pitch,.22 if shed else .42,rl,rt,hip and min(d)>3,(L['planks_paint'] if h('gb')<.4 and not shed else wl,wt),far))
    if far and shed: return
    # openings
    E=sorted(edges(g),key=lambda e:-np.hypot(*(e[1]-e[0])));
    if shed:
        a,q=E[0]; Lw=np.hypot(*(q-a)); un=(q-a)/Lw; c=a+un*Lw*(.35+.3*h('dx')); 
        gar=b['cls']=='garage' or area>22 and h('gd')<.5; w=2.5 if gar else .9; 
        if Lw>w+.6: door(m,c-un*w/2,c+un*w/2,yf+.02,2.05,'garage' if gar else 'door',h('dv'),jit(pick(SHEET,h('dc')),h('j'),10))
        return
    kind=W_WOOD if old and h('wk')<.45 else W_PVC; spec=(1.25,1.4,.85,2.9,kind,.9) if old else (1.5,1.45,.9,3.3,kind,1.0)
    di=int(h('de')*2.99)%len(E); 
    for i,(a,q) in enumerate(E):
        Lw=np.hypot(*(q-a))
        if Lw<1.9: continue
        un=(q-a)/Lw; sk=[]
        if i==di and Lw>2.4:
            c=Lw*(.3+.4*h('dp')); dw=.98; door(m,a+un*(c-dw/2),a+un*(c+dw/2),base,2.1,'door',h('dv'),jit((130,90,60) if h('dc')<.5 else (214,212,206),h('j'),16)); sk=[(c,.75)]
            nrm=np.array([-un[1],un[0]]); mid=a+un*c
            for s in range(3): m.box(mid+nrm*(.35+.3*(2-s)/1-.0),un,.8,.35+.15*(2-s)*0+.0,y0-.3,base-.16*(2-s)-.02 if s<2 else base-.02,L['concrete'],(190,186,178)) if not far else None
            if not far and h('cn')<.7:
                yc=base+2.45; c0,c1=a+un*(c-.95),a+un*(c+.95); o=nrm*1.15; 
                slope_quad(m,[(c0[0]+o[0],yc-.2,c0[1]+o[1]),(c1[0]+o[0],yc-.2,c1[1]+o[1]),(c1[0],yc+.12,c1[1]),(c0[0],yc+.12,c0[1])],rl,rt)
                m.b[0].quad([(c1[0]+o[0],yc-.24,c1[1]+o[1]),(c0[0]+o[0],yc-.24,c0[1]+o[1]),(c0[0],yc+.08,c0[1]),(c1[0],yc+.08,c1[1])],[(0,0),(2,0),(2,1),(0,1)],L['planks_paint'],(130,110,90),(.6,.6,.45,.45))
                for e_ in(c0,c1): m.box(e_+o*.94,un,.04,.04,yf-.2,yc-.2,L['metal_paint'],(90,84,78),top=False)
        if hash01(id,i,'blind')<.12: continue
        windows_on(m,a,q,base,[base+k*fh for k in range(fl)],spec,(id,i),skip=sk)
    if far: return
    r0=rc[0]; c=(r0[0]*(.6-.2*h('cx'))+r0[1]*(.4+.2*h('cx')))@R; c=(c[0]-SIZE/2,SIZE/2-c[1]); axg=(R[0][0],-R[0][1])
    m.box(c,axg,.24,.24,yt,top+.55+.4*h('ch'),L['brick_red'] if h('cb')<.6 else L['plaster'],(196,186,178)); m.box(c,axg,.30,.30,top+.55+.4*h('ch'),top+.62+.4*h('ch'),L['concrete'],(170,166,160),bottom=True)
def door(m,p,q,y,h,layer,rnd,tint):
    p,q=np.asarray(p,float),np.asarray(q,float); u=(q-p)/np.hypot(*(q-p)); n=np.array([-u[1],u[0]])*.015; p=p+n; q=q+n; v=int(rnd*4)/4
    m.b[0].quad([(p[0],y,p[1]),(q[0],y,q[1]),(q[0],y+h,q[1]),(p[0],y+h,p[1])],[(v,1),(v+.25,1),(v+.25,0),(v,0)],L[layer],tint,(.75,.75,1,1))
def rnd_glaz(h): return W_PVC3 if h<.6 else W_OLD3
def block(m,b,Hf,far,road_dir):
    """multi-storey housing: panel, limestone or new rendered blocks"""
    p=b['g'].simplify(.5); p=p if p.geom_type=='Polygon' else b['g']; id=b['id']; h=lambda k:hash01(id,k); g=game(ring(p)); hs=[Hf(x,z) for x,z in g]; y0=min(hs); yf=np.median(hs)
    fl=int(b['fl'] or 5); fh=2.8 if fl>=5 else 3.0; base=yf+.75; yt=base+fl*fh+.25; new=fl>=10 or h('new')<.22
    st='new' if new else 'panel' if h('st')<(.62 if fl>=9 else .35) else 'limestone' if h('st')<.85 else 'brick'
    wl,wt=dict(new=(L['plaster_fine'],pick(PAL_NEW,h('c'))),panel=(L['panel'],pick([(196,190,178),(188,184,176),(204,194,172),(180,186,186)],h('c'))),limestone=(L['limestone'],(206,192,164)),brick=(L['brick_white'] if h('bw')<.6 else L['brick_red'],(210,204,196)))[st]
    wt2=pick(PAL_NEW,h('c2')); bay=3.2 if st!='limestone' else 3.0; un_=1/bay if st=='panel' else 1; vn=1/fh if st=='panel' else 1
    for ei,(a,q) in enumerate(edges(g)):
        w=np.hypot(*(q-a)); 
        if w<.05: continue
        m.wall(a,q,y0-.4,base,L['plaster'],(128,122,114),.55,.95,v0=base)
        nb=max(1,round(w/bay)); su=(nb/w) if st=='panel' else 1
        m.wall(a,q,base,yt,wl,wt,.95,1.,v0=base,su=su,sv=vn)
        if not far: m.wall(a,q,yt,yt+.55,L['concrete'],(176,172,164),.9,1.,v0=base)
        u=(q-a)/w; n=np.array([-u[1],u[0]]); rows=[base+k*fh for k in range(fl)]
        if w<7: 
            if w>3 and hash01(id,ei)<.5: windows_on(m,a,q,base,rows,(1.4,1.45,.85,3.,W_PVC,.6),(id,ei))
            continue
        end=w<15 and len(g)<=6 and st in('panel','limestone')
        if end and hash01(id,ei,'e')<.65: continue
        side=hash01(id,ei,'side')<.5; ent=max(1,round(w/19)); s=w/nb
        for i in range(nb):
            c=(i+.5)*s; pat=hash01(id,i%6,'pat'); is_ent=side and not end and any(abs(c-(k+.5)*w/ent)<s/2 for k in range(ent))
            if is_ent:
                P=a+u*c; 
                for k in range(fl-1): put_win(m,P-u*.6,P+u*.6,rows[k]+fh*.5+.95,1.1,W_STAIR,hash01(id,i,k))
                door(m,P-u*.75,P+u*.75,base-.55,2.2,'door',h('dv'),jit((96,84,78),hash01(id,i),20))
                if not far: m.box(P+n*.9,u,1.5,.9,base+1.95,base+2.1,L['concrete'],(170,166,158),bottom=True); m.box(P+n*.7,u,1.3,.7,y0-.3,base-.57,L['concrete'],(172,168,160))
                continue
            balc=(pat<.42) and s>2.6 and not end
            for k,yb in enumerate(rows):
                r=hash01(id,ei,i,k); P=a+u*c
                if balc and k>0:
                    bw=min(s*.92,2.9)/2; d=1.05; col=(L['sheet'],jit(pick([(196,190,176),(120,140,150),(160,120,90),(210,208,200),(110,130,110)],hash01(id,i,k,'bc')),r,14)) if r<.5 else (L['concrete'],(182,178,170)); 
                    if far: put_win(m,P-u*bw,P+u*bw,yb+.95,1.45,W_PVC3,r,out=.06); continue
                    m.box(P+n*d/2,u,bw,d/2,yb-.14,yb,L['concrete'],(176,172,164),bottom=True); 
                    A,B_=P-u*bw+n*d,P+u*bw+n*d; A0,B0=P-u*bw,P+u*bw
                    m.wall(A,B_,yb-.02,yb+.98,*col,.9,1.); m.wall(A0,A,yb-.02,yb+.98,*col,.7,1.); m.wall(B_,B0,yb-.02,yb+.98,*col,1.,.7)
                    if hash01(id,ei,i,k,'enc')<.72:
                        gk=rnd_glaz(hash01(id,i,k,'g')); ft=(255,255,255) if gk==W_PVC3 else pick([(200,206,210),(160,150,132),(130,160,170)],hash01(id,i,k,'w'))
                        put_win(m,A,B_,yb+.98,fh-1.12,gk,r,ft); put_win(m,A0,A,yb+.98,fh-1.12,W_PVC,r,ft); put_win(m,B_,B0,yb+.98,fh-1.12,W_PVC,r,ft)
                    else:
                        put_win(m,P-u*.8,P+u*.8,yb+.35,1.95,W_PVC3,r); m.b[0].quad([(A[0],yb+.98,A[1]),(B_[0],yb+.98,B_[1]),(B0[0],yb+.98,B0[1]),(A0[0],yb+.98,A0[1])],[(0,0),(1,0),(1,1),(0,1)],L['concrete'],(70,68,66),(.4,.4,.3,.3))
                    if k==fl-1: m.box(P+n*d/2,u,bw+.05,d/2+.05,yb+fh-.14,yb+fh-.04,L['concrete'],(170,166,158),bottom=True)
                else:
                    shop=k==0 and b.get('shop') and not end; w2=.78 if pat<.75 else .62
                    if shop: put_win(m,P-u*(s/2-.18),P+u*(s/2-.18),yb-.45,2.7,W_SHOP,r)
                    else:
                        put_win(m,P-u*w2,P+u*w2,yb+.85,1.45,W_PVC if hash01(id,ei,i,k,'nw')<.72 else W_WOOD,r)
                        if not far and hash01(id,ei,i,k,'ac')<.13: m.box(P+u*(w2+.42)+n*.18,u,.36,.15,yb+.55,yb+1.1,L['metal_paint'],(214,212,206),bottom=True)
        if b.get('shop') and side and not far: m.box((a+q)/2+n*.35,u,w/2-.4,.35,base+2.35,base+2.95,L['sign'],pick([(150,40,36),(40,80,130),(60,110,70),(190,150,60)],h('sg')),bottom=True)
    poly_top(m,g,yt+(.0 if not far else .3),L['bitumen'],(150,148,144))
    if not far:
        ax=frame(p); axg=(ax[0],-ax[1]); c=p.representative_point(); L2=np.sqrt(p.area)
        q=np.asarray(p.minimum_rotated_rectangle.exterior.coords)[:4]; cc=q.mean(0); ln=max(np.hypot(*(q[1]-q[0])),np.hypot(*(q[2]-q[1])))
        for t in np.arange(-ln/2+9,ln/2-6,20):
            z=cc+ax*t
            if p.buffer(-2.2).contains(shapely.Point(z)): m.box((z[0]-SIZE/2,SIZE/2-z[1]),axg,2.2,1.6,yt,yt+2.3,wl,wt,.8)
def hall(m,b,Hf,far):
    """shops, workshops, schools, kindergartens"""
    p=b['g'].simplify(.5); p=p if p.geom_type=='Polygon' else b['g']; id=b['id']; h=lambda k:hash01(id,k); g=game(ring(p)); hs=[Hf(x,z) for x,z in g]; y0=min(hs); yf=np.median(hs); sch=b['cls'] in('school','kindergarten','college','hospital')
    fl=b['fl'] or (2 if sch else 1 if p.area<900 else 2 if h('fl')<.4 else 1); fh=3.3; base=yf+(.6 if sch else .15); yt=base+fl*fh+(.3 if sch else 1.2*h('x')+.4)
    fl=min(fl,5) if not sch else fl
    if sch: wl,wt=pick([(L['plaster_fine'],(214,194,150)),(L['limestone'],(208,196,170)),(L['plaster_fine'],(196,204,204))],h('w'))
    else: wl,wt=pick([(L['sheet'],(190,190,186)),(L['plaster_fine'],pick(PAL_NEW,h('c'))),(L['sheet'],(120,132,146)),(L['brick_white'],(208,202,194)),(L['cladding'],(170,168,164))],h('w'))
    for ei,(a,q) in enumerate(edges(g)):
        w=np.hypot(*(q-a))
        if w<.05: continue
        m.wall(a,q,y0-.4,base,L['plaster'],(120,116,110),.55,.95,v0=base); m.wall(a,q,base,yt,wl,wt,.92,1.,v0=base)
        if not far: m.wall(a,q,yt,yt+.45,L['metal_paint'],(140,140,138),v0=base)
        u=(q-a)/w; n=np.array([-u[1],u[0]])
        if w<4: continue
        rows=[base+k*fh for k in range(fl)]
        if sch: windows_on(m,a,q,base,rows,(2.0,1.8,.85,2.9,W_PVC3,.8),(id,ei))
        elif hash01(id,ei,'sh')<.45:
            nb=max(1,int(w/3.4)); s=w/nb
            for i in range(nb): c=a+u*(i+.5)*s; put_win(m,c-u*(s/2-.2),c+u*(s/2-.2),base+.12,2.5,W_SHOP,hash01(id,ei,i))
            if fl>1: windows_on(m,a,q,base,rows[1:],(1.8,1.5,.9,3.2,W_PVC3,.8),(id,ei))
            if not far: m.box((a+q)/2+n*.08,u,min(w/2-.5,5),.08,base+2.75,base+3.55,L['sign'],pick([(160,40,36),(36,84,140),(56,116,70),(196,150,50),(40,40,44)],hash01(id,ei,'sc')))
        elif hash01(id,ei,'gt')<.5: c=a+u*w*.5; door(m,c-u*1.7,c+u*1.7,base,3.0,'garage',h('gv'),pick(SHEET,h('gc')))
        else: windows_on(m,a,q,base,rows,(1.6,1.1,1.5,3.6,W_PVC3,1.),(id,ei))
    poly_top(m,g,yt+.02,L['bitumen'],(150,148,144))
def garages(m,b,Hf,far):
    p=b['g'].minimum_rotated_rectangle; ax=frame(p); c=ring(p); g=game(c); hs=[Hf(x,z) for x,z in g]; y0=min(hs); yf=np.median(hs); yt=yf+2.55; id=b['id']
    for a,q in edges(g):
        w=np.hypot(*(q-a)); m.wall(a,q,y0-.4,yt,L['limestone'] if hash01(id)<.5 else L['brick_white'],(196,188,172),.6,1.)
        if w>8 or w>np.sqrt(p.area):
            u=(q-a)/w; n=max(1,int(w/3.3)); s=w/n
            for i in range(n): cc=a+u*(i+.5)*s; door(m,cc-u*1.25,cc+u*1.25,yf,2.15,'garage',hash01(id,i),jit(pick([(96,70,58),(70,86,76),(110,60,50),(120,120,116),(76,84,98)],hash01(id,i,'c')),hash01(id,i,'j'),14))
    poly_top(m,g,yt+.12,L['bitumen'],(140,138,134))
    if not far:
        for a,q in edges(g): m.wall(a,q,yt,yt+.13,L['concrete'],(150,146,140))
def church(m,b,Hf,far):
    p=b['g']; ax=frame(p); q=np.asarray(p.minimum_rotated_rectangle.exterior.coords)[:4]; cc=q.mean(0); s=sorted((np.hypot(*(q[1]-q[0])),np.hypot(*(q[2]-q[1])))); g=game(ring(p.simplify(.4))); hs=[Hf(x,z) for x,z in g]; y0,yf=min(hs),np.median(hs); base=yf+.5; yt=base+5.6; wh=(232,228,218)
    for a,e in edges(g):
        m.wall(a,e,y0-.4,base,L['rubble'],(180,176,170),.6,1.); m.wall(a,e,base,yt,L['plaster'],wh,.9,.9,v0=base); windows_on(m,a,e,base,[base],(.9,2.2,1.4,3.6,W_STAIR,1.2),(b['id'],))
    rc,R=rects(p,ax,3); [pitched(m,r,R,yt,np.radians(36),.4,L['metal_tile'],(110,118,112),True,(L['plaster'],wh),far) for r in rc]
    def tower(c,r,y1,dome):
        n=8; P=[(c[0]+r*np.cos(i*2*np.pi/n+.39),c[1]-r*np.sin(i*2*np.pi/n+.39)) for i in range(n)]
        for i in range(n): m.wall(P[i],P[(i+1)%n],base,y1,L['plaster'],wh,.9,1.); put_win(m,*[np.array(P[i])*(1-t)+np.array(P[(i+1)%n])*t for t in(.3,.7)],y1-2.6,1.9,W_STAIR,.3)
        prof=[(1.12,0),(1.12,.12),(.86,.3),(.98,.75),(1.02,1.2),(.86,1.7),(.5,2.15),(.18,2.55),(.07,3.0),(.05,3.6)]; N=16; ring_=lambda q_,k:(c[0]+r*q_[0]*np.cos(k*2*np.pi/N),y1+q_[1]*r*.85,c[1]-r*q_[0]*np.sin(k*2*np.pi/N))
        for u_,v_ in zip(prof[:-1],prof[1:]):
            for k in range(N): m.b[0].quad([ring_(u_,k),ring_(u_,k+1),ring_(v_,k+1),ring_(v_,k)],[(0,0),(.4,0),(.4,.4),(0,.4)],L['metal_paint'],dome)
        yy=y1+3.6*r*.85; m.box(c,(1,0),.04,.04,yy-.2,yy+1.3,L['metal_paint'],(212,170,70)); m.box(c,(1,0),.36,.04,yy+.75,yy+.83,L['metal_paint'],(212,170,70),bottom=True)
    G=lambda v:(v[0]-SIZE/2,SIZE/2-v[1]); tower(G(cc+ax*s[1]*.36),min(2.3,s[0]*.33),yt+6.5,(150,160,150)); tower(G(cc-ax*s[1]*.12),min(3.0,s[0]*.4),yt+4.2,(150,160,150))
def build(m,b,Hf,far,red,city):
    a=b['g'].area; c=b['cls']; fl=b['fl'] or 0
    if c in('church','cathedral','chapel') or b['sub']=='religious': return church(m,b,Hf,far)
    if c in('garages',): return garages(m,b,Hf,far)
    if c in('roof','shelter','carport','canopy') and a<60: return house(m,b,Hf,far,red,city)
    if (c in('apartments','residential','dormitory') and fl>=3) or (fl>=4 and c not in('school','commercial','industrial','retail','office','hospital','kindergarten','college')): return block(m,b,Hf,far,None)
    if c=='apartments' and a>140: b=dict(b,fl=fl or 5); return block(m,b,Hf,far,None)
    if c in('commercial','industrial','retail','office','school','kindergarten','college','hospital','warehouse','supermarket','public','government','service') or a>420: return hall(m,b,Hf,far)
    return house(m,b,Hf,far,red,city)
