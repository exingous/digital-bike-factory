"""Orders in packs and nobody refused: what does the factory earn? Throwaway."""
import random, statistics as s, time, sys, math
from pathlib import Path
from bikefactory.factory import load_factory, minute_of_day
from bikefactory.orders import Day, after_open_minutes, open_minutes
from bikefactory.rules import load_expert, load_genetic, load_network
from bikefactory.runs import Run, Runs, _promised_work
from bikefactory.simulator import draw_breakdowns, draw_variation, play_games
F=load_factory(Path("data/factory.json"))
# size of an order: bikes of one model and one colour, and how often
SIZES={"singles":([1],[1]),"shops":([1,2,3,4,6,8,10,12],[30,18,12,12,12,8,5,3]),"small":([1,2,3,4,5,6],[45,20,12,10,7,6])}
def day(f,name,number,luck,bikes,sizes,due):
    new=f.new_orders; until=minute_of_day(new.last_arrival)-minute_of_day(f.opens); out=[]; n=0; packs=[]
    while n<bikes:
        k=min(luck.choices(*SIZES[sizes])[0],bikes-n); packs.append(k); n+=k
    waits=0; rel=[]
    for k in packs:
        if waits<new.waiting_at_opening: rel.append(0); waits+=k
        else: rel.append(luck.randint(1,until))
    i=0
    for k,r in sorted(zip(packs,rel),key=lambda x:x[1]):
        m=luck.choice(list(f.models)); c=luck.choice(new.colours); rush=luck.random()*100<new.rush_percent; u=luck.random(); w=_promised_work(f,m)
        if due=="work":   # as today, and each further bike of the pack gives a fifth more time
            t=new.deadline_times_the_work.rush if rush else new.deadline_times_the_work.normal
            wait=(t.shortest+u*(t.longest-t.shortest))*w*(1+0.2*(k-1))
        else:             # working days: normal `due`, rush within one day
            lo,hi=(0.25,0.75) if rush else due; wait=(lo+u*(hi-lo))*open_minutes(f)+0*w
        d=after_open_minutes(f,r,max(round(wait),1))
        for _ in range(k):
            i+=1; out.append(dict(id=f"O{i}",model=m,quantity=1,release=r,deadline=d,colour=c,rush=rush))
    return Day.model_validate(dict(id=name,seed=number,orders=out),context={"factory":f})
def run(f,w,bikes,sizes,due,days=5):
    g=f.model_copy(update={"orders_per_day":bikes})
    ds=(*[day(g,f"p-{w}-{d}",w,random.Random(f"packs {w} {d}"),bikes,sizes,due) for d in range(1,days+1)],Day(id=f"p-{w}-end",seed=w,orders=()))
    return Run(g,ds,draw_variation(g,ds,f"packs {w}"),draw_breakdowns(g,f"packs {w}",days))
RULES={"network":load_network().rule,"genetic":load_genetic().rule,"expert":load_expert().rule}
def table(f,cases,weeks,rules=RULES):
    for c in cases:
        rs=[run(f,w,*c) for w in weeks]; line=[]
        for n,r in rules.items():
            g=play_games([(x.start(),r) for x in rs],6); p=[x.profit for x in g]
            line.append(f"{n} {s.fmean(p):8.0f} ({s.fmean(x.on_time for x in g):.0%} on time, no {s.fmean(x.refused for x in g):.0f}, paint {s.fmean(x.colour_changes for x in g):.0f}, worst {min(p):.0f})")
        print(c,"|"," | ".join(line),flush=True)
if __name__=="__main__":
    t=time.time(); Y=F.model_copy(update={"orders_can_be_refused":False}); W=range(1,41)
    table(Y,[(b,z,d) for z in("singles","small","shops") for d in("work",(1,3)) for b in(180,200,220)],W); print(round(time.time()-t),"s")
