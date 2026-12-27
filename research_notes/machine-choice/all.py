import sys; sys.path.insert(0,sys.argv[1])
from market import *
AT=(6,7); W=range(13301,13501); out={}
names=["base"]+[f"buy {x}" for x in STEPS]+[f"sell {x}" for x in STEPS]
opts=[raw]+[buy(raw,x,AT) for x in STEPS]+[sell(raw,x) for x in STEPS]
p=play(opts,W,R["network"]); print("base",round(s.fmean(p[0])))
for n,x in zip(names[1:],p[1:]): g=d(x,p[0]); out[n]=[round(g[0]),round(g[1])]; print(f"{n:16s} {g[0]:+7.0f} ± {g[1]:.0f}")
open(sys.argv[1]+"/result.json","w").write(json.dumps({"base":round(s.fmean(p[0])),"weeks":[13301,13500],"options":out})+"\n")
