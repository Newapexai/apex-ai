"""Compares two sums.txt of gfx_sum.c and the logs of both runs. same.py DIR_A DIR_B; ends with 1 when they differ."""
import sys
def rd(d):
    T=[];F={}
    for l in open(d+'/sums.txt'):
        w=l.split()
        if w[0]=='T': T.append(w)
        else: F.setdefault(int(w[1]),[]).append(w[2:])
    G=[f for _,f in sorted(F.items()) if len(f)>3]; return T,G
(ta,ga),(tb,gb)=rd(sys.argv[1]),rd(sys.argv[2]); print('textures',len(ta),len(tb),'pictures',len(ga),len(gb)); bad=0; big={}
def cmp(x,y,k,w):
    global bad
    if x[:k]!=y[:k]:
        bad+=1
        if bad<12: print('differs',w,x,y)
        return
    for p,q in zip(x[k:],y[k:]):
        p,q=float(p),float(q); e=abs(p-q)/max(abs(p),abs(q),1); big[w.split(':')[0]]=max(big.get(w.split(':')[0],0),e)
        if e>2e-3:
            bad+=1
            if bad<12: print('value',w,x,y,'%.4f'%e)
            break
for x,y in zip(ta,tb): cmp(x[1:],y[1:],4,'T')
for i,(f,g) in enumerate(zip(ga,gb)):
    if len(f)!=len(g): print('picture',i,'shaders',set(a[0] for a in f)^set(a[0] for a in g)); bad+=1; continue
    for x,y in zip(f,g): cmp(x,y,3,x[0]+':%d'%i)
print('BAD' if bad or len(ga)!=len(gb) or len(ta)!=len(tb) else 'SAME',bad,'largest relative differences',{k:'%.1g'%v for k,v in sorted(big.items(),key=lambda t:-t[1])[:5]})
la,lb=[[l for l in open(d+'/log.txt') if ': state' in l or 'STOP' in l] for d in sys.argv[1:3]]; print(''.join(lb)); print('log lines','same' if la==lb else 'DIFFER')
if la!=lb: print(''.join(la))
sys.exit(bool(bad) or len(ga)!=len(gb) or len(ta)!=len(tb) or la!=lb or not ga)
