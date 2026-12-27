"""The table of the README under "Orders in batches, due in weeks": 300 runs that nobody learned
from, was tuned on or was picked by. The best generations are chosen before this is played.

    uv run python research_notes/weeks-in-rust/measure.py CORES
"""

import statistics
import sys
from pathlib import Path

from bikefactory.aim import aim
from bikefactory.comparison import difference
from bikefactory.factory import load_factory
from bikefactory.learning import play_unseen_weeks
from bikefactory.rules import Network, load_expert, load_genetic, load_network
from bikefactory.simulator import average

factory = load_factory(Path("data/factory.json"))
network = load_network().rule
assert isinstance(network, Network)
played = play_unseen_weeks(factory, network, [load_expert(), load_genetic()], int(sys.argv[1]))
profits = {name: [aim(run) for run in runs] for name, runs in played.items()}
for name, runs in played.items():
    mean, worst = statistics.fmean(profits[name]), min(profits[name])
    late, colours = 100 * (1 - average(runs).on_time), average(runs).colour_changes
    print(f"{name}: {mean:,.0f} a week, worst {worst:,.0f}, late {late:.2f}%, colour {colours:.0f}")
    print("  the five worst runs:", *(f"{profit:,.0f}" for profit in sorted(profits[name])[:5]))
mine = profits.pop("network")
for name, theirs in profits.items():
    won = sum(a > b for a, b in zip(mine, theirs, strict=True)) / len(mine)
    print(f"network against {name}: {difference(mine, theirs, decimals=0)}, won {won:.0%}")
