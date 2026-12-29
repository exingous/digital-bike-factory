from common import *
import bikefactory_core as core
from bikefactory.simulator import rule_for_rust
FIRST = {0: "nearest", 1: "longest waiting", 2: "closest deadline", 3: "rush first", 4: "blocks a machine", 5: "next machine idle", 6: "blocks, then idle", 7: "emptiest next area", 8: "soonest in the way"}
RULES = {name: (n, 0, 1, 0) for n, name in FIRST.items()}
RULES |= {f"luck {k}": (0, 0, 1, k) for k in range(1, 9)}
RULES |= {"beside": (0, 1, 1, 0), "elsewhere, keep 1": (0, 2, 1, 0), "elsewhere, keep 2": (0, 2, 2, 0), "elsewhere, keep 4": (0, 2, 4, 0), "beside, then elsewhere": (0, 3, 1, 0), "beside, then elsewhere, keep 2": (0, 3, 2, 0), "beside + blocks, then idle": (6, 1, 1, 0), "beside, then elsewhere + blocks, then idle": (6, 3, 1, 0)}
RULES = {k: (*v, 0) for k, v in RULES.items()}
GETS = {1: "place to closest deadline", 2: "place to rush", 3: "place to colour on a machine", 4: "place to colour of most"}
RULES |= {name: (0, 0, 1, 0, n) for n, name in GETS.items()}
RULES |= {"beside + " + name: (0, 1, 1, 0, n) for n, name in GETS.items()}
RULES |= {f"beside, luck {k}": (0, 1, 1, k, 0) for k in range(1, 9)}
RULES |= {"elsewhere, half kept": (0, 2, 150, 0, 5), "elsewhere, 3/4 kept": (0, 2, 175, 0, 5), "beside, then elsewhere, half kept": (0, 3, 150, 0, 5), "beside, then elsewhere, 3/4 kept": (0, 3, 175, 0, 5)}
RULES = {k: (*v, 0) for k, v in RULES.items()}
STEPS = ["Cut", "Bend", "Weld", "Sand", "Paint", "Decals", "Wheels", "Drivetrain", "Assemble", "Test"]
RULES |= {f"beside, only for {s}": (0, 1, 1, 0, 0, 1 << n) for n, s in enumerate(STEPS) if n}
RULES |= {f"beside, all but {s}": (0, 1, 1, 0, 0, 1023 - (1 << n)) for n, s in enumerate(STEPS) if n}

def starts(file, n0, n, **kw):
    return [r._core if hasattr(r, "_core") else r for r in Runs(factory(file, **kw), "tuning").started(range(n0, n0 + n))]

def inner(run):
    for v in vars(run).values():
        if type(v).__name__ == "Simulation" and type(v).__module__.startswith("bikefactory_core") or isinstance(v, core.Simulation): return v
    raise SystemExit(vars(run).keys())

def play(cores_runs, rule, option, cores=4):
    runs = [r.with_rules(*option) for r in cores_runs]
    return [x[4] for x in core.play_games(runs, [rule_for_rust(rule)] * len(runs), cores)]
