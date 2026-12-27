"""The 5-minute check of 'evolve, then learn' (Leo, 2026-12-26). Learns on from the published genetic algorithm.
Fixed before the run: it passes if its best generation on the judging weeks earns more than the start on tuning
weeks 9001 to 9300, by more than the margin of error. It can never be the third player: it had 54,000 weeks before."""
import json, math, random, statistics as s, sys, time
from pathlib import Path
from bikefactory import learning
from bikefactory.aim import aim
from bikefactory.factory import load_factory
from bikefactory.rules import Network, load_genetic, load_network
from bikefactory.runs import Runs
from bikefactory.simulator import play_many
f=load_factory(Path("data/factory.json")); ga=load_genetic().rule; net=load_network().rule
w=list(ga.root.values()); U,JR,SCALE=16,40,.25
def copy(seed=1):
    r=random.Random(f"copy {seed}")
    row=lambda n:[r.gauss(0,1/math.sqrt(n)) for _ in range(U)]
    def fact(v,n): x=row(n); x[0],x[1]=v*SCALE,-v*SCALE; return x
    rows=[fact(v,41) for v in w[:JR]]+[fact(0,41),[0.]*U]
    own,avg=[row(32) for _ in range(U)],[row(32) for _ in range(U)]
    for x in own+avg: x[0]=x[1]=0.
    own[0],own[1]=[1.]+[0.]*15,[0.,1.]+[0.]*14
    rows+=own+avg+[[0.]*U,[1.,-1.]+[0.]*14]+[fact(v,10) for v in w[JR:]]
    return Network(tuple(round(v,4) for x in rows for v in x))
start=copy(); b=learning.begin(f,1); zero=(0.,)*len(start.numbers)
t=b.model_copy(update={"about":{**b.about,"started_from":"copy of the genetic algorithm"},"now":learning.Position(numbers=start.numbers,direction=zero,square=zero)})
G=int(sys.argv[1]); run=learning.learn(f,t,G); began=time.time(); learning.STEP=.005
for t in run:
    n=len(t.generations); learning.STEP=.005+.015*min(max(n-1,0)/9,1)   # for the generation that comes next
    g=t.generations[-1]; print(n-1,round(g.profit),f"{g.on_time:.3f} refused {g.refused:.0f} colours {g.colour_changes:.0f} {time.time()-began:.0f}s",flush=True)
Path(sys.argv[2]).write_text(json.dumps({"best":t.best,"start":start.numbers,"generations":[g.model_dump() for g in t.generations]}))
who={"start":start,"best":t.best_network,"last":Network(t.now.numbers),"genetic":ga,"network":net}
p=dict(zip(who,([aim(x) for x in y] for y in play_many(Runs(f,"tuning").started(range(9001,9301)),list(who.values())))))
def d(a,b): x=[i-j for i,j in zip(p[a],p[b])]; return f"{a} - {b}: {s.fmean(x):+.0f} ± {1.96*s.stdev(x)/math.sqrt(len(x)):.0f}"
print("best generation",t.best,{k:round(s.fmean(v)) for k,v in p.items()}); print(*[d("best",k) for k in ("start","last","genetic","network")],d("start","genetic"),sep="\n")
