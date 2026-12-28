from lab import *
for file, n, kw in ((SMALL, 6, {}), (SMALL, 6, dict(places=1)), (MEGA, 2, dict(places=2))):
    runs = [inner(r) for r in Runs(factory(file, **kw), "tuning").started(range(39001, 39001 + n))]
    for name in ("expert", "network"):
        rule = method_called(name).rule
        for label in ("nearest", "beside", "elsewhere, keep 1", "elsewhere, keep 4", "beside, then elsewhere", "beside, then elsewhere + blocks, then idle"):
            t = time.time(); r = core.check_lab([x.with_rules(*RULES[label]) for x in runs], rule_for_rust(rule), 4)
            m = [fm for fm in zip(*r)]
            j = core.jams([x.with_rules(*RULES[label]) for x in runs], rule_for_rust(rule), 4)
            p = play(runs, rule, RULES[label])
            print(f"{file[5:9]} {kw} {name:8} {label:44} beside {sum(m[0]):6} elsewhere {sum(m[1]):6} unfinished {m[2]} blocked h {sum(x[0] for x in j)/n/3:.0f} rides {sum(x[2] for x in j)/n/3:.0f} driven {sum(x[1] for x in j)/n/3:.0f} profit {sum(p)/n/3:,.0f} {time.time()-t:.0f}s", flush=True)
