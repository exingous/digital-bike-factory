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
ROUNDS_FOR_BUYING = 6  # for only two settings
RUNS_A_ROUND = 12  # of three weeks each, and new ones each round
CANDIDATES = 32
KEPT = 8

# Where the search starts, and how widely: 1 is about 3 times more or less.
_START = {
    "work_takes_times": (1.5, 0.3),
    "long_job_costs": (1.0, 1.0),
    "hour_to_spare_costs": (0.02, 1.0),  # orders are due after 80 to 240 opening hours
    "must_go_now_wins": (1.0, 1.0),
    "too_late_costs": (1.0, 1.0),
    "paint_change_minute_costs": (0.1, 1.0),
    "speed_wins": (1.0, 1.0),
    "next_area_full_costs": (1.0, 1.0),
    "blocked_machine_wins": (0.3, 1.0),
}
# The same for whether to convert a machine. In a factory without that choice it changes nothing, so
# it stays as it is.
_START_FOR_CONVERSIONS = {"conversion_must_ease": (1.0, 1.0)}
# And for how much material to buy, in a factory with stock.
_START_FOR_BUYING = {"days_to_spare": (3.0, 0.5), "express_days_to_spare": (1.0, 0.5)}
# The second one changes nothing where nobody may wait. It was chosen by playing both factories with
# few orders and with many (DBF-1514).
_NOT_TUNED = {
    "help_must_win_hours": 1.0,
    "waits_times_the_colour_change": 2.0,
    # Good in the small factory, bad in the mega factory (D-075). It was chosen for the small one.
    "bikes_may_wait_beside": True,
}


def tune(
    factory: Factory,
    seed: int,
    rounds: int = ROUNDS,
    runs: int = RUNS_A_ROUND,
    cores: int = HALF_OF_THE_CORES,
    say: Callable[[str], None] = print,
    only_buying: ExpertSettings | None = None,
) -> ExpertSettings:
    """Each round draws settings around the best ones so far, lets them all play the same runs,
    and moves to the average of those that did best. The draws get closer and closer.

    The best is the highest profit (D-046). `only_buying`: the settings to keep, all but the two
    about buying material.
    """
    luck = random.Random(f"expert rule {seed}")
    # On a logarithmic scale: twice as much is as far as half as much, and nothing gets below 0.
    start = {
        **_START,
        **(_START_FOR_CONVERSIONS if factory.machines_can_be_converted else {}),
        **(_START_FOR_BUYING if factory.stock else {}),
    }
    others = _where_it_starts()
    if only_buying:
        start, others = _START_FOR_BUYING, dict(only_buying)
    middle = {name: math.log(value) for name, (value, _) in start.items()}
    spread = {name: width for name, (_, width) in start.items()}
    for number in range(rounds):
        candidates = [
            {name: luck.gauss(middle[name], spread[name]) for name in middle}
            for _ in range(CANDIDATES)
        ]
        rules = [_settings(candidate, others) for candidate in candidates]
        first = number * runs + 1
        met = Runs(factory, "tuning").started(range(first, first + runs))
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
    return _settings(middle, others)


def _where_it_starts() -> dict[str, float | None]:
    """For the settings that change nothing in this factory: they stay there."""
    start = _START_FOR_CONVERSIONS | _START_FOR_BUYING
    return {**_NOT_TUNED, **{name: value for name, (value, _) in start.items()}}


def _settings(logarithms: dict[str, float], others: dict[str, float | None]) -> ExpertSettings:
    """Three digits are enough, and can be read."""
    values = {name: float(f"{math.exp(value):.3g}") for name, value in logarithms.items()}
    return ExpertSettings.model_validate(others | values)
