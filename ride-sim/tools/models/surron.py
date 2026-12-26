"""Sur-Ron Light Bee X, traced from a true side photo: 831 px between the axles = 1255 mm."""
from kit import *
S=1.255/831; Z=lambda x:(x-617)*S; Y=lambda y:(762-y)*S+.311
def pz(*p): return np.array([(Z(x),Y(y)) for x,y in p])
def P3(x,px,py): return A(x,Y(py),Z(px))
def warp(part,fn):
    part.v=[fn(v.copy()) for v in part.v]; return part
def ss(a,b,x): t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
R=.3115; AXF=(0,.311,Z(202)); AXR=(0,.311,Z(1032.5)); HT=P3(0,431,318); HB=P3(0,383,440); FD=nrm(HB-HT)
def wheel(M,node,c,W,rim_r,knob_rows,sprocket):
    c=A(*c); B=R-.013; prof=tyre(B,W,rim_r); M.add(node,'rubber',fix(lathe([(r,x) for r,x in prof]+[(rim_r-.004,W*.30),(rim_r-.004,-W*.30),(prof[0][0],prof[0][1])],c,(1,0,0),72)),40)
    n=36; H=B-rim_r
    for k in range(n):
        a=k/n*2*np.pi
        for x,sz,t0 in knob_rows:
            for s in(-1,1) if x else(1,):
                q=abs(x); rr=rim_r+H*(1-min(1,q/(W/2*.98))**2.6)**.62; M.add(node,'tread',knob(rr-.0015,s*q,a+(.5*2*np.pi/n if t0 else 0),sz,.0135,s*(q/(W/2))**1.6*1.05,c),30)
    # rim, hub, spokes
    w=.0165 if W<.075 else .021; M.add(node,'rim',fix(lathe([(rim_r+.006,-w),(rim_r+.007,-w+.002),(rim_r-.002,-w+.004),(rim_r-.006,-w*.5),(rim_r-.010,0),(rim_r-.006,w*.5),(rim_r-.002,w-.004),(rim_r+.007,w-.002),(rim_r+.006,w),(rim_r-.007,w-.001),(rim_r-.016,w*.45),(rim_r-.018,0),(rim_r-.016,-w*.45),(rim_r-.007,-w+.001),(rim_r+.006,-w)],c,(1,0,0),72)),50)
    hw=.034; M.add(node,'darkmetal',fix(lathe([(0,-hw-.012),(.014,-hw-.012),(.016,-hw-.004),(.029,-hw-.002),(.029,-hw+.002),(.019,-hw+.008),(.016,0),(.019,hw-.008),(.029,hw-.002),(.029,hw+.002),(.016,hw+.004),(.014,hw+.012),(0,hw+.012)],c,(1,0,0),32)),30)
    for k in range(36):
        s=1 if k%2 else -1; a=k/36*2*np.pi; b=a+(1 if (k//2)%2 else -1)*.92; p0=c+A(s*hw,np.cos(b)*.0265,np.sin(b)*.0265); p1=c+A(s*.002,np.cos(a)*(rim_r-.017),np.sin(a)*(rim_r-.017)); M.add(node,'steel',tube([p0,p1],.0010,5,False),70); M.add(node,'steel',tube([p1+(p0-p1)*.045,p1],.0021,6),70)
    if sprocket:
        o=c+A(.052,0,0); T=48; a=np.arange(T*4)/(T*4)*2*np.pi; r=np.where((np.arange(T*4)%4)<2,.104,.0985); H=[[(np.cos(t)*.068+np.cos(q)*0,np.sin(t)*.068) for t in np.arange(30)/30*2*np.pi for q in(0,)]]; o_=np.c_[np.cos(a)*r,np.sin(a)*r]; M.add(node,'gold',plate(o_,-.0016,.0016,.0005,[np.array(H[0])],1).xf(None,o),25)
        for k in range(5): t=k/5*2*np.pi; M.add(node,'darkmetal',rbox((0,.049,0),(.005,.052,.016),.0015).xf(rot((1,0,0),t),o-A(.002,0,0)))
        hub_bolts(M,node,o+A(.002,0,0),.071,5,.0035,1)
    disc(M,node,c+A(-.050,0,0),.101 if not sprocket else .098,.030,6,-1)
def chain(M,p,q,r0,r1,x):
    """roller chain loop between a small front sprocket p and the rear one q, as links"""
    p,q=A(*p),A(*q); d=q-p; D=np.hypot(d[1],d[2]); th=np.arctan2(d[1],d[2]); al=np.arcsin((r1-r0)/D); L=[]
    f=lambda c,r,a:(c[2]+np.cos(a)*r,c[1]+np.sin(a)*r); top=[f(p,r0,a) for a in np.linspace(th-np.pi/2-al+2*np.pi-0,th+np.pi/2+al,14)]; bot=[f(q,r1,a) for a in np.linspace(th+np.pi/2+al,th-np.pi/2-al,40)]; loop=np.array(top+bot+[top[0]]); s=np.r_[0,np.cumsum(np.hypot(*np.diff(loop,axis=0).T))]; pitch=.0127; n=int(s[-1]/pitch)
    for k in range(n):
        t0,t1=k*s[-1]/n,(k+1)*s[-1]/n; a=A(np.interp(t0,s,loop[:,0]),np.interp(t0,s,loop[:,1])); b=A(np.interp(t1%s[-1] if k==n-1 else t1,s,loop[:,0]),np.interp(t1%s[-1] if k==n-1 else t1,s,loop[:,1])); u=(b-a)/np.linalg.norm(b-a); v=A(-u[1],u[0]); w=.0045; e=.0035; pl=A(a-u*e+v*w*.6,a-u*e-v*w*.6,a+u*.002-v*w,b-u*.002-v*w,b+u*e-v*w*.6,b+u*e+v*w*.6,b-u*.002+v*w,a+u*.002+v*w); xo=.0052 if k%2 else .0036
        for sx in(-1,1): M.add('frame','gold',plate(pl,min(sx*xo,sx*(xo+.0014)),max(sx*xo,sx*(xo+.0014)),.0003,(),1).xf(None,(x,0,0)),25)
        M.add('frame','gold',tube([(x-.0055,a[1],a[0]),(x+.0055,a[1],a[0])],.0028,6),60)
def build():
    M=Model(MATS); M.pivot.update(wheel_f=AXF,wheel_r=AXR)
    wheel(M,'wheel_f',AXF,.072,.2415,[(0,(.017,.011),0),(.0155,(.015,.010),1),(.028,(.014,.010),0)],False)
    wheel(M,'wheel_r',AXR,.082,.2300,[(0,(.019,.013),0),(.0180,(.016,.011),1),(.0325,(.015,.011),0)],True)
    # ---- frame side members
    out=pz((434,366),(461,381),(499,402),(549,427),(584,456),(615,476),(628,488),(638,509),(659,548),(680,578),(697,607),(709,625),(728,655),(743,671),(743,690),(736,709),(722,728),(711,744),(703,765),(696,775),(676,775),(663,763),(672,755),(688,736),(691,717),(687,702),(668,684),(649,675),(618,669),(606,667),(601,685),(588,688),(581,664),(565,657),(545,636),(526,601),(511,567),(495,528),(480,498),(465,471),(441,446),(418,428),(404,419),(409,398),(420,376))
    hole=pz((511,453),(545,475),(572,482),(591,501),(607,528),(630,567),(649,601),(664,629),(655,634),(599,641),(572,638),(557,628),(545,605),(534,567),(526,528),(516,490)); h2=pz((610,652),(661,642),(670,658),(652,657)); h3=pz((680,672),(698,672),(708,691),(691,695))
    def fr(v):
        z,y=v[:,2],v[:,1]; k=ss(Z(420),Z(520),z); v[:,0]=v[:,0]*(1-.18*(1-k))-(1-k)*.045; lo=ss(Y(640),Y(700),y); return v
    M.mirror('frame','paint',warp(plate(round_poly(out,.012,3),.078,.112,.007,[round_poly(hole,.012,3),round_poly(h2,.006,2),round_poly(h3,.005,2)],3),fr),32)
    # raised spine and recess lines pressed into the forging
    sp=pz((440,378),(500,410),(548,434),(584,464),(612,484),(624,498),(636,520),(668,572),(690,612),(680,612),(655,570),(622,515),(608,494),(580,474),(544,447),(498,424),(438,392)); M.mirror('frame','paint',warp(plate(round_poly(sp,.006,2),.110,.1155,.003,(),2),fr),32)
    lo=pz((560,646),(600,655),(655,664),(690,688),(700,704),(704,716),(696,716),(690,703),(664,680),(620,664),(580,660)); M.mirror('frame','paint',warp(plate(round_poly(lo,.005,2),.110,.1145,.0025,(),2),fr),32)
    # head tube and cross parts
    M.add('frame','paint',cyl((HT*.62+HB*.38)+FD*.012,FD,.031,.118,.003,32)); M.add('frame','paint',rbox(P3(0,428,396),(.11,.085,.055),.012,rot((1,0,0),-.38)))
    for (px,py,r,l) in((728,674,.017,.262),(672,646,.009,.24),(711,617,.013,.23),(590,683,.009,.2),(606,676,.009,.2),(670,767,.010,.19)): M.add('frame','darkmetal',cyl(P3(0,px,py),(1,0,0),r*.8,l-.012))
    for px,py,r in((728,674,.0125),(672,646,.006),(711,617,.0095),(590,683,.006),(606,676,.006),(670,767,.0075),(742,699,.008),(722,730,.008),(487,464,.0045),(510,590,.003)):
        for s in(-1,1): M.add('frame','alu',ring(P3(s*(.1165 if px>560 else .095),px,py),(1,0,0),r*.55,r*1.35,.004)); M.add('frame','steel',bolt(P3(s*(.1175 if px>560 else .096),px,py),(s,0,0),r*.85))
    # ---- battery with ribs and the factory graphics
    bat=pz((508,440),(545,398),(640,400),(652,440),(668,632),(600,646),(560,640),(536,600),(520,540)); M.add('frame','black',plate(round_poly(bat,.01,3),-.074,.074,.006,(),2))
    def clip(poly,x,mat,th=.0006,wf=None,mask=None):
        g=Polygon(pz(*poly)).buffer(0); g=g.intersection(mask) if mask is not None else g
        for q in(g.geoms if hasattr(g,'geoms') else [g]):
            if q.is_empty or q.area<1e-6: continue
            for s in(-1,1):
                c=np.asarray(q.exterior.coords)[:-1]; h=[np.asarray(i.coords)[:-1] for i in q.interiors]; m=plate(c,x-.0002,x+th,.0001,h,1); m=warp(m,wf) if wf else m
                if s<0: m.v=[v*[-1,1,1] for v in m.v]; m.f=[f[:,::-1] for f in m.f]
                M.add('frame',mat,m,25)
    win=Polygon(hole).buffer(-.001); beam=Polygon(round_poly(out,.012,3),[round_poly(hole,.012,3)]).buffer(-.0075)
    ribs=[((523,470),(552,640)),((548,482),(578,640)),((574,492),(604,640)),((598,520),(630,636)),((622,560),(648,634))]
    for a,b in ribs:
        d=nrm(P3(0,*b)-P3(0,*a)); M.mirror('frame','black',tube([P3(.0745,*a),P3(.0745,*b)],.0055,8),60)
    Yl=[((532,510),(573,487),(573,540),(566,536),(540,552),(530,530)),((543,560),(566,596),(552,614),(560,618),(545,600)),((560,628),(600,606),(600,640),(572,638)),((606,604),(650,588),(658,612),(612,632)),((600,520),(618,500),(640,560),(622,556))]
    Bk=[((573,540),(600,560),(566,596),(543,560),(566,540)),((600,600),(632,580),(646,590),(600,612)),((612,632),(660,612),(662,628),(640,634))]; Gr=[((573,540),(604,520),(630,575),(570,612),(596,570))]
    for q in Bk: clip(q,.0752,'black_gloss',.0004,None,win)
    for q in Gr: clip(q,.0753,'grey',.0004,None,win)
    for q in Yl: clip(q,.0754,'yellow',.0004,None,win)
    for q,m_ in(((552,470),(575,460),(596,476),(600,498),(584,496),(570,482)),'yellow'),(((596,520),(632,508),(655,560),(640,576),(618,545)),'yellow'),(((604,524),(634,509),(615,543)),'grey'),(((640,574),(662,562),(686,590),(650,600)),'black_gloss'),(((500,531),(548,512),(550,520),(504,545)),'black_gloss'),(((514,570),(536,556),(556,612),(543,622)),'black_gloss'): clip(q,.1122,m_,.0006,fr,beam)
    # ---- covers, electronics, seat
    cov=pz((493,393),(520,386),(545,378),(565,377),(600,388),(626,398),(641,404),(653,425),(653,440),(628,442),(612,428),(595,411),(570,402),(549,399),(520,409),(503,404)); M.add('frame','black',plate(round_poly(cov,.006,3),-.060,.060,.012,(),4),45); M.mirror('frame','black_gloss',plate(round_poly(pz((545,383),(565,382),(598,392),(590,400),(566,396),(548,395)),.003,2),.0598,.0612,.0006,(),1)); 
    M.add('frame','black',plate(round_poly(pz((515,404),(560,404),(600,415),(630,442),(655,446),(650,470),(560,440)),.004,2),-.068,.068,.004)); M.mirror('frame','darkmetal',cyl(P3(.070,553,420),(1,0,0),.013,.012)); M.mirror('frame','orange',cyl(P3(.069,532,422),(1,0,0),.005,.012))
    for k in range(5): M.mirror('frame','black',rbox(P3(.069,585+k*11,428+k*4),(.004,.034,.006),.001))
    M.mirror('frame','steel',bolt(P3(.064,497,394),(1,0,0),.006)); M.add('frame','black',cyl(P3(0,497,394),(1,0,0),.010,.124))
    top=[(663,411),(668,401),(680,397),(700,401),(740,402),(790,393),(860,378),(920,370),(945,370),(953,377)]; bot=[(663,413),(668,421),(680,434),(700,447),(735,455),(790,447),(860,422),(920,401),(945,390),(953,381)]; hw=[.012,.034,.050,.062,.075,.080,.076,.066,.054,.030]; RR=[]; xs=np.linspace(0,1,40); idx=np.linspace(0,1,10); a=np.arange(32)/32*2*np.pi
    for t in xs:
        px=np.interp(t,idx,[p[0] for p in top]); ty=np.interp(px,[p[0] for p in top],[p[1] for p in top]); by=np.interp(px,[p[0] for p in bot],[p[1] for p in bot]); w=np.interp(t,idx,hw); yt,yb=Y(ty),Y(by); c,s=np.cos(a),np.sin(a); x=np.sign(c)*np.abs(c)**.75*w; yy=np.where(s>0,(yt-yb)*(.35+.65*s**.55*1.),(yt-yb)*(.35-.35*np.abs(s)**.7)); RR.append(np.c_[x,yb+yy,np.full(32,Z(px))])
    M.add('frame','seat',loft(RR),60)
    T=[]; 
    for px,py,w in((935,392,.050),(955,384,.052),(985,376,.045),(1015,369,.032),(1036,364,.014)): T.append(A((-w,Y(py)-.004,Z(px)),(0,Y(py)+.006,Z(px)),(w,Y(py)-.004,Z(px)),(w,Y(py)-.007,Z(px)),(0,Y(py)+.003,Z(px)),(-w,Y(py)-.007,Z(px))))
    M.add('frame','black_gloss',loft(T),30)
    sub=pz((707,451),(803,451),(790,468),(776,482),(735,524),(690,573),(681,574),(674,567),(676,558),(706,524),(722,507),(737,482),(737,475),(727,470),(700,472),(660,484),(645,493),(634,490),(634,478),(645,470),(599,457),(604,449),(645,441),(684,438)); M.mirror('frame','black',plate(round_poly(sub,.004,2),.050,.066,.004,(),2))
    clipy=pz((652,476),(700,452),(706,452),(690,462),(660,478)); M.mirror('frame','yellow',plate(clipy,.0655,.0664,.0001,(),1))
    for px,py in((603,457),(640,487),(683,566)): M.mirror('frame','steel',bolt(P3(.066,px,py),(1,0,0),.0065)); M.mirror('frame','black',cyl(P3(.060,px,py),(1,0,0),.012,.013))
    for px,py in((700,462),(780,455),(660,480)): M.add('frame','black',tube([P3(-.055,px,py),P3(.055,px,py)],.007,8))
    # rear light with licence bracket
    M.add('frame','black',plate(pz((806,452),(809,452),(811,520),(808,522)),-.045,.045,.0006)); M.add('frame','black',rbox(P3(0,812,470),(.066,.030,.012),.003)); M.add('tail','tail',rbox(P3(0,818,468),(.060,.026,.006),.002))
    # ---- controller cover with cooling fins, skid plate, motor
    ctrl=pz((486,522),(494,530),(512,570),(528,606),(548,640),(566,660),(575,680),(540,684),(510,681),(502,664),(492,600),(481,552)); M.add('frame','black',plate(round_poly(ctrl,.005,2),-.070,.070,.004))
    for k in range(17): t=k/16; p=P3(0,485+t*14,535+t*118); M.add('frame','black',rbox(p+A(0,0,-.004),(.128,.0034,.016),.0012,rot((1,0,0),.12)))
    M.mirror('frame','black',plate(round_poly(pz((500,585),(520,612),(536,640),(520,660),(508,660)),.003,1),.069,.074,.002)); [M.mirror('frame','steel',bolt(P3(.073,a_,b_),(1,0,0),.005)) for a_,b_ in((508,643),(527,633))]
    skid=pz((534,681),(575,682),(592,700),(596,730),(625,756),(660,768),(680,775),(680,779),(622,779),(596,765),(568,744),(548,712)); H=[pz((548,694),(561,694),(552,706)),pz((563,712),(577,712),(568,728)),pz((580,730),(592,734),(586,746))]; M.mirror('frame','black',plate(round_poly(skid,.003,1),.058,.066,.002,H)); M.add('frame','black',plate(pz((528,684),(534,681),(552,708),(572,740),(600,762),(624,776),(680,776),(680,780),(622,780),(596,766),(566,745),(546,713)),-.066,.066,.001))
    mc=P3(0,650,711); M.add('frame','darkmetal',fix(lathe([(0,-.085),(.050,-.085),(.056,-.080),(.0655,-.076),(.0675,-.068),(.0675,.068),(.0655,.076),(.056,.080),(.050,.085),(0,.085)],mc,(1,0,0),48)),30); M.mirror('frame','black',fix(lathe([(0,.084),(.0215,.084),(.0235,.0865),(.0235,.089),(.0205,.0905),(0,.0905)],mc,(1,0,0),32)),30)
    for k in range(8): a0=k/8*2*np.pi; M.mirror('frame','yellow',face(lathe([(.031,.0860),(.0355,.0860)],mc,(1,0,0),6,a0+.12,.5),(1,0,0)),30)
    for k in range(10): a0=k/10*2*np.pi; M.mirror('frame','steel',bolt(mc+A(.077,.060*np.cos(a0),.060*np.sin(a0)),(1,0,0),.0032))
    M.add('frame','black',plate(round_poly(pz((592,692),(640,676),(668,690),(688,706),(690,722),(676,752),(664,766),(630,764),(604,744)),.006,2),-.064,.064,.004)); 
    # belt cover on the right side, chain
    M.add('frame','black',cyl(P3(.060,741,655),(1,0,0),.041,.016,.004,40)); M.add('frame','darkmetal',cyl(P3(.052,741,663),(1,0,0),.022,.012)); chain(M,P3(0,741,663),AXR,.024,.101,.052)
    # ---- shock and linkage
    p0,p1=P3(0,672,519),P3(0,787,652); d=nrm(p1-p0); M.add('frame','black',rodz(p0,p0+d*.060,.019,16)); M.add('frame','gold',cyl(p0+d*.050,d,.023,.030,.002)); M.add('shock','gold',rodz(p0+d*.066,p1-d*.030,.0135,16)); M.add('shock','gold',ring(p0+d*.074,d,.012,.030,.012)); M.add('shock','gold',ring(p0+d*.088,d,.012,.030,.009)); M.add('shock','white',spring(p0+d*.094,p1-d*.045,.0255,.0044,6.5)); M.add('shock','alu',ring(p1-d*.040,d,.010,.029,.010)); M.add('shock','alu',rbox(p1-d*.012,(.024,.034,.03),.006)); M.pivot['shock']=p0+d*.05
    q0=P3(-.030,700,520); M.add('frame','gold',cyl(P3(-.036,706,512),nrm(P3(0,730,545)-P3(0,706,512)),.0155,.062,.003)); M.add('frame','gold',cyl(P3(-.036,693,493),nrm(P3(0,730,545)-P3(0,706,512)),.010,.012))
    rk=pz((708,606),(750,586),(786,572),(798,574),(802,584),(790,592),(760,606),(724,628),(706,626)); M.mirror('swingarm','black',plate(round_poly(rk,.005,2),.034,.044,.002)); lk=pz((788,576),(800,580),(810,612),(800,624),(786,618),(790,600)); M.mirror('swingarm','black',plate(round_poly(lk,.004,2),.045,.053,.002)); [M.mirror('swingarm','steel',bolt(P3(.054,a_,b_),(1,0,0),.006)) for a_,b_ in((793,584),(797,617))]
    # ---- swingarm
    sw=pz((729,657),(745,660),(772,650),(800,632),(826,622),(842,623),(872,642),(912,668),(960,700),(1008,734),(1040,748),(1062,755),(1063,771),(1046,780),(1020,776),(984,762),(936,745),(884,720),(840,700),(796,686),(760,684),(738,690),(722,684)); sh=pz((808,682),(838,676),(868,672),(905,688),(944,710),(976,732),(988,744),(970,741),(934,727),(894,710),(850,694)); 
    def sa(v): k=ss(Z(740),Z(880),v[:,2]); v[:,0]+=.022*k; return v
    M.mirror('swingarm','paint',warp(plate(round_poly(sw,.008,3),.060,.082,.006,[round_poly(sh,.005,2)],3),sa),32); M.add('swingarm','paint',rbox(P3(0,800,655),(.150,.040,.055),.008,rot((1,0,0),.5))); M.pivot['swingarm']=P3(0,728,674)
    M.mirror('swingarm','black_gloss',warp(plate(pz((918,712),(972,738),(966,742),(912,716)),.0815,.0824,.0001,(),1),sa)); M.add('swingarm','steel',rodz(A(-.112,AXR[1],AXR[2]),A(.112,AXR[1],AXR[2]),.0085,14)); [M.add('swingarm','alu',cyl(A(s*.108,AXR[1],AXR[2]),(1,0,0),.014,.012,.002,6)) for s in(-1,1)]; [M.mirror('swingarm','alu',rbox(A(.103,AXR[1],AXR[2]+.0),(.006,.024,.034),.002)) for _ in(0,)]
    fen=[]; 
    for px,py,w in((842,622,.030),(858,604,.040),(880,580,.043),(902,556,.040),(918,545,.030)): fen.append(A((-w,Y(py),Z(px)+.010),(0,Y(py),Z(px)),(w,Y(py),Z(px)+.010),(w,Y(py),Z(px)+.0125),(0,Y(py),Z(px)+.003),(-w,Y(py),Z(px)+.0125)))
    M.add('swingarm','black',loft(fen),40); M.add('swingarm','black',plate(pz((930,652),(1096,664),(1092,674),(1000,670),(932,660)),.045,.066,.002)); cable(M,'swingarm',[P3(-.09,745,640),P3(-.10,790,590),P3(-.108,860,650),P3(-.108,960,720),P3(-.095,1005,700)])
    cal=pz((998,690),(1010,676),(1040,682),(1048,712),(1034,730),(1004,722)); M.add('swingarm','darkmetal',plate(round_poly(cal,.004,2),-.076,-.040,.004)); [M.add('swingarm','black',cyl(P3(-.078,a_,b_),(1,0,0),.0105,.006)) for a_,b_ in((1013,705),(1029,700))]
    # ---- foot pegs, brackets, side stand
    M.mirror('frame','black',plate(round_poly(pz((738,692),(752,700),(752,730),(772,742),(772,768),(758,770),(750,758),(722,758),(716,744),(728,724),(734,708)),.004,2),.088,.100,.003))
    for s in(-1,1):
        M.add('frame','steel',rbox(P3(s*.150,741,748),(.088,.014,.040),.003)); 
        for k in range(8):
            for e in(-1,1): M.add('frame','alu',rbox(P3(s*(.115+k*.0098),741,741)+A(0,0,e*.017),(.0042,.011,.0035),.0008))
        M.add('frame','steel',cyl(P3(s*.104,741,748),(0,1,0),.006,.03))
    M.add('frame','black',tube([P3(-.112,783,748),P3(-.118,800,750),P3(-.128,850,730),P3(-.132,905,690),P3(-.130,955,668),P3(-.130,968,660)],[.0085,.0085,.0078,.0075,.0072],12,smooth=6),60); M.add('frame','steel',bolt(P3(-.121,783,748),(-1,0,0),.007))
    # ---- steering: clamps, stanchions, bars
    M.pivot['steer']=(HT+HB)/2; O=HT-A(0,0,0); fw=nrm(np.cross(FD,(1,0,0))); fw=fw if fw[2]<0 else -fw; fork0=P3(0,428,306); off=.0
    M.marks['fork_dir']=FD; M.marks['head_top']=HT; Fd=nrm(P3(0,305,592)-P3(0,428,308))
    for s in(-1,1):
        t0,t1=P3(s*.092,428,306),P3(s*.092,307,590); M.add('steer','gold',fix(lathe([(0,0),(.0165,0),(.0205,.003),(.0205,.040),(.0225,.050),(.0225,.150),(.0208,.170),(.0208,.30),(.0225,.33),(.0225,np.linalg.norm(t1-t0)-.02),(.0205,np.linalg.norm(t1-t0)),(0,np.linalg.norm(t1-t0))],t0,Fd,28)),40); M.add('steer','orange',cyl(t0-Fd*.003,Fd,.0085,.008)); M.add('steer','darkmetal',cyl(t0-Fd*.002,Fd,.0135,.005,.001,6))
        for (px,py),h in(((420,324),.030),((383,440),.036)): c=P3(s*.092,px,py); M.add('steer','alu',ring(c,Fd,.0205,.0285,h,.002)); M.add('steer','alu',rbox(c+A(s*.028,0,0),(.016,h*.82,.030),.003,basis(Fd)[:,[0,2,1]]*[1,-1,1])); [M.add('steer','steel',bolt(c+A(s*.036,0,0)+Fd*k,(s,0,0),.004)) for k in(-.008,.008)]
        M.add('steer','black',ring(P3(s*.092,407,378),Fd,.020,.0265,.024,.003))
        # lower legs
        l0,l1=P3(s*.092,310,583),P3(s*.092,228,752); D=nrm(l1-l0); M.add('fork_low','chrome',rodz(l0-D*.09,l0+D*.03,.0172,20)); M.add('fork_low','black',ring(l0+D*.012,D,.017,.0245,.016,.003)); M.add('fork_low','black_gloss',rodz(l0+D*.012,l1,.0195,20)); g=pz((292,602),(312,606),(268,700),(236,756),(218,752),(262,664)); M.add('fork_low','black_gloss',plate(round_poly(g,.005,2),min(s*.103,s*.1165),max(s*.103,s*.1165),.004)); yl=pz((236,722),(252,714),(244,742),(228,742)); M.add('fork_low','yellow',plate(yl,min(s*.1163,s*.1172),max(s*.1163,s*.1172),.0002,(),1)); yk=pz((284,625),(291,628),(262,690),(258,688)); M.add('fork_low','yellow',plate(yk,min(s*.1163,s*.1171),max(s*.1163,s*.1171),.0002,(),1))
        M.add('fork_low','darkmetal',plate(round_poly(pz((190,754),(204,747),(236,744),(250,756),(236,772),(206,776),(192,770)),.005,2),min(s*.076,s*.104),max(s*.076,s*.104),.004)); M.add('fork_low','steel',cyl(A(s*.106,AXF[1],AXF[2]),(1,0,0),.012,.010,.002,6))
    M.add('fork_low','steel',rodz(A(-.104,AXF[1],AXF[2]),A(.104,AXF[1],AXF[2]),.0085,14)); cl=pz((252,750),(268,738),(292,742),(290,790),(266,796),(250,778)); M.add('fork_low','darkmetal',plate(round_poly(cl,.005,2),-.088,-.036,.005)); [M.add('fork_low','black',cyl(P3(-.090,a_,b_),(1,0,0),.0115,.006)) for a_,b_ in((269,766),(272,784))]; M.pivot['fork_low']=P3(0,310,583)
    M.add('fork_low','cable',tube([P3(-.112,300,560),P3(-.118,262,620),P3(-.114,250,680),P3(-.106,272,720),P3(-.092,284,748)],.0032,8,smooth=6),60)
    for (px,py),h,z0 in(((424,322),.026,0),((386,437),.030,0)):      # triple clamps
        c=P3(0,px,py); pl=[(-.108,-.014),(-.092,-.028),(-.045,-.022),(0,-.030),(.045,-.022),(.092,-.028),(.108,-.014),(.108,.016),(.092,.028),(.050,.034),(0,.042),(-.050,.034),(-.092,.028),(-.108,.016)]; m=plate(round_poly(A(*pl)[:, ::1],.008,3),-h/2,h/2,.003,(),2); B=np.c_[-Fd,nrm(np.cross(Fd,(1,0,0)))*1.,A(1,0,0)]; M.add('steer','alu',m.xf(np.c_[Fd,-nrm(np.cross(Fd,(1,0,0))),A(1,0,0)],c),30)
    M.add('steer','darkmetal',cyl(P3(0,433,312),FD,.017,.012,.002,6)); 
    # risers and handlebar
    bc=P3(0,446,281); [M.add('steer','black',rbox((P3(0,437,308)+bc)/2+A(s*.032,0,0),(.024,.044,.030),.005,rot((1,0,0),-.35))) for s in(-1,1)]; M.add('steer','black',rbox(bc+A(0,.010,0),(.092,.020,.034),.005,rot((1,0,0),-.35))); [M.add('steer','steel',bolt(bc+A(sx*.032,.020,sz*.011),(0,1,.3),.0042)) for sx in(-1,1) for sz in(-1,1)]
    e=lambda s:[(s*.0,)+tuple(bc[1:]),(s*.060,)+tuple(bc[1:]),(s*.105,bc[1]+.004,bc[2]-.001),(s*.185,bc[1]+.040,bc[2]+.006),(s*.225,bc[1]+.047,bc[2]+.010),(s*.390,Y(250),Z(463))]
    G0,G1={}, {}
    for s in(-1,1):
        p=smooth_path(e(s),7); r=np.interp(np.abs(p[:,0]),[0,.06,.13,.20,.4],[.0143,.0143,.0125,.0111,.0111]); M.add('steer','black',tube(p,r,18),60); q0,q1=A(*e(s)[4]),A(*e(s)[5]); d=nrm(q1-q0); G0[s]=q0+d*(np.linalg.norm(q1-q0)-.128); G1[s]=q1+d*.004
    M.marks['grip_l0'],M.marks['grip_l1']=G0[-1],G1[-1]; M.marks['grip_r0'],M.marks['grip_r1']=G0[1],G1[1]
    grip(M,'steer',G0[-1],G1[-1],.0150,'moto'); grip(M,'throttle',G0[1],G1[1],.0155,'moto'); M.pivot['throttle']=G0[1]; M.marks['throttle_axis']=nrm(G1[1]-G0[1])
    for s in(-1,1):
        d=nrm(G1[s]-G0[s]); b0=G0[s]-d*.012; up=nrm(np.cross(d,(0,0,-1)))*(1 if s<0 else 1); up=up if up[1]>0 else -up; f=nrm(np.cross(d,up)); f=f if f[2]<0 else -f
        if s>0: M.add('steer','black',cyl(b0-d*.013,d,.024,.034,.004,28)); M.add('steer','black',rbox(b0-d*.014+f*.018,(.030,.020,.030),.004)); M.add('steer','red',rbox(b0-d*.014+up*.028,(.014,.006,.012),.002)); M.add('steer','cable',tube([b0-d*.014+f*.03,b0-d*.05+f*.055-up*.01,P3(.06,415,300),P3(.03,425,335)],.0035,8,smooth=6),60)
        else:
            c=b0-d*.012; M.add('steer','black',rbox(c+f*.004,(.034,.040,.044),.008,None,.012)); M.add('steer','yellow',rbox(c-f*.021-up*.008,(.012,.008,.005),.0015)); M.add('steer','red',cyl(c-f*.021+up*.010,f,.0055,.006)); M.add('steer','cable',tube([c+f*.02-up*.012,c-d*.05+f*.030-up*.02,P3(-.05,430,305),P3(-.03,428,340)],.0035,8,smooth=6),60)
        # master cylinder, reservoir and lever
        m0=b0-d*.046; T=np.c_[d*s,up,-f]; M.add('steer','darkmetal',ring(m0,d,.011,.0185,.020,.002)); M.add('steer','darkmetal',tube([m0+f*.024-d*.030,m0+f*.026+d*.022],.0095,14),50); M.add('steer','darkmetal',rbox((0,0,0),(.034,.018,.024),.004).xf(T,m0+f*.024-d*.004+up*.012)); M.add('steer','black_gloss',rbox((0,0,0),(.036,.005,.026),.002).xf(T,m0+f*.024-d*.004+up*.0235)); [M.add('steer','steel',bolt(m0+f*.024+d*k+up*.0255,up,.0024)) for k in(-.016,.008)]
        lv='lever_l' if s<0 else 'lever_r'; pv=m0+f*.030+d*.018; M.pivot[lv]=pv; M.marks[lv+'_axis']=up; lever(M,lv,[pv,pv+d*.022+f*.010,pv+d*.055+f*.013,pv+d*.095+f*.007,pv+d*.120+f*.010],[.013,.0125,.0125,.0115,.0100],.0075,'black'); M.add(lv,'steel',bolt(pv+up*.006,up,.0036))
        M.add('steer','cable',tube([m0+f*.026-d*.031,m0+f*.036-d*.070+up*.002,P3(s*.075,395,290),P3(s*.095,384,345),P3(s*(.106 if s>0 else .112),360,430),P3(s*.112,300,560)] if s<0 else [m0+f*.026-d*.031,m0+f*.034-d*.068,P3(.07,398,292),P3(.055,410,350),P3(.05,430,410)],.0031,8,smooth=8),60)
    # display: small colour screen in front of the clamp
    dc=bc+A(0,.040,-.028); Rd=rot((1,0,0),.62); M.add('steer','black',rbox((0,0,0),(.090,.014,.058),.005).xf(Rd,dc)); M.add('steer','black',rbox(bc+A(0,.018,-.016),(.030,.030,.014),.003,Rd)); m=quad((0,.0074,0),(.0385,0,0),(0,0,-.0235)); M.add('display','display',face(m.xf(Rd,dc),Rd[:,1])); M.pivot['display']=dc; [M.add('steer','grey',cyl((0,0,0),(0,1,0),.0035,.003).xf(Rd,dc+Rd@A(x,.0075,.0262))) for x in(-.02,0,.02)]
    # headlight
    hc=P3(0,372,293); M.add('steer','black_gloss',fix(lathe([(0,.040),(.018,.040),(.031,.024),(.0365,.004),(.0375,-.026),(.0365,-.031),(.0335,-.031),(.0325,-.022),(0,-.018)],hc,(0,0,1),40)),35); [M.add('steer','black',rbox(hc+A(np.cos(a_)*.036,np.sin(a_)*.036,.004),(.0025,.0025,.040),.0006)) for a_ in np.arange(12)/12*2*np.pi]; M.add('steer','chrome',fix(lathe([(.0325,-.026),(.029,-.021),(.020,-.017),(.0125,-.016),(0,-.016)],hc,(0,0,1),32)),40); M.add('steer','black_gloss',rbox(hc+A(0,0,-.0225),(.063,.0035,.006),.001)); [M.add('lamp','lamp',fix(lathe([(0,-.0245),(.005,-.0235),(.0088,-.0200),(.0092,-.0165),(0,-.0165)],hc+A(0,s_*.0125,0),(0,0,1),24)),40) for s_ in(-1,1)]; [M.add('lamp','lamp',rbox(hc+A(s_*.0195,0.0,-.020),(.004,.030,.003),.001)) for s_ in(-1,1)]; M.marks['headlight']=hc+A(0,0,-.03); M.add('steer','black',tube([hc+A(0,0,.03),P3(0,410,300),P3(0,425,318)],.009,10,smooth=4)); M.add('steer','black',rbox(P3(0,404,335),(.15,.03,.012),.003,rot((1,0,0),.4)))
    # number plate shield and front fender
    F=[]; 
    for px,py,w,dr in((150,434,.012,.0),(175,429,.026,.002),(215,421,.040,.006),(262,419,.050,.010),(310,424,.056,.014),(350,434,.056,.018),(376,446,.050,.020)): y_,z_=Y(py),Z(px); u=np.linspace(-1,1,9); F.append(np.r_[np.c_[u*w,y_-dr*np.abs(u)**2.2+.004*(1-np.abs(u)*3).clip(0,1),np.full(9,z_)],np.c_[u[::-1]*w,y_-.0028-dr*np.abs(u[::-1])**2.2+.004*(1-np.abs(u[::-1])*3).clip(0,1),np.full(9,z_)]])
    M.add('steer','black_gloss',loft(F),40); F=[]
    for px,py,w in((374,452,.046),(396,462,.044),(420,487,.038),(440,508,.032),(456,526,.022)): y_,z_=Y(py),Z(px); u=np.linspace(-1,1,9); F.append(np.r_[np.c_[u*w,y_-.012*np.abs(u)**2,z_-.012*np.abs(u)**2],np.c_[u[::-1]*w,y_-.0025-.012*np.abs(u[::-1])**2,z_-.002-.012*np.abs(u[::-1])**2]])
    M.add('steer','black_gloss',loft(F),40); M.add('steer','black',rbox(P3(0,378,450),(.10,.014,.06),.004))
    M.marks.update(seat=P3(0,770,398),peg_l=P3(-.150,741,741),peg_r=P3(.150,741,741),axle_f=A(*AXF),axle_r=A(*AXR),tail=P3(0,818,468),fork_axis=Fd)
    return M
if __name__=='__main__': write(build(),'surron')
