"""Mesh buffers and the material layer table shared with building.gdshader."""
import numpy as np
LAYERS=['plaster','plaster_fine','plaster_old','limestone','brick_red','brick_white','panel','concrete','slate','metal_tile','sheet','clay_tile','bitumen','planks_paint','planks_raw','metal_paint','metal_rust','fence_concrete','rubble','cladding','kerb','paving','glass','door','garage','sign','railing','chainlink','picket']
L={n:i for i,n in enumerate(LAYERS)}
OPAQUE,CUT,WIN=0,1,2
def lin(c): return tuple(int(v) for v in c)
class Buf:
    def __init__(s): s.p=[];s.n=[];s.uv=[];s.c=[];s.d=[]; s.cnt=0; s.idx=[]
    def quad(s,P,uv,layer,tint=(255,255,255),ao=(1,1,1,1),d2=0,d3=0,d1=0,n=None):
        """corners counter-clockwise seen from outside"""
        P=np.asarray(P,float)
        if n is None:
            n=np.cross(P[1]-P[0],P[3]-P[0]); l=np.linalg.norm(n)
            if l<1e-9: n=np.cross(P[2]-P[1],P[3]-P[1]); l=np.linalg.norm(n)
            if l<1e-9: return
            n=n/l
        k=s.cnt; s.p.append(P); s.n.append(np.repeat([n],4,0)); s.uv.append(uv)
        s.c.append([(tint[0],tint[1],tint[2],int(a*255)) for a in ao]); s.d.append([(layer,d1,d2,d3)]*4); s.idx+= [k,k+2,k+1,k,k+3,k+2]; s.cnt+=4       # Godot front faces are clockwise
    def tri(s,P,uv,layer,tint=(255,255,255),ao=(1,1,1),d1=0,d2=0,d3=0):
        P=np.asarray(P,float); n=np.cross(P[1]-P[0],P[2]-P[0]); l=np.linalg.norm(n)
        if l<1e-9: return
        n=n/l; k=s.cnt; s.p.append(P); s.n.append(np.repeat([n],3,0)); s.uv.append(uv); s.c.append([(tint[0],tint[1],tint[2],int(a*255)) for a in ao]); s.d.append([(layer,d1,d2,d3)]*3); s.idx+=[k,k+2,k+1]; s.cnt+=3
    def arrays(s):
        if not s.cnt: return None
        return (np.concatenate(s.p).round(3).astype('<f4'),np.concatenate(s.n).round(3).astype('<f4'),np.concatenate([np.asarray(u,float).reshape(-1,2) for u in s.uv]).round(3).astype('<f4'),
                np.concatenate([np.asarray(c,np.uint8) for c in s.c]),np.concatenate([np.asarray(c,np.uint8) for c in s.d]),np.asarray(s.idx,'<i4'))
class Mesh:
    def __init__(s): s.b=[Buf(),Buf(),Buf()]
    def wall(s,a,b,y0,y1,layer,tint,ao0=1.,ao1=1.,u0=0.,buf=0,v0=None,y0b=None,y1b=None,d2=0,d3=0,su=1.,sv=1.):
        """vertical quad; a->b runs left to right seen from outside; plan points are (x,z)"""
        W=np.hypot(b[0]-a[0],b[1]-a[1]); y0b=y0 if y0b is None else y0b; y1b=y1 if y1b is None else y1b; v=y0 if v0 is None else v0
        s.b[buf].quad([(a[0],y0,a[1]),(b[0],y0b,b[1]),(b[0],y1b,b[1]),(a[0],y1,a[1])],[(u0*su,-(y0-v)*sv),((u0+W)*su,-(y0b-v)*sv),((u0+W)*su,-(y1b-v)*sv),(u0*su,-(y1-v)*sv)],layer,tint,(ao0,ao0,ao1,ao1),d2=d2,d3=d3)
    def box(s,c,ax,hx,hz,y0,y1,layer,tint,ao0=1.,top=True,bottom=False,buf=0,toplayer=None):
        """oriented box; ax is the unit vector of local x in plan"""
        az=(-ax[1],ax[0]); q=[(c[0]+ax[0]*i*hx+az[0]*j*hz,c[1]+ax[1]*i*hx+az[1]*j*hz) for i,j in((-1,1),(1,1),(1,-1),(-1,-1))]
        o=q
        for k in range(4): s.wall(o[k],o[(k+1)%4],y0,y1,layer,tint,ao0,1.,buf=buf)
        if top: s.b[buf].quad([(o[0][0],y1,o[0][1]),(o[1][0],y1,o[1][1]),(o[2][0],y1,o[2][1]),(o[3][0],y1,o[3][1])],[(0,0),(2*hx,0),(2*hx,2*hz),(0,2*hz)],layer if toplayer is None else toplayer,tint)
        if bottom: s.b[buf].quad([(o[3][0],y0,o[3][1]),(o[2][0],y0,o[2][1]),(o[1][0],y0,o[1][1]),(o[0][0],y0,o[0][1])],[(0,0),(2*hx,0),(2*hx,2*hz),(0,2*hz)],layer,tint,(.45,)*4)
