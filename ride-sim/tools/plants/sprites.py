"""Single leaves, twigs and grass blades cut out of photoscanned plant sheets (Poly Haven, CC0). Every sprite lies along +x, stem at the left."""
import os,sys; sys.path.insert(0,os.path.join(os.path.dirname(__file__),'..','textures'))
from lib import *
DIR=os.environ.get('LEAVES','')
def sheet(n):
    f=lambda k,g=False:next((cv2.imread(p,0 if g else 1) for e in('png','jpg') for p in[f'{DIR}/{n}_{k}.{e}'] if os.path.exists(p)),None)
    d,a,r=f('diff'),f('alpha',True),f('nor_gl'); s=d.shape[:2]; a=cv2.resize(a,s[::-1]); r=cv2.resize(r,s[::-1]); return d[...,::-1].astype(np.float32)/255,a.astype(np.float32)/255,r[...,::-1].astype(np.float32)/127.5-1
def cut(n,H=160,lo=.0004,hi=.5,flip=(),skip=(),only=None,up=False):
    """list of (rgb, alpha, normal xy) with the long axis horizontal; H = height in px"""
    d,a,r=sheet(n); k,L,st,_=cv2.connectedComponentsWithStats((a>.35).astype(np.uint8),connectivity=8); T=a.size; o=[]; idx=[i for i in range(1,k) if lo*T<st[i,4]<hi*T]; idx.sort(key=lambda i:(st[i,1]//200,st[i,0]))
    for q,i in enumerate(idx):
        if q in skip or(only is not None and q not in only): continue
        ys,xs=np.nonzero(L==i); p=np.c_[xs,ys].astype(np.float32); c=p.mean(0); w,v=np.linalg.eigh(np.cov((p-c).T)); ax=np.array([0.,-1.]) if up else v[:,1]
        u=(p-c)@ax; b=np.histogram(u,24)[0].astype(np.float32); b/=b.max(); m=(np.arange(24)*b).sum()/b.sum()
        thin=lambda z:np.argmax(z>.16)                       # length of the stalk at that end
        if not up and(thin(b[::-1])>thin(b)+1 or(abs(thin(b[::-1])-thin(b))<=1 and m>11.5)): ax=-ax
        if q in flip: ax=-ax
        ay=np.array([-ax[1],ax[0]]); u=(p-c)@ax; t=(p-c)@ay; u0,u1,t0,t1=u.min()-2,u.max()+2,t.min()-2,t.max()+2; s=H/max(t1-t0,1); 
        if (u1-u0)*s>900: s=900/(u1-u0)
        W,Hh=int((u1-u0)*s)+1,int((t1-t0)*s)+1; o0=c+ax*u0+ay*t0; M=np.array([[ax[0]/s,ay[0]/s,o0[0]],[ax[1]/s,ay[1]/s,o0[1]]],np.float32); own=cv2.dilate((L==i).astype(np.float32),np.ones((5,5),np.uint8))
        f=lambda m,it=cv2.INTER_AREA:cv2.warpAffine(m if s>.5 else m,M,(W,Hh),flags=cv2.INTER_LINEAR|cv2.WARP_INVERSE_MAP)
        A=f(a*own); g=r[...,:2]*np.array([1,-1],np.float32); g=np.dstack([g@ax.astype(np.float32),g@ay.astype(np.float32)]); C=f(d); lum=(C.mean(2)*A).sum()/max(A.sum(),1)
        if lum<.02: continue
        o.append((C,A,f(g)))
    return o
def prof(A):
    """for every column: centre line and half width of the leaf"""
    H,W=A.shape; y=np.arange(H)[:,None]; m=A>.4; n=m.sum(0); top=np.where(n>0,np.argmax(m,0),H/2); bot=np.where(n>0,H-1-np.argmax(m[::-1],0),H/2); return (top+bot)/2,(bot-top)/2
def morph(src,shape,W=420,H=300):
    """the surface of a scanned leaf (veins, blotches, relief) stretched into another outline: shape = (t, half width) in leaf lengths"""
    C,A,N=src; ce,hw=prof(A); on=np.nonzero(hw>.22*hw.max())[0]; x0,x1=on[0],on[-1]; t,w=shape; X=(np.arange(W)+.5)/W; hw2=np.interp(X,t,w)*W; Y=np.arange(H)[:,None]-H/2; v=Y/np.maximum(hw2,1)[None]; sx=x0+X*(x1-x0); si=np.clip(sx.astype(int),0,A.shape[1]-1); pw=np.clip(hw[si],1,None)*.93
    env=np.interp(X,t,np.maximum.accumulate(w)*0+gaussian_filter(np.asarray(w,float),3)); vv=np.clip(Y/np.maximum(env*W,1)[None],-1,1)
    my=(ce[si][None]+vv*pw[None]).astype(np.float32); mx=np.broadcast_to(sx[None],my.shape).astype(np.float32); f=lambda m:cv2.remap(m,mx,my,cv2.INTER_LINEAR); al=np.clip((1-np.abs(v))*np.maximum(hw2,1)[None]+.5,0,1)*(hw2[None]>1.2); return f(C),al.astype(np.float32),f(N)
def norm(L):
    """evens out exposure: mean brightness 1, keeps the colour differences inside and between the leaves"""
    o=[]
    for C,A,N in L:
        l=C**2.2; m=(l*A[...,None]).reshape(-1,3).sum(0)/A.sum(); o.append((l/m.mean(),A,N,m/m.mean()))
    return o
_L={}
def lib(k):
    """the sprites for one kind of leaf, or None when the scans are not there (then leaves.py draws them)"""
    if not DIR: return None
    if k in _L: return _L[k]
    c=lambda n,only,flip=():norm(cut(n,only=only,flip=flip)); t=np.linspace(0,1,41)
    if k=='heart': r=c('shrub_03',(2,5,6,7),(6,7))
    elif k in('tri','rhomb'): r=c('shrub_01',(0,2,5,8,9))
    elif k=='oval': r=c('island_tree_01',(0,1,3,4,5,7))+c('searsia_lucida',(2,3,6))
    elif k=='leaflet': r=c('searsia_lucida',(1,2,3,5,6,7,8))
    elif k=='ovate': r=c('shrub_04',(2,4,7,9,10))+c('searsia_lucida',(2,3))+c('shrub_01',(2,8))
    elif k=='lance': r=c('island_tree_01',(4,5,0))+c('shrub_04',(2,7))+c('weed_plant_02',(3,))
    elif k=='palm': r=c('nettle_plant',(6,8,9))
    elif k=='oak':
        import leaves; b=cut('shrub_01',only=(2,5,8,9),H=300); r=norm([morph(x,leaves.SH[k]) for x in b])
    elif k=='fir': r=norm(cut('fir_tree_01',only=(1,2,3,4,5,6,7),H=420,up=False))
    elif k=='blade': r=c('grass_medium_02',(0,2,3,4,5,8,9))+c('grass_bermuda_01',(8,9))
    elif k=='head': r=c('grass_medium_01',(3,8))
    elif k=='yellow': r=c('dandelion_01',(2,3))
    _L[k]=r; return r
def place(card,o,th,L,sp,col,wid=1.,bend=0.,tilt=(0,0),fold=.25,lum=1.,keep=.25,pale=0.,t=1.,grad=None,mirror=False,anchor=.5):
    """lays one sprite on the card: col = wanted mean colour (srgb 0..1), keep = share of the scan's own hue that stays"""
    C,A,N,m=sp; H,W=A.shape; S=card.a.shape[0]; w=max(int(round(L)),6); h=max(int(round(H*L/W*wid)),2); a=cv2.resize(A,(w,h),interpolation=cv2.INTER_AREA); c=cv2.resize(C,(w,h),interpolation=cv2.INTER_AREA); n=cv2.resize(N,(w,h),interpolation=cv2.INTER_AREA)
    if mirror: a,c,n=a[::-1],c[::-1],n[::-1]*np.array([1,-1],np.float32)
    pad=int(abs(bend)*L)+3; P=((pad,pad),(2,2)); a=np.pad(a,P); c=np.pad(c,P+((0,0),),mode='edge'); n=np.pad(n,P+((0,0),)); hh,ww=a.shape
    ct,st=np.cos(th),np.sin(th); q=np.array([[0,-hh/2],[ww,-hh/2],[0,hh/2],[ww,hh/2]]); q=np.c_[q[:,0]*ct-q[:,1]*st+o[0],q[:,0]*st+q[:,1]*ct+o[1]]; x0,y0=np.maximum(np.floor(q.min(0)).astype(int)-1,0); x1,y1=np.minimum(np.ceil(q.max(0)).astype(int)+2,S)
    if x1<=x0 or y1<=y0: return
    yy,xx=np.mgrid[y0:y1,x0:x1].astype(np.float32); dx,dy=xx-o[0],yy-o[1]; u=dx*ct+dy*st; v=-dx*st+dy*ct; vv=v-bend*L*np.clip(u/L,0,1.2)**2; mx=(u+2).astype(np.float32); my=(vv+(pad+(hh-2*pad)*anchor)).astype(np.float32); f=lambda m:cv2.remap(m,mx,my,cv2.INTER_LINEAR,borderMode=cv2.BORDER_CONSTANT)
    k=f(a.astype(np.float32)); sl=(slice(y0,y1),slice(x0,x1)); K=k[...,None]; g=f(n); g=g*1.0+np.dstack([0*v,np.sign(vv)*fold*np.clip(np.abs(vv)/max(h*.12,1),0,1)]); g=np.dstack([g[...,0]*ct-g[...,1]*st,g[...,0]*st+g[...,1]*ct])+np.asarray(tilt)
    e=f(c)/m**(1-keep)*(np.asarray(col)**2.2)*lum**2.2; e=np.clip(e,0,1)**(1/2.2)
    y_=e@np.array([.3,.59,.11]); e=y_[...,None]+(e-y_[...,None])*.86
    if pale: e=e*(1-.42*pale)+np.array([.36,.40,.30])*.42*pale
    if grad is not None: e=e*grad(xx,yy)[...,None]
    card.c[sl]=card.c[sl]*(1-K)+e*K; card.n[sl]=card.n[sl]*(1-K)+g*K; card.a[sl]=np.maximum(card.a[sl],k); card.t[sl]=card.t[sl]*(1-k)+t*k
