"""How long a 200-order day of the large factory takes. Run it with `make bench`, with nothing
else running: another busy program makes the times longer."""

import platform
import random
import statistics
import time
from pathlib import Path

from random_days import large_day

from bikefactory.factory import load_factory
from bikefactory.simulator import Simulation, draw_variation

DAYS = 200
ROOT = Path(__file__).parents[1]

factory = load_factory(ROOT / "data/factory.json")
play_ms, all_ms, choices, options, unfinished = [], [], [], [], []
for seed in range(DAYS):
    day = large_day(random.Random(seed), factory)
    before = time.perf_counter()
    simulation = Simulation(factory, day, draw_variation(factory, day, seed))
    ready = time.perf_counter()
    simulation.play()
    after = time.perf_counter()
    play_ms.append((after - ready) * 1000)
    all_ms.append((after - before) * 1000)
    listed = [event.options for event in simulation.log() if event.options is not None]
    choices.append(len(listed))
    options.append(statistics.mean(listed))
    unfinished.append(list(simulation.finished().values()).count(None))

print(
    f"{DAYS} days of {factory.orders_per_day} orders, one run each, closest deadline first, "
    f"on {platform.system()} {platform.machine()}\n"
    f"Playing a day: {statistics.median(play_ms):.2f} ms (median), "
    f"{max(play_ms):.2f} ms (slowest); the goal is under 5 ms\n"
    f"With drawing the variation and handing the day to Rust: "
    f"{statistics.median(all_ms):.2f} ms (median)\n"
    f"An average day: {statistics.mean(choices):.0f} choices among "
    f"{statistics.mean(options):.0f} trios, {statistics.mean(unfinished):.0f} orders unfinished"
)
