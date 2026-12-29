"""days.py small|mega places|- first how_many method base option;option... : the same day with each rule."""
from lab import *
which, places, n0, n, name, base, labels = sys.argv[1:8]
n0, n = int(n0), int(n)
kw = {} if places == "-" else dict(places=int(places))
real = labels.split(";")
first, put, keep, _, gets, steps = RULES[base]
luck = {f"luck {k}": (first, put, keep, k, gets, steps) for k in range(1, len(real) + 1)}
runs = [inner(r) for r in Runs(factory(MEGA if which == "mega" else SMALL, **kw), "tuning").started(range(n0, n0 + n))]
rule = rule_for_rust(method_called(name).rule)
fixed = {l: play(runs, method_called(name).rule, RULES[l]) for l in [base] + real}
fixed |= {l: play(runs, method_called(name).rule, o) for l, o in luck.items()}
say = lambda l, a: print(f"{l:58}{'{:+,.0f} ± {:,.0f}'.format(*diff(a, fixed[base]))}", flush=True)
print(f"# {which}, places {places}, {name}, runs {n0} to {n0+n-1}, all days {base} earns {st.fmean(fixed[base])/3:,.0f} a week")
for l in real: say(f"always {l}", fixed[l])
say(f"best rule for each run, afterwards ({len(real)+1})", [max(x) for x in zip(*(fixed[l] for l in [base] + real))])
say(f"the same with {len(real)} rules that mean nothing", [max(x) for x in zip(*(fixed[l] for l in [base] + list(luck)))])
t = time.time(); g = core.day_by_day(runs, rule, [RULES[base]] + [RULES[l] for l in real], True, 4)
say("best rule for each day, afterwards", [x[0] for x in g]); print(f"{time.time()-t:.0f}s")
t = time.time(); h = core.day_by_day(runs, rule, [RULES[base]] + list(luck.values()), True, 4)
say("the same with rules that mean nothing", [x[0] for x in h])
print("  difference of the two {:+,.0f} ± {:,.0f}".format(*diff([x[0] for x in g], [x[0] for x in h])), flush=True)
d = core.day_by_day(runs, rule, [RULES[base]] + [RULES[l] for l in real], False, 4)
Path(__file__).with_name(f"d-{which}-{places}-{name}-{n0}.json").write_text(json.dumps(dict(options=[base] + real, runs=[x[1] for x in d])))
