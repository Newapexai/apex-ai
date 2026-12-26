"""Rider: gloves with finger bones, sleeves and trouser legs as bendable tubes, shoes, jacket and helmet (mostly for shadows and mirrors)."""
from kit import *; from skimage.measure import marching_cubes; from scipy.ndimage import gaussian_filter; import fast_simplification as fs
def ss(a,b,x): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def smin(a,b,k): h=np.clip(.5+.5*(b-a)/k,0,1); return b*(1-h)+a*h-k*h*(1-h)
def cap(P,a,b,ra,rb):
    a,b=A(*a),A(*b); d=b-a; t=np.clip(((P-a)@d)/(d@d),0,1); return np.linalg.norm(P-a-t[...,None]*d,axis=-1)-(ra+(rb-ra)*t)
def ell(P,c,r): q=(P-A(*c))/A(*r); l=np.linalg.norm(q,axis=-1); return (l-1)*min(r)
def box(P,c,s,r,R=None): q=P-A(*c); q=q@R if R is not None else q; q=np.abs(q)-(A(*s)-r); return np.linalg.norm(np.maximum(q,0),axis=-1)+np.minimum(q.max(-1),0)-r
def grid(lo,hi,h): ax=[np.arange(l,u+h,h) for l,u in zip(lo,hi)]; return np.stack(np.meshgrid(*ax,indexing='ij'),-1).astype(np.float32)
def mesh(D,lo,h,target): v,f,_,_=marching_cubes(D,0.,spacing=(h,)*3); v=v+A(*lo); v,f=fs.simplify(v.astype(np.float32),f.astype(np.int32),target_count=target); return v.astype(float),f
def noise3(P,f,seed):
    r=np.random.default_rng(seed); o=np.zeros(P.shape[:-1])
    for k in range(7): d=r.normal(size=3); d/=np.linalg.norm(d); o+=np.sin((P@d)*f*r.uniform(.6,1.5)*6.28+r.random()*6.28)
    return o/7
# ---- right hand, wrist at the origin, fingers towards -z, back of the hand up, thumb on the left (inner) side
MCP=[(-.0315,.002,-.093),(-.0100,.0055,-.097),(.0115,.003,-.092),(.0315,-.003,-.082)]; LEN=[(.044,.027,.023),(.049,.031,.024),(.045,.029,.024),(.035,.022,.021)]; RAD=[(.0118,.0108,.0100,.0092),(.0120,.0110,.0102,.0094),(.0116,.0106,.0098,.0090),(.0106,.0096,.0088,.0082)]; SPL=[.07,.015,-.04,-.10]; REST=(.28,.34,.22)
TH=[(-.026,-.010,-.022),(-.052,-.022,-.052),(-.064,-.030,-.083),(-.066,-.034,-.110)]; TR=(.0170,.0135,.0118,.0108)
def joints():
    B=[('palm',A(0,0,0),A(0,0,-.09))]
    for i in range(4):
        p=A(*MCP[i]); a=0.; 
        for j in range(3): a+=REST[j]; d=A(-np.sin(SPL[i])*np.cos(a)*1.,-np.sin(a),-np.cos(a)*np.cos(SPL[i])); d/=np.linalg.norm(d); q=p+d*LEN[i][j]; B.append((f'f{i}{j}',p,q)); p=q
    for j in range(3): B.append((f't{j}',A(*TH[j]),A(*TH[j+1])))
    return B
def hand():
    h=.00115; lo=(-.092,-.075,-.215); P=grid(lo,(.062,.042,.045),h); B=joints(); J={n:(a,b) for n,a,b in B}
    palm=box(P,(.001,-.006,-.052),(.043,.0165,.046),.0155,rot((0,1,0),.03)); palm=smin(palm,ell(P,(-.026,-.014,-.036),(.021,.018,.034)),.012); palm=smin(palm,ell(P,(.028,-.012,-.034),(.016,.017,.036)),.012)
    wr=cap(P,(0,-.004,.045),(0,-.004,-.02),.0315,.030); wr=np.maximum(wr,-0+(np.abs(P[...,1]+.004)-.0235)); palm=smin(palm,wr,.016)
    fing=[]; 
    for i in range(4):
        d=None
        for j in range(3): a,b=J[f'f{i}{j}']; c=cap(P,a,b,RAD[i][j],RAD[i][j+1]); d=c if d is None else smin(d,c,.004)
        # knuckle padding on the back, a groove at every joint underneath
        for j in range(3): a,b=J[f'f{i}{j}']; m=(a+b)/2; up=nrm(np.cross(nrm(b-a),(1,0,0))); up=up if up[1]>0 else -up; d=smin(d,box(P,m+up*(RAD[i][j]*.72),(.0060,.0030,LEN[i][j]*.30),.0022,basis(-(b-a),up)),.0016) if j<2 else d
        fing.append(d)
    web=np.minimum.reduce(fing); D=smin(web,palm,.010); th=None
    for j in range(3): c=cap(P,TH[j],TH[j+1],TR[j],TR[j+1]); th=c if th is None else smin(th,c,.005)
    D=smin(D,th,.014)
    kn=np.minimum.reduce([ell(P,A(*MCP[i])+[0,.0095,.004],(.0100,.0062,.0135)) for i in range(4)]); bar=box(P,(0,.0125,-.086),(.040,.0030,.0125),.0028,rot((0,1,0),-.09)); D0=D.copy(); D=smin(D,smin(kn,bar,.004),.0014)
    # stitched panels: thin grooves on the back
    for x0 in(-.021,.001,.022): ln=np.hypot(P[...,0]-x0-(P[...,2]+.05)*(-.12*np.sign(x0+.001)),0*P[...,1]); D=D+.0007*np.exp(-(ln/.0011)**2)*(P[...,1]>-.002)*ss(-.076,-.070,P[...,2])*ss(-.012,-.022,P[...,2])
    # strap and cuff
    cuff=np.maximum(smin(wr-.0042,wr-.0042,.001),np.maximum(-P[...,2]-.004,P[...,2]-.040)); D=smin(D,cuff,.003); st=np.maximum(wr-.0072,np.abs(P[...,2]-.016)-.0095); D=smin(D,st,.0012)
    D+=.00045*noise3(P,34,3)+.0009*noise3(P,11,5)*ss(.02,-.02,P[...,1]); D=np.maximum(D,P[...,2]-.0415); v,f=mesh(D,lo,h,15000)
    N=len(B); W=np.zeros((len(v),N))
    for k,(n,a,b) in enumerate(B):
        d=b-a; t=((v-a)@d)/(d@d); q=np.linalg.norm(v-a-np.clip(t,0,1)[:,None]*d,axis=1); W[:,k]=q
    dp=np.maximum(np.abs(box(v,(.001,-.006,-.046),(.043,.0165,.052),.0155)),0)*(box(v,(.001,-.006,-.046),(.043,.0165,.052),.0155)>0); W[:,0]=dp+.0085; W=np.exp(-W/.0024); W[:,[0]]*=1.; 
    # a finger never pulls its neighbour
    fi=np.array([int(n[1]) if n[0]=='f' else -1 for n,_,_ in B]); best=np.array([W[:,fi==i].sum(1) for i in range(4)]).argmax(0)
    for i in range(4): W[:,fi==i]*=(best==i)[:,None]
    far=v[:,2]>-.070; W[far][:,fi>=0]; W[np.ix_(far,np.where(fi>=0)[0])]*=.0; W/=W.sum(1,keepdims=True); o=np.argsort(-W,1)[:,:4]; w=np.take_along_axis(W,o,1); w/=w.sum(1,keepdims=True)
    # material per triangle: leather palm, woven back, rubber armour, strap
    n=nrm(np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]])); c=v[f].mean(1); g=lambda D_:D_
    arm=(np.minimum.reduce([ell(c,A(*MCP[i])+[0,.0095,.004],(.0100,.0062,.0135)) for i in range(4)])<.0010)|(box(c,(0,.0125,-.086),(.040,.0030,.0125),.0028,rot((0,1,0),-.09))<.0008); arm&=n[:,1]>-.1
    pad=np.zeros(len(c),bool)
    for i in range(4):
        for j in range(2): a,b=J[f'f{i}{j}']; m=(a+b)/2; up=nrm(np.cross(nrm(b-a),(1,0,0))); up=up if up[1]>0 else -up; pad|=box(c,m+up*(RAD[i][j]*.72),(.0060,.0030,LEN[i][j]*.30),.0022,basis(-(b-a),up))<.0006
    strap=(np.abs(c[:,2]-.016)<.0100); under=n[:,1]<-.25; tip=np.zeros(len(c),bool)
    M_=np.full(len(f),MATS.index('cloth')); M_[under&(c[:,2]<.0)]=MATS.index('leather'); M_[arm]=MATS.index('rubber'); M_[pad]=MATS.index('grip'); M_[strap]=MATS.index('black'); M_[(c[:,2]>.0265)]=MATS.index('cloth'); M_[strap&(c[:,0]>.004)&(c[:,1]>.012)]=MATS.index('rubber')
    return v,f,M_,o,w,B
def split(v,f,m,ang=60,extra=()):
    """smooth normals, one vertex set per material"""
    n=np.zeros_like(v); fn=np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]]); [np.add.at(n,f[:,k],fn) for k in range(3)]; n=nrm(n); key=f*64+m[:,None]; u,inv=np.unique(key,return_inverse=True); src=u//64; return v[src],n[src],(u%64).astype(np.uint8),inv.reshape(-1,3),src
def sleeve(R,wr,seed,na=64,nt=120,fold=1.0):
    """tube along t in 0..1 (0 = body end); folds are ridges of warped noise, gathered around the joint and the cuff"""
    t=np.linspace(0,1,nt); a=np.arange(na+1)/na*2*np.pi; T,A_=np.meshgrid(t,a,indexing='ij'); r=np.interp(T,*R); d=np.zeros_like(T); Q=np.stack([np.cos(A_),np.sin(A_),T*7.],-1); wx=noise3(Q,.30,seed+7)*1.6; wy=noise3(Q,.55,seed+8)*.7
    ridge=lambda P,f,s:1-np.abs(noise3(P,f,s))*2.6
    for k_,(c,s,k) in enumerate(wr):
        w=np.exp(-((T-c)/s)**2); q=np.stack([np.cos(A_)*.55,np.sin(A_)*.55,(T+.045*np.sin(A_+k_*2+seed)+.02*wx)*17],-1); d+=w*k*(ridge(q,.62,seed+20+k_)*.95+ridge(q,1.25,seed+30+k_)*.40-.45)*(.65+.35*np.sin(A_+k_*1.7+seed))
    d=d*fold+.0034*noise3(Q,.42,seed+2)+.0026*(ridge(Q+wy[...,None],1.1,seed+3)-.3); r=r+d*np.clip(T/.10,0,1)*np.clip((1-T)/.03,.25,1); return t,a,r
def tubebuf(t,a,r,L,mat,uvs=1.):
    nt,na=r.shape; T=np.repeat(t,na); A_=np.tile(a,nt); V=np.c_[np.cos(A_)*r.ravel(),T*L,np.sin(A_)*r.ravel()]; V_=V.reshape(nt,na,3); dt=np.gradient(V_,axis=0); da=np.gradient(V_,axis=1); da[:,0]=da[:,-1]=(V_[:,1]-V_[:,-2])/2; n=nrm(np.cross(dt,da)).reshape(-1,3); s=np.sign((n*np.c_[np.cos(A_),0*A_,np.sin(A_)]).sum(1)); n*=s[:,None]
    i,j=np.meshgrid(np.arange(nt-1),np.arange(na-1),indexing='ij'); q=(i*na+j).ravel(); f=np.r_[np.c_[q,q+na,q+1],np.c_[q+1,q+na,q+na+1]]; c=np.cross(V[f[0,1]]-V[f[0,0]],V[f[0,2]]-V[f[0,0]]); f=f if c@n[f[0,0]]>0 else f[:,::-1]; return V,n,np.full(len(V),MATS.index(mat),np.uint8),f,np.c_[A_/(2*np.pi),T]
def shoe():
    h=.0030; lo=(-.075,-.01,-.215); P=grid(lo,(.075,.175,.125),h); x,y,z=P[...,0],P[...,1],P[...,2]; w=np.interp(z,[-.205,-.18,-.13,-.06,.02,.08,.105],[.018,.038,.049,.044,.034,.034,.022]); hgt=np.interp(z,[-.205,-.15,-.08,-.02,.03,.10],[.040,.052,.072,.100,.120,.118]); cx=.006*np.sin((z+.05)*12)
    q=np.hypot(np.maximum(np.abs(x-cx)-w+.020,0),np.maximum(y-hgt+.03,0))-.022; q=np.maximum(q,.018-y); e=np.maximum(np.abs(z+.050)-.150,0); q=np.maximum(q,np.hypot(np.maximum(np.abs(x-cx)-w+.03,0),np.maximum(np.abs(z+.050)-.125,0))-.030); sole=np.maximum(np.hypot(np.maximum(np.abs(x-cx)-w+.026,0),np.maximum(np.abs(z+.050)-.125,0))-.033,np.maximum(y-.027,-y)); sole=sole+.0016*(np.abs(np.sin(y*330))>.86)
    leg=cap(P,(0,.10,.035),(0,.175,.045),.045,.050); up=smin(q,leg,.02); up=up+.0011*(np.abs(np.sin((z+.02)*110))>.9)*(y>.06)*(np.abs(x)<.024)*(z<.02); lace=np.minimum.reduce([box(P,(0,float(np.interp(zz,[-.12,-.02],[.066,.112])),zz),(.024,.0035,.0045),.003,rot((1,0,0),.42)) for zz in np.arange(-.110,.005,.0185)]); D=np.minimum(smin(up,lace,.002),sole); v,f=mesh(gaussian_filter(D,.6),lo,h,5200); c=v[f].mean(1); m=np.full(len(f),MATS.index('leather')); m[c[:,1]<.027]=MATS.index('white'); m[c[:,1]<.004]=MATS.index('rubber'); k=np.minimum.reduce([box(c,(0,float(np.interp(zz,[-.12,-.02],[.066,.112])),zz),(.024,.0035,.0045),.003,rot((1,0,0),.42)) for zz in np.arange(-.110,.005,.0185)])<.0012; m[k]=MATS.index('grey'); return v,f,m
def cut(v,f,g):
    """splits every triangle that crosses g = 0, so that a colour border can follow the line exactly"""
    d=g(v); d=np.where(np.abs(d)<2e-5,2e-5,d); p=d[f]>0; n=p.sum(1); keep=f[(n==0)|(n==3)]; x=f[(n==1)|(n==2)]; q=p[(n==1)|(n==2)]; lone=np.where((q.sum(1)==1)[:,None],q,~q).argmax(1); i=np.arange(len(x)); a,b,c=x[i,lone],x[i,(lone+1)%3],x[i,(lone+2)%3]
    ab=v[a]+(v[b]-v[a])*(d[a]/(d[a]-d[b]))[:,None]; ac=v[a]+(v[c]-v[a])*(d[a]/(d[a]-d[c]))[:,None]; k=len(v); V=np.r_[v,ab,ac]; u,inv=np.unique(np.round(V,6),axis=0,return_inverse=True); inv=inv.ravel(); e1=k+i; e2=k+len(x)+i
    F=inv[np.r_[keep,np.c_[a,e1,e2],np.c_[e1,b,c],np.c_[e1,c,e2]]]; F=F[(F[:,0]!=F[:,1])&(F[:,1]!=F[:,2])&(F[:,0]!=F[:,2])]; return u,F
def torso():
    """jacket, hips and a small backpack in a relaxed riding pose; origin at the hip centre, y up, z back"""
    h=.0062; lo=(-.29,-.22,-.24); P=grid(lo,(.29,.66,.30),h); y=P[...,1]
    J=smin(ell(P,(0,.365,-.010),(.180,.185,.118)),ell(P,(0,.13,.004),(.158,.26,.116)),.05); J=smin(J,cap(P,(-.158,.452,-.006),(.158,.452,-.006),.062,.062),.045); J=smin(J,cap(P,(0,.46,-.004),(0,.535,-.026),.070,.052),.035)
    q=P*A(2.6,8.5,2.6); fold=1-np.abs(noise3(q,1.0,31))*2.4; w=np.exp(-((y-.07)/.075)**2)+.55*np.exp(-((y-.30)/.05)**2)+.35*np.exp(-((y-.43)/.05)**2); J=J-.0052*fold*w+.0035*noise3(P,5.,8)-.0014*noise3(P,17.,9)
    J=J-.0045*np.exp(-((y+.068)/.014)**2)+.0030*np.exp(-((y+.042)/.0045)**2)-.0030*(np.abs(P[...,0])<.0035)*(P[...,2]<0); J=np.maximum(J-.006*np.clip((.05-y)/.1,0,1),-(y+.086))
    col=np.maximum(cap(P,(0,.50,-.010),(0,.565,-.030),.074,.066),-cap(P,(0,.48,-.008),(0,.62,-.040),.064,.057)); J=np.minimum(J,np.maximum(col,y-.560))
    H=smin(ell(P,(0,.02,.000),(.146,.125,.100)),ell(P,(.060,-.030,.008),(.082,.084,.078)),.06); H=smin(H,ell(P,(-.060,-.030,.008),(.082,.084,.078)),.06)
    for s_ in(1,-1): H=smin(H,cap(P,(s_*.080,-.015,-.018),(s_*.092,-.120,-.085),.088,.086),.05)
    H=H+.004*noise3(P,6.,12)-.003*(1-np.abs(noise3(P*A(3,6,3),1.2,14))*2.2)
    B=box(P,(0,.265,.158),(.128,.205,.062),.050,rot((1,0,0),.05)); B=smin(B,box(P,(0,.185,.222),(.098,.100,.026),.024,rot((1,0,0),.05)),.008); B=B+.0024*noise3(P,7.,41)-.0022*np.exp(-((np.abs(y-.305)-.0)/.004)**2)*(P[...,2]>.15); B=np.minimum(B,cap(P,(-.03,.475,.13),(.03,.475,.13),.008,.008))
    x,z=P[...,0],P[...,2]; shell=np.abs(J-.003)-.0065; T=np.full_like(y,9.)
    for s_ in(1,-1):
        T=np.minimum(T,np.maximum.reduce([shell,np.abs(x-s_*(.080+.040*np.clip((.45-y)/.22,0,1)))-.020,.235-y,z-.13])); T=np.minimum(T,np.maximum.reduce([shell,np.abs(y-(.245-.55*np.clip(z+.10,0,.3)))-.012,.105-s_*x]))
    D=np.minimum.reduce([J,H,B,T]); v,f=mesh(gaussian_filter(D,.55),lo,h,16000)
    for t in(.124,.136,.3015,.3085): v,f=cut(v,f,lambda q:q[:,1]-t)
    c=v[f].mean(1)
    ix=tuple(np.clip(np.round((c-A(*lo))/h).astype(int),0,np.array(D.shape)-1).T); L=np.stack([J[ix],H[ix],B[ix]-.001,T[ix]-.002],1); k=L.argmin(1); m=np.array([MATS.index('cloth'),MATS.index('seat'),MATS.index('black'),MATS.index('black')])[k]
    m[(k==2)&(np.abs(c[:,1]-.130)<.006)&(c[:,2]>.19)]=MATS.index('white'); m[(k==2)&(np.abs(c[:,1]-.305)<.0035)&(c[:,2]>.13)]=MATS.index('grey'); return v,f,m
def helmet():
    """full-face helmet; origin at the eyes"""
    h=.0036; lo=(-.16,-.18,-.21); P=grid(lo,(.16,.19,.23),h); x,y,z=P[...,0],P[...,1],P[...,2]; sh=ell(P,(0,.022,.040),(.127,.137,.156)); sh=smin(sh,ell(P,(0,-.045,.060),(.112,.105,.122)),.03); ch=box(P,(0,-.086,-.050),(.078,.044,.072),.040,rot((1,0,0),-.10)); D=smin(sh,ch,.045)
    D=D-.0035*np.exp(-((np.abs(x)-.052)/.006)**2)*(y>.02)*(z>-.06); D=np.maximum(D,-(y+.150)); vis=box(P,(0,.002,-.12),(.098,.043,.095),.032); D=np.maximum(D,-vis)
    for s_ in(1,-1):
        for zz,yy in((.115,.105),(.155,.062)): D=np.maximum(D,-box(P,(s_*.030,yy,zz),(.012,.012,.03),.006,rot((1,0,0),-.75)))
        D=np.maximum(D,-box(P,(s_*.034,-.088,-.128),(.016,.010,.03),.006))
    gl=np.maximum(ell(P,(0,.012,.036),(.121,.127,.149)),box(P,(0,.002,-.10),(.104,.050,.105),.03)); pk=box(P,(0,.122,-.096),(.078,.0075,.074),.007,rot((1,0,0),-.22)); D3=np.minimum(np.minimum(D,gl),pk)
    v,f=mesh(gaussian_filter(D3,.5),lo,h,14000)
    for t in(-.0455,-.0370,-.034,.034,.0370,.0455): v,f=cut(v,f,lambda q:q[:,0]-t)
    for ax,t in((1,-.06),(1,-.128),(2,-.07)): v,f=cut(v,f,lambda q:q[:,ax]-t)
    c=v[f].mean(1); W=MATS.index; m=np.full(len(f),W('white')); X,Y,Z=c.T; g=(np.abs(ell(c,(0,.012,.036),(.121,.127,.149)))<.0045)&(Z<-.015)&(np.abs(Y-.002)<.052); r=np.linalg.norm((c-A(0,.022,.040))/A(.127,.137,.156),axis=1); m[(np.abs(X)<.034)&(Y>-.06)&(Z>-.07)]=W('black'); m[(np.abs(np.abs(X)-.04125)<.0043)&(Y>-.06)&(Z>-.07)]=W('orange')
    m[(Y>.088)&(Z<-.030)&(pk_(c)<.0035)]=W('black'); m[Y<-.128]=W('black'); m[r<.90]=W('black'); m[g]=W('black_gloss'); return v,f,m
def pk_(c): return np.abs(box(c,(0,.122,-.096),(.078,.0075,.074),.007,rot((1,0,0),-.22)))
def out(b,name,v,n,m,f,uv=None,o=None,w=None,ao=None):
    f=f[:,[0,2,1]]; uv=np.zeros((len(v),2)) if uv is None else uv; c=np.zeros((len(v),4),np.uint8); c[:,0]=m; c[:,1]=255 if ao is None else np.clip(ao*255,0,255); b+=name.encode().ljust(32,b'\0')+struct.pack('<iii',len(v),f.size,0 if o is None else 1)+v.astype('<f4').tobytes()+n.astype('<f4').tobytes()+uv.astype('<f4').tobytes()+c.tobytes()+f.astype('<i4').tobytes()
    if o is not None: b+=o.astype('<i4').tobytes()+w.astype('<f4').tobytes()
    print(name,len(f),end=' '); return b
if __name__=='__main__':
    b=b''; k=0; v,f,m,o,w,B=hand(); V,N,M_,F,src=split(v,f,m); ao=ao_bake([(V,N,F)],32,.03)[0]*.5+.5
    for s,nm in((1,'hand_r'),(-1,'hand_l')): sg=A(s,1,1); b=out(b,nm,V*sg,N*sg,M_,F if s>0 else F[:,::-1],None,o[src],w[src],ao); k+=1
    arm=sleeve(([0,.012,.04,.08,.14,.2,.45,.52,.62,.8,.94,1],[.004,.034,.060,.072,.073,.069,.062,.061,.063,.055,.044,.041]),[(.50,.10,.0095),(.90,.07,.0075),(.70,.10,.0035),(.12,.10,.0050)],3); V,N,M_,F,U=tubebuf(*arm,.60,'cloth'); b=out(b,'sleeve',V,N,M_,F,U); k+=1
    leg=sleeve(([0,.02,.05,.10,.17,.4,.5,.6,.75,.93,.985,1],[.004,.055,.086,.099,.096,.079,.075,.074,.069,.061,.062,.055]),[(.50,.09,.0110),(.93,.07,.0110),(.10,.10,.0070),(.72,.12,.0035)],9); V,N,M_,F,U=tubebuf(*leg,.90,'seat'); b=out(b,'leg',V,N,M_,F,U); k+=1
    for nm,q in(('shoe',shoe()),('torso',torso()),('helmet',helmet())): V,N,M_,F,_=split(*q); a_=ao_bake([(V,N,F)],20,.05)[0]*.5+.5 if nm=='shoe' else None; b=out(b,nm,V,N,M_,F,None,None,None,a_); k+=1
    names=[n for n,_,_ in B]; tail=struct.pack('<i',len(B))+b''.join(n.encode().ljust(8,b'\0')+p.astype('<f4').tobytes()+q.astype('<f4').tobytes() for n,p,q in B); open(f'{GAME}/models/rider.bin','wb').write(struct.pack('<i',k)+b+tail); print('| MB',(len(b))/1e6)
