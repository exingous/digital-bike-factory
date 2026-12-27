"""The most that fewer colour changes could bring: a factory where they cost nothing."""
from weeks import *
raw=json.loads(Y.model_dump_json(exclude_none=True)); raw["paint_change"]["minutes"]=0; raw["money"]["paint_for_a_colour_change"]=0; Z=Factory.model_validate(raw)
W=range(701,713)
for b in (1250,1400):
    p={n:[x.profit/3 for x in play_games([(month(f,w,b).start(),RULES["expert"]) for w in W],6)] for n,f in (("today",Y),("free changes",Z))}
    d=[a-c for a,c in zip(p["free changes"],p["today"])]; print(b,{k:round(s.fmean(v)) for k,v in p.items()},"most to win a week",round(s.fmean(d)),"±",round(2.2*s.stdev(d)/12**.5))
