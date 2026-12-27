from big import *
raw=copy.deepcopy(RAW); raw["orders_can_be_refused"]=False; Y=Factory.model_validate(raw); B=big(raw); C=("shops",(.5,2)); R=RULES
for n,f,k in (("small",Y,220),("large",B,440)):
    W=[run(f,w,k,*C) for w in range(8001,8041)]; G=[x.start() for x in W]; t=time.time(); play_games([(g,R["network"]) for g in G],8); a=time.time()-t
    G={r:play_games([(x.start(),R[r]) for x in W],8) for r in R}; p={r:[x.profit for x in g] for r,g in G.items()}
    d=[a-b for a,b in zip(p["network"],p["expert"])]; e=[a-b for a,b in zip(p["network"],p["genetic"])]
    print(n,f"{1000*a/len(W):.1f} ms a week on 8 cores",{r:round(s.fmean(v)) for r,v in p.items()},"net-expert",round(s.fmean(d)),"±",round(1.96*s.stdev(d)/40**.5),"net-gen",round(s.fmean(e)),"±",round(1.96*s.stdev(e)/40**.5))
