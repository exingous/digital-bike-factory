"""How long made-up runs of the large factory take to make and to play. Run it with `make bench`,
with nothing else running: another busy program makes the times longer."""

import dataclasses
import platform
import statistics
import time
from collections.abc import Callable
from functools import partial
from pathlib import Path

import bikefactory_core

from bikefactory.factory import load_factory
from bikefactory.orders import Day
from bikefactory.rules import Rule, load_expert, load_genetic, new_network
from bikefactory.runs import WEEKS, Run, Runs, luck_for_rust

DATA = Path(__file__).parents[1] / "data"
FACTORY = load_factory(DATA / "factory.json")
RULES: dict[str, Rule] = {
    "oldest-first": "oldest-first",
    "closest-deadline": "closest-deadline",
    "quickest-first": "quickest-first",
    "untrained network": new_network(seed=1),
    "genetic": load_genetic(DATA / "genetic-algorithm.json").rule,
    "expert": load_expert(DATA / "expert-rule.json").rule,
}
POOL = Runs(FACTORY, "tuning")


def timed[T](work: Callable[[], T]) -> tuple[float, T]:
    start = time.perf_counter()
    result = work()
    return (time.perf_counter() - start) * 1000, result


def all_at_opening(run: Run) -> Run:
    def early(day: Day) -> Day:
        orders = tuple(order.model_copy(update={"release": 0}) for order in day.orders)
        return day.model_copy(update={"orders": orders})

    return dataclasses.replace(run, days=tuple(early(day) for day in run.days))


def measure(title: str, count: int, make: Callable[[int], Run]) -> None:
    making, handing_over, options, repairs, unfinished = [], [], [], [], []
    playing: dict[str, list[float]] = {name: [] for name in RULES}
    for number in range(1, count + 1):
        milliseconds, run = timed(partial(make, number))
        making.append(milliseconds)
        milliseconds, simulation = timed(run.start)
        handing_over.append(milliseconds)
        for name, times in playing.items():
            played = simulation.copy()
            times.append(timed(partial(played.play, RULES[name]))[0])
        log = played.log()  # of the last one, the expert rule
        options.append([event.options or 0 for event in log if event.what == "choice"])
        repairs.append(sum(event.what == "sent" for event in log))
        unfinished.append(list(played.finished().values()).count(None))
    print(
        f"\n{title} ({count} runs, median times)\n"
        f"  made, with a name for everything, {statistics.median(making):.1f} ms, handed back to "
        f"Rust {statistics.median(handing_over):.1f} ms\n  played: "
        + ", ".join(f"{name} {statistics.median(ms):.1f} ms" for name, ms in playing.items())
        + f"\n  expert rule: on average {statistics.mean(map(len, options)):.0f} choices among "
        f"{statistics.mean(map(statistics.mean, options)):.0f} trios, the mechanic sent "
        f"{statistics.mean(repairs):.0f} times, {statistics.mean(unfinished):.0f} bikes unfinished"
    )


def measure_making_up(count: int) -> None:
    """Without names, as for a training."""
    luck = luck_for_rust(FACTORY)

    def make(days: int, number: int) -> object:
        return bikefactory_core.MadeUpRun(luck, "tuning", number, "normal", days)

    works: dict[str, Callable[[int], object]] = {
        "one week": partial(make, 5),
        f"{WEEKS} weeks": partial(make, 5 * WEEKS),
        f"{WEEKS} weeks, ready to play": lambda number: POOL.started([number]),
    }
    print(f"\nMaking up a run in Rust ({count} runs, median times)")
    for name, work in works.items():
        times = [timed(partial(work, number))[0] for number in range(1, count + 1)]
        print(f"  {name}: {statistics.median(times):.2f} ms")


print(
    f"{FACTORY.bikes_per_day} bikes a day, then the days to finish them,\n"
    f"on {platform.system()} {platform.machine()}."
)
measure_making_up(200)
measure("One day of orders", 200, lambda number: POOL.run(number, days=1))
measure("One day, every order there at opening", 200, lambda n: all_at_opening(POOL.run(n, days=1)))
measure("Three weeks of orders", 30, POOL.run)
