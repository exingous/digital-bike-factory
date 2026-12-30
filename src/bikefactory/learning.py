"""A training of the neural network: what is kept of it, and how it begins and goes on.

It learns from nothing, only by running the factory (D-018). How it does that is in
rust/src/learning.rs, and what its file must say in rust/src/training_file.rs, for the terminal and
for a web page.

A run is three weeks of orders. Three kinds of runs, never the same ones: it learns on training
runs, picks the best generation on the tuning runs that also judge the genetic algorithm, and is
compared on tuning runs 2601 to 2900. The test runs are out of reach in here.
"""

import json
from collections.abc import Iterable, Iterator, Mapping, Sequence
from pathlib import Path
from typing import Any

import bikefactory_core
from pydantic import model_validator

from bikefactory.aim import aim, refuse_what_played_for_points
from bikefactory.factory import DataError, Factory, _load, _Record
from bikefactory.generations import check_seed, play_generations, refusals_are_explained
from bikefactory.genetic import JUDGING_WEEKS
from bikefactory.rules import Method, Network, _fingerprint
from bikefactory.runs import Runs
from bikefactory.simulator import HALF_OF_THE_CORES, Summary, play_many
from bikefactory.training_file import refuse_another

GENERATIONS = bikefactory_core.GENERATIONS

# The networks that `course` keeps, by generation: more at the start, where most is learned.
MOMENTS = (0, 1, 2, 5, 10, 15, 20, 30, 50, 100)

NOTHING = "nothing"  # where a training starts: random numbers
UNSEEN_WEEKS = range(*bikefactory_core.UNSEEN_RUNS)  # nobody learned from them or was picked on


class Generation(_Record):
    """The network after a generation, and how it plays the judging weeks."""

    profit: float
    score: float  # points
    on_time: float  # share of the bikes
    hours_in_factory: float
    colour_changes: float
    seconds: float  # that the generation took
    numbers: tuple[float, ...]  # empty where `course` left them out


class Position(_Record):
    """Where the network stands, and how it has been moving: see rust/src/learning.rs."""

    numbers: tuple[float, ...]
    direction: tuple[float, ...]  # average over the last 10 generations or so
    square: tuple[float, ...]  # average of its square, over the last 100 or so


class Training(_Record):
    """All that is needed to go on with it, to watch it, and to show it again later."""

    about: Mapping[str, str | int | float]  # what decides how it goes: all the rest follows
    now: Position
    generations: tuple[Generation, ...] = ()  # the first has learned nothing yet

    @model_validator(mode="before")
    @classmethod
    def _not_for_points(cls, data: Any) -> Any:
        refuse_what_played_for_points(data)
        return data

    @property
    def learned(self) -> int:
        """How many generations are over. The network from before the first one doesn't count."""
        return len(self.generations) - 1

    @property
    def seconds(self) -> list[float]:
        """That each of these took."""
        return [generation.seconds for generation in self.generations[1:]]

    @property
    def best(self) -> int:
        worth = [aim(generation) for generation in self.generations]
        best = bikefactory_core.best_generation(worth)
        assert best is not None  # it was judged before it learned anything
        return best

    @property
    def best_network(self) -> Network:
        return Network(self.generations[self.best].numbers)

    @property
    def note(self) -> dict[str, str | int | float]:
        """How its best network was made, for whoever reads the file of that network."""
        about = self.about
        return {
            "seed": about["seed"],
            "generation": self.best,
            "started_from": about["started_from"],
        }


def begin(factory: Factory, seed: int, start: Network | None = None) -> Training:
    """A new training, from random numbers, or from a network that learned something before. Rust
    refuses one whose facts don't fit this factory (rust/src/who_can.rs)."""
    check_seed(seed)
    goes_on_with = None
    if start:
        fingerprint = _fingerprint(json.dumps(tuple(start.numbers)))
        goes_on_with = f"network {fingerprint}", start.numbers
    with refusals_are_explained():
        file = factory.model_dump(mode="json")
        new = bikefactory_core.begin_network(file, seed, goes_on_with)
    return Training.model_validate(new)


def learn(
    factory: Factory,
    so_far: Training,
    generations: int = GENERATIONS,
    judging_weeks: Iterable[int] = JUDGING_WEEKS,
    cores: int = HALF_OF_THE_CORES,
) -> Iterator[Training]:
    """Goes on until there are this many generations, and gives the whole training after each one:
    it can be saved and stopped at any of them."""
    about, start, learned = so_far.about, so_far.now.model_dump(), len(so_far.generations)
    played = play_generations(factory, about, start, learned, judging_weeks, cores)
    missing = range(learned, generations + 1)
    for _, (now, judged, seconds) in zip(missing, played, strict=False):
        new = Generation(**judged, seconds=seconds)
        so_far = Training(about=about, now=Position(**now), generations=(*so_far.generations, new))
        yield so_far


def play_unseen_weeks(
    factory: Factory,
    network: Network,
    others: Sequence[Method],
    cores: int = HALF_OF_THE_CORES,
) -> dict[str, list[Summary]]:
    """How the network and the others play the same weeks, that nobody has used before."""
    weeks = Runs(factory, "tuning").started(UNSEEN_WEEKS)
    played = play_many(weeks, [network, *(other.rule for other in others)], cores)
    return dict(zip(["network", *(other.name for other in others)], played, strict=True))


def course(training: Training) -> Training:
    """Small enough for the repository: how every generation played, but only a few of the networks,
    with the best one. It can be watched, but it can't go on."""
    kept = {*MOMENTS, training.best}
    generations = tuple(
        generation if number in kept else generation.model_copy(update={"numbers": ()})
        for number, generation in enumerate(training.generations)
    )
    nowhere = Position(numbers=(), direction=(), square=())
    return Training(about=training.about, now=nowhere, generations=generations)


def load_training(path: Path, asked: Training) -> Training:
    """What `save_training` wrote, to go on with it. An error if it is not the one asked for."""
    saved = _load(path, Training, DataError)
    check_it_goes_on(path, saved, asked)
    return saved


def check_it_goes_on(path: Path, saved: Training, asked: Training) -> None:
    """An error if what the file holds is not the training asked for, or can't go on."""
    if not saved.now.numbers:
        raise DataError(
            f"{path} only keeps the course of a training, to watch it with `bikefactory studio`. "
            "It can't go on: give another file with --training FILE"
        )
    was, wanted = dict(saved.about), dict(asked.about)
    started_from = was.get("started_from", NOTHING)
    # Nobody has to say again where it started. And a training can save its best network over its
    # start, where the same command then finds it: so any of its own generations will do.
    its_own = any(asked.now.numbers == generation.numbers for generation in saved.generations)
    if wanted["started_from"] == NOTHING or (started_from != NOTHING and its_own):
        wanted["started_from"] = started_from
    refuse_another(path, was, wanted)
