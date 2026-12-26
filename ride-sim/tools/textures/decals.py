"""Road damage: cracks, patches, manholes, oil, sealed joints. 28 slices of 512 px, plus asphalt grain for worn paint."""
from lib import *; import procedural as P
S=512
def small(m): return cv2.resize(m,(S,S),interpolation=cv2.INTER_AREA)
def branch(r,im,p,th,L,w,depth=0):
    n=int(L/4)
    for i in range(n):
        th+=r.normal(0,.22); q=p+4*np.array([np.cos(th),np.sin(th)]); cv2.line(im,tuple((p*16).astype(int)),tuple((q*16).astype(int)),1.,max(1,int(round(w*(1-.7*i/n)))),cv2.LINE_AA,4); p=q
        if depth<3 and r.random()<.045: branch(r,im,p.copy(),th+r.choice([-1,1])*r.uniform(.5,1.4),L*r.uniform(.25,.6),w*.7,depth+1)
def main():
    r=rng(3); L=[]; g=fbm(S,1,1.4,4,250); y,x=np.mgrid[0:S,0:S].astype(np.float32)/S; vig=ss(0,.12,np.minimum(np.minimum(x,1-x),np.minimum(y,1-y)))
    for k in range(4):                                                     # cracks: long, forked, map, map dense
        im=np.zeros((S,S),np.float32)
        if k==0: branch(r,im,np.array([10.,S*.5]),0.,S*1.05,4)
        elif k==1: [branch(r,im,np.array([S*.1,S*(.2+.3*i)]),r.normal(0,.3),S*.9,3) for i in range(3)]
        if k>=2:
            d1,d2,_=cells(S,34 if k==2 else 80,40+k,relax=0); e=d2-d1+(fbm(S,50+k,1.5,3,150)-.5)*.14; d=np.hypot(x-.5,(y-.5)*1.05)+(fbm(S,60+k,2,2,20)-.5)*.35; im=(1-ss(.012,.07,e))*(1-ss(.30,.46,d))
        wide=blur(im,1.2); k_=np.clip(wide*1.5,0,1)*vig; H=1-k_; L.append((np.zeros((S,S,3),np.float32)+col(27,26,25),np.clip(k_*.92,0,1),normal(H,2.2),.95,1.))
    for k in range(4):                                                     # patches: newer, darker or rougher asphalt with sealed rim
        a,h,n,ro,o=[small(m) for m in P.asphalt(200+k,((58,58,60),(84,82,80),(50,50,52),(96,93,88))[k],22,((34,34,36),(60,58,56),(28,28,30),(70,67,63))[k],.55)]
        wob=(fbm(S,210+k,1.8,2,60)-.5)*.05; e=np.minimum(np.minimum(x,1-x),np.minimum(y,1-y))+wob; m=ss(.025,.035,e); rim=m*(1-ss(.035,.062,e)); a=mix(a,col(24,24,25),rim*(.75 if k%2==0 else .35)); L.append((a,m,n,np.where(rim>.5,.7,ro),1.))
    for k in range(4):                                                     # manholes
        d=np.hypot(x-.5,y-.5)*2; ang=np.arctan2(y-.5,x-.5); H=np.full((S,S),.5,np.float32); H[(d>.80)&(d<.84)]=.05
        if k<2: t=(np.floor(x*17)+np.floor(y*17))%2; H=np.where(d<.74,.45+.35*blur(t.astype(np.float32),1.2),H)
        else: rr=((d*7)%1<.5)&(d<.74); H=np.where(rr&(((ang*8/np.pi)%1)<.8),.85,H)
        a=mix(col(70,64,60),col(98,78,62),ss(.45,.7,fbm(S,300+k,1.8,2,100)))*(.7+.5*g[...,None]); cm=ss(.90,.93,d); c=small(P.concrete(310+k,(120,118,112))[0]); a=mix(a,c,cm); a=a*(.5+.5*np.clip(H*1.6,0,1))[...,None]; m=1-ss(.96,1.0,d+(fbm(S,320+k,1.6,2,40)-.5)*.06); L.append((a,m,normal(blur(H,.8),6),np.where(cm>.5,.9,.55),1.))
    for k in range(4):                                                     # oil and drips
        d=np.hypot(x-.5,y-.5)*2+(fbm(S,400+k,2,2,40)-.5)*1.1; m=(1-ss(.25,.85,d))*.55*vig; L.append((np.zeros((S,S,3),np.float32)+col(20,20,21),m,np.full((S,S,2),.5,np.float32),.55,1.))
    for k in range(4):                                                     # tar-sealed joint
        c=.5+(fbm(S,500+k,2.2,1,10)[S//2][None]-.5)*.7; d=np.abs(y-c)+(g-.5)*.05; m=(1-ss(.10,.15,d))*ss(0,.03,np.minimum(x,1-x)); L.append((col(26,26,27)*(.8+.5*g[...,None]),m*.95,normal(blur(m,3),2.2),.80,1.))
    while len(L)<28: L.append(L[-1])
    a=small(P.asphalt(9,(150,150,150),60,(60,60,60),.6)[0]); L.append((a,1.,np.full((S,S,2),.5,np.float32),.8,1.)); pack(L,'deco',8,S,93)
