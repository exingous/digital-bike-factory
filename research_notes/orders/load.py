"""How full can the factory be when orders have 5 to 10 working days?"""
from weeks import *
t=time.time()
def line(tag,b,N,rules=("network","genetic","expert"),**k):
    rs=[month(Y,w,b,**k) for w in range(101,101+N)]; o=[]; P={}
    for r in rules:
        g=play_games([(x.start(),RULES.get(r,r)) for x in rs],6); P[r]=[x.profit for x in g]
        o.append(f"{r} {s.fmean(P[r])/1000:.0f}k ({s.fmean(x.on_time for x in g):.1%} on time, {s.fmean(x.colour_changes for x in g)/3:.0f} changes/wk, worst {min(P[r])/1000:.0f}k)")
    print(tag,b,"|"," | ".join(o),f"| {time.time()-t:.0f}s",flush=True)
for b in (1100,1250,1400): line("5-10 days, 70% on Monday",b,12)
line("same, half on Monday",1250,12,monday=.5)
line("closest deadline first",1250,12,rules=("closest-deadline",))
