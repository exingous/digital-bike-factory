from common import *
file, n0, n = {"small": SMALL, "mega": MEGA}[sys.argv[1]], int(sys.argv[2]), int(sys.argv[3])
names = sys.argv[4].split(",")
base = factory(file).carts.number
cases = [("today", {}), ("carts x0.75", dict(carts=round(base*.75))), ("carts x1.5", dict(carts=round(base*1.5))), ("carts x5", dict(carts=base*5)), ("places 1", dict(places=1)), ("no limit of places", dict(places=0)), ("both", dict(places=0, carts=base*5)), ("places 1, carts x5", dict(places=1, carts=base*5))]
res = {}
for label, kw in cases:
    t = time.time(); runs = Runs(factory(file, **kw), "tuning").started(range(n0, n0+n))
    for name in names:
        res[label, name] = [s.profit for s in play_games([(r, method_called(name).rule) for r in runs], 4)]
        m, e = diff(res[label, name], res["today", name], weeks=1)  # Summary.profit is a week already
        print(f"{sys.argv[1]:6}{name:8}{label:20}{st.fmean(res[label,name]):10,.0f}{m:+10,.0f} ± {e:,.0f}   {time.time()-t:.0f}s", flush=True)
