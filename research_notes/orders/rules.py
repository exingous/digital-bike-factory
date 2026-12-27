import sys, time
from packs import *
Y=F.model_copy(update={"orders_can_be_refused":False}); t=time.time()
R={**RULES,"closest":"closest-deadline"}
W=range(1001,1061)
def cmp(f,c,g=None,weeks=W,rules=R):
    for ff,tag in ((f,"yes to all"),)+(((g,"may refuse"),) if g else ()):
        rs=[run(ff,w,*c) for w in weeks]; P={n:play_games([(x.start(),r) for x in rs],6) for n,r in rules.items()}
        base=[x.profit for x in P["network"]]; line=[]
        for n,gm in P.items():
            p=[x.profit for x in gm]; d=[a-b for a,b in zip(base,p)]; m=1.96*s.stdev(d)/math.sqrt(len(d)) if n!="network" else 0
            line.append(f"{n} {s.fmean(p):7.0f} [net {s.fmean(d):+6.0f}±{m:4.0f}] ot {s.fmean(x.on_time for x in gm):.1%} no {s.fmean(x.refused for x in gm):.0f} col {s.fmean(x.colour_changes for x in gm):.0f} bad {sum(v<0 for v in p)}")
        print(c,tag,"|"," | ".join(line),flush=True)
for c in [(220,"shops",(1,3)),(220,"shops",(.5,2)),(240,"shops",(1,3)),(240,"shops",(.5,2)),(260,"shops",(1,3))]: cmp(Y,c,F)
print(round(time.time()-t),"s")
