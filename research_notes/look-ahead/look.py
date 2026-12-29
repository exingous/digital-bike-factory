"""THROWAWAY (E15-S10): measures what a player that looks ahead earns above the tuned expert rule.

python look.py FACTORY OUT.json --kinds repair,conversion --runs 20 --futures 8
"""

import argparse
import json
import statistics
import time

import bikefactory_core

from bikefactory.factory import load_factory
from bikefactory.rules import expert_for
from bikefactory.runs import Runs
from bikefactory.simulator import rule_for_rust

KINDS = [
    "job",
    "waiting",
    "repair",
    "conversion",
    "express part",
    "call in",
    "stay",
    "buying",
    "seasonal people",
    "lessons",
    "carts",
    "helper",
    "next bike",
]
T95 = {
    2: 12.71,
    3: 4.30,
    4: 3.18,
    5: 2.78,
    6: 2.57,
    8: 2.36,
    10: 2.26,
    12: 2.20,
    15: 2.14,
    20: 2.09,
    24: 2.07,
    30: 2.05,
    40: 2.02,
    60: 2.00,
    100: 1.98,
}


def margin(values):
    if len(values) < 2:
        return float("nan")
    t = T95[max(k for k in T95 if k <= len(values))]
    return t * statistics.stdev(values) / len(values) ** 0.5


GROUPS = {
    "job": [
        "work_takes_times",
        "long_job_costs",
        "hour_to_spare_costs",
        "must_go_now_wins",
        "too_late_costs",
        "paint_change_minute_costs",
        "speed_wins",
        "next_area_full_costs",
        "blocked_machine_wins",
    ],
    "converting": ["conversion_must_ease"],
    "waiting": ["waits_times_the_colour_change"],
    "buying": ["days_to_spare", "express_days_to_spare"],
}


def variants(rule, group, steps):
    """The labels, the rules and the step that is taught, of each way to run a day."""
    labels, rules, teach = ["as tuned"], [rule_for_rust(rule)], [None]
    if group == "lessons":
        for step in range(steps):
            labels.append(f"teach at step {step}")
            rules.append(rules[0])
            teach.append(step)
        return labels, rules, teach
    times = {
        "job": (0.5, 2.0),
        "converting": (0.0, 0.5, 2.0, 1000.0),
        "waiting": (0.0, 3.0, 8.0),
        "buying": (0.6, 1.6),
    }[group]
    for name in GROUPS[group]:
        for factor in times:
            changed = rule.model_copy(update={name: getattr(rule, name) * factor})
            labels.append(f"{name} x{factor}")
            rules.append(rule_for_rust(changed))
            teach.append(None)
    return labels, rules, teach


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("factory")
    parser.add_argument("out")
    parser.add_argument("--kinds", default="")  # name[:every[:at most]], comma between them
    parser.add_argument("--runs", type=int, default=2)
    parser.add_argument("--first", type=int, default=8001)
    parser.add_argument("--futures", type=int, default=8)
    parser.add_argument("--days", type=int, default=0)
    parser.add_argument("--sure", type=float, default=2.0)
    parser.add_argument("--cores", type=int, default=2)
    parser.add_argument("--proof", action="store_true")
    parser.add_argument("--mornings", default="")  # job, converting, waiting, buying or lessons
    args = parser.parse_args()

    factory = load_factory(args.factory)
    method = expert_for(factory)
    assert method.is_made_for(factory), "no expert rule tuned for this factory"
    runs = Runs(factory, "tuning")
    numbers = list(range(args.first, args.first + args.runs))
    started = [run._core for run in runs.started(numbers)]
    names = [f"tuning {n}" for n in numbers]
    looks = []
    for part in filter(None, args.kinds.split(",")):
        name, *rest = part.split(":")
        every = int(rest[0]) if rest else 1
        at_most = int(rest[1]) if len(rest) > 1 else 10**9
        looks.append((KINDS.index(name), every, at_most))
    rule = rule_for_rust(method.rule)
    since = time.time()
    if args.proof:
        out = bikefactory_core.look_ahead_proof(
            started, names, rule, runs._luck, looks, args.futures, args.cores
        )
        looked, same, cheat = (sum(column) for column in zip(*out, strict=True))
        print(
            f"looked at {looked} choices; same numbers after the real future was changed: "
            f"{same} of {looked}; a player that sees the real future: {cheat} of {looked}"
        )
        return
    if args.mornings:
        labels, rules, teach = variants(method.rule, args.mornings, len(factory.steps))
        out = bikefactory_core.look_ahead_mornings(
            started,
            names,
            rules,
            teach,
            runs._luck,
            args.futures,
            args.days,
            args.sure,
            args.cores,
        )
    else:
        out = bikefactory_core.look_ahead(
            started,
            names,
            rule,
            runs._luck,
            looks,
            args.futures,
            args.days,
            args.sure,
            args.cores,
        )
    seconds = time.time() - since
    weeks = 3
    rows = [
        {
            "run": n,
            "expert": e / weeks,
            "player": p / weeks,
            "met": met,
            "looked": looked,
            "changed": changed,
            "examples": examples,
        }
        for n, (e, p, met, looked, changed, examples) in zip(numbers, out, strict=True)
    ]
    with open(args.out, "w") as file:
        json.dump({"args": vars(args), "seconds": seconds, "rows": rows}, file)
    more = [row["player"] - row["expert"] for row in rows]
    total = lambda key: {
        KINDS[i]: round(sum(r[key][i] for r in rows) / len(rows), 1)
        for i in range(len(KINDS))
        if sum(r[key][i] for r in rows)
    }
    if args.mornings:
        picked = {}
        for row in rows:
            for example in row["examples"]:
                label = labels[int(example.split("|")[0])]
                picked[label] = picked.get(label, 0) + 1
        print("  picked", sorted(picked.items(), key=lambda it: -it[1])[:8])
    print(
        f"{args.mornings}{args.kinds} | {len(rows)} runs, {args.futures} futures, days {args.days}, "
        f"sure {args.sure} | {seconds:.0f} s"
    )
    print(
        f"  expert ${statistics.mean(r['expert'] for r in rows):,.0f} a week; "
        f"player {statistics.mean(more):+,.0f} +- {margin(more):,.0f}"
    )
    print(f"  met {total('met')}\n  looked {total('looked')}\n  changed {total('changed')}")


if __name__ == "__main__":
    main()
