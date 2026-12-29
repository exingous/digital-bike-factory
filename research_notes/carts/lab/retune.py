"""Is the expert rule still set right when bikes may stand beside a machine? Its two settings about full areas, tried
for today's rule and for the new one on 42001 to 42150, and the best of each compared on runs that chose nothing."""
from lab import *
expert = method_called("expert").rule
which, n, fresh = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
file = MEGA if which == "mega" else SMALL
make = lambda a, k: [inner(r) for r in Runs(factory(file), "tuning").started(range(a, a + k))]
def settings(full, blocked): return expert.model_copy(update=dict(next_area_full_costs=expert.next_area_full_costs * full, blocked_machine_wins=expert.blocked_machine_wins * blocked))
runs, best = make(42001, n), {}
for label in ("nearest", "beside"):
    tried = {(f, b): st.fmean(play(runs, settings(f, b), RULES[label])) / 3 for f in (0, .3, 1, 3) for b in (.3, 1, 3)}
    best[label] = max(tried, key=tried.get)
    print(label, {k: round(v) for k, v in tried.items()}, "best", best[label], flush=True)
runs = make(43001, fresh)
old = play(runs, expert, RULES["nearest"])
print(f"{which}, fresh runs 43001 to {43000+fresh}: today, old settings {st.fmean(old)/3:,.0f}")
for label in ("nearest", "beside"):
    for s in ((1, 1), best[label]):
        print("{:10}{}: {:+,.0f} ± {:,.0f}".format(label, s, *diff(play(runs, settings(*s), RULES[label]), old)), flush=True)
