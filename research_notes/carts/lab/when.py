"""when.py d-....json : does anything that is known in the morning tell on which days another rule is better?
For each fact and each cut (a quarter, half, three quarters of the days) the other rule is used on one side only. Chosen on half of
the runs, judged on the other half, and the other way round."""
import json, math, statistics as st, sys
FACTS = ["day", "weekday", "season", "orders on paper", "bikes in the hall", "due soon", "blocked machines", "broken machines", "places taken", "ill people"]
d = json.load(open(sys.argv[1])); runs = d["runs"]
say = lambda x: f"{st.fmean(x):+,.0f} ± {1.96*st.stdev(x)/math.sqrt(len(x)):,.0f}"
for o, name in enumerate(d["options"][1:], 1):
    gain = [[(p[o] - p[0]) / 3 for _, p in run] for run in runs]  # dollars a week, for this one day
    days = [g for run in gain for g in run]
    print(f"{name}: on one day only {say([st.fmean(r) for r in gain])}; summed over 15 days {say([sum(r) for r in gain])}; "
          f"better on {sum(g > 0 for g in days)/len(days):.0%}, equal on {sum(g == 0 for g in days)/len(days):.0%} of the days")
    def value(run, g, fact, cut, above): return sum(x for (f, _), x in zip(run, g) if (f[fact] > cut) == above)
    judged, chosen = [0.0] * len(runs), []
    for half in (0, 1):
        learn = [i for i in range(len(runs)) if i % 2 == half]
        best = (0.0, None)
        for fact in range(len(FACTS)):
            seen = sorted(f[fact] for i in learn for f, _ in runs[i])
            for cut in {seen[len(seen) * q // 4] for q in (1, 2, 3)}:
                for above in (True, False):
                    v = sum(value(runs[i], gain[i], fact, cut, above) for i in learn) / len(learn)
                    if v > best[0]: best = (v, (fact, cut, above))
        chosen.append("never" if not best[1] else f"{FACTS[best[1][0]]} {'>' if best[1][2] else '<='} {best[1][1]:.2f} ({best[0]:+,.0f} where chosen)")
        for i in range(len(runs)):
            if i % 2 != half and best[1]: judged[i] = value(runs[i], gain[i], *best[1])
    print("   only when it helps:", "; ".join(chosen), "-> on the other half", say(judged))
