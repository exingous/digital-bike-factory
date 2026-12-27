"""Never refusing: how bad are the bad weeks, and what is behind them?"""
from big import *
t=time.time(); raw=copy.deepcopy(RAW); C=("shops",(.5,2)); W=range(7001,7201); net=RULES["network"]
Y=F.model_copy(update={"orders_can_be_refused":False})
def show(n,p): q=sorted(p); print(f"{n:34s} mean {s.fmean(p):7.0f} median {s.median(p):7.0f} | below 0: {sum(x<0 for x in p)}/{len(p)} | worst {[round(x/1000) for x in q[:8]]}k",flush=True)
A=[run(Y,w,220,*C) for w in W]; ga=play_games([(x.start(),net) for x in A],6); pa=[x.profit for x in ga]; show("small, never refuse",pa)
gb=[x.profit for x in play_games([(run(F,w,220,*C).start(),net) for w in W],6)]; show("small, may refuse",gb)
x=[a-b for a,b in zip(pa,gb)]; print("never minus may",round(s.fmean(x)),"±",round(1.96*s.stdev(x)/math.sqrt(len(x))))
for i in sorted(range(len(pa)),key=lambda i:pa[i])[:6]:
    b=[(k.machine,f"day {k.minute//1440+1}",k.size,round(k.wait_for_part_minutes/60)) for k in A[i].breakdowns if k.wait_for_part_minutes]
    print(W[i],round(pa[i]),"may refuse:",round(gb[i]),f"on time {ga[i].on_time:.0%}",b)
web=[x.profit for x in play_games([(run(Y,w,220,*C).start(),net) for w in range(900001,900013)],6)]; print("12 weeks of the page",[round(x/1000) for x in web])
print(round(time.time()-t),"s")
