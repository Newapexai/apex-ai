"""Mesh kit for the vehicles. Space: x right, y up, z back (the machine points to -z), metres, ground at y=0.
Parts are built as raw faces and get area-weighted smooth normals across soft edges only, so bevels catch the light."""
import numpy as np, struct, os
import mapbox_earcut as earcut, shapely
from shapely.geometry import Polygon
GAME=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','game')
A=lambda *a:np.array(a,float)
def nrm(v): v=np.asarray(v,float); return v/np.maximum(np.linalg.norm(v,axis=-1,keepdims=True),1e-12)
def rot(axis,ang):
    x,y,z=nrm(axis); c,s=np.cos(ang),np.sin(ang); C=1-c
    return np.array([[c+x*x*C,x*y*C-z*s,x*z*C+y*s],[y*x*C+z*s,c+y*y*C,y*z*C-x*s],[z*x*C-y*s,z*y*C+x*s,c+z*z*C]])
def basis(d,up=(0,1,0)):
    """columns: side, up', direction"""
    d=nrm(d); up=np.asarray(up,float); up=up if abs(d@nrm(up))<.97 else A(0,0,1) if abs(d[2])<.9 else A(1,0,0); s=nrm(np.cross(up,d)); return np.c_[s,np.cross(d,s),d]
def smooth_path(p,n=8):
    p=np.asarray(p,float)
    if len(p)<3: return p
    q=np.r_[[2*p[0]-p[1]],p,[2*p[-1]-p[-2]]]; o=[]
    for i in range(1,len(q)-2):
        a,b,c,d=q[i-1:i+3]
        for t in np.arange(n)/n: o.append(.5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t**3))
    return np.array(o+[p[-1]])
def round_poly(P,r,n=4):
    """fillet corners of a polygon; r scalar or per-vertex"""
    P=np.asarray(P,float); m=len(P); r=np.broadcast_to(r,(m,)); o=[]
    for i in range(m):
        a,b,c=P[i-1],P[i],P[(i+1)%m]; u,v=a-b,c-b; lu,lv=np.linalg.norm(u),np.linalg.norm(v)
        if r[i]<=0 or lu<1e-9 or lv<1e-9: o.append(b); continue
        u/=lu; v/=lv; co=np.clip(u@v,-1,1); th=np.arccos(co)
        if th>3.0: o.append(b); continue
        t=min(r[i]/np.tan(th/2),lu*.48,lv*.48); p,q=b+u*t,b+v*t
        for k in range(n+1): s=k/n; o.append((1-s)**2*p+2*s*(1-s)*b+s*s*q)
    return np.array(o)
def area2(P): x,y=np.asarray(P).T; return np.dot(x,np.roll(y,-1))-np.dot(y,np.roll(x,-1))
def offset(P,d):
    """mitred inward offset of a counter-clockwise ring keeping the vertex count"""
    e=nrm(np.roll(P,-1,0)-P); n=np.c_[-e[:,1],e[:,0]]; n0=np.roll(n,1,0); m=n+n0; k=1/np.maximum((m*m).sum(1)/2,.35); return P+m*k[:,None]*d
def tri(rings):
    v=np.concatenate(rings); e=np.cumsum([len(r) for r in rings]).astype(np.uint32); return earcut.triangulate_float64(v,e).reshape(-1,3)
class Part:
    def __init__(s): s.v=[]; s.f=[]; s.u=[]; s.k=0
    def add(s,v,f,uv=None):
        v=np.asarray(v,float); s.v.append(v); s.f.append(np.asarray(f,int).reshape(-1,3)+s.k); s.u.append(np.zeros((len(v),2)) if uv is None else np.asarray(uv,float)); s.k+=len(v); return s
    def quads(s,v,q,uv=None): q=np.asarray(q,int).reshape(-1,4); return s.add(v,np.r_[q[:,[0,1,2]],q[:,[0,2,3]]],uv)
    def xf(s,R=None,t=(0,0,0)):
        for i in range(len(s.v)): s.v[i]=(s.v[i]@np.asarray(R).T if R is not None else s.v[i])+np.asarray(t,float)
        if R is not None and np.linalg.det(R)<0: s.f=[f[:,::-1] for f in s.f]
        return s
    def join(s,o): 
        for v,f,u in zip(o.v,o.f,o.u): s.v.append(v); s.f.append(f+s.k); s.u.append(u)
        s.k+=o.k; return s
def plate(poly,x0,x1,b=.0015,holes=(),seg=2):
    """profile in (z,y) extruded from x0 to x1 with rounded edges"""
    P=[np.asarray(poly,float)]+[np.asarray(h,float) for h in holes]; P=[p if (area2(p)>0)==(i==0) else p[::-1] for i,p in enumerate(P)]; b=min(b,(x1-x0)*.49); m=Part(); rings=[]
    prof=[(b*(1-np.sin(t)),b*(1-np.cos(t))) for t in np.linspace(np.pi/2,0,seg+1)]   # inset, depth from face
    prof=[(b*(1-np.cos(t)),b*(1-np.sin(t))) for t in np.linspace(0,np.pi/2,seg+1)][::-1]   # face edge first
    lev=[(i,x0+d) for i,d in prof]+[(i,x1-d) for i,d in prof[::-1]]
    for p in P:
        V=[];n=len(p)
        for ins,x in lev: q=offset(p,ins) if ins>0 else p; V.append(np.c_[np.full(n,x),q[:,1],q[:,0]])
        V=np.concatenate(V); Q=[]
        for l in range(len(lev)-1):
            i=np.arange(n); j=(i+1)%n; Q.append(np.c_[l*n+i,(l+1)*n+i,(l+1)*n+j,l*n+j])
        m.quads(V,np.concatenate(Q))
    f=tri([offset(p,prof[0][0]) if prof[0][0]>0 else p for p in P]); c=np.concatenate([offset(p,prof[0][0]) if prof[0][0]>0 else p for p in P])
    e1,e2=c[f[:,1]]-c[f[:,0]],c[f[:,2]]-c[f[:,0]]; a2=e1[:,0]*e2[:,1]-e1[:,1]*e2[:,0]; f=np.where((a2>0)[:,None],f,f[:,::-1])
    m.add(np.c_[np.full(len(c),x0),c[:,1],c[:,0]],f); m.add(np.c_[np.full(len(c),x1),c[:,1],c[:,0]],f[:,::-1])
    # orientation check: plan (z,y) with x normal
    return fix(m)
def fix(m):
    """outward winding by signed volume"""
    v=np.concatenate(m.v); f=np.concatenate(m.f); 
    if np.einsum('ij,ij->i',v[f[:,0]]-v.mean(0),np.cross(v[f[:,1]]-v.mean(0),v[f[:,2]]-v.mean(0))).sum()<0: m.f=[g[:,::-1] for g in m.f]
    return m
def face(m,d):
    """turns an open sheet towards direction d"""
    v=np.concatenate(m.v); f=np.concatenate(m.f)
    if (np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]).sum(0)@np.asarray(d,float))<0: m.f=[g[:,::-1] for g in m.f]
    return m
def tube(path,r,n=12,caps=True,smooth=0,flat=1.,up=(0,1,0),uvs=1.):
    """swept round (or oval) section; r scalar or per point"""
    p=smooth_path(path,smooth) if smooth else np.asarray(path,float); K=len(p); r=np.interp(np.linspace(0,1,K),np.linspace(0,1,len(np.atleast_1d(r))),np.atleast_1d(r)); d=nrm(np.gradient(p,axis=0)); B=basis(d[0],up); s=B[:,0]; V=[];U=[]; a=np.arange(n)/n*2*np.pi; L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
    for k in range(K): s=nrm(s-d[k]*(s@d[k])); t=np.cross(d[k],s); V.append(p[k]+r[k]*(np.cos(a)[:,None]*s+np.sin(a)[:,None]*t*flat)); U.append(np.c_[a/(2*np.pi),np.full(n,L[k]*uvs)])
    return loft(V,caps,U)
def loft(R,caps=True,U=None,close=True):
    n=len(R[0]); K=len(R); m=Part(); i=np.arange(n if close else n-1); j=(i+1)%n; Q=np.concatenate([np.c_[k*n+i,k*n+j,(k+1)*n+j,(k+1)*n+i] for k in range(K-1)]); m.quads(np.concatenate(R),Q,None if U is None else np.concatenate(U))
    if caps:
        for k,fl in((0,True),(K-1,False)): c=R[k].mean(0); V=np.r_[R[k],[c]]; f=np.c_[i,j,np.full(len(i),n)]; m.add(V,f[:,::-1] if fl else f)
    return fix(m) if caps else m
def lathe(prof,c=(0,0,0),axis=(1,0,0),n=32,a0=0.,sweep=2*np.pi):
    """profile [(radius, height along axis)]"""
    B=basis(axis,(0,1,0)); full=abs(sweep-2*np.pi)<1e-6; N=n if full else n+1; a=a0+np.arange(N)/n*sweep; P=np.asarray(prof,float); V=np.concatenate([np.asarray(c)+B[:,2]*h+r*(np.cos(a)[:,None]*B[:,0]+np.sin(a)[:,None]*B[:,1]) for r,h in P]); i=np.arange(n); j=(i+1)%N; m=Part(); U=np.concatenate([np.c_[a/(2*np.pi),np.full(N,k/(len(P)-1))] for k in range(len(P))])
    m.quads(V,np.concatenate([np.c_[k*N+i,k*N+j,(k+1)*N+j,(k+1)*N+i] for k in range(len(P)-1)]),U)
    v=np.concatenate(m.v); f=np.concatenate(m.f)
    # orient away from the profile's own inside: profile given with material on the left when walking up
    return m
def cyl(c,axis,r,h,b=.001,n=24): return fix(lathe([(0,-h/2),(r-b,-h/2),(r,-h/2+b),(r,h/2-b),(r-b,h/2),(0,h/2)],c,axis,n))
def ring(c,axis,r0,r1,h,b=.0008,n=32): return fix(lathe([(r0,-h/2+b),(r0+b,-h/2),(r1-b,-h/2),(r1,-h/2+b),(r1,h/2-b),(r1-b,h/2),(r0+b,h/2),(r0,h/2-b),(r0,-h/2+b)],c,axis,n))
def rbox(c,s,b=.003,R=None,r=0.):
    """rounded box; r rounds the outline seen along x"""
    x,y,z=np.asarray(s)/2; P=A((-z,-y),(z,-y),(z,y),(-z,y)); P=round_poly(P,r) if r>0 else P; return plate(P,-x,x,b).xf(R,c)
def ball(c,r,n=16,sq=(1,1,1)):
    t=np.linspace(0,np.pi,n//2+1); m=fix(lathe([(np.sin(k)*r,-np.cos(k)*r) for k in t],(0,0,0),(0,1,0),n)); return m.xf(np.diag(np.asarray(sq,float)),c)
def bolt(c,axis,r=.005,h=None,kind='hex'):
    """socket-head or dome screw with a hex recess"""
    h=h or r*.9; d=r*.45; pr=[(r*1.0,-.002),(r*1.0,h*.75),(r*.86,h),(r*.55,h)] if kind=='hex' else [(r*1.05,-.002),(r*1.05,h*.2),(r*.85,h*.7),(r*.55,h*.8)]
    m=lathe(pr,(0,0,0),(0,0,1),14); m=Part().join(m); ph=np.arange(6)/6*2*np.pi; o=np.arange(14)/14*2*np.pi
    m.join(lathe([(r*.55,pr[-1][1]),(r*.50,pr[-1][1]),(r*.50,pr[-1][1]-d),(0,pr[-1][1]-d)],(0,0,0),(0,0,1),6)); v=np.concatenate(m.v); f=np.concatenate(m.f)
    n=np.cross(v[f[0,1]]-v[f[0,0]],v[f[0,2]]-v[f[0,0]]); cc=v[f[0]].mean(0); 
    if n[:2]@cc[:2]<0: m.f=[g[:,::-1] for g in m.f]
    return m.xf(basis(axis),c)
def spring(p0,p1,R,r,turns,n=8,seg=14):
    p0,p1=np.asarray(p0,float),np.asarray(p1,float); B=basis(p1-p0); L=np.linalg.norm(p1-p0); t=np.linspace(0,1,int(turns*seg)+1); a=t*turns*2*np.pi; e=np.clip(t*turns/1.0,0,1)*.0; P=np.c_[np.cos(a)*R,np.sin(a)*R,t*L]@B.T+p0; return tube(P,r,n)
class Model:
    def __init__(s,mats): s.mats=mats; s.nodes={}; s.pivot={}; s.marks={}
    def add(s,node,mat,part,sm=38.):
        s.nodes.setdefault(node,[]).append((s.mats.index(mat),part,sm)); return part
    def mirror(s,node,mat,part,sm=38.):
        """adds the part and its mirror image across the centre plane"""
        s.add(node,mat,part,sm); q=Part(); q.v=[v*[-1,1,1] for v in part.v]; q.f=[f[:,::-1] for f in part.f]; q.u=[u.copy() for u in part.u]; q.k=part.k; s.add(node,mat,q,sm)
    def finish(s,node):
        P=[];N=[];U=[];M=[];I=[];k=0
        for mi,part,sm in s.nodes[node]:
            v,n,u,f=soften(np.concatenate(part.v),np.concatenate(part.f),np.concatenate(part.u),sm); P.append(v);N.append(n);U.append(u);M.append(np.full(len(v),mi));I.append(f+k);k+=len(v)
        return tuple(np.concatenate(x) for x in(P,N,U,M,I))
def soften(v,f,u,ang):
    a,b,c=v[f[:,0]],v[f[:,1]],v[f[:,2]]; fn=np.cross(b-a,c-a); ar=np.linalg.norm(fn,axis=1); ok=ar>1e-14; f=f[ok]; fn=fn[ok]; ar=ar[ok]; un=fn/ar[:,None]
    key=np.round(v*2e5).astype(np.int64); _,w=np.unique(key,axis=0,return_inverse=True); w=w.ravel(); cv=f.ravel(); cw=w[cv]; cf=np.repeat(np.arange(len(f)),3); o=np.argsort(cw,kind='stable'); st=np.searchsorted(cw[o],np.arange(w.max()+2)); cnt=np.diff(st)
    e=cnt[cw]; rep=np.repeat(np.arange(len(cv)),e); base=st[cw]; idx=np.arange(e.sum())-np.repeat(np.cumsum(e)-e,e); oth=o[base[rep]+idx]; fa,fb=cf[rep],cf[oth]; keep=(un[fa]*un[fb]).sum(1)>np.cos(np.radians(ang)); n=np.zeros((len(cv),3)); np.add.at(n,rep[keep],fn[fb[keep]]); n=nrm(n)
    full=np.c_[cw,np.round(n*400).astype(np.int64),np.round(u[cv]*1e5).astype(np.int64)]; _,first,inv=np.unique(full,axis=0,return_index=True,return_inverse=True); return v[cv[first]],n[first],u[cv[first]],inv.ravel().reshape(-1,3)
def ao_bake(meshes,rays=40,dist=.22):
    """ambient occlusion per vertex; meshes: list of (P,N,I) in one common space; returns list of arrays"""
    import bpy; from mathutils.bvhtree import BVHTree; from multiprocessing import Pool
    global _B
    V=np.concatenate([m[0] for m in meshes]); off=np.cumsum([0]+[len(m[0]) for m in meshes]); F=np.concatenate([m[2]+o for m,o in zip(meshes,off)]); N=np.concatenate([m[1] for m in meshes]); _B=BVHTree.FromPolygons(V.tolist(),F.tolist(),epsilon=0.)
    key=np.round(np.c_[V*700,N*3]).astype(np.int64); _,fi,inv=np.unique(key,axis=0,return_index=True,return_inverse=True); g=np.random.default_rng(1); z=1-(np.arange(rays)+.5)/rays; ph=np.arange(rays)*2.39996; D=np.c_[np.cos(ph)*np.sqrt(1-z*z),np.sin(ph)*np.sqrt(1-z*z),z]
    jobs=[(V[c],N[c],D,dist) for c in np.array_split(fi,16)]
    with Pool(4) as p: r=np.concatenate(p.map(_ao,jobs))
    a=r[inv.ravel()]; return [a[off[i]:off[i+1]] for i in range(len(meshes))]
def _ao(j):
    V,N,D,dist=j; o=np.empty(len(V)); 
    for i in range(len(V)):
        B=basis(N[i]); d=D@B.T; p=V[i]+N[i]*.0012; s=0.; w=0.
        for k in range(len(d)):
            c=D[k,2]; w+=c; h=_B.ray_cast(p.tolist(),d[k].tolist(),dist)
            if h[0] is None: s+=c
            else: s+=c*(h[3]/dist)**1.0*.75
        o[i]=s/w
    return o
def write(model,name,ao=True):
    """file: i32 nodes; per node: 32-byte name, pivot 3f, i32 nv, ni, pos, normal, uv, custom u8x4 (material, ao, 0, 0), index"""
    names=list(model.nodes); data={n:model.finish(n) for n in names}; A_=ao_bake([(data[n][0],data[n][1],data[n][4]) for n in names]) if ao else [np.ones(len(data[n][0])) for n in names]; b=struct.pack('<i',len(names)); tot=0
    for n,a in zip(names,A_):
        P,N,U,M,I=data[n]; pv=np.asarray(model.pivot.get(n,(0,0,0)),float); c=np.zeros((len(P),4),np.uint8); c[:,0]=M; c[:,1]=np.clip(a*255,0,255); I=I[:,[0,2,1]]   # the engine wants clockwise triangles
        b+=n.encode().ljust(32,b'\0')+pv.astype('<f4').tobytes()+struct.pack('<ii',len(P),I.size)+(P-pv).astype('<f4').tobytes()+N.astype('<f4').tobytes()+U.astype('<f4').tobytes()+c.tobytes()+I.astype('<i4').tobytes(); tot+=len(I)
        print(f'{n}:{len(I)}',end=' ')
    b+=struct.pack('<i',len(model.marks))+b''.join(k.encode().ljust(32,b'\0')+np.asarray(v,'<f4').tobytes() for k,v in model.marks.items()); os.makedirs(GAME+'/models',exist_ok=True); open(f'{GAME}/models/{name}.bin','wb').write(b); print(f'| {name} tris {tot} MB {len(b)/1e6:.2f}')
# ---- shared parts
MATS=['paint','paint2','black','black_gloss','rubber','alu','steel','gold','chrome','orange','yellow','white','grey','red','glass','display','lamp','tail','seat','grip','tread','rim','cable','deck','darkmetal','glow','reflector','decal','cloth','leather','orange_plastic','brake']
def rodz(p0,p1,r,n=12,b=0): return tube([p0,p1],r,n)
def screw_row(M,node,pts,axis,r,mat='steel'):
    for p in pts: M.add(node,mat,bolt(p,axis,r))
def hub_bolts(M,node,c,R,n,r,side,mat='steel',a0=0.):
    for k in range(n): a=a0+k/n*2*np.pi; M.add(node,mat,bolt(np.asarray(c)+[0,R*np.cos(a),R*np.sin(a)],(side,0,0),r))
def tyre(R,W,rim,shoulder=.45,n=72,m=14):
    """cross-section profile of a pneumatic tyre: returns list (r,x) around from left bead to right bead"""
    a=np.linspace(-1,1,m*2+1); H=R-rim; return [(rim+H*np.clip(1-abs(t)**(2.6),0,1)**.62,W/2*np.sign(t)*(1-(1-min(1,abs(t)*1.18))**2.0)*(1.0 if abs(t)<.85 else 1-(abs(t)-.85)*1.6)) for t in a]
def knob(R,x,ang,size,h,tilt,c,b=.0012,sh=.8):
    """tread block standing on the tyre at (x, angle)"""
    l,w=size; P=round_poly(A((-w/2,-l/2),(w/2,-l/2),(w/2*sh,l/2),(-w/2*sh,l/2)),.0015,1); m=plate(P,-h*.6,h,b,seg=1)       # local x is outward
    T=np.c_[A(np.sin(tilt),np.cos(tilt),0),A(0,0,1),A(np.cos(tilt),-np.sin(tilt),0)]                                              # outward, along the tread, across
    m.xf(np.c_[T[:,0],T[:,1],T[:,2]]); m.xf(None,(x,R,0)); return fix(m.xf(rot((1,0,0),ang))).xf(None,c)
def disc(M,node,c,R,r0,arms=6,side=1,th=.0022,mat='brake',holes=36,wave=.02):
    a=np.arange(240)/240*2*np.pi; o=np.c_[np.cos(a),np.sin(a)]*(R*(1-wave*.5+wave*.5*np.cos(a*arms*3)))[:,None]; H=[]; ri=R*.80
    for k in range(arms):      # windows between swept arms
        a0=k/arms*2*np.pi; w=2*np.pi/arms; q=[]; 
        for t in np.linspace(.09,.91,9): q.append((a0+w*t+.42,ri))
        for t in np.linspace(.85,.15,6): q.append((a0+w*t,r0*1.28))
        H.append(round_poly([(np.cos(x)*y,np.sin(x)*y) for x,y in q],.003,2))
    for k in range(holes): x=k/holes*2*np.pi; rr=R*(.86+.055*(k%2)); H.append([(np.cos(x)*rr+np.cos(t)*.0026,np.sin(x)*rr+np.sin(t)*.0026) for t in np.arange(8)/8*2*np.pi])
    H.append([(np.cos(t)*r0*.72,np.sin(t)*r0*.72) for t in np.arange(24)/24*2*np.pi]); M.add(node,mat,plate(o,-th/2,th/2,.0003,H,1).xf(None,c),25)
    hub_bolts(M,node,np.asarray(c)+[side*th/2,0,0],r0*.98,arms,.0042,side,'darkmetal')
def lever(M,node,pts,w,t,mat='black'):
    """flat brake lever swept along pts"""
    p=smooth_path(pts,6); d=nrm(np.gradient(p,axis=0)); K=len(p); W=np.interp(np.linspace(0,1,K),np.linspace(0,1,len(w)),w); V=[]; a=np.arange(12)/12*2*np.pi
    for k in range(K): s=nrm(np.cross((0,1,0),d[k])); u=np.cross(d[k],s); V.append(p[k]+(np.sign(np.cos(a))*np.abs(np.cos(a))**.6*W[k]/2)[:,None]*s+(np.sign(np.sin(a))*np.abs(np.sin(a))**.6*t/2)[:,None]*u)
    e=p[-1]; M.add(node,mat,loft(V),60); M.add(node,mat,ball(e,W[-1]*.62,12),60)
def grip(M,node,p0,p1,r,style,mat='grip'):
    p0,p1=np.asarray(p0,float),np.asarray(p1,float); L=np.linalg.norm(p1-p0); d=(p1-p0)/L; B=basis(d); pr=[]
    if style=='moto':
        pr=[(.0,-.001),(r*1.75,0),(r*1.75,.004),(r*1.15,.007)]; k=int(L/.0042); 
        for i in range(2,k-2): h=i*.0042; pr+=[(r*1.02,h),(r*1.10,h+.0008),(r*1.10,h+.0024),(r*1.02,h+.0032)]
        pr+=[(r*1.12,L-.008),(r*1.12,L-.002),(r*1.02,L),(0,L)]; M.add(node,mat,fix(lathe(pr,p0,d,28)),30)
    elif style=='block':
        M.add(node,mat,fix(lathe([(0,0),(r*1.22,0),(r*1.22,.005),(r*1.04,.007),(r*1.04,L-.007),(r*1.2,L-.005),(r*1.2,L),(0,L)],p0,d,28)),30); nr=14; nl=int(L/.0095)
        for i in range(1,nl):
            for j in range(nr):
                a=(j+.5*(i%2))/nr*2*np.pi; o=B[:,0]*np.cos(a)+B[:,1]*np.sin(a); T=np.c_[o,np.cross(d,o),d]; M.add(node,mat,rbox((0,0,0),(.0032,r*2*np.pi/nr*.80,.0072),.0007).xf(T,p0+d*(i*.0095)+o*(r*1.04+.0008)),30)
    else:      # winged ergonomic grip
        R=[]; 
        for t in np.linspace(0,1,22):
            a=np.arange(28)/28*2*np.pi; w=np.clip((t-.42)/.5,0,1)**1.4; rr=r*(1.08+.10*np.sin(t*np.pi)); x=np.cos(a)*rr; y=np.sin(a)*rr; back=np.clip(np.cos(a),0,1)**1.5; x=x+back*w*r*1.9; y=y*(1-.35*w*back); R.append(p0+d*(t*L)+B[:,0]*x[:,None]*0+(np.outer(x,A(0,.10,1))+np.outer(y,A(0,1,-.10))))
        R.append((R[-1]-R[-1].mean(0))*.80+R[-1].mean(0)+d*.0035)
        M.add(node,mat,loft(R),50); M.add(node,'black',ring(p0+d*.004,d,r*1.0,r*1.42,.008)); M.add(node,'black',cyl(p1,d,r*1.15,.006))
def cable(M,node,pts,r=.0024,mat='cable'): M.add(node,mat,tube(pts,r,8,smooth=6),60)
def quad(c,u,v,uv=(0,0,1,1)):
    """decal rectangle: centre, half vectors, atlas rect"""
    c,u,v=A(*c),A(*u),A(*v); a,b,w,h=uv; m=Part(); m.quads([c-u-v,c+u-v,c+u+v,c-u+v],[[0,1,2,3]],[(a,b+h),(a+w,b+h),(a+w,b),(a,b)]); return m
