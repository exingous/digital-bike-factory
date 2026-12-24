"""The genetic algorithm: it finds how much each fact counts (D-029) by letting many candidates
compete, keeping the best, and mixing them with small random changes, again and again.

Three kinds of weeks, never the same ones: it learns on training weeks, picks the best generation
on tuning weeks 641 to 740, and is compared on tuning weeks from 1001 on. The expert rule was
tuned on 1 to 640. The test weeks are out of reach in here.
"""

import random
import statistics
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass

from bikefactory.comparison import FIRST_WEEK, Difference, difference
from bikefactory.factory import Factory
from bikefactory.rules import FACTS, Rule, Weights
from bikefactory.runs import Runs, training
from bikefactory.simulator import HALF_OF_THE_CORES, Simulation, average, play_many

GENERATIONS = 60
CANDIDATES = 60
PARENTS = 12  # the best ones, whose weights go on
SURVIVORS = 4  # the very best, which also stay as they are
WEEKS = 6  # that each candidate plays, new ones for each generation
# How much a weight changes at random: large steps to explore, then small ones to settle.
FIRST_CHANGE, LAST_CHANGE = 0.3, 0.07

# Tuning weeks. `bikefactory tune` fits the expert rule to 1 to 640.
JUDGING_WEEKS = range(641, 741)
UNSEEN_WEEKS = range(FIRST_WEEK["tuning"], FIRST_WEEK["tuning"] + 200)  # met by neither

Candidate = tuple[float, ...]  # one weight per fact, in the order of FACTS


@dataclass(frozen=True)
class Evolved:
    weights: Weights
    generation: int  # the one they come from, counted from 1
    scores: tuple[float, ...]  # of the best of each generation, all on the same tuning weeks


def evolve(
    factory: Factory,
    seed: int,
    generations: int = GENERATIONS,
    weeks: int = WEEKS,
    judging_weeks: Iterable[int] = JUDGING_WEEKS,
    cores: int = HALF_OF_THE_CORES,
    say: Callable[[str], None] = print,
) -> Evolved:
    """In each generation all the candidates play the same weeks, so that nobody wins by luck, and
    the next generation gets new ones, so that nobody learns a week by heart."""
    luck = random.Random(f"genetic algorithm {seed}")
    leaders: list[Weights] = []
    scores: list[float] = []
    candidates = [_changed([0.0] * len(FACTS), 1.0, luck) for _ in range(CANDIDATES)]
    with training(factory) as runs:  # from here on, no test week can be made
        judging = Runs(factory, "tuning").started(judging_weeks)
        for number in range(generations):
            met = runs.started(luck.randrange(10**9) for _ in range(weeks))
            won = _average_scores(met, [_weights(each) for each in candidates], cores)
            ranking = sorted(range(CANDIDATES), key=lambda place: -won[place])
            parents = [candidates[place] for place in ranking[:PARENTS]]

            # Playing 6 weeks well can be luck. The best one of each generation plays 100 others,
            # always the same, and these scores can be compared from generation to generation.
            leaders.append(_weights(parents[0]))
            scores += _average_scores(judging, leaders[-1:], cores)
            say(
                f"generation {number + 1} of {generations}: {scores[-1]:.1f} on "
                f"{len(judging)} tuning weeks, best so far {max(scores):.1f}"
            )
            change = FIRST_CHANGE * (LAST_CHANGE / FIRST_CHANGE) ** (number / generations)
            children = [
                _changed(_mixed(luck.choice(parents), luck.choice(parents), luck), change, luck)
                for _ in range(CANDIDATES - SURVIVORS)
            ]
            candidates = parents[:SURVIVORS] + children
    best = scores.index(max(scores))
    return Evolved(leaders[best], best + 1, tuple(scores))


def _mixed(one: Candidate, other: Candidate, luck: random.Random) -> list[float]:
    """Each weight comes from one of the two parents."""
    return [luck.choice(pair) for pair in zip(one, other, strict=True)]


def _changed(weights: Sequence[float], typical_change: float, luck: random.Random) -> Candidate:
    """Three decimals are enough, and can be read. They are also what plays, so the file holds
    exactly what was judged."""
    return tuple(round(weight + luck.gauss(0, typical_change), 3) for weight in weights)


def _weights(candidate: Candidate) -> Weights:
    return Weights(dict(zip(FACTS, candidate, strict=True)))


def _average_scores(runs: Sequence[Simulation], rules: Sequence[Rule], cores: int) -> list[float]:
    return [average(played).score for played in play_many(runs, rules, cores)]


def _scores(
    factory: Factory, weeks: Sequence[int], rules: Sequence[Rule], cores: int
) -> list[list[float]]:
    """Of each rule on each of these tuning weeks."""
    met = Runs(factory, "tuning").started(weeks)
    return [[week.score for week in played] for played in play_many(met, rules, cores)]


@dataclass(frozen=True)
class Duel:
    score: float
    other_score: float
    difference: Difference


def duel(
    factory: Factory,
    rule: Rule,
    other: Rule,
    weeks: Sequence[int],
    cores: int = HALF_OF_THE_CORES,
) -> Duel:
    mine, theirs = _scores(factory, weeks, [rule, other], cores)
    return Duel(statistics.fmean(mine), statistics.fmean(theirs), difference(mine, theirs))


def points_lost_without(
    factory: Factory, weights: Weights, weeks: Sequence[int], cores: int = HALF_OF_THE_CORES
) -> dict[str, Difference]:
    """What each group of facts is worth, and then each fact, by name.

    A weight alone says little: a large one can belong to a fact that is nearly always the same
    for all the options. So each fact is ignored in turn (its weight is set to 0), and what counts
    is how many points of score that costs on the same weeks.
    """
    ignored = {group: [name for name in FACTS if FACTS[name] == group] for group in FACTS.values()}
    ignored |= {name: [name] for name in FACTS}
    without = [
        Weights(dict(weights.root) | dict.fromkeys(names, 0.0)) for names in ignored.values()
    ]
    with_all, *others = _scores(factory, weeks, [weights, *without], cores)
    return {
        what: difference(with_all, scores) for what, scores in zip(ignored, others, strict=True)
    }
