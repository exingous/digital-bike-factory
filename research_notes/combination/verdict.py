"""The verdict of check.py on tuning weeks 12001 to 12300: 9001 to 9600 had been used before (seen while it ran, before any result)."""
import json, math, statistics as s, sys
from pathlib import Path
from bikefactory.aim import aim
from bikefactory.factory import load_factory
from bikefactory.rules import Network, load_expert, load_genetic, load_network
from bikefactory.runs import Runs
from bikefactory.simulator import play_many
r=json.loads(Path(sys.argv[1]).read_text()); g=r["generations"]
who={"start":Network(tuple(r["start"])),"best":Network(tuple(g[r["best"]]["numbers"])),"last":Network(tuple(g[-1]["numbers"])),"genetic":load_genetic().rule,"network":load_network().rule,"expert":load_expert().rule}
played=play_many(Runs(load_factory(Path("data/factory.json")),"tuning").started(range(12001,12301)),list(who.values())); p=dict(zip(who,([aim(x) for x in y] for y in played)))
for k,y in zip(who,played): print(f"{k:8s} {s.fmean(p[k]):8.0f}  on time {s.fmean(x.on_time for x in y):.3f}  refused {s.fmean(x.refused for x in y):.0f}  colours {s.fmean(x.colour_changes for x in y):.0f}")
for a,b in (("best","start"),("last","start"),("best","genetic"),("best","network"),("start","genetic"),("network","genetic")):
    x=[i-j for i,j in zip(p[a],p[b])]; print(f"{a} - {b}: {s.fmean(x):+.0f} ± {1.96*s.stdev(x)/math.sqrt(len(x)):.0f}")
