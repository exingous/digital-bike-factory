"""Every single purchase and sale, tried on the same weeks. Round 1 finds, round 2 judges on weeks that chose nothing.
The new machine never breaks, and all the others meet the same breakdowns as before, so only the change differs."""
import json, math, statistics as s, sys, time
from pathlib import Path
from bikefactory.factory import Factory, load_factory
from bikefactory.rules import load_expert, load_genetic, load_network
from bikefactory.runs import Run, Runs
from bikefactory.simulator import play_games
raw=json.load(open("data/factory.json")); base=load_factory(Path("data/factory.json"))
SIGN={v:k for k,v in raw["map"]["signs"].items()}; FREE=[(1,1),(1,7),(1,13),(6,1),(6,7),(6,13)]
def buy(d,step,at):
    d=json.loads(json.dumps(d)); n=1+max(int(m["id"].split("-")[-1]) for m in d["machines"] if m["step"]==step)
    d["machines"].append({"id":f"{step.lower()}-{n}","step":step}); rows=[r.split() for r in d["map"]["squares"]]; rows[at[0]][at[1]]=f"{SIGN[step]}{n}"
    d["map"]["squares"]=[" ".join(r) for r in rows]; return d
def sell(d,step):
    d=json.loads(json.dumps(d)); last=[m for m in d["machines"] if m["step"]==step][-1]; d["machines"].remove(last); n=last["id"].split("-")[-1]
    d["map"]["squares"]=[" ".join("." if c==f"{SIGN[step]}{n}" else c for c in r.split()) for r in d["map"]["squares"]]; return d
def play(options,weeks,rule):
    made=[Runs(base,"tuning").run(w) for w in weeks]; games=[]
    for d in options:
        f=Factory.model_validate(d); ids={m.id for m in f.machines}
        games+=[(Run(f,r.days,r.variation,tuple(b for b in r.breakdowns if b.machine in ids)).start(),rule) for r in made]
    p=[x.profit for x in play_games(games,6)]; n=len(weeks); return [p[i*n:(i+1)*n] for i in range(len(options))]
def d(a,b): x=[i-j for i,j in zip(a,b)]; return s.fmean(x),1.96*s.stdev(x)/math.sqrt(len(x))
STEPS=raw["steps"]; R={"genetic":load_genetic().rule,"network":load_network().rule,"expert":load_expert().rule}
if __name__=="__main__":
    t=time.time(); names=["as it is"]+[f"buy {x} at {a}" for x in STEPS for a in FREE]+[f"sell {x}" for x in STEPS]
    opts=[raw]+[buy(raw,x,a) for x in STEPS for a in FREE]+[sell(raw,x) for x in STEPS]
    p=play(opts,range(13001,13041),R["genetic"]); g=[d(x,p[0]) for x in p]
    print("base",round(s.fmean(p[0])),f"{time.time()-t:.0f}s")
    for x in STEPS:
        i=[k for k,n in enumerate(names) if n.startswith(f"buy {x} ")]; print(f"{x:11s} buy, by place:",*[f"{g[k][0]:+6.0f}" for k in i]," ±",round(g[i[0]][1]),"| sell",*[f"{g[k][0]:+.0f} ± {g[k][1]:.0f}" for k,n in enumerate(names) if n==f"sell {x}"])
    json.dump([(n,a[0]) for n,a in zip(names,g)],open(sys.argv[1],"w"))
