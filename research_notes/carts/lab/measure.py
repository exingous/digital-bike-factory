"""measure.py small|mega places|- first how_many expert|network label,label... (or: fetch, put, luck, all)"""
from lab import *
which, places, n0, n, name, labels = sys.argv[1:7]
n0, n = int(n0), int(n)
kw = {} if places == "-" else dict(places=int(places))
groups = {"steps": [k for k in RULES if "only for" in k], "fetch": list(RULES)[1:9], "luck": [k for k in RULES if k.startswith("luck")], "put": list(RULES)[17:23], "gets": [k for k in RULES if "place to" in k], "all": list(RULES)[1:]}
labels = ["nearest"] + [x for l in labels.split(";") for x in groups.get(l, [l])]
runs = [inner(r) for r in Runs(factory(MEGA if which == "mega" else SMALL, **kw), "tuning").started(range(n0, n0 + n))]
seasons = [r.season() for r in runs]
rule, out = method_called(name).rule, {}
print(f"# {which}, places {places}, {name}, tuning runs {n0} to {n0+n-1}; dollars a week against today; then quiet (<90), usual, busy (>110)", flush=True)
for label in labels:
    t = time.time(); out[label] = play(runs, rule, RULES[label])
    parts = []
    for lo, hi in ((0, 90), (90, 111), (111, 999)):
        at = [i for i, s in enumerate(seasons) if lo <= s < hi]
        parts.append("{:+,.0f} ± {:,.0f}".format(*diff([out[label][i] for i in at], [out["nearest"][i] for i in at])) if len(at) > 2 else "-")
    m, e = diff(out[label], out["nearest"])
    print(f"{label:44}{st.fmean(out[label])/3:10,.0f} {m:+8,.0f} ± {e:<6,.0f} | " + " | ".join(parts) + f"   {time.time()-t:.0f}s", flush=True)
Path(__file__).with_name(f"m-{which}-{places}-{name}-{n0}-{len(labels)}.json").write_text(json.dumps(dict(seasons=seasons, profit=out)))
