import numpy as np, cv2, os
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter
TEX=os.path.join(os.path.dirname(__file__),'..','..','game','tex'); os.makedirs(TEX,exist_ok=True)
def rng(s): return np.random.default_rng(s)
def fbm(n,seed,beta=2.0,lo=1,hi=None,ax=1.0):
    """tileable spectral noise, 0..1; ax stretches along x"""
    r=rng(seed); f=np.fft.fftfreq(n)*n; fx,fy=np.meshgrid(f*ax,f); k=np.hypot(fx,fy); a=np.where(k>0,1/np.maximum(k,1e-6)**(beta/2),0); a[(k<lo)|(k>(hi or n))]=0
    z=np.real(np.fft.ifft2(a*np.exp(2j*np.pi*r.random((n,n))))); z=(z-z.mean())/z.std(); return np.clip(z*.18+.5,0,1).astype(np.float32)
def blur(m,s): return gaussian_filter(m,s,mode='wrap').astype(np.float32)
def cells(n,count,seed,jx=1.0,relax=0):
    """tileable cellular pattern: distance to nearest, second nearest, id"""
    r=rng(seed); p=r.random((count,2))
    for _ in range(relax):
        g=(np.indices((160,160)).reshape(2,-1).T+.5)/160; q=np.concatenate([p+[i,j] for i in(-1,0,1) for j in(-1,0,1)]); _,i=cKDTree(q).query(g); i%=count
        # wrapped centroid
        d=(g-p[i]+.5)%1-.5; s=np.zeros((count,2)); c=np.bincount(i,minlength=count); np.add.at(s,i,d); p=(p+s/np.maximum(c,1)[:,None])%1
    q=np.concatenate([p+[i,j] for i in(-1,0,1) for j in(-1,0,1)]); g=(np.indices((n,n)).reshape(2,-1).T+.5)/n; d,i=cKDTree(q).query(g,k=2,workers=4); s=np.sqrt(1/count)
    return (d[:,0]/s).reshape(n,n).astype(np.float32),(d[:,1]/s).reshape(n,n).astype(np.float32),(i[:,0]%count).reshape(n,n)
def normal(h,strength):
    """h in texel units of relief; returns rg in 0..1, y down in the image"""
    gx=(np.roll(h,1,1)-np.roll(h,-1,1))*.5*strength; gy=(np.roll(h,1,0)-np.roll(h,-1,0))*.5*strength; l=np.sqrt(gx*gx+gy*gy+1); return np.dstack([gx/l*.5+.5,gy/l*.5+.5]).astype(np.float32)
def ao(h,s=6,k=1.6): return np.clip(1-k*np.clip(blur(h,s)-h,0,1),0,1)
def mix(a,b,t): t=np.asarray(t)[...,None] if np.ndim(t)==2 else t; return np.asarray(a,np.float32)*(1-t)+np.asarray(b,np.float32)*t
def col(*c): return np.array(c,np.float32)/255
def ss(a,b,x): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def pack(layers,name,nx,size,q=92):
    """layers: list of (albedo rgb srgb 0..1, alpha/height, normal rg, rough, ao)"""
    ny=-(-len(layers)//nx); A=np.zeros((ny*size,nx*size,4),np.uint8); B=np.zeros_like(A)
    for i,(a,h,n,r,o) in enumerate(layers):
        y,x=(i//nx)*size,(i%nx)*size; f=lambda m:cv2.resize(np.broadcast_to(np.asarray(m,np.float32),(m.shape[0],m.shape[1])+m.shape[2:]) if np.ndim(m)>=2 else np.full((size,size),m,np.float32),(size,size),interpolation=cv2.INTER_AREA)
        c=np.dstack([f(a),f(h)]); d=np.dstack([f(n),f(r),f(o)]); A[y:y+size,x:x+size]=np.clip(c*255+.5,0,255); B[y:y+size,x:x+size]=np.clip(d*255+.5,0,255)
    from PIL import Image
    Image.fromarray(A,'RGBA').save(f'{TEX}/{name}_albedo.webp',quality=q,method=4,exact=True); Image.fromarray(B,'RGBA').save(f'{TEX}/{name}_normal.webp',quality=q+3,method=4,exact=True)
    for k in('albedo','normal'): imp(f'{name}_{k}.webp',nx,ny)
    print(name,len(layers),'layers',A.shape)
def imp(f,nx=0,ny=0,hq=True,mode=2,normal_map=0):
    """import settings: BC7 texture array or plain texture"""
    p=f'{TEX}/{f}.import'
    if nx: s=f'[remap]\nimporter="2d_array_texture"\ntype="CompressedTexture2DArray"\n\n[params]\ncompress/mode={mode}\ncompress/high_quality={str(hq).lower()}\ncompress/hdr_compression=1\ncompress/channel_pack=0\nmipmaps/generate=true\nmipmaps/limit=-1\nslices/horizontal={nx}\nslices/vertical={ny}\n'
    else: s=f'[remap]\nimporter="texture"\ntype="CompressedTexture2D"\n\n[params]\ncompress/mode={mode}\ncompress/high_quality={str(hq).lower()}\ncompress/hdr_compression=1\ncompress/normal_map={normal_map}\ncompress/channel_pack=0\nmipmaps/generate=true\nmipmaps/limit=-1\nroughness/mode=0\nprocess/fix_alpha_border=true\nprocess/premult_alpha=false\nprocess/normal_map_invert_y=false\nprocess/hdr_as_srgb=false\nprocess/hdr_clamp_exposure=false\nprocess/size_limit=0\ndetect_3d/compress_to=0\n'
    if not os.path.exists(p): open(p,'w').write(s)
