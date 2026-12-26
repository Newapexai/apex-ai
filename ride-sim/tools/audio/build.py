"""All sounds are computed here. Loops are periodic by construction (built in the frequency domain or with wrapped grains), so they have no seam."""
import numpy as np, soundfile as sf, os, sys
from scipy.signal import fftconvolve
from concurrent.futures import ProcessPoolExecutor
SR=44100; OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','game','snd')
def rng(s): return np.random.default_rng(abs(hash(s))%2**32 if not isinstance(s,int) else s)
def seed(n): return sum((i+1)*ord(c) for i,c in enumerate(n))*7919%2**31
def noise(n,shape,r):
    """periodic noise with the given amplitude over frequency"""
    f=np.fft.rfftfreq(n,1/SR); a=shape(np.maximum(f,1.)); x=np.fft.irfft(a*(r.normal(size=len(f))+1j*r.normal(size=len(f))),n); return x/(x.std()+1e-12)
def slow(n,hz,r,p=1.): return noise(n,lambda f:np.exp(-(f/hz)**2)*(f>=SR/n*.9),r)**1*p
def band(lo,hi,sl=2.,tilt=0.): return lambda f:1/np.sqrt((1+(lo/f)**(2*sl))*(1+(f/hi)**(2*sl)))*(f/1000.)**tilt
def peaks(f,ps): return sum(g/np.sqrt(1+((f-c)/w)**2) for c,w,g in ps)
def norm(x,rms=.12,pk=.95): x=x-x.mean(0); x=x*rms/(np.sqrt((x**2).mean())+1e-12); m=np.abs(x).max(); return x*min(1,pk/m) if m>pk else x
def save(name,x,rms=.12):
    x=norm(x,rms) if rms else x*.95/max(np.abs(x).max(),1e-9); sf.write(f'{OUT}/{name}.ogg',x.astype(np.float32),SR,format='OGG',subtype='VORBIS'); return name,round(len(x)/SR,1)
def add(x,g,at,wrap=True):
    n=len(x); 
    if wrap: np.add.at(x,(int(at)+np.arange(len(g)))%n,g)
    else: k=min(len(g),n-int(at)); x[int(at):int(at)+k]+=g[:k]
def modes(ms,dur,r,click=.0):
    t=np.arange(int(dur*SR))/SR; y=sum(a*np.exp(-t*d)*np.sin(2*np.pi*f*t+r.random()*6.28) for f,d,a in ms); return y+click*r.normal(size=len(t))*np.exp(-t*900)
# ---- motors. The pitch follows the machine at run time; three loops cover low, middle and high speed
def motor(k,ref,i):
    r=rng(seed(k)+i); fe=ref; pp=4 if k=='surron' else 15; revs=max(8,int(round(4.6*fe/pp))); n=int(round(revs*pp/fe*SR)); fe=revs*pp*SR/n; t=np.arange(n)/SR; fm=fe/pp; x=np.zeros(n)
    H={'surron':{1:.10,2:.55,4:.20,6:.80,8:.10,12:.55,18:.22,24:.16,36:.05},'g4':{1:.35,2:.60,3:.10,4:.18,6:1.0,12:.42,18:.16,24:.08},'g2m':{1:.30,2:.75,3:.12,4:.12,6:.85,12:.50,18:.22,24:.10}}[k]
    for h,a in H.items():
        f=fe*h; 
        if f>15000: continue
        res=1+1.6*np.exp(-((np.log2(f/1150.))/.8)**2)+.9*np.exp(-((np.log2(f/3300.))/.5)**2); a=a*res/(1+(f/6500.)**2)*[1.25,1.,.85][i]**(1 if h>4 else -1)
        am=1+.16*slow(n,3.5,r)+.10*np.sin(2*np.pi*fm*t+r.random()*6)+.06*np.sin(4*np.pi*fm*t+r.random()*6); ph=r.random()*6.28+.05*slow(n,2.,r); x+=a*am*np.sin(2*np.pi*f*t+ph)
        for sb in(1,2) if k!='surron' else(1,): x+=a*.10*np.sin(2*np.pi*(f+sb*fm)*t+r.random()*6)+a*.10*np.sin(2*np.pi*(f-sb*fm)*t+r.random()*6)
    if k=='surron':       # gear mesh of the first stage and the hiss of the belt
        for z,a in((17,.30),(34,.16),(51,.05)):
            f=fm*z; x+=a*(1+.25*slow(n,6,r))*np.sin(2*np.pi*f*t+.08*slow(n,5,r)) if f<14000 else 0
        x+=.10*noise(n,band(1500,7000),r)*(1+.4*np.sin(2*np.pi*fm*2*t))
    else: x+=.07*noise(n,band(250,2400),r)*(1+.5*np.sin(2*np.pi*fm*t))
    return save(f'motor_{k}_{i}',x,.13)
def chain():
    r=rng(5); n=int(4.4*SR); x=np.zeros(n); links=440
    for k in range(links): g=modes([(r.uniform(2300,3000),420,.5),(r.uniform(4200,6200),600,.5),(r.uniform(700,900),260,.3)],.02,r,.3); add(x,g*r.uniform(.4,1.),k*n/links+r.normal()*30)
    return save('chain',x+.02*noise(n,band(800,6000),r),.09)
def inverter(): r=rng(6); n=int(3.1*SR); t=np.arange(n)/SR; q=lambda f:round(f*n/SR)*SR/n; return save('inverter',sum(a*np.sin(2*np.pi*q(f)*t+.4*slow(n,4,r)) for f,a in((7900,.4),(8060,.25),(11900,.2),(3950,.12)))*(1+.3*slow(n,7,r))+.25*noise(n,band(5000,9000),r),.05)
# ---- tyres
def grains(n,rate,make,r,vary=.5):
    x=np.zeros(n); 
    for at in np.sort(r.random(int(rate*n/SR)))*n: add(x,make()*(r.random()**vary),at)
    return x
def tyre_asphalt(): r=rng(11); n=int(11.3*SR); x=noise(n,lambda f:band(90,1100,1.6)(f)*(1+1.4*np.exp(-(np.log2(f/760.)/.55)**2)+1.2*np.exp(-(np.log2(f/210.)/.5)**2)),r)*(1+.10*slow(n,5,r)+.06*slow(n,23,r)); return save('tyre_asphalt',x+.05*noise(n,band(2200,8000),r))
def tyre_rough():
    r=rng(12); n=int(12.7*SR); x=noise(n,lambda f:band(60,1500,1.4)(f)*(1+1.6*np.exp(-(np.log2(f/330.)/.7)**2)),r)*(1+.28*slow(n,9,r)+.15*slow(n,40,r)); s=grains(n,160,lambda:modes([(r.uniform(900,3200),700,.5),(r.uniform(180,420),220,.6)],.018,r,.5),r,2.); return save('tyre_rough',x/x.std()+.55*s/s.std())
def tyre_gravel():
    r=rng(13); n=int(13.1*SR); stone=lambda:modes([(r.uniform(1500,5200),r.uniform(350,900),.7),(r.uniform(3200,9500),900,.5),(r.uniform(260,700),300,.5)],.016,r,.9); a=grains(n,1500,stone,r,2.5); b=grains(n,120,lambda:1.6*stone(),r,1.); x=noise(n,band(70,600,1.5),r)*(1+.3*slow(n,8,r)); return save('tyre_gravel',a/a.std()+.6*b/b.std()+.6*x/x.std())
def tyre_dirt():
    r=rng(14); n=int(12.2*SR); x=noise(n,band(45,420,1.5),r)*(1+.40*slow(n,7,r)+.2*slow(n,30,r)); g=grains(n,300,lambda:modes([(r.uniform(500,1700),700,.6),(r.uniform(120,260),180,.7)],.02,r,.6),r,3.); return save('tyre_dirt',x/x.std()+.45*g/g.std()+.10*noise(n,band(1500,5000),r))
def tyre_grass():
    r=rng(15); n=int(12.9*SR); x=noise(n,band(500,5200,1.3),r)*np.maximum(1+.55*slow(n,11,r)+.25*slow(n,45,r),0.05); l=noise(n,band(50,320,1.5),r)*(1+.3*slow(n,6,r)); tw=grains(n,9,lambda:modes([(r.uniform(1200,3800),500,.8),(r.uniform(2800,7000),800,.6)],.03,r,1.2),r,2.); return save('tyre_grass',x/x.std()*.75+l/l.std()*.8+.35*tw/tw.std())
def tyre_paving():      # joints every 20 cm, at 5 m/s
    r=rng(16); n=int(8*SR); x=.35*noise(n,band(90,1300,1.5),r); m=200
    for k in range(m): add(x,modes([(r.uniform(150,210),120,.9),(r.uniform(420,620),240,.6),(r.uniform(1300,2100),520,.3)],.035,r,.5)*r.uniform(.5,1.),k*n/m+r.normal()*60)
    return save('tyre_paving',x)
def knobs():     # tread blocks, 100 per second
    r=rng(17); n=int(6*SR); x=np.zeros(n); m=600; t=np.arange(n)/SR
    for k in range(m): add(x,modes([(r.uniform(95,115),70,.7),(r.uniform(240,330),160,.5),(r.uniform(700,1100),420,.25)],.03,r,.35)*r.uniform(.6,1.),k*n/m+r.normal()*22)
    return save('knobs',x)
def wet(): r=rng(18); n=int(10.7*SR); x=noise(n,band(1200,7500,1.2),r)*(1+.22*slow(n,9,r)); d=grains(n,420,lambda:modes([(r.uniform(900,4200),400,.8)],.02,r,.3),r,3.); return save('tyre_wet',x/x.std()+.3*d/d.std())
def skid(): r=rng(19); n=int(5.3*SR); t=np.arange(n)/SR; w=1+.05*slow(n,5,r); ph=2*np.pi*np.cumsum(820*w)/SR; ph*=round(ph[-1]/(2*np.pi))*2*np.pi/ph[-1]; x=(np.sin(ph+.8*np.sin(ph))+.4*np.sin(2*ph))*np.maximum(.5+.6*slow(n,12,r),0)+.8*noise(n,lambda f:peaks(f,[(850,160,1.),(1700,300,.5),(420,200,.5)]),r); return save('skid',x)
def brake(): r=rng(20); n=int(4.9*SR); x=noise(n,lambda f:peaks(f,[(1900,220,.8),(3300,300,.6),(5200,500,.4),(640,200,.5)]),r)*(1+.35*np.sin(2*np.pi*round(9*n/SR)*np.arange(n)/n)+.2*slow(n,14,r)); return save('brake',x,.08)
# ---- wind at the microphone
def wind_lo(): r=rng(31); n=int(17.3*SR); x=noise(n,lambda f:1/(1+(f/62.)**2.2)*(f>18),r); g=np.maximum(1+.75*slow(n,1.6,r)+.45*slow(n,6,r),.05); return save('wind_low',np.tanh(x*g*.75),.15)
def wind_mid(): r=rng(32); n=int(14.9*SR); x=noise(n,lambda f:band(170,900,1.1)(f)*(1+.8*np.exp(-(np.log2(f/520.)/.6)**2)),r)*np.maximum(1+.42*slow(n,1.9,r)+.2*slow(n,8,r),.1); return save('wind_mid',x)
def wind_hi(): r=rng(33); n=int(12.1*SR); x=noise(n,band(1400,6500,1.1),r)*np.maximum(1+.35*slow(n,2.6,r)+.18*slow(n,12,r),.1); return save('wind_high',x,.08)
# ---- knocks
def knock(i):
    r=rng(40+i); y=modes([(r.uniform(52,70),20,1.),(r.uniform(105,150),34,.8),(r.uniform(260,380),60,.40),(r.uniform(700,1000),95,.16),(r.uniform(1900,2600),160,.10)],.35,r,.6)
    for k in range(r.integers(2,5)): add(y,modes([(r.uniform(1500,4200),190,.13),(r.uniform(3500,7200),260,.10)],.06,r,.25),r.uniform(.006,.06)*SR,False)
    y[-900:]*=np.linspace(1,0,900); return save(f'knock_{i}',y,None)
def rattle(i): r=rng(50+i); y=np.zeros(int(.3*SR)); [add(y,modes([(r.uniform(1200,2600),160,.4),(r.uniform(3000,6500),240,.4)],.05,r,.4)*r.uniform(.2,1.)*np.exp(-k*.35),(k*.022+r.random()*.012)*SR,False) for k in range(8)]; return save(f'rattle_{i}',y,None)
def crash(): r=rng(60); y=np.zeros(int(2.2*SR)); [add(y,modes([(r.uniform(60,130),16,1.),(r.uniform(300,900),50,.6),(r.uniform(1500,4200),80,.5),(r.uniform(4000,8000),120,.3)],.5,r,1.)*a,t_*SR,False) for t_,a in((0,1.),(.11,.6),(.29,.8),(.52,.4),(.80,.3))]; n=len(y); y+=.35*noise(n,lambda f:peaks(f,[(900,500,1.),(2600,900,.8),(5200,1500,.5)]),r)*np.interp(np.arange(n)/SR,[0,.15,.3,1.3,2.2],[0,.2,1.,.4,0])*(1+.5*slow(n,18,r)); return save('crash',y,None)
def click(): r=rng(61); y=modes([(2400,300,.6),(4300,420,.5),(950,220,.35)],.06,r,.8); z=np.zeros(int(.12*SR)); add(z,y,0,False); add(z,y*.5,.045*SR,False); return save('click',z,None)
def ui(): r=rng(62); t=np.arange(int(.05*SR))/SR; return save('ui',(np.sin(2*np.pi*1150*t)*np.exp(-t*130)+.4*np.sin(2*np.pi*2300*t)*np.exp(-t*220))*np.minimum(t*900,1)*.3,.05)
# ---- surroundings
def leaves(): r=rng(70); n=int(21.7*SR); x=np.stack([noise(n,band(900,6000,.9,-.35),r) for _ in(0,1)],1); g=np.maximum(1+.55*slow(n,.45,r)+.25*slow(n,1.8,r),.12); return save('leaves',x*g[:,None],.09)
def city(): r=rng(71); n=int(19.3*SR); x=np.stack([noise(n,lambda f:1/(1+(f/110.)**1.35)*(f>28),r) for _ in(0,1)],1); y=.05*np.stack([noise(n,band(500,1600),r)*np.maximum(slow(n,.25,r),0) for _ in(0,1)],1); return save('city',x*(1+.18*slow(n,.3,r))[:,None]+y,.10)
def rainl(k):
    r=rng(72+k); n=int([16.1,14.3][k]*SR); L=[]
    for c in(0,1): L.append(noise(n,band([1100,500][k],[9000,6500][k],.9,-.1),r)*.55+(lambda g:g/g.std())(grains(n,[700,2600][k],lambda:modes([(r.uniform(1400,7800),r.uniform(500,1300),.8),(r.uniform(400,1100),420,.35)],.012,r,.7),r,3.))*.8)
    return save(['rain_light','rain_heavy'][k],np.stack(L,1)*(1+.08*slow(n,.7,r))[:,None],.12)
def helmet_rain(): r=rng(75); n=int(9.7*SR); x=grains(n,170,lambda:modes([(r.uniform(380,900),170,.8),(r.uniform(1300,2600),330,.5)],.03,r,.5),r,1.6); return save('rain_helmet',x,.08)
def thunder(i):
    r=rng(80+i); d=[9.,7.5,11.][i]; n=int(d*SR); t=np.arange(n)/SR; x=noise(n,lambda f:1/(1+(f/85.)**1.7)*(f>16),r); e=np.zeros(n)
    for k in range(9): a=r.uniform(0,d*.45); e+=r.uniform(.25,1.)*np.where(t>a,np.exp(-(t-a)/r.uniform(.5,1.7)),0)*np.minimum(np.maximum(t-a,0)*r.uniform(3,14),1)
    c=noise(n,band(200,2600,1.),r)*np.exp(-t*2.2)*np.maximum(slow(n,14,r)+.4,0)*[.30,.08,.03][i]; y=(x*e+c)*np.minimum(t*6,1)*np.minimum((d-t)*.8,1); return save(f'thunder_{i}',np.tanh(y*.55),None)
def crickets(i):
    r=rng(90+i); n=int([8.,9.3,7.1][i]*SR); t=np.arange(n)/SR; f=[4350,4720,3150][i]; x=np.zeros(n)
    if i<2:       # field cricket: three or four pulses per chirp
        per=[.37,.44][i]; m=int(round(n/SR/per)); 
        for k in range(m):
            for p in range(4 if i else 3): d=int(.017*SR); tt=np.arange(d)/SR; add(x,np.sin(2*np.pi*(f*(1-.012*tt/.017))*tt)*np.sin(np.pi*tt/.017)**.7*[.6,.85,1.,.95][p]*r.uniform(.92,1),(k*n/SR/m+p*.034)*SR+r.normal()*60)
    else: x=noise(n,lambda f_:peaks(f_,[(9200,900,1.),(12500,1500,.5)]),r)*(np.sin(2*np.pi*round(23*n/SR)*np.arange(n)/n)>-.2)*np.minimum(np.abs(np.sin(np.pi*np.arange(n)/n*2))*3,1)
    return save(f'cricket_{i}',x,.07)
def chirp(fs,d,amp=None,r=None,vib=0,vf=30,h2=.10):
    t=np.arange(int(d*SR))/SR; u=t/d; f=np.interp(u,np.linspace(0,1,len(fs)),fs)*(1+vib*np.sin(2*np.pi*vf*t)); ph=2*np.pi*np.cumsum(f)/SR; e=np.interp(u,np.linspace(0,1,len(amp)),amp) if amp is not None else np.sin(np.pi*u)**.6; return (np.sin(ph)+h2*np.sin(2*ph+.4)+h2*.3*np.sin(3*ph))*e
def bird(k,i):
    r=rng(100+seed(k)%1000*10+i); y=np.zeros(int(4.5*SR)); at=0.
    def put(g,gap): 
        nonlocal at
        add(y,g,at*SR,False); at+=len(g)/SR+gap
    if k=='tit':       # two-note teacher song
        a,b=r.uniform(5600,6300),r.uniform(3900,4400)
        for _ in range(r.integers(4,8)): put(chirp([a*1.02,a,a*.99],.085)*.8,.045); put(chirp([b,b*1.01,b*.97],.12),.075+r.normal()*.004)
    elif k=='sparrow':
        for _ in range(r.integers(4,9)): c=r.uniform(3300,4600); put(chirp([c*.75,c*1.35,c*1.1,c*.8],r.uniform(.05,.10),[0,1,.8,0],vib=.03,vf=r.uniform(60,140),h2=.35),r.uniform(.12,.42))
    elif k=='blackbird':
        for _ in range(r.integers(3,5)): c=r.uniform(1700,2500); d=r.uniform(.12,.32); put(chirp([c*r.uniform(.85,1.2) for _ in range(4)],d,[0,.9,1,.8,0],vib=.012,vf=r.uniform(8,28),h2=.06),r.uniform(.02,.09))
        for _ in range(r.integers(4,9)): c=r.uniform(3800,6800); put(.4*chirp([c,c*r.uniform(.7,1.3),c*r.uniform(.8,1.2)],r.uniform(.03,.07),vib=.05,vf=90,h2=.2),r.uniform(.005,.03))
    elif k=='dove':
        for _ in range(3):
            for d,f,a,g in((.22,500,.7,.10),(.52,560,1.,.12),(.20,490,.6,.42)): put(a*chirp([f*.94,f,f*1.01,f*.95],d,[0,.8,1,.8,0],vib=.012,vf=24,h2=.12),g)
    elif k=='swift':
        for _ in range(r.integers(1,3)): c=r.uniform(4800,6000); put(chirp([c*.9,c*1.1,c*1.05,c*.85],r.uniform(.5,.9),[0,.7,1,.8,0],vib=.06,vf=r.uniform(70,95),h2=.25),.3)
    elif k=='nightingale':
        for _ in range(r.integers(2,5)):
            c=r.uniform(1900,5200); q=r.integers(4,14); d=r.uniform(.03,.10); s=r.uniform(.6,1.4)
            for j in range(q): put(chirp([c,c*s],d,h2=.1)*(.3+.7*j/q),d*r.uniform(.2,.8))
            at+=r.uniform(.05,.2)
    y=y[:int(min(at+.05,4.5)*SR)]; e=np.zeros(int(.35*SR)); e[0]=1.; [e.__setitem__(int(r.uniform(.01,.33)*SR),r.normal()*.10*np.exp(-_/14)) for _ in range(40)]; y=fftconvolve(y,e)[:len(y)+int(.3*SR)]; return save(f'bird_{k}_{i}',y,None)
def bell(): r=rng(130); d=7.; t=np.arange(int(d*SR))/SR; f0=196.; return save('bell',sum(a*np.exp(-t/q)*np.sin(2*np.pi*f0*m*t+r.random()*6)*(1+.12*np.sin(2*np.pi*b*t)) for m,a,q,b in((.5,.55,3.6,.7),(1.,.8,2.4,1.1),(1.19,.6,1.9,.9),(1.5,.35,1.4,1.3),(2.,.9,1.5,1.7),(2.52,.4,.8,2.),(3.01,.35,.6,2.3),(4.05,.25,.4,3.),(5.3,.15,.25,3.),(6.7,.10,.18,4.)))+.12*r.normal(size=len(t))*np.exp(-t*60),None)
JOBS=[(motor,(k,ref,i)) for k,R in(('surron',(60,150,290)),('g4',(55,130,270)),('g2m',(55,130,270))) for i,ref in enumerate(R)]+[(f,()) for f in(chain,inverter,tyre_asphalt,tyre_rough,tyre_gravel,tyre_dirt,tyre_grass,tyre_paving,knobs,wet,skid,brake,wind_lo,wind_mid,wind_hi,crash,click,ui,leaves,city,helmet_rain,bell)]+[(knock,(i,)) for i in range(5)]+[(rattle,(i,)) for i in range(3)]+[(rainl,(i,)) for i in(0,1)]+[(thunder,(i,)) for i in range(3)]+[(crickets,(i,)) for i in range(3)]+[(bird,(k,i)) for k in('tit','sparrow','blackbird','dove','swift','nightingale') for i in range(3)]
def run(j): return j[0](*j[1])
if __name__=='__main__':
    os.makedirs(OUT,exist_ok=True)
    with ProcessPoolExecutor(3) as ex: print(*ex.map(run,JOBS,chunksize=2))
