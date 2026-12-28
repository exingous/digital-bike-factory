"""The genetic algorithm: it finds how much each fact counts (D-029) by letting many candidates
compete, keeping the best, and mixing them with small random changes, again and again. In 150
generations it plays 54,000 weeks of orders, as many as the neural network (D-037).

A run is three weeks of orders. Three kinds of runs, never the same ones: it learns on training
runs, picks the best generation on tuning runs 641 to 674, and is compared on tuning runs from 1001
on. The expert rule was tuned on 1 to 240. The test runs are out of reach in here.
"""

import random
import statistics
import time
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import model_validator

from bikefactory.aim import aim, refuse_what_played_for_points
from bikefactory.comparison import FIRST_WEEK, Difference, difference
from bikefactory.factory import DataError, Factory, _load, _Record
from bikefactory.rules import (
    ALL_FACTS,
    Rule,
    Weights,
    _with_fingerprints,
    facts_in,
)
from bikefactory.runs import Runs, runs_fingerprint, runs_for, training
from bikefactory.simulator import HALF_OF_THE_CORES, Simulation, average, play_many
from bikefactory.training_file import refuse_another

GENERATIONS = 150
CANDIDATES = 60
PARENTS = 12  # the best ones, whose weights go on
SURVIVORS = 4  # the very best, which also stay as they are
WEEKS = 6  # of orders that each candidate gets, new ones for each generation
# How much a weight changes at random: large steps to explore, then small ones to settle.
FIRST_CHANGE, LAST_CHANGE = 0.3, 0.07

# Tuning runs. `bikefactory tune` fits the expert rule to 1 to 240.
JUDGING_WEEKS = range(641, 675)
UNSEEN_WEEKS = range(FIRST_WEEK["tuning"], FIRST_WEEK["tuning"] + 200)  # met by neither

Candidate = tuple[float, ...]  # one weight per fact, in the order of `facts_in`


class Leader(_Record):
    """The best candidate of a generation."""

    profit: float  # on the judging weeks, the same for all generations
    seconds: float  # that the generation took
    weights: Candidate


class Evolution(_Record):
    """A training: all that is needed to go on with it, and what it has found so far."""

    about: Mapping[str, str | int | float]  # what decides how it goes: all the rest follows
    luck: tuple[int, tuple[int, ...], float | None]  # which random numbers come next
    candidates: tuple[Candidate, ...]  # who plays the next generation
    generations: tuple[Leader, ...] = ()

    @model_validator(mode="before")
    @classmethod
    def _not_for_points(cls, data: Any) -> Any:
        refuse_what_played_for_points(data)
        return data

    @property
    def learned(self) -> int:
        """How many generations are over."""
        return len(self.generations)

    @property
    def profits(self) -> list[float]:
        return [leader.profit for leader in self.generations]

    @property
    def seconds(self) -> list[float]:
        """That each generation took."""
        return [leader.seconds for leader in self.generations]

    @property
    def best(self) -> int:
        """The generation whose leader is kept, counted from 1."""
        return self.profits.index(max(self.profits)) + 1

    @property
    def best_weights(self) -> Weights:
        return _weights(self.generations[self.best - 1].weights)

    @property
    def note(self) -> dict[str, str | int]:
        """How its best weights were made, for whoever reads their file."""
        return {"seed": int(self.about["seed"]), "generation": self.best}


def begin_evolution(
    factory: Factory, seed: int, generations: int = GENERATIONS, weeks: int = WEEKS
) -> Evolution:
    """A new training, with random candidates. How many generations it gets is fixed here, because
    the changes get smaller towards the last one."""
    luck = random.Random(f"genetic algorithm {seed}")
    # Like a new network, they begin without converting a machine or paying to have one back sooner,
    # they fill up a large one, and nobody waits on purpose: see `first_sizes` in
    # rust/src/network.rs. Nor does the season change anything at first.
    lets_be = {"conversion", "sooner for money", "goes in too", "job later", "repair later"}
    lets_be |= {"season"}
    sizes = [0.0 if group in lets_be else 1.0 for group in facts_in(factory).values()]
    candidates = tuple(
        tuple(round(luck.gauss(0, size), 3) for size in sizes) for _ in range(CANDIDATES)
    )
    about: dict[str, str | int | float] = {
        "seed": seed,
        "generations": generations,
        "candidates": CANDIDATES,
        "weeks_a_candidate": weeks,
        "parents": PARENTS,
        "survivors": SURVIVORS,
        "first_change": FIRST_CHANGE,
        "last_change": LAST_CHANGE,
        "runs_fingerprint": runs_fingerprint(factory),
    }
    return Evolution(
        about=_with_fingerprints(about, factory), luck=luck.getstate(), candidates=candidates
    )


def evolve(
    factory: Factory,
    so_far: Evolution,
    judging_weeks: Iterable[int] = JUDGING_WEEKS,
    cores: int = HALF_OF_THE_CORES,
) -> Iterator[Evolution]:
    """Goes on until the last generation, and gives the whole training after each one: it can be
    saved and stopped at any of them.

    In each generation all the candidates play the same weeks, so that nobody wins by luck, and
    the next generation gets new ones, so that nobody learns a week by heart."""
    generations, weeks = int(so_far.about["generations"]), int(so_far.about["weeks_a_candidate"])
    luck = random.Random()
    luck.setstate(so_far.luck)
    with training(factory) as runs:  # from here on, no test week can be made
        judging = Runs(factory, "tuning").started(judging_weeks)
        for number in range(so_far.learned, generations):
            began = time.perf_counter()
            candidates = so_far.candidates
            met = runs.started(luck.randrange(10**9) for _ in range(runs_for(weeks)))
            won = _average_profits(met, [_weights(each) for each in candidates], cores)
            ranking = sorted(range(CANDIDATES), key=lambda place: -won[place])
            parents = [candidates[place] for place in ranking[:PARENTS]]

            # Playing 6 weeks well can be luck. The best one of each generation plays 34 other runs,
            # always the same, and these profits can be compared from generation to generation.
            [profit] = _average_profits(judging, [_weights(parents[0])], cores)
            change = FIRST_CHANGE * (LAST_CHANGE / FIRST_CHANGE) ** (number / generations)
            children = [
                _changed(_mixed(luck.choice(parents), luck.choice(parents), luck), change, luck)
                for _ in range(CANDIDATES - SURVIVORS)
            ]
            seconds = round(time.perf_counter() - began, 1)
            leader = Leader(profit=profit, seconds=seconds, weights=parents[0])
            so_far = Evolution(
                about=so_far.about,
                luck=luck.getstate(),
                candidates=(*parents[:SURVIVORS], *children),
                generations=(*so_far.generations, leader),
            )
            yield so_far


def load_evolution(path: Path, asked: Evolution) -> Evolution:
    """What `save_training` wrote, to go on with it. An error if it is not the one asked for."""
    saved = _load(path, Evolution, DataError)
    refuse_another(path, saved.about, asked.about)
    return saved


def _mixed(one: Candidate, other: Candidate, luck: random.Random) -> list[float]:
    """Each weight comes from one of the two parents."""
    return [luck.choice(pair) for pair in zip(one, other, strict=True)]


def _changed(weights: Sequence[float], typical_change: float, luck: random.Random) -> Candidate:
    """Three decimals are enough, and can be read. They are also what plays, so the file holds
    exactly what was judged."""
    return tuple(round(weight + luck.gauss(0, typical_change), 3) for weight in weights)


def _weights(candidate: Candidate) -> Weights:
    # Not strict: one that learned where no machine can be converted has no weights for that.
    return Weights(dict(zip(ALL_FACTS, candidate, strict=False)))


def _average_profits(runs: Sequence[Simulation], rules: Sequence[Rule], cores: int) -> list[float]:
    return [aim(average(played)) for played in play_many(runs, rules, cores)]


def _profits(
    factory: Factory, weeks: Sequence[int], rules: Sequence[Rule], cores: int
) -> list[list[float]]:
    """Of each rule on each of these tuning weeks."""
    met = Runs(factory, "tuning").started(weeks)
    return [[aim(week) for week in played] for played in play_many(met, rules, cores)]


@dataclass(frozen=True)
class Duel:
    profit: float
    other_profit: float
    difference: Difference


def duel(
    factory: Factory,
    rule: Rule,
    other: Rule,
    weeks: Sequence[int],
    cores: int = HALF_OF_THE_CORES,
) -> Duel:
    mine, theirs = _profits(factory, weeks, [rule, other], cores)
    return Duel(
        statistics.fmean(mine), statistics.fmean(theirs), difference(mine, theirs, decimals=0)
    )


def lost_without(
    factory: Factory, weights: Weights, weeks: Sequence[int], cores: int = HALF_OF_THE_CORES
) -> dict[str, Difference]:
    """What each group of facts is worth, and then each fact, by name.

    A weight alone says little: a large one can belong to a fact that is nearly always the same
    for all the options. So each fact is ignored in turn (its weight is set to 0), and what counts
    is how much profit that costs on the same weeks.
    """
    known = {name: group for name, group in ALL_FACTS.items() if name in weights.root}
    ignored = {group: [name for name in known if known[name] == group] for group in known.values()}
    ignored |= {name: [name] for name in known}
    without = [
        Weights(dict(weights.root) | dict.fromkeys(names, 0.0)) for names in ignored.values()
    ]
    with_all, *others = _profits(factory, weeks, [weights, *without], cores)
    return {
        what: difference(with_all, profits, decimals=0)
        for what, profits in zip(ignored, others, strict=True)
    }
