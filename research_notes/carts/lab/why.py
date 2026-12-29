"""Where does the money go when bikes may stand beside their machine? A week, beside against today."""
from lab import *
from collections import Counter
which, n, name = sys.argv[1], int(sys.argv[2]), sys.argv[3]
runs = [inner(r) for r in Runs(factory(MEGA if which == "mega" else SMALL), "tuning").started(range(41001, 41001 + n))]
rule, seen = rule_for_rust(method_called(name).rule), {}
for label in ("nearest", "beside"):
    rows = []
    for r in runs:
        r = r.with_rules(*RULES[label]); r.play(rule, None)
        c = Counter()
        for e in r.entries(): c[e[1]] += e[2] / 100
        s = r.summary(); c["(colour changes)"], c["(hours a bike is in the factory)"] = s[3], s[2] * 3
        rows.append(c)
    seen[label] = rows
for k in sorted({k for rows in seen.values() for c in rows for k in c}):
    a, b = ([c[k] for c in seen[l]] for l in ("beside", "nearest"))
    m, e = diff(a, b)
    if abs(m) > e: print(f"{which} {name} {k:36} today {st.fmean(b)/3:12,.1f}   beside {m:+10,.1f} ± {e:,.1f}", flush=True)
