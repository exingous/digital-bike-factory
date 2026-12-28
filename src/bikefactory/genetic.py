"""A training of the genetic algorithm: what is kept of it, how it begins and goes on, and what it
has found.

It lets many candidates compete and mixes the best ones. How it does that is in rust/src/genetic.rs,
for the terminal and for a web page. In 150 generations it plays 54,000 weeks of orders, as many as
the neural network (D-037).

A run is three weeks of orders. Three kinds of runs, never the same ones: it learns on training
runs, picks the best generation on tuning runs 641 to 674, and is compared on tuning runs from 1001
on. The expert rule was tuned on 1 to 240. The test runs are out of reach in here.
"""

import statistics
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import bikefactory_core
from pydantic import model_validator

from bikefactory.aim import aim, refuse_what_played_for_points
from bikefactory.comparison import FIRST_WEEK, Difference, difference
from bikefactory.factory import DataError, Factory, _load, _Record
from bikefactory.generations import check_seed, play_generations
from bikefactory.rules import ALL_FACTS, Rule, Weights, _with_fingerprints
from bikefactory.runs import Runs, luck_for_rust, runs_fingerprint
from bikefactory.simulator import HALF_OF_THE_CORES, factory_for_rust, play_many
from bikefactory.training_file import refuse_another

GENERATIONS = bikefactory_core.GENERATIONS
WEEKS = bikefactory_core.WEEKS_A_CANDIDATE  # of orders, new ones for each generation

# Tuning runs, 641 to 674. `bikefactory tune` fits the expert rule to 1 to 240.
JUDGING_WEEKS = range(*bikefactory_core.JUDGING_RUNS)
UNSEEN_WEEKS = range(FIRST_WEEK["tuning"], FIRST_WEEK["tuning"] + 200)  # met by neither

Candidate = tuple[float, ...]  # one weight per fact, in the order of `ALL_FACTS`


class Leader(_Record):
    """The best candidate of a generation."""

    profit: float  # on the judging weeks, the same for all generations
    seconds: float  # that the generation took
    weights: Candidate


class Population(_Record):
    candidates: tuple[Candidate, ...]  # who plays the next generation


class Evolution(_Record):
    """A training: all that is needed to go on with it, and what it has found so far."""

    about: Mapping[str, str | int | float]  # what decides how it goes: all the rest follows
    now: Population
    generations: tuple[Leader, ...] = ()

    @model_validator(mode="before")
    @classmethod
    def _from_todays_program(cls, data: Any) -> Any:
        refuse_what_played_for_points(data)
        if isinstance(data, dict) and "luck" in data:
            raise ValueError(
                "this training is from an earlier version of the program, which drew its random "
                "numbers in another way, so it can't go on as if it had not been stopped. Move "
                "its file away and train again, or give the new training another file"
            )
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
    check_seed(seed)
    numbers = factory_for_rust(factory), luck_for_rust(factory)
    new = bikefactory_core.begin_genetic(*numbers, seed, generations, weeks)
    about = {**new["about"], "runs_fingerprint": runs_fingerprint(factory)}
    return Evolution(about=_with_fingerprints(about, factory), now=Population(**new["now"]))


def evolve(
    factory: Factory,
    so_far: Evolution,
    judging_weeks: Iterable[int] = JUDGING_WEEKS,
    cores: int = HALF_OF_THE_CORES,
) -> Iterator[Evolution]:
    """Goes on until the last generation, and gives the whole training after each one: it can be
    saved and stopped at any of them."""
    about, start, learned = so_far.about, so_far.now.model_dump(), so_far.learned
    played = play_generations(factory, about, start, learned, judging_weeks, cores)
    missing = range(learned, int(about["generations"]))
    for _, (now, judged, seconds) in zip(missing, played, strict=False):
        leader = Leader(profit=judged["profit"], seconds=seconds, weights=judged["numbers"])
        so_far = Evolution(
            about=about, now=Population(**now), generations=(*so_far.generations, leader)
        )
        yield so_far


def load_evolution(path: Path, asked: Evolution) -> Evolution:
    """What `save_training` wrote, to go on with it. An error if it is not the one asked for."""
    saved = _load(path, Evolution, DataError)
    refuse_another(path, saved.about, asked.about)
    return saved


def _weights(candidate: Candidate) -> Weights:
    # Not strict: one that learned where no machine can be converted has no weights for that.
    return Weights(dict(zip(ALL_FACTS, candidate, strict=False)))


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
