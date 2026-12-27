"""Leo's second dates: due in 10 to 15 working days (14 to 21 days), express in 5 to 10 (7 to 14)."""
from weeks import *
t=time.time(); D=dict(due=(10,15),express=(5,10),tail=11); W=range(801,807)
for b in (1250,1400):
    o=[]
    for r in ("expert","genetic","network","closest-deadline"):
        g=play_games([(month(Y,w,b,**D).start(),RULES.get(r,r)) for w in W],6)
        o.append(f"{r} {s.fmean(x.profit for x in g)/1000:.0f}k {s.fmean(x.on_time for x in g):.1%} on time, {s.fmean(x.colour_changes for x in g)/3:.0f} changes a week")
    print(b," | ".join(o),f"{time.time()-t:.0f}s",flush=True)
