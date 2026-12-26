import sys; from lib import *; import procedural as P, decals, scans
def ground():
    return [P.asphalt(1,(82,82,84),20,(56,56,58),.45),P.asphalt(11,(122,117,110),30,(88,84,79),.70,.6,26),P.gravel(21),P.dirt(31),
     P.litter(41,[(88,103,56),(103,117,66),(77,90,49),(120,125,74),(138,131,90)],5200,34,2.6,(66,62,40),True),P.litter(42,[(150,140,92),(168,154,104),(128,128,70),(108,118,58),(182,168,120)],5200,38,2.2,(92,78,54),True),
     P.litter(43,[(92,72,52),(108,84,60),(78,62,46),(122,100,72),(66,54,42),(92,88,58)],3600,17,9.5,(46,38,30)),P.soil(51),P.pavers(61),P.gravel(71,(150,142,130),(96,88,78),(96,82,64),1500,.75)]
def build():
    r=[P.plaster(101,.8,1.2),P.plaster(102,.3,.6),P.plaster(103,.7,1.2,.9),P.bricks(104,5,10,(206,196,176),9,(176,170,158),7,.6,.5,1),P.bricks(105,6,18,(160,88,66),15,(170,164,154),7,.5),P.bricks(106,6,18,(206,200,190),8,(160,156,148),7,.4),P.panel(107),P.concrete(108),
     P.waves(109,8,lambda t:.5+.5*np.sin(t*2*np.pi),(168,166,162),(110,108,98),.55,1,.88),P.tileroof(110),P.waves(111,5,lambda t:np.clip(1.5-np.abs((t-.5))*6+.9,0,1).astype(np.float32),(190,190,188),(120,100,80),.25,0,.42),P.claytile(112),P.bitumen(113),P.planks(114,10,(150,124,94),.62),P.planks(115,8,(142,130,114)),
     P.metal(116),P.metal(117,.7),P.fencepanel(118),P.rubble(119),P.bricks(120,3,6,(188,178,162),14,(130,124,114),4,.6,.35),P.kerb(121),P.pavers(122),P.metal(123,0,(60,64,68)),P.doors(),P.doors(True),P.signboard(),P.alpha_rail(),P.alpha_chain(),P.alpha_picket()]
    return r
if __name__=='__main__':
    from multiprocessing import Process
    js=[Process(target=lambda:pack(scans.use(ground(),scans.GROUND,name='ground'),'ground',5,1024)),Process(target=lambda:pack(scans.use(build(),scans.BUILD),'build',6,1024)),Process(target=decals.main),Process(target=P.windows)]
    [p.start() for p in js]; [p.join() for p in js]; sys.exit(max(p.exitcode for p in js))
