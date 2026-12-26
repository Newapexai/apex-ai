"""Downloads the photoscanned surfaces (Poly Haven, CC0) that build.py uses. Run: python fetch_scans.py FOLDER, then SCANS=FOLDER python build.py"""
import sys,json,os,urllib.request,concurrent.futures as cf
from scans import GROUND,BUILD,BARK
D=sys.argv[1]; R='2k'; M=['Diffuse','nor_dx','Rough','AO','Displacement']; os.makedirs(D,exist_ok=True); H={'User-Agent':'asset-fetch/1.0'}
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=60).read()
def one(n):
    try: f=json.loads(get('https://api.polyhaven.com/files/'+n))
    except Exception as e: return n,str(e)
    o=[]
    for m in M:
        k=next((q for q in f if q.lower()==m.lower()),None)
        if not k or R not in f[k]: o.append('no '+m); continue
        e=f[k][R]; e=e.get('jpg') or e.get('png'); p=f"{D}/{n}_{m}.{e['url'].rsplit('.',1)[1]}"
        if not os.path.exists(p):
            b=get(e['url']); open(p,'wb').write(b)
        o.append(round(os.path.getsize(p)/1e3))
    return n,o
with cf.ThreadPoolExecutor(5) as ex:
    for r in ex.map(one,sorted({v[0] for d in(GROUND,BUILD,BARK) for v in d.values()})): print(*r,flush=True)
