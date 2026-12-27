"""Fits the short film curve of the console shaders to the look of the PC version. Prints the numbers for tools/shaders.py."""
import numpy as np
from scipy.optimize import least_squares
I=np.array([[0.544814746488245,0.140416948464053,0.0888104196149096],[0.373787398372697,0.754137554567394,0.178871756420858],[0.0813978551390581,0.105445496968552,0.732317823964232]]).T
O=np.array([[1.96488741169489,-0.299313364904742,-0.164352742528393],[-0.855988495690215,1.32639796461980,-0.238183969428088],[-0.108898916004672,-0.0270845997150571,1.40253671195648]]).T
c=1.35; w=16.29; x0=.18; ta=(1/x0-1)*x0**c; den=x0**c+ta; sl=c*x0**(c-1)*ta/den**2; sm=1-x0; aw=(w-x0)**2/sm*sl
def curve(x):
    s=x-x0; q=sl*s; s=q*(1+s/aw)/(1+q/sm)+x0; t=np.maximum(x,0)**c; return np.where(x<x0,t/(t+ta),s)
def agx(C): return np.clip(np.minimum(curve(C@I.T),1)@O.T,0,1)
srgb=lambda v: np.where(v<=.0031308,v*12.92,1.055*np.maximum(v,1e-9)**(1/2.4)-.055)
r=np.random.default_rng(1); n=6000; L=10**r.uniform(-3,1.1,n); sat=r.beta(1.2,3,n); hue=r.random((n,3)); hue/=hue@np.array([.2126,.7152,.0722])[:,None]; C=L[:,None]*(1-sat[:,None]+sat[:,None]*np.clip(hue,0,2.5)); T=srgb(agx(C)); W=np.array([.2126,.7152,.0722])
def film(p,C): 
    l=C@np.array([.26,.60,.14]); c_=np.maximum(l[:,None]+(C-l[:,None])*p[0],0); return np.clip((c_*(c_*p[1]+p[2]))/(c_*(c_*p[3]+p[4])+p[5]),0,1)
f=lambda p:((film(p,C)-T)).ravel()
best=None
for s in range(6):
    q=least_squares(f,[1.0,2.51,.03,2.43,.59,.14]*r.uniform(.7,1.3,6),loss='soft_l1',f_scale=.05)
    if best is None or q.cost<best.cost: best=q
p=best.x; p[1:]/=p[4]; e=film(p,C)-T; print(p,'rms',np.sqrt((e**2).mean()),'max',abs(e).max())
g=np.array([.001,.003,.01,.03,.06,.1,.18,.3,.5,.8,1.2,2,4,8])[:,None]*np.ones(3); print(np.c_[g[:,0],srgb(agx(g))[:,0],film(p,g)[:,0]].round(3))
for col in ([.1,.2,.04],[.3,.2,.1],[.2,.4,.8],[1,.6,.3],[.02,.05,.01]): a=np.array([col]); print(col,srgb(agx(a)).round(3),film(p,a).round(3))
open('/home/user/apex-ai/ride-sim/xbox360/tools/film.txt','w').write('# fitted to the PC version\'s film curve (AgX, contrast 1.35)\n'+''.join(f'FILM_{k} {v:.6g}\n' for k,v in zip(('SAT','A','B','C','D','E'),p)))
