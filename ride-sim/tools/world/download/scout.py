import pyarrow.fs as fs, pyarrow.dataset as ds, pyarrow.compute as pc, pyarrow.parquet as pq, sys, time, os
from concurrent.futures import ThreadPoolExecutor
fs.initialize_s3(fs.S3LogLevel.Off) if False else None
s3=fs.S3FileSystem(anonymous=True,region='us-west-2',proxy_options=os.environ.get('HTTPS_PROXY') or os.environ.get('https_proxy'),tls_ca_file_path=os.environ.get('SSL_CERT_FILE'))
W,S,E,N=28.66,46.95,28.90,47.10
R="overturemaps-us-west-2/release/2026-12-16.0"
f=(pc.field("bbox","xmin")<E)&(pc.field("bbox","xmax")>W)&(pc.field("bbox","ymin")<N)&(pc.field("bbox","ymax")>S)
def q(a):
    t=time.time(); th,ty=a
    d=ds.dataset(f"{R}/theme={th}/type={ty}/",filesystem=s3,format='parquet')
    tb=d.to_table(filter=f); pq.write_table(tb,f'geo/{ty}.parquet'); print(ty,tb.num_rows,tb.schema.names,round(time.time()-t),flush=True)
L=[("transportation","segment"),("buildings","building"),("base","land_use"),("base","land"),("base","infrastructure"),("base","water"),("divisions","division_area"),("places","place")]
with ThreadPoolExecutor(8) as ex: list(ex.map(q,L))
