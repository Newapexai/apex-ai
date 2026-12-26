"""Branching trees with three detail levels -> game/world/plants.bin
vertex: pos, normal, uv, custom0 = (ao, sway, kind [0 bark, 255 leaf], layer/cell)"""
import numpy as np, struct, sys, os
OUT=os.path.join(os.path.dirname(__file__),'..','..','game','world','plants.bin')
class M:
    def __init__(s): s.p=[];s.n=[];s.u=[];s.c=[];s.i=[];s.k=0
    def add(s,p,n,u,c,i): p=np.asarray(p,float); s.p.append(p);s.n.append(n);s.u.append(u);s.c.append(np.asarray(c));s.i.append(np.asarray(i)+s.k);s.k+=len(p)
    def bytes(s):
        if not s.k: return struct.pack('<ii',0,0)
        i=np.concatenate(s.i).astype('<i4'); return struct.pack('<ii',s.k,len(i))+np.concatenate(s.p).astype('<f4').tobytes()+np.concatenate(s.n).astype('<f4').tobytes()+np.concatenate(s.u).astype('<f4').tobytes()+np.clip(np.concatenate(s.c),0,255).astype(np.uint8).tobytes()+i.tobytes()
    def tris(s): return sum(len(i) for i in s.i)//3
def norm(v): return v/max(np.linalg.norm(v),1e-9)
def tube(m,pts,rad,sides,layer,H,vs=1.0,ao=1.0):
    pts=np.asarray(pts); n=len(pts); d=np.gradient(pts,axis=0); a=np.arange(sides+1)/sides*2*np.pi; ref=np.array([1.,0,0]); P=[];N=[];U=[];C=[]; L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pts,axis=0),axis=1))]; rep=max(1,round(2*np.pi*rad[0]/.9))
    for k in range(n):
        t=norm(d[k]); ref=norm(ref-t*(ref@t)); b=np.cross(t,ref); ring=np.cos(a)[:,None]*ref+np.sin(a)[:,None]*b; P.append(pts[k]+ring*rad[k]); N.append(ring); U.append(np.c_[a/(2*np.pi)*rep,np.full(sides+1,-L[k]/1.6*vs)]); s=min(255,(pts[k][1]/H)**2*70+(.05/max(rad[k],.012))*9); C.append(np.tile([255*ao,s,0,layer],(sides+1,1)))
    I=[]
    for k in range(n-1):
        for j in range(sides): q=k*(sides+1)+j; I+=[q,q+1,q+sides+1,q+1,q+sides+2,q+sides+1]
    m.add(np.concatenate(P),np.concatenate(N),np.concatenate(U),np.concatenate(C),I)
def card(m,o,d,up,L,W,cell,cen,ext,rnd,H,fold=True):
    """bent leaf card growing from o along d; normals lean outward from the crown centre so the crown shades as a volume"""
    d=norm(d); s=norm(np.cross(d,up)); n=np.cross(s,d); u0,v0=(cell%4)/4,(cell//4)/4; e=.002; mir=rnd>.5; P=[];U=[]
    ks=((0,0.),(.55,.02),(1.,-.10)) if fold else ((0,0.),(1.,-.05))
    for t,b in ks:
        for sg in(-1,1): P.append(o+d*L*t+s*W*.5*sg+n*L*b); x=(sg*.5+.5); x=1-x if mir else x; U.append((u0+e+(.25-2*e)*x,v0+.25-e-(.25-2*e)*t))
    P=np.array(P); q=(P-cen)/ext; r=np.linalg.norm(q,axis=1); out=np.array([norm(v) for v in (P-cen)/ext**1.0]); N=np.array([norm(o_*.75+n*(1 if n[1]>0 else -1)*.45+np.array([0,.25,0])) for o_ in out]); a=np.clip(.30+.75*r**1.6,.25,1)*(.82+.18*np.clip((P[:,1]-cen[1])/ext[1]+.5,0,1)); sw=np.clip((P[:,1]/H)**2*70+np.array([20,60,110] if fold else [20,110]).repeat(2),0,255)
    I=[0,1,2,1,3,2,2,3,4,3,5,4] if fold else [0,1,2,1,3,2]; m.add(P,N,U,np.c_[a*255,sw,np.full(len(P),255),np.full(len(P),cell)],I)
SPEC=dict( # height, crown base, crown radius, trunk radius, branches, angle, droop, card length, cards, bark, cell, forest
 oak=(16,.26,4.3,.24,24,1.10,.0,1.5,900,0,0),linden=(14,.17,3.7,.20,28,.98,.05,1.35,980,1,1),acacia=(13,.30,3.5,.17,19,.85,.0,1.5,680,2,2),walnut=(9,.19,3.9,.19,18,1.05,.05,1.45,760,3,3),poplar=(20,.10,1.5,.24,44,.38,.0,1.15,760,2,4),fruit=(4,.24,1.75,.085,13,.9,.08,.8,420,4,5),
 spruce=(13,.06,2.5,.17,62,1.42,-.06,1.35,560,4,6),birch=(12,.20,2.2,.12,25,.75,.30,1.1,720,5,7),bush=(2.0,.02,1.05,.03,11,.75,.0,.75,190,4,8),vine=(1.75,.30,.75,.028,8,1.2,.1,.52,90,4,9))
def tree(sp,seed):
    H,cb,R,tr,nb,ang,dro,cl,nc,bark,cell=SPEC[sp]; r=np.random.default_rng(seed*97+cell); T=np.linspace(0,1,9); wob=np.cumsum(r.normal(0,.016*H/3,(9,2)),0)*(0.4 if sp in('spruce','poplar') else 1); trunk=np.c_[wob[:,0]*T,T*H*(.97 if sp in('spruce','poplar') else .86),wob[:,1]*T]; rad=tr*np.clip(1-T*.86,.05,1)**(.85); rad[0]*=1.45; rad=np.r_[rad]; br=[]; tips=[]
    def pt(L,u): i=min(int(u*(len(L)-1)),len(L)-2); return L[i]+(L[i+1]-L[i])*(u*(len(L)-1)-i)
    ga=r.random()*6.28; multi=sp in('bush',)
    for k in range(nb):
        u=(cb+(1-cb)*((k+.4)/nb)**(.9))*1; u=min(u,.985); ga+=2.39996+r.normal(0,.3); o=pt(trunk,u) if not multi else np.array([r.normal(0,.12),0,r.normal(0,.12)])
        rel=np.clip((o[1]/H-cb)/(1-cb),0,1) if not multi else r.random(); 
        if sp=='spruce': l=R*(1.03-rel)*r.uniform(.85,1.1)
        elif sp=='poplar': l=R*2.2*(.55+.45*np.sin(np.pi*min(1,rel*1.05+.12)))*r.uniform(.8,1.1)
        elif multi: l=H*r.uniform(.6,.95)
        else: l=R*(.34+.80*np.sin(np.pi*np.clip(rel*.80+.18,0,1)))*r.uniform(.84,1.14)
        a=ang*(1.12-.62*rel**1.5) if sp not in('spruce','poplar') else ang; d=np.array([np.cos(ga)*np.sin(a),np.cos(a),np.sin(ga)*np.sin(a)]); n=7; P=[o]; dd=d.copy(); 
        for j in range(n-1): dd=norm(dd+r.normal(0,.10,3)+np.array([0,(.10 if dro<=0 and sp not in('spruce',) else -.02-dro*.35),0])); P.append(P[-1]+dd*l/(n-1))
        P=np.array(P); rb=np.clip(tr*.44*(l/R)**.8*(1-rel*.45),.012,tr*.7); 
        if multi: rb=.018
        br.append((P,rb*np.linspace(1,.16,n),1)); m2=(3 if sp in('spruce','poplar') else 5) if sp not in('fruit','bush','vine') else 4
        tips.append((P,1.))
        for j in range(m2):
            v=.28+.66*(j+r.random()*.6)/m2; o2=pt(P,v); sd=norm(np.cross(P[-1]-P[0],[0,1,0]))*(1 if j%2 else -1); d2=norm(norm(P[-1]-P[0])*.75+sd*r.uniform(.6,1.0)+np.array([0,r.uniform(-.1,.45) if sp!='spruce' else -.05,0])); l2=l*(.62-.32*v)*r.uniform(.8,1.25); Q=[o2]
            for _ in range(4): d2=norm(d2+r.normal(0,.13,3)+np.array([0,-dro*.4,0])); Q.append(Q[-1]+d2*l2/4)
            Q=np.array(Q); br.append((Q,np.clip(rb*.42,.007,.05)*np.linspace(1,.25,5),2)); tips.append((Q,.8))
    allp=np.concatenate([t[0] for t in tips]); cen=(allp.min(0)+allp.max(0))/2; cen[1]=allp[:,1].min()*.45+allp[:,1].max()*.55; ext=np.maximum((allp.max(0)-allp.min(0))/2+cl*.35,.3)
    w=np.array([np.linalg.norm(np.diff(t[0],axis=0),axis=1).sum()*t[1] for t in tips]); w/=w.sum(); cards=[]
    for _ in range(nc):
        i=r.choice(len(tips),p=w); L=tips[i][0]; v=r.uniform(.25 if tips[i][1]==1 else .15,1.0)**.8; o=pt(L,min(v,.999)); d=norm(L[-1]-L[max(0,len(L)-3)]); q=norm(d*.8+r.normal(0,.62,3)+np.array([0,.12-dro*1.4,0]))
        if sp=='spruce': q=norm(d+r.normal(0,.28,3)+np.array([0,-.12,0]))
        up=norm(np.array([0,1,0])+r.normal(0,.40,3)) if sp=='spruce' else norm(np.array([0,.45,0])+r.normal(0,.75,3));   # broadleaf twigs are turned every way, only spruce sprays lie flat
        cards.append((o-q*cl*.10,q,up,cl*r.uniform(.72,1.18),r.random()))
    Lods=[]
    for lod,(sd,frac,sc,lv) in enumerate(((9,1.,1.,2),(5,.34,1.62,1),(4,.115,2.7,0))):
        m=M(); 
        if not multi: tube(m,trunk[::1 if lod==0 else 2],rad[::1 if lod==0 else 2],sd,bark,H)
        for P,rb,l in br:
            if l<=lv: st=1 if lod==0 else 3 if len(P)==7 else 2; tube(m,P[::st],rb[::st],max(3,(6 if l==1 else 4) if lod==0 else 3),bark,H,ao=.8)
        k=max(int(nc*frac),14); [card(m,o,q,up,L*sc,L*sc*.92,cell,cen,ext,rn,H,fold=lod==0) for o,q,up,L,rn in cards[:k]]; Lods.append(m)
    return max(p[:,1].max() for p in Lods[0].p),np.max([np.abs(np.concatenate(l.p)).max(0) for l in Lods[:2]],0)/1.15,Lods
if __name__=='__main__':
    names=list(SPEC); blob=struct.pack('<ii',len(names),2); 
    for s in names:
        for v in range(2):
            H,ext,L=tree(s,v+1); print(s,v,[l.tris() for l in L],end=' | '); blob+=struct.pack('<4f',H,*ext)+b''.join(l.bytes() for l in L)
    open(OUT,'wb').write(blob); print('\nMB',len(blob)/1e6)
