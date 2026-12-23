"""How long a 200-order day of the large factory takes. Run it with `make bench`, with nothing
else running: another busy program makes the times longer."""

import platform
import random
import statistics
import time
from pathlib import Path

from random_days import large_day

from bikefactory.factory import load_factory
from bikefactory.orders import Day
from bikefactory.simulator import Simulation, draw_breakdowns, draw_variation

DAYS = 200
FACTORY = load_factory(Path(__file__).parents[1] / "data/factory.json")


def all_at_opening(day: Day) -> Day:
    orders = tuple(order.model_copy(update={"release": 0}) for order in day.orders)
    return day.model_copy(update={"orders": orders})


def measure(title: str, runs: list[list[Day]], with_breakdowns: bool = True) -> None:
    milliseconds, options, repairs, unfinished = [], [], [], []
    for seed, days in enumerate(runs):
        breakdowns = draw_breakdowns(FACTORY, seed, len(days)) if with_breakdowns else ()
        simulation = Simulation(FACTORY, days, draw_variation(FACTORY, days, seed), breakdowns)
        start = time.perf_counter()
        simulation.play()
        milliseconds.append((time.perf_counter() - start) * 1000)
        log = simulation.log()
        options.append([event.options or 0 for event in log if event.what == "choice"])
        repairs.append(sum(event.what == "sent" for event in log))
        unfinished.append(list(simulation.finished().values()).count(None))
    print(
        f"\n{title}\n"
        f"  {statistics.median(milliseconds):.2f} ms (median), {max(milliseconds):.2f} ms "
        f"(slowest), {sum(ms > 5 for ms in milliseconds)} of {len(runs)} over 5 ms\n"
        f"  on average {statistics.mean(map(len, options)):.0f} choices among "
        f"{statistics.mean(map(statistics.mean, options)):.0f} trios, the mechanic sent "
        f"{statistics.mean(repairs):.0f} times, {statistics.mean(unfinished):.0f} orders unfinished"
    )


print(
    f"{DAYS} different days of {FACTORY.orders_per_day} orders, each played once with the "
    f"closest deadline first,\non {platform.system()} {platform.machine()}"
)
normal = [[large_day(random.Random(seed), FACTORY)] for seed in range(DAYS)]
extreme = [[all_at_opening(day)] for [day] in normal]
weeks = [[day for [day] in normal[n : n + 5]] for n in range(0, DAYS, 5)]
measure("Normal days, orders arriving over 14 hours (the goal is under 5 ms):", normal)
measure("The same days without breakdowns:", normal, with_breakdowns=False)
measure("Extreme days, every order there at opening:", extreme)
measure("The normal days again, 5 in a row, for the whole run:", weeks)
