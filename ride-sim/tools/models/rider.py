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
    d=d*fold+.0034*noise3(Q,.42,seed+2)+.0026*(ridge(Q+wy[...,None],1.1,seed+3)-.3); r=r+d; return t,a,r
def tubebuf(t,a,r,L,mat,uvs=1.):
    nt,na=r.shape; T=np.repeat(t,na); A_=np.tile(a,nt); V=np.c_[np.cos(A_)*r.ravel(),T*L,np.sin(A_)*r.ravel()]; V_=V.reshape(nt,na,3); dt=np.gradient(V_,axis=0); da=np.gradient(V_,axis=1); da[:,0]=da[:,-1]=(V_[:,1]-V_[:,-2])/2; n=nrm(np.cross(dt,da)).reshape(-1,3); s=np.sign((n*np.c_[np.cos(A_),0*A_,np.sin(A_)]).sum(1)); n*=s[:,None]
    i,j=np.meshgrid(np.arange(nt-1),np.arange(na-1),indexing='ij'); q=(i*na+j).ravel(); f=np.r_[np.c_[q,q+na,q+1],np.c_[q+1,q+na,q+na+1]]; c=np.cross(V[f[0,1]]-V[f[0,0]],V[f[0,2]]-V[f[0,0]]); f=f if c@n[f[0,0]]>0 else f[:,::-1]; return V,n,np.full(len(V),MATS.index(mat),np.uint8),f,np.c_[A_/(2*np.pi),T]
def shoe():
    h=.0030; lo=(-.075,-.01,-.215); P=grid(lo,(.075,.175,.125),h); x,y,z=P[...,0],P[...,1],P[...,2]; w=np.interp(z,[-.205,-.18,-.13,-.06,.02,.08,.105],[.018,.038,.049,.044,.034,.034,.022]); hgt=np.interp(z,[-.205,-.15,-.08,-.02,.03,.10],[.040,.052,.072,.100,.120,.118]); cx=.006*np.sin((z+.05)*12)
    q=np.hypot(np.maximum(np.abs(x-cx)-w+.020,0),np.maximum(y-hgt+.03,0))-.022; q=np.maximum(q,.018-y); e=np.maximum(np.abs(z+.050)-.150,0); q=np.maximum(q,np.hypot(np.maximum(np.abs(x-cx)-w+.03,0),np.maximum(np.abs(z+.050)-.125,0))-.030); sole=np.maximum(np.hypot(np.maximum(np.abs(x-cx)-w+.026,0),np.maximum(np.abs(z+.050)-.125,0))-.033,np.maximum(y-.027,-y)); sole=sole+.0016*(np.abs(np.sin(y*330))>.86)
    leg=cap(P,(0,.10,.035),(0,.175,.045),.045,.050); up=smin(q,leg,.02); up=up+.0011*(np.abs(np.sin((z+.02)*110))>.9)*(y>.06)*(np.abs(x)<.024)*(z<.02); lace=np.minimum.reduce([box(P,(0,float(np.interp(zz,[-.12,-.02],[.066,.112])),zz),(.024,.0035,.0045),.003,rot((1,0,0),.42)) for zz in np.arange(-.110,.005,.0185)]); D=np.minimum(smin(up,lace,.002),sole); v,f=mesh(gaussian_filter(D,.6),lo,h,5200); c=v[f].mean(1); m=np.full(len(f),MATS.index('leather')); m[c[:,1]<.027]=MATS.index('white'); m[c[:,1]<.004]=MATS.index('rubber'); k=np.minimum.reduce([box(c,(0,float(np.interp(zz,[-.12,-.02],[.066,.112])),zz),(.024,.0035,.0045),.003,rot((1,0,0),.42)) for zz in np.arange(-.110,.005,.0185)])<.0012; m[k]=MATS.index('grey'); return v,f,m
def torso():
    """jacket in a relaxed riding pose; origin at the hip centre, y up, z back"""
    h=.0085; lo=(-.29,-.16,-.22); P=grid(lo,(.29,.66,.20),h); D=smin(ell(P,(0,.30,-.01),(.175,.24,.118)),ell(P,(0,.08,.0),(.165,.17,.120)),.06); D=smin(D,cap(P,(-.15,.45,-.01),(.15,.45,-.01),.070,.070),.05); D=smin(D,cap(P,(0,.44,-.01),(0,.55,-.03),.062,.058),.03); D+=.006*noise3(P,3.2,2)+.003*noise3(P,8,4); v,f=mesh(gaussian_filter(D,.7),lo,h,7000); return v,f,np.full(len(f),MATS.index('cloth'))
def helmet():
    """full-face helmet; origin at the eyes"""
    h=.0045; lo=(-.16,-.17,-.19); P=grid(lo,(.16,.17,.20),h); sh=ell(P,(0,.025,.045),(.128,.138,.158)); ch=box(P,(0,-.095,-.055),(.080,.036,.080),.034,rot((1,0,0),-.12)); D=smin(sh,ch,.035); D=np.maximum(D,-(P[...,1]+.150)); pk=box(P,(0,.105,-.115),(.085,.0045,.075),.004,rot((1,0,0),-.30)); vis=box(P,(0,.0,-.12),(.092,.042,.09),.03); D2=np.maximum(D,-vis); gl=ell(P,(0,.012,.040),(.120,.128,.150)); D3=np.minimum(np.minimum(D2,gl),pk); v,f=mesh(gaussian_filter(D3,.6),lo,h,9000); c=v[f].mean(1); m=np.full(len(f),MATS.index('white')); g=(np.abs(ell(c,(0,.012,.040),(.120,.128,.150)))<.0035)&(c[:,2]<-.02)&(np.abs(c[:,1])<.045); m[g]=MATS.index('black_gloss'); m[(c[:,1]>.075)&(c[:,2]<-.08)]=MATS.index('black'); m[c[:,1]<-.125]=MATS.index('black'); m[(np.abs(c[:,0])<.024)&(c[:,1]>.06)&(m==MATS.index('white'))]=MATS.index('orange'); return v,f,m
def out(b,name,v,n,m,f,uv=None,o=None,w=None,ao=None):
    f=f[:,[0,2,1]]; uv=np.zeros((len(v),2)) if uv is None else uv; c=np.zeros((len(v),4),np.uint8); c[:,0]=m; c[:,1]=255 if ao is None else np.clip(ao*255,0,255); b+=name.encode().ljust(32,b'\0')+struct.pack('<iii',len(v),f.size,0 if o is None else 1)+v.astype('<f4').tobytes()+n.astype('<f4').tobytes()+uv.astype('<f4').tobytes()+c.tobytes()+f.astype('<i4').tobytes()
    if o is not None: b+=o.astype('<i4').tobytes()+w.astype('<f4').tobytes()
    print(name,len(f),end=' '); return b
if __name__=='__main__':
    b=b''; k=0; v,f,m,o,w,B=hand(); V,N,M_,F,src=split(v,f,m); ao=ao_bake([(V,N,F)],32,.03)[0]*.5+.5
    for s,nm in((1,'hand_r'),(-1,'hand_l')): sg=A(s,1,1); b=out(b,nm,V*sg,N*sg,M_,F if s>0 else F[:,::-1],None,o[src],w[src],ao); k+=1
    arm=sleeve(([0,.2,.45,.52,.62,.8,.94,1],[.078,.070,.062,.061,.063,.055,.044,.041]),[(.50,.10,.0095),(.90,.07,.0075),(.70,.10,.0035),(.12,.10,.0050)],3); V,N,M_,F,U=tubebuf(*arm,.60,'cloth'); b=out(b,'sleeve',V,N,M_,F,U); k+=1
    leg=sleeve(([0,.15,.4,.5,.6,.75,.93,1],[.108,.096,.078,.075,.074,.069,.058,.061]),[(.50,.09,.0110),(.93,.07,.0110),(.10,.10,.0070),(.72,.12,.0035)],9); V,N,M_,F,U=tubebuf(*leg,.90,'seat'); b=out(b,'leg',V,N,M_,F,U); k+=1
    for nm,q in(('shoe',shoe()),('torso',torso()),('helmet',helmet())): V,N,M_,F,_=split(*q); a_=ao_bake([(V,N,F)],20,.05)[0]*.5+.5 if nm=='shoe' else None; b=out(b,nm,V,N,M_,F,None,None,None,a_); k+=1
    names=[n for n,_,_ in B]; tail=struct.pack('<i',len(B))+b''.join(n.encode().ljust(8,b'\0')+p.astype('<f4').tobytes()+q.astype('<f4').tobytes() for n,p,q in B); open(f'{GAME}/models/rider.bin','wb').write(struct.pack('<i',k)+b+tail); print('| MB',(len(b))/1e6)
