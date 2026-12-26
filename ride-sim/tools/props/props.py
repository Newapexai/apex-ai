"""Street furniture meshes -> game/world/propmesh.bin and the sign atlas. Local frame: y up, -z toward the road, +x sign face."""
import sys,os; H_=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[H_+'/../world',H_+'/../textures']
import numpy as np, struct, json
from mesher import *; from PIL import Image, ImageDraw, ImageFont
import lib
OUT=H_+'/../../game/world/propmesh.bin'; SIGN,LAMP=1,2
class P(Mesh):
    def tube(s,p,r0,r1,layer,tint,n=8,buf=0,cap=True,ao0=1.):
        p=np.asarray(p,float); d=np.gradient(p,axis=0); d/=np.linalg.norm(d,axis=1)[:,None]; ref=np.array([1.,0,0]) if abs(d[0][0])<.8 else np.array([0,0,1.]); R=np.linspace(r0,r1,len(p)); a=np.arange(n+1)/n*2*np.pi; rings=[]; L=0; Ls=[0]
        for k in range(len(p)):
            ref=ref-d[k]*(ref@d[k]); ref/=np.linalg.norm(ref); b=np.cross(d[k],ref); rings.append((p[k]+R[k]*(np.cos(a)[:,None]*ref+np.sin(a)[:,None]*b),np.cos(a)[:,None]*ref+np.sin(a)[:,None]*b)); 
            if k: L+=np.linalg.norm(p[k]-p[k-1]); Ls.append(L)
        B=s.b[buf]
        for k in range(len(p)-1):
            for j in range(n):
                P4=[rings[k][0][j],rings[k][0][j+1],rings[k+1][0][j+1],rings[k+1][0][j]]; N4=[rings[k][1][j],rings[k][1][j+1],rings[k+1][1][j+1],rings[k+1][1][j]]; u=2*np.pi*max(r0,.05)/n; i=B.cnt
                g=np.cross(np.subtract(P4[1],P4[0]),np.subtract(P4[3],P4[0])); 
                if g@N4[0]<0: P4=P4[::-1]; N4=N4[::-1]; uv=[(j*u,-Ls[k+1]),((j+1)*u,-Ls[k+1]),((j+1)*u,-Ls[k]),(j*u,-Ls[k])]
                else: uv=[(j*u,-Ls[k]),((j+1)*u,-Ls[k]),((j+1)*u,-Ls[k+1]),(j*u,-Ls[k+1])]
                B.p.append(np.array(P4)); B.n.append(np.array(N4)); B.uv.append(uv); a0=ao0 if k==0 else 1.; B.c.append([(*tint,int(255*a0))]*4); B.d.append([(L[layer] if isinstance(L,dict) else LAY[layer],0,0,0)]*4); B.idx+=[i,i+2,i+1,i,i+3,i+2]; B.cnt+=4
        if cap:
            q=rings[-1][0]; 
            for j in range(1,n-1): t=[q[0],q[j],q[j+1]]; t=t if np.cross(np.subtract(t[1],t[0]),np.subtract(t[2],t[0]))@d[-1]>0 else t[::-1]; B.tri(t,[(0,0),(.1,0),(.1,.1)],LAY[layer],tint)
    def bx(s,c,h,layer,tint,ao0=1.,buf=0): s.box((c[0],c[2]),(1,0),h[0],h[2],c[1]-h[1],c[1]+h[1],LAY[layer],tint,ao0,bottom=True,buf=buf)
LAY=L
def mk(f): m=P(); f(m); return m
def plate(m,c,w,h,cell,shape='rect',face=1,x=.0):
    """sign face looking along +x, grey back"""
    y=c[1]; z=c[2]; x=c[0]; u0,v0,uw,vh=cell; e=.012
    F=[(x+e,y-h/2,z+w/2),(x+e,y-h/2,z-w/2),(x+e,y+h/2,z-w/2),(x+e,y+h/2,z+w/2)]; m.b[SIGN].quad(F,[(u0,v0+vh),(u0+uw,v0+vh),(u0+uw,v0),(u0,v0)],0,(255,255,255)); B=[(x-e*.2,p[1],p[2]) for p in F][::-1]; m.b[SIGN].quad(B,[(u0+uw,v0+vh),(u0,v0+vh),(u0,v0),(u0+uw,v0)][::-1] if False else [(u0,v0),(u0+uw,v0),(u0+uw,v0+vh),(u0,v0+vh)],1,(150,152,154))
GR=(160,162,162)
def pole(m,lamp=False):
    m.box((0,0),(1,0),.105,.12,-.5,8.6,LAY['concrete'],(196,192,184),.6)
    for y in(7.55,8.15):
        m.box((0,0),(1,0),.03,.62 if y>8 else .5,y,y+.05,LAY['metal_rust'],(120,110,100),bottom=True)
        for z in((-.58,-.2,.2,.58) if y>8 else (-.45,.45)): m.tube([(0,y+.05,z),(0,y+.12,z),(0,y+.17,z)],.035,.028,'metal_paint',(214,214,206),6)
    if lamp: arm(m,8.0,1.5)
def arm(m,y,l,both=False):
    m.tube([(0,y-.6,-.1),(0,y+.1,-.35),(0,y+.32,-l*.6),(0,y+.36,-l)],.028,.024,'metal_paint',GR,6); head(m,(0,y+.36,-l-.22))
def head(m,c): m.bx(c,(.11,.035,.30),'metal_paint',(70,72,74)); x,y,z=c; m.b[LAMP].quad([(x-.09,y-.037,z-.26),(x+.09,y-.037,z-.26),(x+.09,y-.037,z+.22),(x-.09,y-.037,z+.22)][::1],[(0,0),(1,0),(1,1),(0,1)],0,(255,255,255))
def city(m): m.tube([(0,-.3,0),(0,.9,0)],.095,.095,'metal_paint',GR,10); m.tube([(0,.9,0),(0,8.4,0)],.072,.045,'metal_paint',GR,10); m.tube([(0,8.2,0),(0,8.75,-.35),(0,8.9,-1.1),(0,8.92,-1.7)],.032,.028,'metal_paint',GR,6); head(m,(0,8.92,-1.95)); m.box((0,0),(1,0),.17,.17,-.3,.06,LAY['concrete'],(170,166,158))
def post(m,h=2.9): m.tube([(0,-.3,0),(0,h,0)],.03,.03,'metal_paint',GR,8)
C=lambda i,j,w=1,h=1:(i/8,j/8,w/8,h/8)
def sign(cell,h=2.55,s=.72): return lambda m:(post(m,h+.34),plate(m,(.034,h,0),s,s,cell))
def name(m): post(m,2.7); plate(m,(.034,2.5,0),.95,.24,(0,0,1,1)); m.b[SIGN].d[-2]=[(2,0,0,0)]*4
def town(m): [m.tube([(0,-.3,z),(0,2.6,z)],.03,.03,'metal_paint',GR,8) for z in(-.6,.6)]; plate(m,(.034,2.2,0),1.75,.62,C(0,3,4,1.42))
def bus(m):
    c=(74,92,112)
    for x in(-1.7,1.7):
        for z in(-.45,.75): m.tube([(x,-.2,z),(x,2.35,z)],.04,.04,'metal_paint',c,8)
    m.bx((0,2.42,.1),(1.95,.05,.85),'metal_paint',c); m.bx((0,.45,.55),(1.4,.03,.19),'planks_paint',(150,120,90)); [m.bx((x,.2,.55),(.04,.24,.15),'metal_paint',c) for x in(-1.1,1.1)]
    m.bx((0,1.25,.78),(1.68,.95,.012),'sheet',(150,170,186)); [m.bx((x,1.25,.35),(.012,.95,.40),'sheet',(150,170,186)) for x in(-1.72,1.72)]; m.bx((0,-.05,.2),(2.3,.07,1.2),'concrete',(176,172,164))
def bench(m): [m.bx((0,.45,z),(.8,.02,.05),'planks_paint',(150,110,76)) for z in(-.14,0,.14)]; [m.bx((x,.2,0),(.03,.22,.18),'metal_paint',(50,50,52)) for x in(-.6,.6)]
def container(m):
    for k,x in enumerate((-1.6,-.1,1.4)):
        c=((66,104,72),(72,98,126),(66,104,72))[k]; m.bx((x,.72,0),(.62,.55,.48),'metal_paint',c,.6); m.bx((x,1.31,0),(.66,.05,.52),'metal_paint',(60,62,64)); [m.tube([(x+a*.5,.0,b*.36),(x+a*.5,.17,b*.36)],.07,.07,'metal_paint',(30,30,30),6) for a in(-1,1) for b in(-1,1)]
def well(m):
    m.tube([(0,-.3,0),(0,.85,0)],.62,.62,'rubble',(214,206,190),16,cap=False,ao0=.6); m.tube([(0,.85,0),(0,.93,0)],.68,.68,'concrete',(190,186,176),16); m.tube([(0,.931,0),(0,.94,0)],.48,.48,'metal_paint',(40,90,110),16); bl=(70,116,150)
    for a in(-1,1):
        for b in(-1,1): m.tube([(a*.95,-.2,b*.95),(a*.95,2.25,b*.95)],.055,.055,'planks_paint',bl,6)
    apex=(0,3.35,0); e=1.35; q=[(-e,2.2,e),(e,2.2,e),(e,2.2,-e),(-e,2.2,-e)]
    for i in range(4): a,b=q[i],q[(i+1)%4]; m.b[0].tri([a,b,apex],[(0,0),(2.7,0),(1.35,-1.75)],LAY['metal_paint'],(120,132,128)); m.b[0].tri([b,a,(0,3.3,0)],[(0,0),(2.7,0),(1.35,1.75)],LAY['planks_paint'],(150,130,100),(.5,.5,.4))
    for i in range(4): a,b=q[i],q[(i+1)%4]; c=((a[0]+b[0])/2,2.2,(a[2]+b[2])/2); m.box((c[0]*.98,c[2]*.98),(1,0) if a[2]==b[2] else (0,1),e,.02,2.03,2.21,LAY['planks_paint'],bl,bottom=True)
    m.tube([(-.95,1.35,0),(.95,1.35,0)],.07,.07,'planks_raw',(150,130,110),8); m.tube([(0,3.3,0),(0,3.75,0)],.02,.012,'metal_paint',(200,170,90),6)
def cross(m):
    m.bx((0,.2,0),(.55,.35,.55),'concrete',(196,192,182),.6); m.bx((0,1.9,0),(.08,1.45,.08),'planks_paint',(196,176,140)); m.bx((0,2.55,0),(.62,.08,.07),'planks_paint',(196,176,140)); m.bx((0,1.6,-.09),(.05,.36,.03),'metal_paint',(196,160,80)); m.bx((0,1.72,-.09),(.26,.04,.03),'metal_paint',(196,160,80))
    for s in(-1,1): a,b=(0,3.62,-.5),(s*.95,2.95,-.5); m.b[0].quad([(b[0],b[1],.4),(b[0],b[1],-.5),(0,3.62,-.5),(0,3.62,.4)][::s],[(0,0),(.9,0),(.9,-1.1),(0,-1.1)][::s],LAY['metal_paint'],(110,126,130)); m.b[0].quad([(b[0],b[1],.4),(b[0],b[1],-.5),(0,3.6,-.5),(0,3.6,.4)][::-s],[(0,0),(.9,0),(.9,-1.1),(0,-1.1)],LAY['planks_paint'],(150,130,110),(.5,)*4)
def tower(m):
    H=27; w=lambda y:2.6*(1-y/H)+.42; T='metal_rust'; c=(190,192,192); q=lambda y,i:((w(y)*(1 if i in(0,3) else -1))*.5,y,(w(y)*(1 if i<2 else -1))*.5)
    ys=[0,4.5,8.5,12,15,17.7,20,22,24,26,H]
    for i in range(4):
        m.tube([q(y,i) for y in(-.5,9,18,H)],.07,.05,T,c,4)
        for a,b in zip(ys[:-1],ys[1:]): m.tube([q(a,i),q(b,(i+1)%4)],.03,.03,T,c,3,cap=False); m.tube([q(b,i),q(a,(i+1)%4)],.03,.03,T,c,3,cap=False); m.tube([q(b,i),q(b,(i+1)%4)],.03,.03,T,c,3,cap=False)
    for y,l in((19,3.6),(22.5,4.4),(26,3.2)):
        for s in(-1,1): m.tube([(0,y+.7,0),(s*l,y,0)],.045,.03,T,c,4); m.tube([(0,y-.1,0),(s*l,y,0)],.045,.03,T,c,4); m.tube([(s*l,y,0),(s*l,y-1.5,0)],.09,.09,'metal_paint',(150,110,90),6)
def signal(m): post(m,3.4); m.bx((.12,3.0,0),(.11,.46,.15),'metal_paint',(34,36,38)); m.b[SIGN].quad([(.235,2.56,.13),(.235,2.56,-.13),(.235,3.44,-.13),(.235,3.44,.13)],[(7/8,2/8+.125*2),(1,2/8+.125*2),(1,2/8),(7/8,2/8)],3,(255,255,255))
def delin(m): m.bx((0,.45,0),(.055,.55,.03),'metal_paint',(236,236,232)); m.bx((0,.78,0),(.057,.09,.032),'metal_paint',(24,24,26)); m.bx((0,.78,-.034),(.02,.05,.002),'metal_paint',(255,140,40))
TYPES=['pole','pole_lamp','lamp_city','lamp_double','sign_give','sign_main','sign_cross','sign_30','sign_50','sign_90','sign_town','sign_stop','bus_stop','bench','bin','container','well','cross','tower','signal','km_post','sign_curve','guard','sign_bus','delineator','street_name']
F=dict(pole=pole,pole_lamp=lambda m:pole(m,True),lamp_city=city,sign_give=sign(C(0,0)),sign_main=sign(C(1,0)),sign_cross=sign(C(2,0),s=.68),sign_30=sign(C(3,0)),sign_50=sign(C(4,0)),sign_90=sign(C(5,0)),sign_stop=sign(C(6,0)),sign_bus=sign(C(7,0),s=.62),sign_town=town,bus_stop=bus,bench=bench,container=container,well=well,cross=cross,tower=tower,signal=signal,sign_curve=sign(C(0,1)),delineator=delin,street_name=name)
def atlas():
    from PIL import ImageDraw
    S=256; im=Image.new('RGBA',(2048,2048),(0,0,0,0)); d=ImageDraw.Draw(im); fnt=lambda s,b=True:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans%s.ttf'%('-Bold' if b else ''),s); R,W,B,K=(182,22,28,255),(236,236,232,255),(18,62,140,255),(18,18,20,255); m=8
    def at(i,j): return i*S,j*S
    def tri(x,y,flip): p=[(x+m,y+30),(x+S-m,y+30),(x+S/2,y+S-22)] if flip else [(x+S/2,y+18),(x+S-m,y+S-32),(x+m,y+S-32)]; d.polygon(p,R); c=(sum(a for a,_ in p)/3,sum(b for _,b in p)/3); d.polygon([(c[0]+(a-c[0])*.70,c[1]+(b-c[1])*.70) for a,b in p],W)
    x,y=at(0,0); tri(x,y,True); x,y=at(1,0); d.polygon([(x+S/2,y+m),(x+S-m,y+S/2),(x+S/2,y+S-m),(x+m,y+S/2)],W); d.polygon([(x+S/2,y+38),(x+S-38,y+S/2),(x+S/2,y+S-38),(x+38,y+S/2)],(240,180,20,255))
    x,y=at(2,0); d.rounded_rectangle((x+m,y+m,x+S-m,y+S-m),14,W); d.rounded_rectangle((x+m+6,y+m+6,x+S-m-6,y+S-m-6),10,B); d.polygon([(x+S/2,y+34),(x+S-30,y+S-44),(x+30,y+S-44)],W); d.ellipse((x+118,y+74,x+140,y+96),fill=K); d.line([(x+128,y+98),(x+124,y+140)],K,15); d.line([(x+124,y+140),(x+104,y+188)],K,11); d.line([(x+124,y+140),(x+150,y+186)],K,11); d.line([(x+127,y+104),(x+104,y+132)],K,8); d.line([(x+127,y+104),(x+152,y+126)],K,8); [d.rectangle((x+58+i*26,y+194,x+72+i*26,y+206),fill=K) for i in range(6)]
    for i,t in((3,'30'),(4,'50'),(5,'90')): x,y=at(i,0); d.ellipse((x+m,y+m,x+S-m,y+S-m),fill=R); d.ellipse((x+m+30,y+m+30,x+S-m-30,y+S-m-30),fill=W); d.text((x+S/2,y+S/2),t,K,fnt(118),'mm')
    x,y=at(6,0); p=[(x+S/2+122*np.cos(a),y+S/2+122*np.sin(a)) for a in np.arange(8)*np.pi/4+np.pi/8]; d.polygon(p,W); d.polygon([(x+S/2+113*np.cos(a),y+S/2+113*np.sin(a)) for a in np.arange(8)*np.pi/4+np.pi/8],R); d.text((x+S/2,y+S/2),'STOP',W,fnt(74),'mm')
    x,y=at(7,0); d.rounded_rectangle((x+20,y+m,x+S-20,y+S-m),12,B); d.rectangle((x+48,y+60,x+S-48,y+S-52),fill=W); d.rounded_rectangle((x+66,y+92,x+190,y+176),10,K); [d.rectangle((x+76+i*28,y+102,x+98+i*28,y+130),fill=W) for i in range(4)]; [d.ellipse((x+c-12,y+164,x+c+12,y+188),fill=K) for c in(94,162)]
    x,y=at(0,1); tri(x,y,False); d.line([(x+118,y+196),(x+118,y+150),(x+146,y+122),(x+146,y+92)],K,17,'curve')
    x,y=at(0,3); d.rounded_rectangle((x+6,y+6,x+1018,y+357),20,K); d.rounded_rectangle((x+14,y+14,x+1010,y+349),16,W); d.text((x+512,y+182),'DURLEȘTI',K,fnt(168),'mm')
    x,y=at(7,2); d.rectangle((x,y,x+S,y+2*S),fill=(24,24,26,255)); [d.ellipse((x+48,y+14+i*164,x+208,y+14+i*164+156),fill=c) for i,c in enumerate(((90,14,12,255),(96,66,10,255),(20,220,120,255)))]
    im.save(lib.TEX+'/signs.webp',quality=95,exact=True); lib.imp('signs.webp')
    names=json.load(open(H_+'/../../game/world/world.json'))['sign_names']; n=len(names); im=Image.new('RGB',(1024,4096),(16,52,120)); d=ImageDraw.Draw(im); rows=-(-n//2); assert rows*32<=4096
    for i,t in enumerate(names):
        x,y=(i%2)*512,(i//2)*32; d.rectangle((x+1,y+1,x+510,y+30),outline=(230,230,230)); t=t.replace('ş','ș').replace('ţ','ț').upper(); f=fnt(21)
        while d.textlength(t,f)>494: f=fnt(f.size-1)
        d.text((x+256,y+16),t,(238,238,238),f,'mm')
    im.save(lib.TEX+'/street_names.webp',quality=95); lib.imp('street_names.webp'); print('street plates',n)
if __name__=='__main__':
    from chunks import pk
    atlas(); blob=struct.pack('<i',len(TYPES)); 
    for t in TYPES: m=mk(F[t]) if t in F else P(); blob+=b''.join(pk(b.arrays()) for b in m.b); print(t,[len(b.idx)//3 for b in m.b],end=' ')
    open(OUT,'wb').write(blob); print('\nKB',len(blob)//1000)
