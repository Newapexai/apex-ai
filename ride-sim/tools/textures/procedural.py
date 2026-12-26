"""Procedural materials. Each returns (albedo, height, normal, roughness, ao), 1024 px, tileable."""
from lib import *
N=1024
def stones(count,seed,flat=.35,relax=1):
    d1,d2,i=cells(N,count,seed,relax=relax); e=np.clip((d2-d1),0,1); h=ss(0,flat,e); return h,i,e
def asphalt(seed,base=(74,74,76),spread=26,bind=(46,46,48),wear=.5,tan=0.0,cracks=0):
    h1,i1,_=stones(9000,seed,.30); h2,i2,_=stones(30000,seed+1,.35,0); r=rng(seed); c1=r.normal(0,1,9000)[i1]; c2=r.normal(0,1,30000)[i2]; big=fbm(N,seed+2,2.2,1,12); ex=(r.random(9000)[i1]<wear).astype(np.float32); ex=blur(ex,.7)
    h=.42*h2+.58*h1*ex; g=(np.array(base)/255)[None,None]+(c1*ex*spread/255*.62+c2*spread/255*.4)[...,None]; warm=np.array([1.05,1.0,.92]) if tan else np.ones(3); g=g*(1+(warm-1)*(tan*ex*(c1>0.4))[...,None]); a=mix(np.array(bind)/255,g,np.clip(h*1.25,0,1)); a=a*(.84+.32*big[...,None])
    ro=np.clip(.80+.10*(1-h)+.05*(big-.5),0,1); H=h*.8
    if cracks:
        for s,(cnt,w,dep) in enumerate(((cracks,.020,.9),(cracks*7,.030,.6))):
            wx=fbm(N,seed+20+s,1.6,3,120)-.5; d1,d2,_=cells(N,cnt,seed+30+s,relax=0); e=(d2-d1); m=fbm(N,seed+40+s,2,1,6); k=(1-ss(w*.35,w*1.6,e+wx*.10+.012))*ss(.40+.12*s,.58+.1*s,m); a=a*(1-.62*k[...,None]); H=H*(1-k*dep); 
    return a,np.clip(H,0,1),normal(H,3.2),ro,ao(H,4,1.1)
def gravel(seed,c0=(146,138,124),c1=(98,92,84),soil=(116,102,82),cnt=2600,fill=.6):
    h1,i1,e1=stones(cnt,seed,.55,2); h2,i2,_=stones(cnt*6,seed+1,.5,0); r=rng(seed); t=np.clip(r.normal(.5,.28,cnt),0,1)[i1]; t2=np.clip(r.normal(.5,.3,cnt*6),0,1)[i2]; keep=(r.random(cnt)<fill)[i1].astype(np.float32); keep=blur(keep,1.0); sz=r.uniform(.55,1,cnt)[i1]; dirt=fbm(N,seed+5,2,2,200)
    top=h1*sz*keep; H=np.maximum(top,.38*h2+.12*dirt); w=ss(.02,.10,top-(.38*h2+.12*dirt)); a=mix(mix(col(*soil),mix(col(*c1),col(*c0),t2),np.clip(h2*.8,0,1)),mix(col(*c1),col(*c0),t),w); a=a*(.78+.22*np.clip(H*1.6,0,1))[...,None]*(.9+.2*fbm(N,seed+7,2,1,8)[...,None]); return a,H,normal(H,7),np.clip(.86+.08*(1-H),0,1),ao(H,7,1.6)
def dirt(seed,c0=(141,126,103),c1=(108,94,74),peb=.16):
    f=fbm(N,seed,2.1,1,300); g=fbm(N,seed+1,1.2,20,500); h2,i2,_=stones(5200,seed+2,.6,0); r=rng(seed); k=(r.random(5200)<peb)[i2]*h2; k=blur(k.astype(np.float32),.8); H=np.clip(.55*f+.25*g+.45*k,0,1); d1,d2,_=cells(N,220,seed+3,relax=1); e=d2-d1+(g-.5)*.25; cr=(1-ss(.01,.06,e))*ss(.45,.65,fbm(N,seed+4,2,1,5)); H=np.clip(H-cr*.25,0,1); a=mix(col(*c1),col(*c0),np.clip(.2+.9*f+.35*(g-.5),0,1)); a=mix(a,col(150,140,124),k*.7); a=a*(1-.35*cr[...,None]); return a,H,normal(H,6),np.full((N,N),.93,np.float32),ao(H,8,1.2)
def litter(seed,cols,cnt=2600,ln=30,wd=9,bg=(70,58,42),blades=False):
    """strands or leaves drawn one above another"""
    r=rng(seed); a=np.zeros((N,N,3),np.float32)+col(*bg)*(.7+.5*fbm(N,seed,1.6,3,300)[...,None]); H=fbm(N,seed+1,2,2,200)*.25; cols=np.array(cols,np.float32)/255
    for k in range(cnt):
        z=.25+.75*k/cnt; x,y=r.random(2)*N; th=r.random()*np.pi*2; L=ln*r.uniform(.6,1.4); W=wd*r.uniform(.6,1.3); c=cols[r.integers(len(cols))]*r.uniform(.72,1.2)*(.55+.45*z)
        t=np.linspace(-1,1,9 if blades else 11); bend=r.normal(0,.35); cx=L*t; cy=L*bend*(t*t-.4); wv=W*np.sqrt(np.clip(1-t*t,0,1)) if not blades else W*np.clip(1-((t+1)/2)**2,0,1)*np.ones_like(t)
        p=np.r_[np.c_[cx,cy+wv],np.c_[cx,cy-wv][::-1]]; R=np.array([[np.cos(th),-np.sin(th)],[np.sin(th),np.cos(th)]]); p=p@R.T
        for ox in(0,-N if x>N/2 else N):
            for oy in(0,-N if y>N/2 else N):
                q=((p+[x+ox,y+oy])*16).astype(np.int32)
                if q[:,0].max()<0 or q[:,1].max()<0 or q[:,0].min()>N*16 or q[:,1].min()>N*16: continue
                cv2.fillPoly(a,[q],c.tolist(),cv2.LINE_AA,4); cv2.fillPoly(H,[q],float(.25+.75*z),cv2.LINE_AA,4)
                l=((np.c_[cx,cy]@R.T+[x+ox,y+oy])*16).astype(np.int32); cv2.polylines(a,[l],False,(c*(.72 if not blades else 1.18)).tolist(),1,cv2.LINE_AA,4)
    H=blur(H,1.0); return np.clip(a,0,1)*(.86+.28*fbm(N,seed+3,2,1,10)[...,None]),H,normal(H,9),np.full((N,N),.82 if blades else .78,np.float32),ao(H,7,1.8)
def soil(seed): 
    a,H,n,r,o=gravel(seed,(97,85,71),(64,54,44),(74,63,52),2600,.9); f=fbm(N,seed+9,2,2,60); H=np.clip(H*.6+f*.5,0,1); return a,H,normal(H,10),np.full((N,N),.95,np.float32),ao(H,10,1.6)
def plaster(seed,g=.5,amp=1.0,damage=0,c=(200,198,194)):
    f=fbm(N,seed,1.3,12,420); b=fbm(N,seed+1,2.2,1,10); H=.5+.5*(f-.5)*g; a=col(*c)*(.90+.2*b[...,None])*(.95+.1*f[...,None]); ro=np.full((N,N),.88,np.float32)
    if damage:
        m=fbm(N,seed+2,2.0,2,120); k=ss(.62,.64,m)*damage; H=H*(1-.6*k); a=mix(a,col(150,134,112)*(.8+.4*f[...,None]),k); d1,d2,_=cells(N,16,seed+3); e=d2-d1+(fbm(N,seed+4,1.6,4,200)-.5)*.16; cr=(1-ss(.004,.02,e))*ss(.45,.6,b); a=a*(1-.45*cr[...,None]); H=H*(1-.5*cr)
    return np.clip(a,0,1),H,normal(H,5*amp),ro,ao(H,6,.8)
def bricks(seed,nx,ny,c,var,mort=(168,162,152),joint=7,rough=.5,bond=.5,pits=0):
    r=rng(seed); w,hh=N/nx,N/ny; y,x=np.mgrid[0:N,0:N].astype(np.float32); wob=(fbm(N,seed,1.8,3,90)-.5)*5; row=np.floor(y/hh).astype(int)%ny; xs=(x+(row%2)*bond*w)%N; ci=np.floor(xs/w).astype(int)%nx; fx=xs%w; fy=y%hh; e=np.minimum(np.minimum(fx,w-fx),np.minimum(fy,hh-fy))+wob; m=ss(joint*.45,joint*1.05,e); t=r.normal(0,1,(ny,nx,3))[row,ci]*var/255*.22+(r.normal(0,1,(ny,nx,1))[row,ci]*var*1.15+r.normal(0,1,(ny,nx,1))[row,ci]*var*.35*np.array([1,.1,-.7]))/255
    f=fbm(N,seed+1,1.4,6,400); H=m*(.72+.18*r.random((ny,nx))[row,ci])+(f-.5)*.25*rough; a=mix(col(*mort)*(.85+.3*f[...,None]),np.clip(col(*c)+t,0,1)*(.80+.4*f[...,None]),m)
    if pits: k=ss(.60,.72,fbm(N,seed+5,1.0,30,300))*m; H=H-k*.25; a=a*(1-.28*k[...,None])
    H=np.clip(H,0,1); return np.clip(a,0,1),H,normal(H,6),np.full((N,N),.88,np.float32),ao(H,6,1.0)
def panel(seed):
    """one Soviet facade panel per tile: fine crushed-stone face, tar joints"""
    a,H,n,ro,o=gravel(seed,(206,202,192),(170,164,152),(188,182,170),14000,.9); y,x=np.mgrid[0:N,0:N]; e=np.minimum(np.minimum(x,N-1-x),np.minimum(y,N-1-y)).astype(np.float32); j=ss(5,9,e+(fbm(N,seed+1,1.6,3,60)-.5)*3); H=H*.35*j+.3*j; a=mix(col(92,88,84),a,j); st=fbm(N,seed+3,2,1,40,8.0); a=a*(1-.20*ss(.5,.8,st)[...,None]); sm=(1-ss(8,34,e+(fbm(N,seed+4,1.6,2,40)-.5)*26))*.5; a=mix(a,col(150,146,138),sm*j); return a,H,normal(H,4),np.full((N,N),.9,np.float32),ao(H,8,1.0)
def concrete(seed,c=(160,158,152)):
    f=fbm(N,seed,1.7,2,400); b=fbm(N,seed+1,2.2,1,8); p=ss(.70,.76,fbm(N,seed+2,.6,60,260)); H=np.clip(.6+.3*(f-.5)-.35*p,0,1); a=col(*c)*(.78+.34*b[...,None])*(.88+.24*f[...,None])*(1-.35*p[...,None]); return np.clip(a,0,1),H,normal(H,4.5),np.full((N,N),.86,np.float32),ao(H,5,.8)
def waves(seed,n,prof,c,dirtc,streak=.4,lap=0,rough=.55):
    y,x=np.mgrid[0:N,0:N].astype(np.float32)/N; w=prof(x*n%1); H=w.copy(); f=fbm(N,seed,1.8,1,200,6); g=fbm(N,seed+1,1.6,2,300)
    if lap: e=(y*lap)%1; H=H*.86+.14*(1-e); edge=1-ss(.0,.012,e)
    else: edge=np.zeros_like(x)
    a=col(*c)*(.86+.28*g[...,None]); a=mix(a,col(*dirtc),np.clip(streak*ss(.45,.8,f)*(1.2-w),0,1)); a=a*(1-.55*edge[...,None]); return np.clip(a,0,1),np.clip(H,0,1),normal(H,22 if n<9 else 13),np.clip(np.full((N,N),rough,np.float32)+.25*(g-.5),0,1),ao(H,14,.8)*(1-.4*edge)
def tileroof(seed):
    """pressed metal tile: 6 waves, 4 steps"""
    y,x=np.mgrid[0:N,0:N].astype(np.float32)/N; u=(x*6)%1; w=.5+.5*np.sin((u-.25)*2*np.pi); w=w**.8; v=(y*4+.06*w)%1; H=.55*w+.45*(1-v)*1.0; g=fbm(N,seed,1.8,2,300); edge=1-ss(0,.05,v); a=col(186,184,182)*(.9+.2*g[...,None])*(1-.45*edge[...,None]); return a,H,normal(blur(H,1.2),26),np.clip(.42+.2*g,0,1),ao(H,10,.9)*(1-.35*edge)
def claytile(seed):
    a,H,n,r,o=tileroof(seed); f=fbm(N,seed+4,1.5,3,300); y,x=np.mgrid[0:N,0:N]; i=(x*6//N)+(y*4//N)*6; t=rng(seed).normal(0,.09,24)[i]; a=np.clip(col(196,170,156)*(1+t[...,None])*(.78+.44*f[...,None]),0,1); return a,H,n,np.full((N,N),.85,np.float32),o
def planks(seed,n,c,paint=0.0,horizontal=False):
    y,x=np.mgrid[0:N,0:N].astype(np.float32); u=x*n/N; i=np.floor(u).astype(int)%n; fx=(u%1)*N/n; e=np.minimum(fx,N/n-fx); r=rng(seed); gr=np.stack([np.roll(fbm(N,seed+3+k,1.5,2,400,.0+14),0,1) for k in range(3)]); g=gr[i%3,(y.astype(int)+i*137)%N,x.astype(int)]; j=ss(2,6,e); t=r.normal(0,.10,n)[i]; H=j*(.7+.25*g); a=col(*c)*(1+t[...,None])*(.70+.6*g[...,None]) 
    if paint: k=ss(.40,.46,fbm(N,seed+9,1.6,3,200)+paint-.5); a=mix(a,col(206,204,200)*(.92+.16*g[...,None]),k)
    a=a*(.35+.65*j[...,None]); return np.clip(a,0,1),H,normal(H,6),np.full((N,N),.75 if paint else .88,np.float32),ao(H,5,.8)
def metal(seed,rust=0.0,c=(200,200,198)):
    f=fbm(N,seed,1.9,1,300); g=fbm(N,seed+1,1.2,8,400); a=col(*c)*(.93+.14*g[...,None]); H=.6+.1*(g-.5); ro=.42+.2*(f-.5)
    if rust: k=ss(.70-rust*.35,.76-rust*.30,f+.12*(g-.5)); a=mix(a,mix(col(96,54,30),col(142,84,48),g),k); ro=ro*(1-k)+.88*k; H=H+k*.12*g
    return np.clip(a,0,1),H,normal(H,4),np.clip(ro,0,1),ao(H,4,.6)
def fencepanel(seed):
    """cast concrete fence section: frame, two rows of diamonds, balusters on top"""
    y,x=np.mgrid[0:N,0:N].astype(np.float32)/N; H=np.full((N,N),.35,np.float32); fr=(np.minimum(x,1-x)<.02)|(np.abs(y-.33)<.012)|(np.abs(y-.66)<.012)|(y<.02)|(y>.98); H[fr]=.8
    u=(x*3)%1-.5; v=((y-.34)*3)%1-.5; d=np.abs(u)+np.abs(v); m=(y>.34)&(y<.98); H=np.where(m,np.maximum(H,.35+.5*np.clip((.42-d)*4,0,1)*np.clip(1-(.16-d)*6,0.3,1)),H); w=(x*8)%1-.5; b=np.clip(1-(np.abs(w)/(.20+.12*np.sin(y*3*np.pi*2)))**4,0,1); H=np.where(y<.32,np.maximum(H*.2,.75*b),H); H=blur(H,2.0)
    a,h2,_,ro,_=concrete(seed,(190,186,176)); H2=H+.06*(h2-.5); return a*(.72+.28*np.clip(H*1.3,0,1))[...,None],np.clip(H2,0,1),normal(H2,20),ro,ao(H,14,1.4)
def rubble(seed): 
    h,i,e=stones(70,seed,.16,2); r=rng(seed); f=fbm(N,seed+1,1.6,3,400); t=r.normal(0,.12,70)[i]; H=h*(.7+.2*r.random(70)[i])+.2*(f-.5); a=mix(col(150,144,134),(col(178,166,146)*(1+t[...,None]))*(.75+.5*f[...,None]),h); return np.clip(a,0,1),np.clip(H,0,1),normal(H,8),np.full((N,N),.9,np.float32),ao(H,10,1.0)
def bitumen(seed): 
    a,H,n,r,o=asphalt(seed,(96,96,98),12,(70,70,72),.3); y,x=np.mgrid[0:N,0:N]; e=np.abs((x/N*3)%1-.5); k=(1-ss(.0,.02,e)); return a*(1-.35*k[...,None]),H,n,r,o
def kerb(seed):
    a,h,n,ro,o=concrete(seed,(176,174,166)); y,x=np.mgrid[0:N,0:N]; e=np.minimum(x,N-1-x).astype(np.float32); j=ss(6,16,e+(fbm(N,seed+3,1.6,3,90)-.5)*10); st=ss(.45,.75,fbm(N,seed+5,1.8,1,60)); a=mix(a*.35,a,j)*(1-.18*st[...,None]); H=h*j; return a,H,normal(H,5),ro,ao(H,8,1)
def pavers(seed): return bricks(seed,8,16,(158,152,146),9,(104,98,90),6,.35,.5)
def alpha_rail():
    a=np.zeros((N,N),np.float32); s=lambda p,q,w:cv2.line(a,tuple(int(v*N) for v in p),tuple(int(v*N) for v in q),1.,w,cv2.LINE_AA)
    for i in range(8): x=(i+.5)/8; s((x,.06),(x,.98),20); cv2.fillPoly(a,[np.array([[x*N-20,.07*N],[x*N,.0],[x*N+20,.07*N]],np.int32)],1.)
    for y in(.14,.93): s((0,y),(1,y),24)
    for i in range(4):
        c=((i+.5)/4*N+0,.55*N); cv2.ellipse(a,(int(c[0]),int(c[1])),(60,110),0,0,360,1.,12,cv2.LINE_AA)
    a3,h,_,ro,o=metal(5,0,(210,210,210)); H=blur(a,4); return a3,a,normal(H,14),ro,np.ones((N,N),np.float32)
def alpha_chain():
    y,x=np.mgrid[0:N,0:N].astype(np.float32)/N*14; d=np.minimum(np.abs(((x+y)%1)-.5),np.abs(((x-y)%1)-.5)); a=1-ss(.035,.075,d); a3,h,_,ro,o=metal(6,.6,(190,190,186)); return a3,a,normal(blur(a,2),6),ro,np.ones((N,N),np.float32)
def alpha_picket():
    a=np.zeros((N,N),np.float32)
    for i in range(9): x0,x1=int((i+.14)/9*N),int((i+.86)/9*N); t=int((.03+.03*((i*7)%3)/3)*N); a[t+30:,x0:x1]=1; cv2.fillPoly(a,[np.array([[x0,t+31],[(x0+x1)//2,t],[x1-1,t+31]],np.int32)],1.)
    p=planks(61,9,(176,164,148)); c=p[0].copy()
    for yy in(.22,.74): a[int(yy*N):int((yy+.07)*N)]=1
    return c,a,p[2],p[3],p[4]
def signboard():
    im=np.zeros((N,N,3),np.float32)+.86; f=cv2.FONT_HERSHEY_DUPLEX
    for r,rw in enumerate((('MAGAZIN','ALIMENTARA','FARMACIE'),('FRIZERIE','PIZZA','FLORI'),('MOBILA','BANCA','OPTICA'),('AUTO SERVICE','CAFENEA','PANIFICATIE'))):
        pass
    return im,np.ones((N,N),np.float32),np.full((N,N,2),.5,np.float32),np.full((N,N),.35,np.float32),np.ones((N,N),np.float32)
def doors(garage=False):
    im=np.zeros((N,N,3),np.float32); H=np.zeros((N,N),np.float32); g=fbm(N,71,1.6,2,300)
    for k in range(4):
        x0,w=k*256,256; h=np.full((N,w),.6,np.float32); c=np.full((N,w,3),.80,np.float32); R=lambda y0,y1,a,b,v,cc=None:(h.__setitem__((slice(int(y0*N),int(y1*N)),slice(int(a*w),int(b*w))),v), c.__setitem__((slice(int(y0*N),int(y1*N)),slice(int(a*w),int(b*w))),cc) if cc is not None else None)
        if garage:
            if k in(0,2):
                for i in range(16): R(0,1,i/16,(i+.5)/16,.75)
                R(0,1,.494,.506,.1,.15); [R(y,y+.03,.02,.98,.95) for y in(.08,.5,.9)]
            elif k==1: [R(i/6,(i+.94)/6,.0,1.,.7) for i in range(6)]; [R(i/6-.008,i/6+.008,0,1,.2,.35) for i in range(1,6)]
            else: R(0,1,.494,.506,.1,.12); R(.62,.78,.40,.46,.95,.3)
        else:
            R(0,1,0,.06,.95,.62);R(0,1,.94,1,.95,.62);R(0,.03,0,1,.95,.62)
            if k==0: [R(a,b,.18,.82,.35) for a,b in((.10,.42),(.52,.90))]; [R(a+.03,b-.03,.26,.74,.7) for a,b in((.10,.42),(.52,.90))]
            elif k==1: R(.10,.48,.2,.8,.4,np.array([.10,.12,.13])); R(.56,.9,.2,.8,.4)
            elif k==2: [R(.08+i*.11,.16+i*.11,.14,.86,.42) for i in range(8)]
            else: R(.06,.95,.12,.44,.45); R(.06,.95,.56,.88,.45); R(.03,1,.49,.51,.1,.2)
            R(.50,.53,.84,.91,1.,np.array([.55,.52,.46]))
        im[:,x0:x0+w]=c*(.86+.28*g[:,x0:x0+w,None]); H[:,x0:x0+w]=h
    H=blur(H,1.6); o=ao(H,8,1.4); return np.clip(im*(.6+.4*o[...,None]),0,1),H,normal(H,16),np.clip(.48+.2*(g-.5),0,1),o
def windows():
    """albedo+mask atlas, 6 kinds, 512 px"""
    S=512; out=[];mask=[]; g=fbm(S,81,1.6,2,200)
    def mk(sashes,fr,mul,wood,trans=0,rows=0):
        c=np.zeros((S,S,3),np.float32); h=np.zeros((S,S),np.float32); gl=np.ones((S,S),np.float32); F=int(fr*S); M=int(mul*S)
        def bar(x0,y0,x1,y1,z): gl[y0:y1,x0:x1]=0; h[y0:y1,x0:x1]=np.maximum(h[y0:y1,x0:x1],z)
        bar(0,0,S,F,.7);bar(0,S-F,S,S,.7);bar(0,0,F,S,.7);bar(S-F,0,S,S,.7)
        for i in range(sashes):
            a,b=F+(S-2*F)*i//sashes,F+(S-2*F)*(i+1)//sashes; t=F+int(trans*S) if trans else F
            for (p,q) in(((t,S-F),)+(((F,t),) if trans else ())): bar(a,p,a+M,q,1.);bar(b-M,p,b,q,1.);bar(a,p,b,p+M,1.);bar(a,q-M,b,q,1.)
            for r in range(1,rows+1): y=t+(S-F-t)*r//(rows+1); bar(a,y-M//3,b,y+M//3,.9)
        base=col(216,216,212) if not wood else col(196,190,178); c[:]=base*(.93+.14*g[...,None])
        if wood: k=ss(.60,.66,fbm(S,82+sashes,1.5,3,200)); c=mix(c,col(120,104,84)*(.7+.6*g[...,None]),k)
        H=blur(h,1.2); o=ao(H,7,1.3); e=np.clip(1-(blur(1-gl,5))*1.0,0,1); gx=np.abs(np.gradient(H,axis=0))+np.abs(np.gradient(H,axis=1)); c=c*(.62+.38*o[...,None])*(1-.8*np.clip(gx*2.2,0,.6)[...,None]); out.append(np.clip(c,0,1)); mask.append(np.dstack([blur(gl,.6),H,np.zeros((S,S)),np.where(gl>.5,e*.6+.4,o)]))
    mk(2,.035,.045,0); mk(3,.03,.035,0); mk(2,.04,.04,1,.30); mk(1,.02,.012,0); mk(2,.05,.03,1,0,3); mk(4,.03,.028,1,.0)
    from PIL import Image
    A=np.concatenate([np.dstack([o,np.ones((S,S),np.float32)]) for o in out],1); B=np.concatenate(mask,1); Image.fromarray((A*255).astype(np.uint8),'RGBA').save(f'{TEX}/win_albedo.webp',quality=94); Image.fromarray((np.clip(B,0,1)*255).astype(np.uint8),'RGBA').save(f'{TEX}/win_mask.webp',quality=96,exact=True); imp('win_albedo.webp',6,1); imp('win_mask.webp',6,1)
