"""KuKirin G4, traced from the maker's side photo (774 px between the axles = 1050 mm)."""
from scoot import *
S=1.05/774.6; R=.140; Z=lambda x:(x-607.3)*S; Y=lambda y:(1006.3-y)*S+R
def pz(*p): return np.array([(Z(x),Y(y)) for x,y in p])
def P3(x,px,py): return A(x,Y(py),Z(px))
AXF,AXR=(0,R,Z(220)),(0,R,Z(994.6))
def tyre_road(M,node,c,W,rim):
    prof=tyre(R,W,rim); M.add(node,'rubber',fix(lathe([(r,x) for r,x in prof]+[(rim-.003,W*.32),(rim-.003,-W*.32),(prof[0][0],prof[0][1])],c,(1,0,0),88)),40); H=R-rim
    # tread: thin raised pads between swept sipes
    n=26
    for k in range(n):
        for s in(-1,1):
            for x0,x1,sw,l in((.004,.017,.10,.80),(.020,.036,.16,.74)):
                a0=(k+(.5 if s>0 else 0)+(.25 if x0>.01 else 0))/n*2*np.pi; m=Part(); I=[];V=[]; U_=5
                for j in range(U_+1):
                    t=j/U_
                    for q in np.linspace(0,1,4):
                        x=x0+(x1-x0)*q; rr=rim+H*(1-min(1,x/(W/2))**2.6)**.62+.0011; a=a0+(t-.5)*l*2*np.pi/n+sw*q*.55; e=1. if 0<j<U_ and 0<q<1 else 0.; V.append((s*x,(rr-(1-e)*.0016)*np.cos(a),(rr-(1-e)*.0016)*np.sin(a)))
                V=np.array(V)+A(*c); Q=[(j*4+i,j*4+i+1,(j+1)*4+i+1,(j+1)*4+i) for j in range(U_) for i in range(3)]; m.quads(V,Q); ctr=V.mean(0)-A(*c); M.add(node,'tread',face(m,ctr),50)
def build():
    M=Model(MATS); M.pivot.update(wheel_f=AXF,wheel_r=AXR); rim=.0865
    for n,c in(('wheel_f',AXF),('wheel_r',AXR)): tyre_road(M,n,c,.090,rim)
    c=A(*AXF); w=.030; M.add('wheel_f','rim',fix(lathe([(rim+.004,-w),(rim-.004,-w+.001),(rim-.012,-w*.7),(rim-.017,-.010),(rim-.017,.010),(rim-.012,w*.7),(rim-.004,w-.001),(rim+.004,w),(rim+.004,-w)],c,(1,0,0),72)),45)
    for k in range(5):       # paired spokes, open rim
        for e in(-.20,.20):
            a=k/5*2*np.pi+e; b=k/5*2*np.pi+e*.45; p0=c+A(0,np.cos(b)*.022,np.sin(b)*.022); p1=c+A(0,np.cos(a)*(rim-.014),np.sin(a)*(rim-.014)); M.add('wheel_f','rim',tube([p0,(p0+p1)/2,p1],[.0075,.0050,.0062],8,flat=1.8,up=(1,0,0)),50)
        a=k/5*2*np.pi+np.pi/5; M.add('wheel_f','rim',tube([c+A(0,np.cos(a)*.022,np.sin(a)*.022),c+A(0,np.cos(a)*(rim-.014),np.sin(a)*(rim-.014))],[.0045,.0035],8,flat=1.6,up=(1,0,0)),50)
    M.add('wheel_f','rim',fix(lathe([(0,-.036),(.018,-.036),(.026,-.028),(.027,0),(.026,.028),(.018,.036),(0,.036)],c,(1,0,0),36)),30); disc(M,'wheel_f',c+A(.040,0,0),.070,.026,5,1); disc(M,'wheel_f',c+A(-.034,0,0),.062,.024,5,-1)
    c=A(*AXR); M.add('wheel_r','rim',fix(lathe([(0,-.040),(.024,-.040),(.030,-.033),(.060,-.030),(.071,-.027),(.075,-.022),(.080,-.026),(rim+.004,-.031),(rim+.004,.031),(.080,.026),(.074,.022),(.060,.028),(.030,.031),(.024,.038),(0,.038)],c,(1,0,0),72)),28); hub_bolts(M,'wheel_r',c+A(-.0275,0,0),.066,9,.0030,-1,'darkmetal'); disc(M,'wheel_r',c+A(.043,0,0),.070,.026,5,1); M.add('wheel_r','grey',rbox(c+A(-.0318,.020,.036),(.0006,.012,.012),.0002))
    # ---- swinging arms
    af=pz((210,1022),(200,1005),(206,990),(220,980),(242,969),(312,934),(330,929),(342,921),(372,917),(381,922),(384,940),(378,950),(344,972),(335,974),(328,969),(242,1024),(226,1026)); patch(M,'arm_f','paint2',af,.060,.0665,.0018,.004); M.pivot['arm_f']=P3(0,362,931); M.pivot['arm_r']=P3(0,826,945)
    ar=pz((818,932),(832,929),(852,931),(935,961),(1000,985),(1010,992),(1010,1010),(1001,1022),(990,1024),(880,990),(852,980),(832,962),(818,946)); patch(M,'arm_r','paint2',ar,.060,.0665,.0018,.004,[pz(*[(858+np.cos(a)*6,979+np.sin(a)*6) for a in np.arange(12)/12*6.283])])
    for n,L in(('arm_f',[(220,1007,.0095),(362,931,.0105),(344,954,.005),(300,967,.0036),(246,995,.0036)]),('arm_r',[(994.6,1006,.0105),(826,944,.0085),(908,975,.0036),(965,996,.0036)])):
        for px,py,r in L: M.mirror(n,'black',cyl(P3(.0685,px,py),(1,0,0),r*1.25,.004,.001,24)); M.mirror(n,'darkmetal',bolt(P3(.0705,px,py),(1,0,0),r))
    M.add('arm_f','steel',rodz(P3(-.066,220,1007),P3(.066,220,1007),.006)); M.add('arm_r','steel',rodz(P3(-.066,994.6,1006),P3(.066,994.6,1006),.006)); [M.add(n,'paint2',tube([P3(-.061,a_,b_),P3(.061,a_,b_)],.009,12)) for n,a_,b_ in(('arm_f',330,950),('arm_r',870,960))]
    for s in(-1,1):       # orange checker on the arms
        r_=A(0,0,1)*(1 if s<0 else -1)
        d=nrm(P3(0,330,945)-P3(0,220,1000)); d=d if s<0 else -d; flat(M,'arm_f','orange',checker(.040,.030,.0052,0),P3(s*.0668,(290 if s<0 else 318),(984 if s<0 else 960)),d,np.cross((s,0,0),d)*1,.0003); text(M,'arm_f','orange','B-01',P3(s*.0668,268,980),d,np.cross((s,0,0),d),.011)
        d=nrm(P3(0,990,1000)-P3(0,850,945)); d=d if s<0 else -d; flat(M,'arm_r','orange',checker(.040,.026,.0052,0),P3(s*.0668,(842 if s<0 else 874),(966 if s<0 else 976)),d,np.cross((s,0,0),d),.0003); text(M,'arm_r','orange','B-08',P3(s*.0668,944,985),d,np.cross((s,0,0),d),.011)
    for n,px,py,q in(('arm_f',258,985,(300,935)),('arm_r',962,985,(930,948))): cc=P3(.052,px,py-22); M.add(n,'orange',rbox(cc,(.026,.034,.046),.006,rot((1,0,0),.5 if n=='arm_f' else -.4))); M.add(n,'black',cyl(cc+A(.014,0,0),(1,0,0),.011,.006)); M.add(n,'steel',bolt(cc+A(.017,0,0),(1,0,0),.004))
    # ---- fork bracket and spring units inside
    fb=pz((252,805),(270,806),(296,814),(312,828),(350,875),(384,916),(386,934),(378,946),(352,928),(318,900),(285,868),(262,857),(240,849),(236,838),(245,825)); patch(M,'steer','black',fb,.044,.0515,.002,.004); M.add('steer','black',plate(round_poly(pz((252,806),(296,815),(318,836),(300,850),(262,842),(244,826)),.004,2),-.046,.046,.003)); M.add('steer','black',rbox(P3(0,335,872),(.086,.010,.060),.003,rot((1,0,0),-.82)))
    [M.mirror('steer','steel',bolt(P3(.0515,a_,b_),(1,0,0),.005)) for a_,b_ in((315,868),)]; [M.mirror('steer','black',rbox(P3(.050,332,898),(.012,.024,.018),.003))]
    for s in(-1,1): a_,b_=P3(s*.030,318,858),P3(s*.030,342,940); M.add('steer','steel',rodz(a_,b_,.006)); M.add('steer','black',spring(a_+A(0,-.012,.002),b_,.0155,.0033,6)); a_,b_=P3(s*.030,838,888),P3(s*.030,868,962); M.add('frame','steel',rodz(a_,b_,.006)); M.add('frame','black',spring(a_,b_,.0155,.0033,6))
    F=[]; 
    for px,py,w_ in((196,835,.030),(204,834,.044),(225,834,.050),(246,837,.050)): F.append(A((-w_,Y(py)+.0012,Z(px)),(w_,Y(py)+.0012,Z(px)),(w_,Y(py)-.0012,Z(px)),(-w_,Y(py)-.0012,Z(px))))
    M.add('steer','black',loft(F),30); M.add('steer','black',rbox(P3(0,250,838),(.10,.010,.02),.003))
    # ---- frame: neck beam and deck box
    nk=pz((268,752),(305,752),(318,758),(332,778),(435,918),(438,996),(420,998),(411,986),(400,926),(312,816),(301,811),(292,812),(253,805),(258,785)); patch(M,'frame','paint2',nk,.032,.0440,.003,.004); inner=pz((272,756),(304,756),(330,784),(434,924),(434,990),(420,990),(404,928),(316,822),(300,814),(262,804)); M.add('frame','paint2',plate(round_poly(inner,.004,2),-.034,.034,.003))
    dk=pz((431,921),(803,921),(803,988),(797,995),(430,996),(424,985)); M.add('frame','paint2',plate(round_poly(dk,.003,2),-.106,.106,.003)); M.add('frame','deck',plate(round_poly(pz((436,908),(800,906),(804,922),(433,922)),.003,2),-.107,.107,.002)); y=Y(907); 
    for k in range(17):       # chevrons moulded into the mat
        z0=Z(462+k*20)
        for s in(-1,1): M.add('frame','deck',tube([A(0,y+.0003,z0),A(s*.092,y+.0003,z0+.040)],.0011,5),60)
    for px in(448,522,610,700,790): M.mirror('frame','darkmetal',bolt(A(.098,y,Z(px)),(0,1,0),.0036,None,'dome'))
    up=(0,1,0); flat(M,'frame','orange',affinity.scale(unary_union([Polygon([(0,0),(.5,.1),(.9,.6),(.6,.7),(1,1.3),(.5,1.1),(.2,1.6),(.1,.9),(-.3,.8),(.1,.5)]),Polygon([(.9,1.2),(1.5,1.4),(1.8,2.0),(1.2,1.8),(1.1,2.3),(.8,1.7)]),Polygon([(1.0,.1),(1.9,.0),(2.1,.8),(1.6,1.0),(1.7,.5)])]),.022,.022,origin=(0,0)),A(-.022,y+.0008,Z(492)),(1,0,0),(0,0,-1)); text(M,'frame','orange','G4',A(.066,y+.0010,Z(772)),(1,0,0),(0,0,-1),.018)
    for s in(-1,1):
        r_=(0,0,1) if s<0 else (0,0,-1); f=(lambda a_:a_) ; x=s*.1063; text(M,'frame','orange','B-05-1',P3(x,532,966),r_,up,.0145,th=.0003,slant=0.); ck=checker(.046,.034,.0057); mk=affinity.scale(ck,-1,1,origin=(0,0)); L,Rr=(448,798); flat(M,'frame','orange',ck if s<0 else mk,P3(x,449,985),r_,up,.0003); flat(M,'frame','orange',mk if s<0 else ck,P3(x,800,985),r_,up,.0003)
    M.add('frame','grey',rbox(P3(-.1062,768,942),(.0008,.028,.100),.0003)); M.add('frame','black',rbox(P3(-.1067,768,942),(.0004,.025,.096),.0001)); text(M,'frame','grey','KuKirin G4',P3(-.1071,768,936),(0,0,1),up,.0075); M.add('frame','yellow',rbox(P3(.1062,740,942),(.0006,.022,.090),.0002))
    # foot rest over the rear wheel
    rs=pz((814,890),(880,874),(889,882),(870,930),(856,934),(842,930),(812,938),(805,932),(824,914),(826,902)); patch(M,'frame','paint2',rs,.040,.0465,.002,.004); T=[]
    for px,py,w_ in((800,896,.060),(806,884,.070),(840,872,.074),(880,860,.074),(906,848,.072),(926,834,.064),(936,836,.056)): y_,z_=Y(py),Z(px); T.append(A((-w_,y_,z_),(w_,y_,z_),(w_,y_-.007,z_+.002),(-w_,y_-.007,z_+.002)))
    M.add('frame','deck',loft(T),25); M.add('frame','paint2',plate(round_poly(pz((812,890),(880,872),(886,880),(820,896)),.002,1),-.044,.044,.002)); M.add('tail','tail',rbox(P3(0,930,848),(.090,.020,.008),.003,rot((1,0,0),.5))); [M.mirror('frame','darkmetal',bolt(P3(.0465,a_,b_),(1,0,0),.0062)) for a_,b_ in((873,886),(820,924))]; [M.mirror('frame','darkmetal',bolt(P3(.050,a_,b_)+A(0,.003,0),(0,1,.25),.0034)) for a_,b_ in((822,877),(868,863))]
    M.add('frame','black',plate(round_poly(pz((803,924),(818,930),(822,946),(812,986),(800,990)),.003,1),-.055,.055,.002)); fender(M,'arm_r','paint2',AXR,.166,-.02,1.22,.056,drop=.030,flare=([0,.15,.8,1],[.72,1,1,.86])); fender(M,'arm_r','black',AXR,.1675,-.10,.10,.045,drop=.024); M.mirror('arm_r','black',plate(round_poly(pz((1000,980),(1012,960),(1020,915),(1032,918),(1026,965),(1010,992)),.003,2),.056,.061,.0015)); M.add('tail2','tail',rbox(P3(0,1094,928),(.050,.030,.006),.002,rot((1,0,0),-.25)))
    # side stand folded under the deck
    M.add('frame','black',rbox(P3(-.060,705,1000),(.040,.012,.050),.003)); M.add('frame','black',tube([P3(-.082,708,1004),P3(-.084,760,1004),P3(-.088,800,1006),P3(-.094,814,1012)],[.008,.0075,.007,.006],12,smooth=5),60); M.add('frame','steel',bolt(P3(-.092,710,1003),(-1,0,0),.006))
    # ---- column: two plates with ladder braces
    st=pz((296,684),(320,600),(412,236),(420,232),(438,234),(420,300),(337,660),(327,700),(318,716),(300,716)); patch(M,'steer','black',st,.0165,.0205,.0012,.002); D=nrm(P3(0,424,236)-P3(0,312,700)); fd=nrm(np.cross(D,(1,0,0))); fd=fd if fd[2]<0 else -fd
    for k in range(9):
        t=(k+.5)/9; p=P3(0,318,668)*(1-t)+P3(0,420,262)*t; M.add('steer','black',tube([p+A(0,0,-.018)-D*.014,p+A(0,0,.018)+D*.014],.0045,6,flat=3.4,up=(1,0,0)),40); M.add('steer','black',rbox(p+A(0,0,.014),(.034,.006,.010),.002))
    for s in(-1,1): r_=-D if s<0 else D; u_=np.cross((s,0,0),r_); text(M,'steer','orange','KuKirin G4',P3(s*.0207,365,478),r_ if s<0 else r_,u_,.0235,slant=.25); text(M,'steer','orange','B-09-1',P3(s*.0207,328,604),r_,u_,.0085,slant=0); flat(M,'steer','orange',checker(.030,.026,.0050,0),P3(s*.0207,(330 if s<0 else 312),(650 if s<0 else 676)),r_,u_,.0003)
    for px,py in((390,393),(349,558),(308,685),(322,689),(302,711),(315,715),(414,260),(421,234),(434,238)): M.mirror('steer','darkmetal',bolt(P3(.0205,px,py),(1,0,0),.0046,None,'dome'))
    fbk=pz((272,714),(300,714),(322,722),(316,757),(268,750)); M.add('steer','black',plate(round_poly(fbk,.004,2),-.030,.030,.003)); M.mirror('steer','steel',bolt(P3(.030,298,728),(1,0,0),.0062)); M.mirror('steer','steel',bolt(P3(.030,309,739),(1,0,0),.0045)); lt=pz((286,640),(290,648),(284,674),(292,676),(294,714),(270,724),(264,718),(274,688),(282,662)); M.add('steer','black',plate(round_poly(lt,.002,2),-.011,.011,.002)); M.mirror('steer','steel',bolt(P3(.0115,288,703),(1,0,0),.0045))
    # ---- handlebar
    bc=P3(0,408,214); M.add('steer','black',plate(round_poly(pz((398,202),(412,196),(434,206),(446,224),(444,242),(412,246),(402,232)),.004,2),-.023,.023,.003)); M.add('steer','black',cyl(P3(0,428,200)+A(0,.004,0),nrm(D),.0135,.010,.002,32)); [M.add('steer','steel',bolt(bc+A(x,.017,z),(0,1,0),.0036,.008)) for x in(-.014,.014) for z in(-.012,.012)]; [M.add('steer','black',rbox(bc+A(x,.004,0),(.013,.034,.040),.004)) for x in(-.0155,.0155)]
    o=cockpit(M,bc,.3175,'block',rise=.040,back=.030,gl=.115); up_=A(0,1,0)
    # wide display head: screen towards the rider, lamp in front
    hc=P3(0,378,192)+A(0,.004,-.006); Rt=rot((1,0,0),-.72); back=A((-.106,-.006),(-.101,.018),(-.074,.043),(-.030,.050),(.030,.050),(.074,.043),(.101,.018),(.106,-.006),(.096,-.034),(.084,-.041),(-.084,-.041),(-.096,-.034)); V=[]
    for z,k,yo in((.010,1.,0),(.0125,.985,0),(-.016,1.0,-.004),(-.040,.92,-.012),(-.062,.74,-.020),(-.070,.60,-.024)): V.append(np.c_[back[:,0]*k,back[:,1]*k*(1 if z>-.03 else .82)+yo,np.full(12,z)]@Rt.T+hc)
    V=[V[1],V[0]]+V[2:]; M.add('steer','black_gloss',loft(V[1:]),28); hood=np.r_[[(-.106,-.002),(-.101,.020),(-.074,.046),(-.030,.053),(.030,.053),(.074,.046),(.101,.020),(.106,-.002)],[(.101,-.002),(.096,.016),(.071,.040),(.028,.047),(-.028,.047),(-.071,.040),(-.096,.016),(-.101,-.002)]]; M.add('steer','black',plate(hood[:, ::1],-.004,.026,.0015,(),2).xf(np.c_[Rt[:,2],Rt[:,1],Rt[:,0]],hc),30)
    face_=A((-.092,-.030),(-.094,-.010),(-.080,.024),(-.066,.034),(.066,.034),(.080,.024),(.094,-.010),(.092,-.030),(.082,-.036),(-.082,-.036)); M.add('steer','black_gloss',plate(round_poly(face_,.004,2),.0095,.0112,.0006,(),1).xf(np.c_[Rt[:,2],Rt[:,1],Rt[:,0]],hc),30); m=quad((0,0,.0116),(.078,0,0),(0,.029,0)); M.add('display','display',face(m.xf(Rt,hc),Rt[:,2])); M.pivot['display']=hc; M.marks['display_size']=A(.156,.058,0)
    lc=P3(0,346,209); Rl=rot((1,0,0),.10); M.add('steer','black',rbox(lc+A(0,-.002,.012),(.150,.034,.030),.006,Rl)); M.add('steer','chrome',rbox(lc+A(0,0,-.004),(.136,.022,.004),.0015,Rl)); [M.add('lamp','lamp',fix(lathe([(0,-.002),(.0095,-.003),(.0095,.003),(0,.004)],lc+A(x,0,-.007),(0,0,-1),20))) for x in(-.030,0,.030)]; M.marks['headlight']=lc+A(0,0,-.012); M.add('steer','black',rbox(bc+A(0,.004,-.024),(.040,.018,.030),.004))
    # key switch and strap
    M.add('steer','black',cyl(P3(.028,430,232),(1,0,0),.0085,.014)); M.add('steer','chrome',cyl(P3(.036,430,232),(1,0,0),.0065,.003)); [M.add('steer','black',rbox(P3(.052+k*.004,433+k*3,246+k*14),(.0035,.030,.020),.0016,rot((0,0,1),.3+k*.3),.007)) for k in(0,1)]; M.add('steer','steel',ring(P3(.046,432,238),(0,.3,1),.007,.0082,.0012,.0003,18))
    sx=-.028; Ls=[]; 
    for y0,z0 in((246,437),(300,437.5),(360,436),(410,435),(418,438),(410,441),(360,442),(300,442),(248,441)): Ls.append(P3(sx,z0,y0))
    ps=smooth_path(Ls,5); V=[]; d=nrm(np.gradient(ps,axis=0))
    for k in range(len(ps)): n_=nrm(np.cross(d[k],(0.25,0,.97))); w_=A(.25,0,.97)*.0128; V.append(A(ps[k]-w_+n_*.0007,ps[k]+w_+n_*.0007,ps[k]+w_-n_*.0007,ps[k]-w_-n_*.0007))
    M.add('steer','cloth',loft(V),40)
    d_=A(0,-1,0); nrm_=nrm(np.cross((0.25,0,.97),(0,1,0))); 
    for sgn in(-1,1): n_=nrm_*sgn; text(M,'steer','orange','KuKirin',P3(sx,(434 if (n_@A(0,0,1))*1<0 else 443),345)*0+P3(sx,439,335)+n_*.0046,(0,-1,0),np.cross(n_,(0,-1,0)),.0165,slant=.2)
    # hoses down the column
    for s in(-1,1): h=o[(s,'hose')]; cable(M,'steer',[h,h+A(-s*.05,-.012,-.006),P3(s*.022,372,232),P3(s*.012,386,290),P3(s*.011,372,360),P3(s*.010,350,440)],.0026); cable(M,'steer',[P3(s*.011,318,600),P3(s*.020,304,650),P3(s*.024,290,690),P3(s*.034,262,760),P3(s*.046,250,820),P3(s*.050,290,900)],.0028)
    cable(M,'frame',[P3(.050,800,930),P3(.052,850,920),P3(.054,900,922),P3(.052,940,935)],.0028); M.pivot['steer']=P3(0,285,790); M.marks['fork_dir']=-D; M.marks['head_top']=P3(0,285,790); M.marks.update(axle_f=A(*AXF),axle_r=A(*AXR),deck_f=A(0,Y(907),Z(500)),deck_r=A(0,Y(880),Z(830)),tail=P3(0,930,848)); return M
if __name__=='__main__': write(build(),'g4')
