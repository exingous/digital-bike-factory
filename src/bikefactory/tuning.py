"""Find good settings for the expert rule. Tuning weeks only."""

import math
import random
import statistics
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from functools import partial

from bikefactory.comparison import play_week
from bikefactory.factory import Factory
from bikefactory.rules import ExpertSettings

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


def tune(
    factory: Factory,
    seed: int,
    rounds: int = ROUNDS,
    weeks: int = WEEKS_A_ROUND,
    say: Callable[[str], None] = print,
) -> ExpertSettings:
    """Each round draws settings around the best ones so far, lets them all play the same weeks,
    and moves to the average of those that did best. The draws get closer and closer.
    """
    luck = random.Random(f"expert rule {seed}")
    # On a logarithmic scale: twice as much is as far as half as much, and nothing gets below 0.
    middle = {name: math.log(value) for name, (value, _) in _START.items()}
    spread = {name: width for name, (_, width) in _START.items()}
    with ProcessPoolExecutor() as processes:
        for number in range(rounds):
            candidates = [
                {name: luck.gauss(middle[name], spread[name]) for name in middle}
                for _ in range(CANDIDATES)
            ]
            rules = [_settings(candidate) for candidate in candidates]
            first = number * weeks + 1
            play = partial(play_week, factory, rules, "tuning")
            by_week = list(processes.map(play, range(first, first + weeks)))
            scores = [
                statistics.fmean(result.score for result in results)
                for results in zip(*by_week, strict=True)
            ]
            ranking = sorted(range(CANDIDATES), key=lambda place: -scores[place])
            best = [candidates[place] for place in ranking[:KEPT]]
            for name in middle:
                values = [candidate[name] for candidate in best]
                middle[name] = statistics.fmean(values)
                # Half of the old spread stays: a few lucky ones must not end the search early.
                spread[name] = (spread[name] + statistics.stdev(values)) / 2
            say(
                f"round {number + 1} of {rounds}: the best {KEPT} of {CANDIDATES} score "
                f"{statistics.fmean(scores[place] for place in ranking[:KEPT]):.1f}"
            )
    return _settings(middle)


def _settings(logarithms: dict[str, float]) -> ExpertSettings:
    """Three digits are enough, and can be read."""
    values = {name: float(f"{math.exp(value):.3g}") for name, value in logarithms.items()}
    return ExpertSettings.model_validate(values)
