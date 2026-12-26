"""Pieces shared by the two scooters: lettering, cockpit controls, tyres, wrapped hoses."""
from kit import *
from shapely.geometry import LineString
from shapely.ops import unary_union
from shapely import affinity
G=dict(K=([[(0,0),(0,1)],[(.62,1),(.14,.5),(.62,0)]],.62),u=([[(0,.72),(0,0),(.5,0),(.5,.72)]],.5),i=([[(0,0),(0,.72)],[(0,.88),(0,1.02)]],.0),r=([[(0,0),(0,.72),(.40,.72)]],.40),n=([[(0,0),(0,.72),(.5,.72),(.5,0)]],.5),G=([[(.6,1),(0,1),(0,0),(.6,0),(.6,.48),(.3,.48)]],.6),M=([[(0,0),(0,1),(.4,.45),(.8,1),(.8,0)]],.8),a=([[(0,.72),(.5,.72),(.5,0),(0,0),(0,.36),(.5,.36)]],.5),s=([[(.5,.72),(0,.72),(0,.36),(.5,.36),(.5,0),(0,0)]],.5),t=([[(.15,1),(.15,0),(.45,0)],[(0,.72),(.45,.72)]],.45),e=([[(.5,0),(0,0),(0,.72),(.5,.72),(.5,.36),(0,.36)]],.5),
 B=([[(0,0),(0,1),(.52,1),(.52,.52),(0,.52)],[(.52,.52),(.52,0),(0,0)]],.55),S=([[(.6,1),(0,1),(0,.5),(.6,.5),(.6,0),(0,0)]],.6),U=([[(0,1),(0,0),(.6,0),(.6,1)]],.6),R=([[(0,0),(0,1),(.6,1),(.6,.5),(0,.5)],[(.25,.5),(.6,0)]],.6),O=([[(0,0),(0,1),(.6,1),(.6,0),(0,0),(0,.1)]],.6),N=([[(0,0),(0,1),(.6,0),(.6,1)]],.6))
G['4']=([[(.5,0),(.5,1),(0,.34),(.7,.34)]],.7); G['2']=([[(0,1),(.6,1),(.6,.5),(0,.5),(0,0),(.6,0)]],.6); G['0']=G['O']; G['5']=G['S']; G['1']=([[(.2,0),(.2,1),(0,.84)]],.2); G['8']=([[(0,0),(0,1),(.6,1),(.6,0),(0,0),(0,.1)],[(0,.5),(.6,.5)]],.6); G['9']=([[(.6,.5),(0,.5),(0,1),(.6,1),(.6,0),(0,0)]],.6); G['-']=([[(0,.45),(.4,.45)]],.4); G[' ']=([],.35)
def letters(s,h,th=.17,slant=.18,gap=.26):
    x=0; o=[]
    for c in s: st,w=G[c]; o+=[LineString([(a+x,b) for a,b in l]).buffer(th/2,cap_style='flat',join_style='mitre') for l in st]; x+=w+gap
    g=unary_union(o); g=affinity.affine_transform(g,[1,slant,0,1,0,0]); return affinity.scale(g,h,h,origin=(0,0)),x*h-gap*h
def flat(M,node,mat,g,o,right,up,th=.0004):
    """thin raised graphic: shapely shape in (right, up) metres placed at o"""
    r,u=nrm(right),nrm(up); n=np.cross(r,u); T=np.c_[n,u,-r]
    for q in(g.geoms if hasattr(g,'geoms') else [g]):
        if q.is_empty or q.geom_type!='Polygon' or q.area<1e-8: continue
        m=plate([(-x,y) for x,y in np.asarray(q.exterior.coords)[:-1]],-.0002,th,.0001,[[(-x,y) for x,y in np.asarray(i.coords)[:-1]] for i in q.interiors],1); M.add(node,mat,m.xf(T,o),25)
def text(M,node,mat,s,o,right,up,h,th=.0004,**k): g,w=letters(s,h,**k); flat(M,node,mat,g,A(*o)-nrm(right)*w/2-nrm(up)*h/2,right,up,th)
def checker(w,h,c,taper=1): return unary_union([Polygon([(i*c,j*c),((i+1)*c,j*c),((i+1)*c,(j+1)*c),(i*c,(j+1)*c)]).buffer(-c*.03) for i in range(int(w/c)) for j in range(int(h/c)) if (i+j)%2==0 and (taper==0 or i*c<w-(j*c if taper>0 else h-j*c)*w/h*1.0)])
def hose(M,node,pts,r=.0065):
    """hose bundle in black spiral wrap"""
    p=smooth_path(pts,14); L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]; n=int(L[-1]/.0016); q=np.c_[[np.interp(np.linspace(0,L[-1],n),L,p[:,k]) for k in range(3)]].T; d=nrm(np.gradient(q,axis=0)); B=basis(d[0])[:,0]; V=[]; a=np.arange(12)/12*2*np.pi
    for k in range(n): B=nrm(B-d[k]*(B@d[k])); t=np.cross(d[k],B); w=np.abs(np.sin((k*.0016/.0125)*np.pi-a/2)); V.append(q[k]+((r*(.80+.26*w**.45))[:,None])*(np.cos(a)[:,None]*B+np.sin(a)[:,None]*t))
    M.add(node,'cable',loft(V),60)
def frame_of(d): up=nrm(np.cross(d,(0,0,-1))); up=up if up[1]>0 else -up; f=nrm(np.cross(d,up)); f=f if f[2]<0 else -f; return up,f
def cockpit(M,bc,half,style,rise=.02,back=.05,node='steer',gl=.118,thr='finger',grip_r=.0148):
    """handlebar with grips, levers, switch pods and throttle; the machine's own hoses start at the returned points"""
    bc=A(*bc); G0,G1={}, {}; out={}
    for s in(-1,1):
        pts=[bc,bc+A(s*.055,0,0),bc+A(s*.095,rise*.25,.003),bc+A(s*.150,rise*.95,.016),bc+A(s*.190,rise,.024),bc+A(s*half,rise+.004,back)]; p=smooth_path(pts,7); r=np.interp(np.abs(p[:,0]),[0,.055,.11,.16,.4],[.0159,.0159,.0135,.0111,.0111]); M.add(node,'black',tube(p,r,20),60)
        q0,q1=pts[4],pts[5]; d=nrm(q1-q0); G1[s]=q1+d*.003; G0[s]=G1[s]-d*gl; grip(M,node,G0[s],G1[s],grip_r,style); up,f=frame_of(d); out[s]=(d,up,f); g0=G0[s]
        # lever clamp and body
        c=g0-d*(.062 if s>0 else .050); T=np.c_[d*s,up,-f]; M.add(node,'black',ring(c,d,.0111,.0175,.016,.002)); M.add(node,'black',rbox((0,0,0),(.016,.012,.022),.003).xf(T,c+f*.020)); M.add(node,'steel',bolt(c+f*.012-up*.016,-up,.0026)); body=[c+f*.026-d*.034,c+f*.030-d*.012,c+f*.031+d*.012,c+f*.030+d*.026]; M.add(node,'black',tube(body,[.0060,.0085,.0098,.0080],14,smooth=5,flat=.85),60)
        M.add(node,'black',cyl(c+f*.026-d*.040,d,.0052,.014,.001,16)); M.add(node,'rubber',tube([c+f*.026-d*.046,c+f*.028-d*.066],[.0046,.0030],10)); M.add(node,'steel',cyl(c+f*.031+up*.0095+d*.010,up,.0048,.003,.0008,16))
        lv='lever_l' if s<0 else 'lever_r'; pv=c+f*.032+d*.016; M.pivot[lv]=pv; M.marks[lv+'_axis']=up; lever(M,lv,[pv-d*.004,pv+d*.022+f*.012,pv+d*.055+f*.019,pv+d*.095+f*.016,pv+d*.126+f*.010,pv+d*.143+f*.020],[.0135,.013,.0125,.0118,.0105,.0100],.0072)
        out[(s,'hose')]=c+f*.028-d*.066
        if s>0:
            h=g0-d*.021; M.add(node,'black',cyl(h-d*.004,d,.0205,.026,.003,32)); M.add(node,'black',cyl(h-d*.004+up*.0205,up,.0082,.003,.001,24)); M.add(node,'grey',ring(h-d*.004+up*.0222,up,.0040,.0050,.0006,.0001,20))
            if style=='block':
                M.add(node,'black',cyl(h+d*.013,d,.0165,.012,.001,32)); [M.add(node,'black',rbox(h+d*.013+(up*np.cos(a)+f*np.sin(a))*.0168,(.0016,.0024,.011),.0005).xf(None) if False else rbox((0,0,0),(.0024,.0022,.011),.0005).xf(np.c_[np.cross(d,up*np.cos(a)+f*np.sin(a)),up*np.cos(a)+f*np.sin(a),d],h+d*.013+(up*np.cos(a)+f*np.sin(a))*.0168)) for a in np.arange(22)/22*2*np.pi]
            # thumb throttle paddle under the bar, pointing back to the rider
            M.pivot['throttle']=h; M.marks['throttle_axis']=d; P=[(.017,.004),(.030,.006),(.045,.010),(.050,.006),(.049,-.004),(.036,-.006),(.018,-.006)]; dirp=nrm(-f*.72-up*.69); nn=np.cross(d,dirp); w=.0225 if style=='block' else .017
            M.add('throttle','black' if style!='block' else 'grey',plate(round_poly(A(*P),.004,2),-w/2,w/2,.002).xf(np.c_[d,nn,dirp]@np.array([[1,0,0],[0,1,0],[0,0,1.]]),h+d*.002)); [M.add('throttle','black',rbox((0,0,0),(w*.8,.0012,.0016),.0004).xf(np.c_[d,nn,dirp],h+d*.002+dirp*(.026+k*.0036)+nn*.0082)) for k in range(6)]; M.add('throttle','black',ring(h+d*.002,d,.0205 if style=='block' else .019,.0225,w*.9,.001))
            if thr=='key': kc=h-up*.031-f*.004-d*.002; M.add(node,'black',rbox((0,0,0),(.026,.030,.028),.006).xf(np.c_[d,up,-f],h-up*.018)); M.add(node,'black',cyl(kc-f*.006,-f,.0115,.030,.002,24)); M.add(node,'chrome',cyl(kc-f*.022,-f,.0088,.004,.001,24)); M.add(node,'black',rbox((0,0,0),(.004,.024,.020),.0019,None,.006).xf(np.c_[d,up,-f],kc-f*.036-up*.006))
        else:
            h=g0-d*.020; M.add(node,'black',ring(h,d,.0111,.0180,.018,.002)); M.add(node,'black',rbox((0,0,0),(.019,.026,.022),.004,None,.004).xf(np.c_[d,up,-f],h-f*.018-up*.012)); [M.add(node,m_,rbox((0,0,0),(.011,.0065,.004),.0012).xf(np.c_[d,up,-f],h-f*.030-up*(.004+k*.0095))) for k,m_ in enumerate(('grey','black'))]; M.add(node,'red',cyl(h-f*.028-up*.024,-f,.004,.004,.001,14))
    M.marks['grip_l0'],M.marks['grip_l1'],M.marks['grip_r0'],M.marks['grip_r1']=G0[-1],G1[-1],G0[1],G1[1]; return out
def fender(M,node,mat,c,R0,a0,a1,w,th=.003,drop=.020,n=16,flare=None,m=11):
    """shell around a wheel from angle a0 to a1 (radians from up, positive to the rear)"""
    V=[]; u=np.linspace(-1,1,m); 
    for t in np.linspace(0,1,n):
        a=a0+(a1-a0)*t; W=w*(np.interp(t,*flare) if flare else 1.); e=np.abs(u)**3.0; r=R0-drop*e; q=np.r_[np.c_[u*W,r],np.c_[u[::-1]*W*.985,r[::-1]-th]]; V.append(A(*c)+np.c_[q[:,0],q[:,1]*np.cos(a),q[:,1]*np.sin(a)])
    M.add(node,mat,loft(V),40)
def patch(M,node,mat,poly,x0,x1,b=.0015,r=.004,holes=(),mirror=True,seg=2):
    m=plate(round_poly(poly,r,2) if r else poly,x0,x1,b,[round_poly(h,.002,2) for h in holes],seg); (M.mirror if mirror else M.add)(node,mat,m,32)
