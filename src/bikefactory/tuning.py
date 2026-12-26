"""Find good settings for the expert rule. Tuning weeks only."""

import math
import random
import statistics
from collections.abc import Callable

from bikefactory.aim import aim, in_words
from bikefactory.factory import Factory
from bikefactory.rules import ExpertSettings
from bikefactory.runs import Runs
from bikefactory.simulator import HALF_OF_THE_CORES, average, play_many

ROUNDS = 20
WEEKS_A_ROUND = 32  # new ones each round
CANDIDATES = 32
KEPT = 8

# Where the search starts, and how widely: 1 is about 3 times more or less.
_START = {
    "work_takes_times": (1.5, 0.3),
    "long_job_costs": (1.0, 1.0),
    "hour_to_spare_costs": (1.0, 1.0),
    "must_go_now_wins": (1.0, 1.0),
    "too_late_costs": (1.0, 1.0),
    "paint_change_minute_costs": (0.1, 1.0),
    "speed_wins": (1.0, 1.0),
    "next_area_full_costs": (1.0, 1.0),
    "blocked_machine_wins": (0.3, 1.0),
}
# The same for whether an order is worth its work, found by hand in E15-S01, and for whether to
# convert a machine. In a factory without that choice they change nothing, so they stay as they are.
_START_FOR_ORDERS = {
    "new_work_takes_times": (0.914, 0.3),
    "busiest_step_delays_times": (0.877, 0.3),
    "other_work_delays_times": (0.32, 1.0),
    "busy_minute_costs": (0.346, 1.0),
    "hours_ahead_are_normal": (1.17, 1.0),
}
_START_FOR_CONVERSIONS = {"conversion_must_ease": (0.3, 0.5)}
_NOT_TUNED = {"help_must_win_hours": 1.0}


def tune(
    factory: Factory,
    seed: int,
    rounds: int = ROUNDS,
    weeks: int = WEEKS_A_ROUND,
    cores: int = HALF_OF_THE_CORES,
    say: Callable[[str], None] = print,
) -> ExpertSettings:
    """Each round draws settings around the best ones so far, lets them all play the same weeks,
    and moves to the average of those that did best. The draws get closer and closer.

    The best is the highest profit (D-046).
    """
    luck = random.Random(f"expert rule {seed}")
    # On a logarithmic scale: twice as much is as far as half as much, and nothing gets below 0.
    start = _START | (_START_FOR_ORDERS if factory.orders_can_be_refused else {})
    start |= _START_FOR_CONVERSIONS if factory.machines_can_be_converted else {}
    middle = {name: math.log(value) for name, (value, _) in start.items()}
    spread = {name: width for name, (_, width) in start.items()}
    for number in range(rounds):
        candidates = [
            {name: luck.gauss(middle[name], spread[name]) for name in middle}
            for _ in range(CANDIDATES)
        ]
        rules = [_settings(candidate) for candidate in candidates]
        first = number * weeks + 1
        met = Runs(factory, "tuning").started(range(first, first + weeks))
        profits = [aim(average(played)) for played in play_many(met, rules, cores)]
        ranking = sorted(range(CANDIDATES), key=lambda place: -profits[place])
        best = [candidates[place] for place in ranking[:KEPT]]
        for name in middle:
            values = [candidate[name] for candidate in best]
            middle[name] = statistics.fmean(values)
            # Half of the old spread stays: a few lucky ones must not end the search early.
            spread[name] = (spread[name] + statistics.stdev(values)) / 2
        earned = in_words(statistics.fmean(profits[place] for place in ranking[:KEPT]), factory)
        say(f"round {number + 1} of {rounds}: the best {KEPT} of {CANDIDATES} earn {earned} a week")
    return _settings(middle)


def _settings(logarithms: dict[str, float]) -> ExpertSettings:
    """Three digits are enough, and can be read."""
    values = {name: float(f"{math.exp(value):.3g}") for name, value in logarithms.items()}
    more = _START_FOR_ORDERS | _START_FOR_CONVERSIONS
    unchanged = _NOT_TUNED | {name: value for name, (value, _) in more.items()}
    return ExpertSettings.model_validate(unchanged | values)
