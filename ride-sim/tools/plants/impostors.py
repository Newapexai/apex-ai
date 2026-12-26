"""Turns the two images baked by src/dev_impostor.tscn into the compressed impostor atlas."""
import sys,os; H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H+'/../textures')
import numpy as np, cv2, lib
from scipy import ndimage as nd
a=cv2.imread(H+'/../../_imp_a.png',-1)[...,[2,1,0,3]].astype('f4')/255; n=cv2.imread(H+'/../../_imp_n.png',-1)[...,[2,1,0,3]].astype('f4')/255
print(a.shape,a[...,3].mean(),n[...,3].mean(),n[...,:3][a[...,3]>.9].mean(0))
al=a[...,3]; c=a[...,:3]/np.maximum(al,1e-3)[...,None]; C=256; out=np.zeros_like(a); on=np.zeros_like(n)
for j in range(a.shape[0]//C):
    for i in range(8):
        s=(slice(j*C,j*C+C),slice(i*C,i*C+C)); m=al[s]>.6
        if not m.any(): continue
        ix=nd.distance_transform_edt(~m,return_distances=False,return_indices=True); cc=c[s][ix[0],ix[1]]; nn=(n[s][...,:3]/np.maximum(n[s][...,3:],1e-3))[ix[0],ix[1]]
        out[s]=np.dstack([np.clip(cc,0,1),al[s]]); on[s]=np.dstack([np.clip(nn,0,1),np.ones((C,C))])
        # crowns are darker deep inside: cheap occlusion from coverage around a pixel
        cov=nd.gaussian_filter(m.astype('f4'),14); on[s][...,3]=np.clip(1.25-.55*cov,.5,1)
for f,x in(('impostor_albedo',out),('impostor_normal',on)):
    cv2.imwrite(f'{lib.TEX}/{f}.webp',(np.clip(x,0,1)*255+.5).astype('u1')[...,[2,1,0,3]],[cv2.IMWRITE_WEBP_QUALITY,101]); lib.imp(f+'.webp')
