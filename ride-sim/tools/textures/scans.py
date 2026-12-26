"""Photoscanned surfaces from Poly Haven (CC0). Each takes the place of one procedural layer and keeps that layer's calibrated average colour."""
import os; from lib import *
DIR=os.environ.get('SCANS','')
# layer: (scan, how much of the layer's hue to take over, contrast)
GROUND={0:('asphalt_track',.9,1.5),1:('asphalt_floor',.9,1.0),2:('gravel_floor_02',.8,1.0),3:('dry_mud_field_001',.6,1.1),4:('forrest_ground_01',.7,1.0),5:('leafy_grass',.85,1.0),6:('forest_leaves_03',.6,1.0),7:('brown_mud_03',.7,1.0),8:('patterned_brick_floor',.5,.8),9:('gravel_floor',.5,1.0)}
BUILD={0:('painted_plaster_wall',1.,1.0),1:('plastered_wall',1.,1.0),4:('red_brick',.35,1.0),7:('concrete_wall_007',.8,1.0),8:('asbestos_sheet_02',.8,1.0),11:('clay_roof_tiles_03',.4,1.0),13:('weathered_planks',.7,1.0),14:('wood_planks_grey',.8,1.0),18:('stone_wall',.3,1.0)}
BARK={0:('bark_brown_02',.7,.9),1:('tree_bark_03',.7,.9),2:('bark_brown_01',.7,.9),4:('trident_maple_bark',.8,1.0)}
CRACKS={('ground',1):1.0}          # layers that keep the crack network of the procedural surface
SIZE={'asphalt_track':2.0,'asphalt_floor':2.35,'gravel_floor_02':2.0,'dry_mud_field_001':3.0,'forrest_ground_01':2.0,'leafy_grass':2.0,'forest_leaves_03':2.3,'brown_mud_03':1.3,'patterned_brick_floor':1.81,'gravel_floor':2.25}
def load(n,k,size,grey=False):
    for e in('jpg','png'):
        f=f'{DIR}/{n}_{k}.{e}'
        if os.path.exists(f):
            i=cv2.imread(f,0 if grey else 1).astype(np.float32)/255; i=cv2.resize(i,(size,size),interpolation=cv2.INTER_AREA); return i if grey else i[...,::-1]
def wave(size,f,seed):
    r=np.random.default_rng(seed); g=r.normal(0,1,(size,size)); return (lambda q:(q/q.std()).astype(np.float32))(gaussian_filter(g,size/f/2.5,mode='wrap'))
def cracks(size,seed=5):
    """crack network of tired asphalt: long joints that branch into smaller fields, wandering, uneven in width, closed in places; tiles"""
    y,x=np.mgrid[0:size,0:size].astype(np.float32)/size; x=x+.016*wave(size,7,seed)+.0042*wave(size,38,seed+1); y=y+.016*wave(size,7,seed+2)+.0042*wave(size,38,seed+3); out=np.zeros((size,size),np.float32)
    for n,wd,lo,k in((7,.0022,-.55,1),(34,.0013,.55,2)):
        p=np.random.default_rng(seed+k).random((n,2)); P=np.concatenate([p+[i,j] for i in(-1,0,1) for j in(-1,0,1)]); q=np.c_[x.ravel(),y.ravel()]; d,i=cKDTree(P).query(q,k=2); e=(d[:,1]-d[:,0])*.5/np.maximum(np.linalg.norm(P[i[:,0]]-P[i[:,1]],axis=1),1e-3)*(d.sum(1)); e=e.reshape(size,size)
        w=wd*np.clip(1+.55*wave(size,16,seed+10*k),.25,2.2); on=ss(lo-.25,lo+.25,wave(size,4,seed+20*k)); out=np.maximum(out,(1-ss(w*.55,w*1.5,e))*on)
    return out.astype(np.float32)
def use(layers,table,size=1024,name=''):
    """returns the layers with the scans in place of the procedural ones"""
    if not DIR: print('no SCANS folder: procedural surfaces'); return layers
    out=list(layers)
    for l,(n,hue,con) in table.items():
        a0,h0,n0,r0,o0=layers[l]; lum=np.array([.2126,.7152,.0722],np.float32); T=(np.asarray(a0,np.float32)**2.2).reshape(-1,3).mean(0)
        a=load(n,'Diffuse',size)**2.2; L=a@lum
        g=blur(L,size/9); a=a*((L.mean()/np.maximum(g,1e-4))**.7)[...,None]                    # large light and dark areas would show the repeat
        M=a.reshape(-1,3).mean(0); gl=(T@lum)/(M@lum); a=a*(gl*(1-hue)+hue*T/M); a=a/(a.reshape(-1,3).mean(0)@lum)*(T@lum); m=a.reshape(-1,3).mean(0); a=np.maximum(m+(a-m)*con,0)
        d=load(n,'Displacement',size,True); d=d-blur(d,size/9); q=np.percentile(d,[2,98]); h=np.clip((d-np.median(d))/max(q[1]-q[0],1e-4)*.8+.5,0,1)
        no=load(n,'nor_dx',size); r=load(n,'Rough',size,True); r=np.clip(r+(np.mean(r0)-r.mean())*.6,.05,1); o=load(n,'AO',size,True); o=np.ones_like(r) if o is None else np.clip(o/max(np.percentile(o,95),.2),0,1)
        if (name,l) in CRACKS:
            c=cracks(size)*CRACKS[name,l]; gx=(np.roll(c,1,1)-np.roll(c,-1,1))*.9; gy=(np.roll(c,1,0)-np.roll(c,-1,0))*.9
            a=a*(1-.82*c)[...,None]*(1-.16*blur(c,5))[...,None]; h=h*(1-c)+.10*c; no=no*1.; no[...,0]=np.clip(no[...,0]-gx*.5,0,1); no[...,1]=np.clip(no[...,1]-gy*.5,0,1); r=r*(1-c)+.95*c; o=o*(1-.55*c)
        out[l]=(np.clip(a,0,1)**(1/2.2),h,no[...,:2],r,o); print('  scan',l,n,'mean',np.round((np.clip(a,0,1)**(1/2.2)).reshape(-1,3).mean(0)*255).astype(int))
    return out
