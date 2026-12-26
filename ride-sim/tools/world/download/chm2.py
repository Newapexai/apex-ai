import sys; sys.argv=['x','none']; exec(open('geo/rasters.py').read())
z=9;lat=math.radians(LAT0);x=int((LON0+180)/360*2**z);y=int((1-math.asinh(math.tan(lat))/math.pi)/2*2**z)-1
qk=''.join(str(((x>>i)&1)+2*((y>>i)&1)) for i in range(z-1,-1,-1)); print(qk)
grab(f"/vsicurl/https://dataforgood-fb-data.s3.amazonaws.com/forests/v1/alsgedi_global_v6_float/chm/{qk}.tif",'geo/chm_n.npy',1,Resampling.bilinear)
import numpy as np
a=np.load('geo/chm.npy')[0];b=np.load('geo/chm_n.npy')[0]; np.save('geo/chm_all.npy',np.maximum(a,b))
