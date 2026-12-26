import numpy as np
from pyproj import Transformer, CRS
LON0,LAT0=28.750,47.0335; SIZE=4096
LOCAL=CRS.from_proj4(f"+proj=tmerc +lat_0={LAT0} +lon_0={LON0} +k=1 +x_0={SIZE/2} +y_0={SIZE/2} +ellps=WGS84 +units=m")
# local frame: x east 0..4096, y north 0..4096. Raster row 0 = north (z = 4096-y)
to_local=Transformer.from_crs(4326,LOCAL,always_xy=True)
to_ll=Transformer.from_crs(LOCAL,4326,always_xy=True)
import os, hashlib
DATA=os.environ.get('RIDE_DATA',os.path.join(os.path.dirname(__file__),'..','..','build','geo'))   # raw downloads
GAME=os.path.join(os.path.dirname(__file__),'..','..','game')
HMIN,HRANGE=0.0,300.0                       # metres encoded in the 16 bit height map
def hash01(*a):
    return int.from_bytes(hashlib.blake2b(repr(a).encode(),digest_size=6).digest(),'big')/2**48
