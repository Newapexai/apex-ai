import sys,os; sys.path.insert(0,'geo')
from common import *
import rasterio
from rasterio.warp import reproject,Resampling
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT
import re,urllib.request,math
os.environ.update(AWS_NO_SIGN_REQUEST='YES',GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR',CURL_CA_BUNDLE='/root/.ccr/ca-bundle.crt',GDAL_HTTP_MAX_RETRY='4',GDAL_HTTP_RETRY_DELAY='2')
def grab(url,out,res,rs,pad=0,bands=None):
    n=int((SIZE+2*pad)/res)
    with rasterio.open(url) as s:
        with WarpedVRT(s,crs=LOCAL,transform=from_origin(-pad,SIZE+pad,res,res),width=n,height=n,resampling=rs) as v:
            a=v.read(bands) if bands else v.read()
    np.save(out,a); print(out,a.shape,a.dtype,a.min(),a.max(),float(a.mean()),flush=True)
def ls(b,p,delim='/',region='us-west-2'):
    u=f"https://{b}.s3.{region}.amazonaws.com/?list-type=2&prefix={p}&delimiter={delim}"
    t=urllib.request.urlopen(u,timeout=40).read().decode(); return re.findall(r'<Prefix>([^<]+)</Prefix>',t)[1:]
w=sys.argv[1]
if w=='dem':
    n='Copernicus_DSM_COG_10_N47_00_E028_00_DEM'
    grab(f"/vsicurl/https://copernicus-dem-30m.s3.amazonaws.com/{n}/{n}.tif",'geo/dem.npy',8,Resampling.cubic_spline,pad=4096)
if w=='wc':
    grab("/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N45E027_Map.tif",'geo/wc.npy',4,Resampling.nearest,pad=4096)
if w=='chm':
    # quadkey zoom 9
    z=9;lat=math.radians(LAT0);x=int((LON0+180)/360*2**z);y=int((1-math.asinh(math.tan(lat))/math.pi)/2*2**z)
    qk=''.join(str(((x>>i)&1)+2*((y>>i)&1)) for i in range(z-1,-1,-1)); print(qk)
    grab(f"/vsicurl/https://dataforgood-fb-data.s3.amazonaws.com/forests/v1/alsgedi_global_v6_float/chm/{qk}.tif",'geo/chm.npy',1,Resampling.bilinear)
if w=='s2':
    import json
    best=[]
    for yr in (2024,2025,2023):
        for m in (6,7):
            for p in ls('sentinel-cogs',f'sentinel-s2-l2a-cogs/35/T/PN/{yr}/{m}/'):
                i=p.rstrip('/').split('/')[-1]
                try:
                    d=json.load(urllib.request.urlopen(f"https://sentinel-cogs.s3.us-west-2.amazonaws.com/{p}{i}.json",timeout=20))
                    best.append((d['properties'].get('eo:cloud_cover',100),p+'TCI.tif',d['properties'].get('datetime'),d['bbox']))
                except Exception as e: pass
    best.sort(); print(best[:4])
    for i,b in enumerate(best[:2]): grab("/vsicurl/https://sentinel-cogs.s3.us-west-2.amazonaws.com/"+b[1],f'geo/s2_{i}.npy',5,Resampling.cubic,pad=4096)
if w=='dem46':
    n='Copernicus_DSM_COG_10_N46_00_E028_00_DEM'
    grab(f"/vsicurl/https://copernicus-dem-30m.s3.amazonaws.com/{n}/{n}.tif",'geo/dem46.npy',8,Resampling.cubic_spline,pad=4096)
