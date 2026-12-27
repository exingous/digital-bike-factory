"""Throwaway. Is there a simple rule by hand that keeps colours together? One colour at a time, the last steps first."""
import collections,statistics as s,sys,math,time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from bikefactory.factory import load_factory
from bikefactory.runs import Runs
from bikefactory.rules import load_expert,load_network,load_genetic
f=load_factory(Path("data/factory.json")); STEPS=list(f.steps)
from bikefactory.simulator import colours_of
from bikefactory.orders import orders_in_a_row
def play(w):
    run=Runs(f,"tuning").run(w); out=[]
    for r in ("hand",load_expert().rule,load_genetic().rule,load_network().rule):
        g=run.start()
        if r!="hand": g.play(r); out.append((g.summary().profit,g.summary().colour_changes)); continue
        now=None; col={b:o.colour for o in orders_in_a_row(run.days) for b in o.bikes}
        while g.help() or g.repairs() or g.conversions() or g.trios():
            if g.help() is not None: g.pay_for_help(False); continue
            if g.repairs(): q=g.repairs(); g.send_mechanic(min(range(len(q)),key=lambda i:q[i].minutes_left)); continue
            if g.conversions(): g.convert(None); continue
            t=g.trios()
            if not t: break
            first=[x for x in t if x.step==STEPS[0]]
            if first:
                c=collections.Counter(col[x.order] for x in first)
                if now not in c: now=c.most_common(1)[0][0]
            def key(i):
                x=t[i]; return (x.paint_change_minutes>0,x.step==STEPS[0] and col[x.order]!=now,-STEPS.index(x.step),x.planned_minutes)
            g.choose(min(range(len(t)),key=key))
        out.append((g.summary().profit,g.summary().colour_changes))
    return out
if __name__=="__main__":
    t=time.time()
    with ProcessPoolExecutor(5) as p: r=list(p.map(play,range(4001,4011)))
    for k,n in enumerate(("hand: one colour at a time","expert","genetic","network")):
        d=[x[3][0]-x[k][0] for x in r]; print(n,round(s.fmean(x[k][0] for x in r)),"changes",round(s.fmean(x[k][1] for x in r)),"network better by",round(s.fmean(d)),"±",round(2.26*s.stdev(d)/math.sqrt(len(d))))
    print(round(time.time()-t),"s")
