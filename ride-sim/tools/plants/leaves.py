"""Leaf-cluster atlas (4 x 4 cells of 512 px) drawn leaf by leaf with veins, curl and per-leaf tilt, plus bark textures."""
import sys,os; sys.path.insert(0,os.path.join(os.path.dirname(__file__),'..','textures'))
from lib import *; import procedural as P, sprites as Z
S=1024; OUT=512
class Card:
    def __init__(s,seed): s.r=rng(seed); s.c=np.zeros((S,S,3),np.float32); s.a=np.zeros((S,S),np.float32); s.n=np.zeros((S,S,2),np.float32); s.t=np.zeros((S,S),np.float32)
    def poly(s,p,c,n,t=1.):
        q=np.round(p*16).astype(np.int32); x0,y0=np.maximum(np.floor(p.min(0)).astype(int)-2,0); x1,y1=np.minimum(np.ceil(p.max(0)).astype(int)+3,S)
        if x1<=x0 or y1<=y0: return None
        m=np.zeros((y1-y0,x1-x0),np.uint8); cv2.fillPoly(m,[q-[x0*16,y0*16]],255,cv2.LINE_AA,4); m=m.astype(np.float32)/255; sl=(slice(y0,y1),slice(x0,x1)); k=m[...,None]
        yy,xx=np.mgrid[y0:y1,x0:x1]; cc=c(xx,yy) if callable(c) else np.asarray(c); nn=n(xx,yy) if callable(n) else np.asarray(n)
        s.c[sl]=s.c[sl]*(1-k)+cc*k; s.n[sl]=s.n[sl]*(1-k)+nn*k; s.a[sl]=np.maximum(s.a[sl],m); s.t[sl]=s.t[sl]*(1-m)+t*m
    def stem(s,p,w0,w1,c=(.30,.24,.15)):
        d=np.gradient(p,axis=0); d/=np.maximum(np.hypot(*d.T),1e-6)[:,None]; n=np.c_[-d[:,1],d[:,0]]; w=np.linspace(w0,w1,len(p))[:,None]; s.poly(np.r_[p+n*w,(p-n*w)[::-1]],np.array(c)*s.r.uniform(.8,1.2),np.zeros(2),.1)
    def leaf(s,o,th,L,shape,cols,veins=7,back=.12,lum=1.,kind=None):
        r=s.r; t,w=shape; bend=r.normal(0,.22); fs=r.uniform(.45,1.0); R=np.array([[np.cos(th),-np.sin(th)],[np.sin(th),np.cos(th)]]); mid=np.c_[t*L,bend*L*(t*t)]; up=np.c_[t*L,bend*L*t*t+w*L*fs]; lo=np.c_[t*L,bend*L*t*t-w*L*r.uniform(.45,1.0)]
        c=np.array(cols[r.integers(len(cols))])/255*r.uniform(.78,1.2)*lum; c=c*np.array([r.uniform(.88,1.14),1,r.uniform(.8,1.15)]); isb=r.random()<back
        if isb: c=c*.75+np.array([.36,.40,.30])*.30
        tilt=r.normal(0,.30,2); ax=R[:,1]; o=np.asarray(o)
        L_=Z.lib(kind) if kind else None
        if L_:
            wm={'heart':.92,'tri':.95,'rhomb':.95,'palm':1.25,'oak':1.,'oval':.95,'leaflet':.85,'ovate':1.05,'lance':.9}[kind]; Z.place(s,o,th,L*r.uniform(.82,1.04)*(1.45 if kind=='palm' else 1),L_[r.integers(len(L_))],np.array(cols[r.integers(len(cols))])/255*np.array([r.uniform(.90,1.12),1,r.uniform(.8,1.12)])*r.uniform(.80,1.16),wid=wm*r.uniform(.60,1.08),bend=r.normal(0,.13),tilt=tilt,lum=lum,pale=1. if isb else 0.,mirror=r.random()<.5); return
        def colr(sg):
            def f(X,Y):
                d=np.dstack([X-o[0],Y-o[1]])@R/L; v=np.abs(d[...,1]-bend*d[...,0]**2); k=.93+.10*sg; ve=np.abs(((d[...,0]-v*.8)*veins)%1-.5)*2; ve=ss(.80,.97,ve)*.16; mr=(1-ss(.004,.018,v))*.35; return c[None,None]*(k-(0.10 if not isb else 0)*(1-np.clip(v*5,0,1))+ve+mr)[...,None]
            return f
        def nor(sg): return lambda X,Y:(tilt+ax*sg*.38)[None,None]*np.ones(X.shape+(1,))
        A=lambda q:q@R.T+o; s.poly(A(np.r_[mid,up[::-1]]),colr(1),nor(1)); s.poly(A(np.r_[mid,lo[::-1]]),colr(-1),nor(-1))
    def out(s,OUT=S):
        a=s.a; k=(a>.02).astype(np.float32); c=s.c.copy(); b=[blur(c[...,i]*a,14)/np.maximum(blur(a,14),1e-3) for i in range(3)]; c=np.where(a[...,None]>.5,c,np.dstack(b)); f=lambda m:cv2.resize(m,(OUT,OUT),interpolation=cv2.INTER_AREA); n=np.clip(s.n,-.85,.85)*.5+.5; return f(np.clip(c,0,1)),f(a),f(np.where(a[...,None]>.3,n,.5).astype(np.float32)),f(s.t)
t=np.linspace(0,1,15)
SH=dict(ovate=(t,.34*np.sin(np.pi*t**.75)*(1-.25*t)),heart=(t,.50*np.sin(np.pi*np.clip(t,0,1)**.55)*(1-.35*t)),oval=(t,.24*np.sin(np.pi*t)**.7),tri=(t,.52*np.where(t<.22,t/.22,((1-t)/.78)**1.15)),rhomb=(t,.42*np.where(t<.35,(t/.35)**.8,((1-t)/.65)**.95)),lance=(t,.17*np.sin(np.pi*t**.85)))
_t=np.linspace(0,1,41); SH['oak']=(_t,(.10+.26*np.sin(np.pi*_t**1.35)**.9)*(1+.42*np.sin(_t*np.pi*9.2-1.2))*(np.sin(np.pi*_t)>.02)); SH['palm']=(_t,.56*np.sin(np.pi*_t**.6)*(1+.26*np.sin(_t*np.pi*5.5)))
GR=dict(oak=[(74,96,38),(84,108,44),(64,86,34),(98,116,52)],linden=[(82,110,44),(96,124,52),(70,98,40)],acacia=[(98,126,58),(84,112,50),(112,138,66)],walnut=[(88,116,46),(104,130,54),(76,102,40)],poplar=[(86,112,50),(100,126,58),(74,98,44)],fruit=[(72,98,42),(86,112,50),(62,86,38),(110,120,56)],birch=[(94,122,52),(108,134,60),(82,108,46)],bush=[(76,98,42),(92,114,50),(64,86,38),(104,112,56)],vine=[(88,114,46),(104,126,54),(74,100,40)],spruce=[(44,66,40),(54,76,46),(38,58,36)])
def twig(k,seed,shape,cols,n,ln,sub=5,pin=0,spread=1.0,veins=7):
    c=Card(seed); r=c.r; base=np.array([S*.5,S*.985]); T=np.linspace(0,1,24); L=S*.86; bend=r.normal(0,.10); main=np.c_[base[0]+bend*L*T**2,base[1]-L*T]; tips=[]
    lines=[(main,7,2)]; W=lambda a:np.cumsum(r.normal(0,a,24))*T
    main[:,0]+=W(7); side=r.choice([-1,1])
    def shoot(q,u,sg,l,a,b,ang):
        i=min(int(u*23),22); d=q[i+1]-q[i]; th=np.arctan2(d[1],d[0])+sg*ang; cv=-sg*r.uniform(-.05,.40)*l; o=np.array([-np.sin(th),np.cos(th)]); z=q[i]+np.array([np.cos(th),np.sin(th)])*(l*T)[:,None]+o*(cv*T**2+W(l*.010))[:,None]+np.array([0,.09*l])*(T**2)[:,None]; lines.append((z,a,b)); return z
    for i in range(sub):
        k_=np.clip(.10+.80*(i+r.uniform(.1,.9))/sub,.05,.95); side=-side if r.random()<.8 else side; l=L*(.56-.36*k_)*r.uniform(.62,1.25); z=shoot(main,k_,side,l,4,1.2,r.uniform(.45,1.0)*spread)
        for g in range(int(l/(L*.13))): shoot(z,r.uniform(.22,.85),r.choice([-1,1]),l*r.uniform(.22,.46),2.4,1.,r.uniform(.5,1.0)*spread)
    for q,a,b in lines: c.stem(q,a,b)
    J=[]
    for q,_,_ in lines:
        seg=np.hypot(*np.diff(q,axis=0).T).sum(); m=max(3,int(n*seg/L))
        for i in range(m): J.append((q,(i+.6)/m,1 if i%2 else -1))
        J.append((q,.999,0))
    r.shuffle(J)
    nj=len(J)
    for ji,(q,u,sg) in enumerate(sorted(J,key=lambda j:r.random())):
        lm=.52+.62*(ji/nj)**.8                      # leaves drawn first lie deeper in the twig and get less light
        i=min(int(u*23),22); p=q[i]+(q[i+1]-q[i])*(u*23-i); d=q[i+1]-q[i]; th=np.arctan2(d[1],d[0])+sg*r.uniform(.5,1.25)*spread+r.normal(0,.2); l=ln*S*r.uniform(.72,1.15)*(1.1-.35*u)
        if pin:
            ls=l; rq=np.c_[p[0]+np.cos(th)*ls*T,p[1]+np.sin(th)*ls*T+ls*.14*T**2]; c.stem(rq,2.2,1.0,(.34,.38,.18))
            for j in range(pin):
                v=(j+1)/(pin+.2); pp=rq[int(v*22)]
                for g in(-1,1): c.leaf(pp,th+g*r.uniform(1.0,1.35),ls*(.62/ (pin**.62))*r.uniform(.85,1.15),SH[shape],cols,veins,lum=lm,kind='leaflet' if pin>4 else shape)
            c.leaf(rq[-1],th,ls*.62/(pin**.62),SH[shape],cols,veins,lum=lm,kind='leaflet' if pin>4 else shape)
        else: e=p+np.array([np.cos(th),np.sin(th)])*l*.18; c.stem(np.array([p,e]),1.8,1.2,(.36,.38,.18)); c.leaf(e,th,l,SH[shape],cols,veins,lum=lm,kind=shape)
    return c.out()
def spruce(seed):
    c=Card(seed); r=c.r; T=np.linspace(0,1,24); base=np.array([S*.5,S*.99]); L=S*.9; F=Z.lib('fir')
    if F:
        q=np.c_[base[0]+18*np.sin(T*3),base[1]-L*T]; c.stem(q,6,1.6,(.30,.21,.13)); J=[(.06+.86*i/22,1 if i%2 else -1) for i in range(23)]
        for u,sg in J: p=q[int(u*23)]; Z.place(c,p,-np.pi/2+sg*r.uniform(.62,1.0),L*(.50-.33*u)*r.uniform(.9,1.1),F[r.integers(len(F))],np.array(GR['spruce'][r.integers(3)])/255*r.uniform(.9,1.2),wid=r.uniform(.8,1.),bend=sg*r.uniform(0,.10),tilt=r.normal(0,.3,2),fold=.1,keep=.35,t=.5,lum=.75+.4*u)
        Z.place(c,q[19],-np.pi/2,L*.26,F[2],np.array(GR['spruce'][1])/255*1.15,fold=.1,keep=.35,t=.5); return c.out()
    for th,l,o in [(-np.pi/2,L,0)]+[(-np.pi/2+(1 if i%2 else -1)*r.uniform(.7,1.0),L*(.50-.34*(i/14)),.06+.85*i/14) for i in range(14)]:
        p0=base+np.array([0,-L*o]); q=np.c_[p0[0]+np.cos(th)*l*T,p0[1]+np.sin(th)*l*T+l*.08*T**2]; c.stem(q,4,1.4,(.30,.21,.13))
        for i in range(int(l/3.2)):
            u=r.random(); p=q[int(u*23)]; a=th+r.choice([-1,1])*r.uniform(.45,1.1); m=S*.040*r.uniform(.8,1.15); e=p+np.array([np.cos(a),np.sin(a)])*m; n=np.array([-np.sin(a),np.cos(a)])*1.9; c.poly(np.array([p-n,p+n,e]),np.array(GR['spruce'][r.integers(3)])/255*r.uniform(.8,1.3),r.normal(0,.5,2),.5)
    return c.out()
def grass(seed,cols,n,h,w,heads=0,flowers=None):
    c=Card(seed); r=c.r; B=Z.lib('blade')
    if B:
        sh=lambda X,Y:.50+.56*np.clip((S-Y)/(S*h),0,1)
        for i in range(int(n*1.4)):
            x=S*(.5+.46*np.clip(r.normal(0,.42),-1,1)); H=S*h*r.uniform(.45,1.0); th=-np.pi/2+(x/S-.5)*.7+r.normal(0,.13); b=B[r.integers(len(B))]; hw=np.median(b[1].sum(0)); wd=w*1.25*r.uniform(.7,1.5)/(hw*H/b[1].shape[1])
            Z.place(c,(x,S+4),th,H,b,np.array(cols[r.integers(len(cols))])/255*r.uniform(.8,1.2),wid=np.clip(wd,.3,4),bend=np.sign(x-S/2+r.normal(0,150))*abs(r.normal(.10,.12)),tilt=np.array([r.normal(0,.35),0.]),fold=.3,keep=.45,t=.8,grad=sh,mirror=r.random()<.5)
        for i in range(heads):
            G_=Z.lib('head'); x=S*r.uniform(.12,.88); H=S*h*r.uniform(.78,1.02); a=-np.pi/2+(x/S-.5)*.5+r.normal(0,.08); e=np.array([x+np.cos(a)*H*.72,S+np.sin(a)*H*.72]); c.stem(np.array([[x,S],[(x+e[0])/2,(S+e[1])/2],e]),2.2,1.6,(.52,.46,.28)); Z.place(c,e,a+r.normal(0,.15),H*.30,G_[r.integers(len(G_))],np.array([178,158,108])/255*r.uniform(.85,1.12),wid=r.uniform(.7,1.),bend=r.normal(0,.2),fold=0,keep=.2,t=.6,mirror=r.random()<.5)
    n=0 if B else n
    for i in range(n):
        x=S*(.5+.46*np.clip(r.normal(0,.42),-1,1)); H=S*h*r.uniform(.45,1.0); b=r.normal(0,.30)*H+(x-S/2)*.35; T=np.linspace(0,1,10); q=np.c_[x+b*T**1.8,S-H*T*(1-.10*abs(b/H)*T)]; W=w*r.uniform(.7,1.3)*np.clip(1-T**2.2,.04,1); d=np.gradient(q,axis=0); d/=np.hypot(*d.T)[:,None]; nn=np.c_[-d[:,1],d[:,0]]*W[:,None]; cc=np.array(cols[r.integers(len(cols))])/255*r.uniform(.75,1.2); n_=np.array([r.normal(0,.35),0.])
        g=lambda X,Y,cc=cc:cc[None,None]*(.55+.5*np.clip((S-Y)/ (S*h),0,1))[...,None]; c.poly(np.r_[q+nn,(q-nn)[::-1]],g,n_,.8)
        if i<heads:
            for k in range(26): u=.72+.28*k/26; p=q[min(int(u*9),8)]+(q[9]-q[min(int(u*9),8)])*((u*9)%1); a=r.uniform(-2.6,-.5); e=p+np.array([np.cos(a),np.sin(a)])*r.uniform(8,20); c.poly(np.array([p+[-2.4,0],p+[2.4,0],e]),np.array([176,156,104])/255*r.uniform(.8,1.15),r.normal(0,.3,2),.6)
    if flowers:
        for i in range(flowers[1]):
            x,y=S*r.uniform(.2,.8),S*(1-h*r.uniform(.5,.95)); c.stem(np.array([[x,S],[x+r.normal(0,20),y]]),2.2,1.5,(.30,.38,.16)); p=np.array([x,y]); 
            Y_=Z.lib('yellow') if flowers[0][2]<100 else None
            if Y_: Z.place(c,p-np.array([flowers[2]*.8,0]),0,flowers[2]*1.7,Y_[r.integers(2)],np.array(flowers[0])/255,wid=r.uniform(.5,.8),fold=0,keep=.8); continue
            for a in np.arange(0,6.28,.42): e=p+np.array([np.cos(a),np.sin(a)*.62])*flowers[2]; q=np.array([-np.sin(a),np.cos(a)*.62])*flowers[2]*.2; c.poly(np.array([p,(p+e)/2+q,e,(p+e)/2-q]),np.array(flowers[0])/255*r.uniform(.85,1.1),np.zeros(2),.8)
            c.poly(p+np.c_[np.cos(np.arange(0,6.28,.5)),np.sin(np.arange(0,6.28,.5))*.62]*flowers[2]*.26,np.array(flowers[3])/255,np.zeros(2),.4)
    return c.out()
def weed(seed,cols):
    c=Card(seed); r=c.r
    for i in range(13):
        a=-np.pi/2+r.normal(0,.42); l=S*r.uniform(.45,.88); T=np.linspace(0,1,24); q=np.c_[S*.5+r.normal(0,40)+np.cos(a)*l*T,S*.99+np.sin(a)*l*T+l*.05*T**2]; c.stem(q,3.2,1.2,(.36,.38,.20))
        for j in range(17): u=.10+.88*j/17; k_=q[int(u*23)]; c.leaf(k_,a+(1 if j%2 else -1)*r.uniform(.5,1.2),S*.13*(1.15-u*.8)*r.uniform(.8,1.2),SH['lance' if (i+seed)%3 else 'ovate'],cols,9,kind='lance' if (i+seed)%3 else 'ovate')
    return c.out()
def bark(seed,c0,c1,fx,dep,plates=0):
    f=fbm(P.N,seed,1.6,2,300,fx); g=fbm(P.N,seed+1,1.3,8,400,1.5); 
    if plates: d1,d2,_=cells(P.N,plates,seed+2,relax=1); e=d2-d1+(f-.5)*.5; h=ss(.02,.35,e)*.8+.2*g
    else: rd=1-np.abs(f-.5)*2; h=np.clip(rd**1.5*.85+.25*(g-.5),0,1)
    a=mix(col(*c1),col(*c0),np.clip(h*1.1,0,1))*(.8+.4*g[...,None]); m=ss(.56,.72,fbm(P.N,seed+5,2,1,30)); a=mix(a,a*np.array([.86,1.02,.68]),m*.5); return np.clip(a,0,1),h,normal(h,dep),np.full((P.N,P.N),.92,np.float32),ao(h,8,1.6)
def job(i):
    G=GR; dry=[(176,160,104),(160,146,92),(140,140,78),(118,126,62)]; gn=[(84,108,42),(100,124,50),(72,96,36),(122,134,62)]
    return [lambda:twig(0,1,'oak',G['oak'],38,.078,12),lambda:twig(1,2,'heart',G['linden'],34,.072,11),lambda:twig(2,3,'oval',G['acacia'],13,.18,9,7),lambda:twig(3,4,'oval',G['walnut'],11,.21,8,3),lambda:twig(4,5,'tri',G['poplar'],46,.072,13,spread=.8),lambda:twig(5,6,'ovate',G['fruit'],35,.088,11),
      lambda:spruce(7),lambda:twig(7,8,'rhomb',G['birch'],50,.057,14,spread=.95),lambda:twig(8,9,'ovate',G['bush'],40,.074,12),lambda:twig(9,10,'palm',G['vine'],11,.17,7),
      lambda:grass(11,gn,95,.80,6.0),lambda:grass(12,dry,80,.95,4.6,26),lambda:grass(13,gn+dry,60,.62,6,0,((236,236,228),9,34,(214,170,40))),lambda:weed(14,G['bush']+[(110,128,58)]),lambda:grass(15,gn,70,.45,7,0,((224,188,40),8,30,(200,150,30))),lambda:weed(16,[(96,112,58),(120,126,72),(80,98,48)])][i]()
def barks():
    import scans; pack(scans.use([bark(1,(128,116,100),(62,52,42),7,11),bark(2,(140,130,116),(84,74,62),9,7),bark(3,(150,132,108),(70,56,42),6,13),bark(4,(150,146,136),(98,92,82),5,6),bark(5,(110,92,76),(58,46,38),2,7,160),bark(6,(222,218,208),(70,64,58),.35,4)],scans.BARK),'bark',3,1024)
if __name__=='__main__':
    from multiprocessing import Pool; from PIL import Image
    with Pool(4) as p: L=p.map(job,range(16),chunksize=1)
    A=np.zeros((S*4,S*4,4),np.float32); B=np.zeros((OUT*4,OUT*4,4),np.float32)
    for i,(c,a,n,t_) in enumerate(L): s=lambda Q:(slice(i//4*Q,(i//4+1)*Q),slice(i%4*Q,(i%4+1)*Q)); A[s(S)]=np.dstack([c,a]); B[s(OUT)]=cv2.resize(np.dstack([n,t_,np.ones_like(a)]),(OUT,OUT),interpolation=cv2.INTER_AREA)
    Image.fromarray((A*255).astype(np.uint8),'RGBA').save(f'{TEX}/leaf_albedo.webp',quality=94,exact=True); Image.fromarray((B*255).astype(np.uint8),'RGBA').save(f'{TEX}/leaf_normal.webp',quality=95,exact=True); imp('leaf_albedo.webp'); imp('leaf_normal.webp')
    barks()
