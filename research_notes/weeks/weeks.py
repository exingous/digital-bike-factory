"""The quick factory that thinks in weeks (rust/src/weeks.rs) against the real simulator (E24-S03).

    python research_notes/weeks/weeks.py play fit     # plays the real runs, keeps them in real.jsonl
    python research_notes/weeks/weeks.py play test
    python research_notes/weeks/weeks.py fit          # the fitted numbers, from the fit runs only
    python research_notes/weeks/weeks.py test         # the test below, and the table

The test, written down before anything was fitted:

- 100 factories (seeds 10001 to 10100) that nothing was fitted to, each with a plan A and a plan B
  that differ in machines or people (factories.py).
- Each plan is played by the real simulator for 52 weeks on the same 4 order books, with the expert
  rule on the floor (settings of data/expert-rule-with-everything.json). Tuning runs, never test runs.
- A pair differs clearly if the mean over the books of profit a week of B less A is more than 2
  margins of error (95%) away from 0.
- The quick factory is asked for the same books. It agrees if its mean difference has the same sign.
- To pass: it agrees on at least 9 of 10 clear pairs.
- Beside it, three trivial guesses on the same pairs: "more machines and people is better", "less is
  better", and "the one nearer to what `reckon` says is better".

Beside it, written down after the test had run and before these were played, because "nearer to
reckon" got every clear pair of the test right: 40 factories (seeds 20001 to 20040) whose two plans
make the same change at two different steps, so that knowing how much is no help. Same 52 weeks, 4
books and margins. Its guess: the fuller step for what is added, the emptier one for what is sold.
"""

import argparse
import dataclasses
import json
import statistics
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

import bikefactory_core
from bikefactory.factory import Factory
from bikefactory.rules import load_expert
from bikefactory.runs import Runs, luck_for_rust
from factories import WEEKS, Made, data_file, made, placed

HERE = Path(__file__).parent
CACHE = HERE / "real.jsonl"  # not in git: the real runs, so that none is played twice
FIT = [(seed, book) for seed in range(1, 121) for book in [seed]]
TEST = [(seed, 20_000 + 10 * seed + k) for seed in range(10_001, 10_101) for k in range(4)]
PLACES = [(seed, 20_000 + 10 * seed + k) for seed in range(20_001, 20_041) for k in range(4)]
SETS = {"fit": FIT, "test": TEST, "places": PLACES}
T_OF_3 = 3.182  # Student's t for 4 books: 3 degrees of freedom, 95%
EXPERT = HERE.parents[1] / "data" / "expert-rule-with-everything.json"


def play_one(job: tuple[int, int, str]) -> dict[str, Any]:
    seed, book, which = job
    start = time.perf_counter()
    one = factory_of(data_file(), seed)
    plan = one.plan_a if which == "a" else one.plan_b
    factory = Factory.model_validate(one.file)
    run = Runs(factory, "tuning").long_run(book, WEEKS, one.orders)
    played = dataclasses.replace(run, changes=tuple(plan)).start()
    played.play(load_expert(EXPERT).rule)
    week, finished, entries = played.summary(), played.finished(), played.entries()
    assert week is not None and entries is not None
    by_reason: Counter[str] = Counter()
    for entry in entries:
        by_reason[entry.reason] += entry.cents / 100 / WEEKS
    return {
        "seed": seed, "book": book, "which": which, "profit": week.profit,
        "on_time": week.on_time, "bikes": len(finished),
        "done": sum(minute is not None for minute in finished.values()),
        "seconds": round(time.perf_counter() - start, 1),
        "money": {reason: round(amount) for reason, amount in by_reason.items()},
    }  # fmt: skip


def factory_of(data: dict[str, Any], seed: int) -> Made:
    return placed(data, seed) if seed > 20_000 else made(data, seed)


def results() -> dict[tuple[int, int, str], dict[str, Any]]:
    if not CACHE.exists():
        return {}
    lines = [json.loads(line) for line in CACHE.read_text().splitlines()]
    return {(r["seed"], r["book"], r["which"]): r for r in lines}


def play(pairs: list[tuple[int, int]], cores: int) -> None:
    there = results()
    jobs = [(s, b, w) for s, b in pairs for w in "ab" if (s, b, w) not in there]
    with ProcessPoolExecutor(cores) as pool, CACHE.open("a") as cache:
        # Each is kept as soon as it is played: one run of a very busy factory takes minutes.
        waiting = [pool.submit(play_one, job) for job in jobs]
        for number, result in enumerate(as_completed(waiting), 1):
            cache.write(json.dumps(result.result()) + "\n")
            cache.flush()
            if number % 50 == 0 or number == len(jobs):
                print(f"{number} of {len(jobs)} real runs played", flush=True)


class Quick:
    """A factory and an order book, ready for the quick factory."""

    def __init__(self, one: Made, book: int) -> None:
        factory = Factory.model_validate(one.file)
        run = bikefactory_core.MadeUpRun.long(
            luck_for_rust(factory), "tuning", book, "normal", WEEKS, one.orders
        )
        self.weeks = bikefactory_core.InWeeks(factory.model_dump(mode="json"), run)
        self.one = one

    def profit(self, which: str, numbers: list[float] | None = None) -> float:
        plan = self.one.plan_a if which == "a" else self.one.plan_b
        return self.weeks.play(plan, numbers)[0]


def quick_of(pairs: list[tuple[int, int]]) -> dict[tuple[int, int], Quick]:
    data = data_file()
    factories = {seed: factory_of(data, seed) for seed, _ in pairs}
    return {(seed, book): Quick(factories[seed], book) for seed, book in pairs}


def misses(numbers: list[float], quick: Any, real: Any) -> float:
    """What the fit makes small: how far the profit a week is off, and how far the difference
    between the two plans, both against what a week brings in (so that large factories don't
    count for more), and how often the quick one ranks the two the wrong way round."""
    off = []
    for (seed, book), one in quick.items():
        a, b = (real[seed, book, which] for which in "ab")
        scale = max(a["money"].get("sale", 0), 1)
        qa, qb = one.profit("a", numbers), one.profit("b", numbers)
        level = (abs(qa - a["profit"]) + abs(qb - b["profit"])) / 2 / scale
        change = abs((qb - qa) - (b["profit"] - a["profit"])) / scale
        d, qd = b["profit"] - a["profit"], qb - qa
        wrong = abs(d) > 0.003 * scale and (d > 0) != (qd > 0)
        off.append(min(level, 0.3) + 3 * min(change, 0.1) + 0.1 * wrong)
    return statistics.fmean(off)


def fit() -> None:
    """Each number in turn, a step up or down as long as it helps, with smaller and smaller steps.
    From the same start every time, so the same runs give the same numbers."""
    real, quick = results(), quick_of(FIT)
    names = bikefactory_core.FITTED
    numbers = [start for _, _, _, start in names]
    best = misses(numbers, quick, real)
    for step in [0.2, 0.1, 0.05, 0.02, 0.01]:
        better = True
        while better:
            better = False
            for place, (_, low, high, _) in enumerate(names):
                for way in (step, -step):
                    tried = list(numbers)
                    tried[place] = min(high, max(low, tried[place] + way * (high - low)))
                    if (value := misses(tried, quick, real)) < best - 1e-6:
                        numbers, best, better = tried, value, True
                        break
        print(f"step {step}: {best:.4f}", [round(n, 3) for n in numbers], flush=True)
    for (name, *_), value in zip(names, numbers, strict=True):
        print(f"{name}: {value:.3f}")


def agrees(pairs: list[tuple[int, int]], name: str) -> None:
    """The test, on these factories (with as many order books each as `pairs` has)."""
    real, quick = results(), quick_of(pairs)
    rows = []
    for seed in dict.fromkeys(seed for seed, _ in pairs):
        books = [book for s, book in pairs if s == seed]
        one = quick[seed, books[0]].one
        diffs = [real[seed, b, "b"]["profit"] - real[seed, b, "a"]["profit"] for b in books]
        mean = statistics.fmean(diffs)
        margin = T_OF_3 * statistics.stdev(diffs) / len(books) ** 0.5 if len(books) > 1 else 0
        a = [quick[seed, b].profit("a") for b in books]
        b = [quick[seed, b].profit("b") for b in books]
        q = statistics.fmean(b) - statistics.fmean(a)
        levels = [real[seed, x, w]["profit"] for x in books for w in "ab"]
        rows.append(
            {
                "seed": seed,
                "kind": one.kind,
                "one": one,
                "real": mean,
                "margin": margin,
                "quick": q,
                "off": statistics.fmean(a + b) - statistics.fmean(levels),
                "level": statistics.fmean(levels),
                "bikes": one.bikes,
                "machines": len(one.file["machines"]),
                "busy": one.busy,
            }  # fmt: skip
        )
    report(rows, name)


def report(rows: list[dict[str, Any]], name: str) -> None:
    guesses = {
        "the quick factory": lambda r: r["quick"],
        "more is better": lambda r: r["one"].more,
        "less is better": lambda r: -r["one"].more,
        "nearer to reckon is better": lambda r: r["one"].off_a - r["one"].off_b,
    }
    if name.startswith("beside"):
        guesses = {
            "the quick factory": lambda r: r["quick"],
            "the fuller step": lambda r: r["one"].more,
            "nearer to reckon is better": guesses["nearer to reckon is better"],
        }
    for margins in (2, 1):
        clear = [r for r in rows if abs(r["real"]) > margins * r["margin"]]
        print(f"\n{name}: {len(clear)} of {len(rows)} pairs differ by more than {margins} margins")
        for guess, says in guesses.items():
            right = sum((says(r) > 0) == (r["real"] > 0) and says(r) != 0 for r in clear)
            print(f"  {guess}: {right} of {len(clear)} ({100 * right / max(len(clear), 1):.0f}%)")
    print("\nProfit a week, quick less real, in dollars (middle of the sizes of the misses)")
    print(f"{'':28}{'factories':>10}{'real':>10}{'miss':>9}{'quick-real':>12}")
    groups = [
        ("all", lambda r: True),
        ("under 22 machines", lambda r: r["machines"] < 22),
        ("22 to 35 machines", lambda r: 22 <= r["machines"] <= 35),
        ("over 35 machines", lambda r: r["machines"] > 35),
        ("quiet: busiest step <70%", lambda r: r["busy"] < 0.7),
        ("busy: 70 to 90%", lambda r: 0.7 <= r["busy"] <= 0.9),
        ("overloaded: over 90%", lambda r: r["busy"] > 0.9),
    ]
    for group, is_in in groups:
        its = [r for r in rows if is_in(r)]
        if not its:
            continue
        level = statistics.median(r["level"] for r in its)
        miss = statistics.median(abs(r["off"]) for r in its)
        off = statistics.median(r["off"] for r in its)
        print(f"{group:28}{len(its):>10}{level:>10,.0f}{miss:>9,.0f}{off:>+12,.0f}")
    print("\nClear pairs that it got wrong:")
    for r in rows:
        if abs(r["real"]) > 2 * r["margin"] and (r["quick"] > 0) != (r["real"] > 0):
            print(
                f"  {r['seed']} {r['kind']:12} real {r['real']:+9,.0f} ± {r['margin']:6,.0f} "
                f"quick {r['quick']:+9,.0f}  busy {r['busy']:.2f} {r['machines']} machines"
            )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("what", choices=["play", "fit", "test", "places", "check"])
    parser.add_argument("set", nargs="?", choices=list(SETS), default="fit")
    parser.add_argument("--cores", type=int, default=3)
    args = parser.parse_args()
    if args.what == "play":
        play(SETS[args.set], args.cores)
    elif args.what == "fit":
        fit()
    elif args.what == "check":
        agrees(FIT, "the fitting factories (not the test)")
    elif args.what == "places":
        agrees(PLACES, "beside the test, the same change at two steps")
    else:
        agrees(TEST, "the test")


if __name__ == "__main__":
    main()
