"""Find good settings for the expert rule. Tuning weeks only."""

import json
import math
import random
import statistics
from collections.abc import Callable, Mapping
from pathlib import Path

from bikefactory.aim import aim, in_words
from bikefactory.factory import Factory
from bikefactory.rules import ExpertSettings, factory_fingerprint
from bikefactory.runs import Runs
from bikefactory.simulator import HALF_OF_THE_CORES, average, play_many

ROUNDS = 20
ROUNDS_FOR_BUYING = 6  # for only two settings
RUNS_A_ROUND = 12  # of three weeks each, and new ones each round
CANDIDATES = 32
KEPT = 8
# Each yes or no is tried on so many times the runs of a round: 96, which the search doesn't use.
ROUNDS_FOR_A_SWITCH = 8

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
_NOT_TUNED = {"help_must_win_hours": 1.0, "waits_times_the_colour_change": 2.0}


def tune(
    factory: Factory,
    seed: int,
    rounds: int = ROUNDS,
    runs: int = RUNS_A_ROUND,
    cores: int = HALF_OF_THE_CORES,
    say: Callable[[str], None] = print,
    only_buying: ExpertSettings | None = None,
    checkpoint: Path | None = None,
) -> ExpertSettings:
    """Each round draws settings around the best ones so far, lets them all play the same runs,
    and moves to the average of those that did best. The draws get closer and closer.

    The best is the highest profit (D-046). `only_buying`: the settings to keep, all but the two
    about buying material. `checkpoint`: a file that keeps each round as it ends, so that a tuning
    that was stopped goes on from there.

    The yes or no settings, `_switches`, are not drawn: each is tried both ways on runs of its own,
    after a quarter of the rounds and again at the end.
    """
    luck = random.Random(f"expert rule {seed}")
    # On a logarithmic scale: twice as much is as far as half as much, and nothing gets below 0.
    start = {
        **_START,
        **(_START_FOR_CONVERSIONS if factory.machines_can_be_converted else {}),
        **(_START_FOR_BUYING if factory.stock else {}),
    }
    others: dict[str, float | None] = _where_it_starts()
    if factory.stock:
        others["leaves_room_for_each_material"] = True
    if only_buying:
        start, others = _START_FOR_BUYING, dict(only_buying)
    switches = {} if only_buying else _switches(factory)
    first = rounds * runs + 1  # after those of the search
    for_the_switches = range(first, first + ROUNDS_FOR_A_SWITCH * runs)
    middle = {name: math.log(value) for name, (value, _) in start.items()}
    spread = {name: width for name, (_, width) in start.items()}
    about = {"factory": factory_fingerprint(factory), "seed": seed, "rounds": rounds, "runs": runs}
    done = 0
    if checkpoint and checkpoint.exists():
        kept = json.loads(checkpoint.read_text(encoding="utf-8"))
        if kept["about"] == about:
            done, middle, spread = kept["done"], kept["middle"], kept["spread"]
            switches = kept["switches"]
            version, state, gauss = kept["luck"]
            luck.setstate((version, tuple(state), gauss))
            say(f"{checkpoint} already has {done} rounds.")
    for number in range(done, rounds):
        candidates = [
            {name: luck.gauss(middle[name], spread[name]) for name in middle}
            for _ in range(CANDIDATES)
        ]
        rules = [_settings(candidate, others | switches) for candidate in candidates]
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
        line = f"round {number + 1} of {rounds}: the best {KEPT} of {CANDIDATES} earn {earned}"
        if number + 1 == rounds // 4 and switches:
            found = _settings(middle, others | switches)
            switches = _try_switches(factory, found, switches, for_the_switches, cores, say)
        if checkpoint:
            now = {"about": about, "done": number + 1, "middle": middle, "spread": spread}
            now |= {"switches": switches, "luck": luck.getstate()}
            checkpoint.parent.mkdir(parents=True, exist_ok=True)
            checkpoint.write_text(json.dumps(now), encoding="utf-8")
        say(f"{line} a week")
    if switches and rounds:
        found = _settings(middle, others | switches)
        switches = _try_switches(factory, found, switches, for_the_switches, cores, say)
    return _settings(middle, others | switches)


def _switches(factory: Factory) -> dict[str, bool]:
    """The yes or no settings that change something here, as the search begins with them."""
    switches = {}
    if factory.bikes_may_wait_beside:
        switches["bikes_may_wait_beside"] = True
    if factory.machines_can_be_converted:
        switches["lends_only_if_two_stay"] = True
        switches["takes_lent_machines_back"] = True
    return switches


def _try_switches(
    factory: Factory,
    settings: ExpertSettings,
    switches: Mapping[str, bool],
    numbers: range,
    cores: int,
    say: Callable[[str], None],
) -> dict[str, bool]:
    """One yes or no after the other: the other answer counts if it earns more."""
    met = Runs(factory, "tuning").started(numbers)
    chosen = dict(switches)
    for name, answer in switches.items():
        other = settings.model_copy(update={name: not answer})
        now, then = (aim(average(played)) for played in play_many(met, [settings, other], cores))
        if then > now:
            settings, chosen[name] = other, not answer
        more = in_words(abs(then - now), factory)
        say(f"{name}: {'yes' if chosen[name] else 'no'}, which earns {more} a week more")
    return chosen


def _where_it_starts() -> dict[str, float | None]:
    """For the settings that change nothing in this factory: they stay there."""
    start = _START_FOR_CONVERSIONS | _START_FOR_BUYING
    return {**_NOT_TUNED, **{name: value for name, (value, _) in start.items()}}


def _settings(logarithms: dict[str, float], others: Mapping[str, float | None]) -> ExpertSettings:
    """Three digits are enough, and can be read."""
    values = {name: float(f"{math.exp(value):.3g}") for name, value in logarithms.items()}
    return ExpertSettings.model_validate(dict(others) | values)
