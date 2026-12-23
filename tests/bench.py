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
from bikefactory.simulator import Simulation, draw_variation

DAYS = 200
FACTORY = load_factory(Path(__file__).parents[1] / "data/factory.json")


def all_at_opening(day: Day) -> Day:
    orders = tuple(order.model_copy(update={"release": 0}) for order in day.orders)
    return day.model_copy(update={"orders": orders})


def measure(title: str, days: list[Day]) -> None:
    milliseconds, choices, options, unfinished = [], [], [], []
    for seed, day in enumerate(days):
        simulation = Simulation(FACTORY, day, draw_variation(FACTORY, day, seed))
        start = time.perf_counter()
        simulation.play()
        milliseconds.append((time.perf_counter() - start) * 1000)
        listed = [event.options for event in simulation.log() if event.options is not None]
        choices.append(len(listed))
        options.append(statistics.mean(listed))
        unfinished.append(list(simulation.finished().values()).count(None))
    print(
        f"\n{title}\n"
        f"  {statistics.median(milliseconds):.2f} ms a day (median), "
        f"{max(milliseconds):.2f} ms (slowest), {sum(ms > 5 for ms in milliseconds)} days "
        f"over 5 ms\n"
        f"  on average {statistics.mean(choices):.0f} choices among "
        f"{statistics.mean(options):.0f} trios, {statistics.mean(unfinished):.0f} orders unfinished"
    )


print(
    f"{DAYS} different days of {FACTORY.orders_per_day} orders, each played once with the "
    f"closest deadline first,\non {platform.system()} {platform.machine()}"
)
normal = [large_day(random.Random(seed), FACTORY) for seed in range(DAYS)]
measure("Normal days, orders arriving over 14 hours (the goal is under 5 ms):", normal)
measure("Extreme days, every order there at opening:", [all_at_opening(day) for day in normal])
