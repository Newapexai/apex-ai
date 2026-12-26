"""Downloads the scanned plant sheets (Poly Haven, CC0) that sprites.py cuts leaves from. Run: python fetch_leaves.py FOLDER, then LEAVES=FOLDER SCANS=... python leaves.py"""
import sys,json,os,urllib.request,concurrent.futures as cf
D,R=sys.argv[1],'2k'; os.makedirs(D,exist_ok=True); NAMES='island_tree_01:leaves searsia_lucida: fir_tree_01:twig grass_medium_01: grass_medium_02: grass_bermuda_01: shrub_01: shrub_03: shrub_04: nettle_plant: weed_plant_02: dandelion_01:'.split(); H={'User-Agent':'asset-fetch/1.0'}
def get(u): return urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=60).read()
def one(a):
    n,part=a.split(':'); f=json.loads(get('https://api.polyhaven.com/files/'+n)); o=[]
    for k,v in f.items():
        if not isinstance(v,dict) or R not in v or k in('blend','gltf','fbx','usd','mtlx'): continue
        l=k.lower()
        if part and part not in l: continue
        w=next((q for q in('diff','alpha','nor_gl','translucent') if q in l),None)
        if not w: o.append('-'+k); continue
        e=v[R].get('png' if w=='alpha' else 'jpg') or v[R].get('png') or v[R].get('jpg'); q=f"{D}/{n}_{w}.{e['url'].rsplit('.',1)[1]}"
        if not os.path.exists(q): open(q,'wb').write(get(e['url']))
        o.append(k+' %d'%(e['size']//1000))
    return n,o
with cf.ThreadPoolExecutor(5) as ex:
    for r in ex.map(one,NAMES): print(*r,flush=True)
