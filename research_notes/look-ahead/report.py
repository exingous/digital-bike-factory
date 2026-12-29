"""The rows of the table, and examples in names, from out/*.json."""

import json
import re
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from bikefactory.factory import load_factory

from look import KINDS, margin

OUT = Path(__file__).parent / "out"
factory = load_factory(sys.argv[1])
workers, mechanics = list(factory.workers), list(factory.mechanics)
machines, steps, models = list(factory.machines), list(factory.steps), list(factory.models)
materials = list(factory.stock.materials) if factory.stock else []


def short(names):
    return [getattr(n, "id", getattr(n, "name", n)) for n in names]


workers, mechanics, machines, steps, models, materials = map(
    short, (workers, mechanics, machines, steps, models, materials)
)


def named(text):
    for key, names in (
        ("worker", workers),
        ("machine", machines),
        ("step", steps),
        ("from", steps),
        ("to", steps),
        ("model", models),
        ("mechanic", mechanics),
        ("material", materials),
    ):
        text = re.sub(rf"\b{key}=(\d+)", lambda m, n=names, k=key: f"{k}={n[int(m[1])]}", text)
    return text


for path in sorted(OUT.glob("*.json")):
    data = json.loads(path.read_text())
    rows, args = data["rows"], data["args"]
    if path.stem == "count":
        continue
    more = [r["player"] - r["expert"] for r in rows]
    label = args["mornings"] or args["kinds"]
    total = lambda key: sum(sum(r[key]) for r in rows) / len(rows)
    index = [KINDS.index(p.split(":")[0]) for p in args["kinds"].split(",") if p] or [0]
    per = lambda key: sum(r[key][i] for r in rows for i in index) / len(rows)
    print(
        f"{path.stem} | {label} | runs {len(rows)} futures {args['futures']} days {args['days']}"
        f" | {statistics.mean(more):+,.0f} +- {margin(more):,.0f} | looked {per('looked'):.0f}"
        f" of {per('met'):.0f}, changed {per('changed'):.1f} | expert "
        f"{statistics.mean(r['expert'] for r in rows):,.0f} | {data['seconds']:.0f} s | "
        f"up in {sum(m > 0 for m in more)}, down in {sum(m < 0 for m in more)}"
    )
    if "-x" in sys.argv:
        if args["mornings"]:
            from look import variants
            from bikefactory.rules import expert_for

            labels = variants(expert_for(factory).rule, args["mornings"], len(steps))[0]
            picked = {}
            for r in rows:
                for e in r["examples"]:
                    n = labels[int(e.split("|")[0])]
                    picked[n] = picked.get(n, 0) + 1
            print("    ", sorted(picked.items(), key=lambda it: -it[1])[:8])
        else:
            examples = [e for r in rows for e in r["examples"]]
            examples.sort(key=lambda e: -float(e.split("|")[1]))
            for e in examples[len(examples) // 2 :][:3]:
                print("    ", named(e))
