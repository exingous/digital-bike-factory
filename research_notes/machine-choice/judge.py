import sys; sys.path.insert(0,sys.argv[1])
from market import *
pick=[("buy Paint",buy(raw,"Paint",(6,13))),("buy Test",buy(raw,"Test",(6,7))),("buy Assemble",buy(raw,"Assemble",(6,1))),("buy Decals",buy(raw,"Decals",(6,1))),("buy Cut",buy(raw,"Cut",(6,7))),("sell Weld",sell(raw,"Weld")),("buy Paint and Test",buy(buy(raw,"Paint",(6,13)),"Test",(6,7)))]
W=range(13101,13301)
for who in ("genetic","network"):
    p=play([raw]+[x for _,x in pick],W,R[who]); print(who,"base",round(s.fmean(p[0])),*[f"\n  {n:20s} {d(x,p[0])[0]:+6.0f} ± {d(x,p[0])[1]:.0f}" for (n,_),x in zip(pick,p[1:])],flush=True)
