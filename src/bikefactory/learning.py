"""The neural network learns from nothing, only by running the factory (D-018).

Nobody tells it which choice was good. In each generation it tries 60 small random changes of its
numbers. One copy of the network adds a change, another one subtracts it, and both play the same
runs. If the first did better, the change helps; if the second did, its opposite helps. Then the
network takes one small step towards everything that helped. This is known as evolution strategies.

A run is three weeks of orders. Three kinds of runs, never the same ones: it learns on training
runs, picks the best generation on the tuning runs that also judge the genetic algorithm, and is
compared on tuning runs 2601 to 2900. The test runs are out of reach in here.
"""

import json
import math
import random
import statistics
import time
from bisect import bisect, bisect_left
from collections.abc import Iterable, Iterator, Mapping, Sequence
from itertools import batched
from pathlib import Path
from typing import Any, NamedTuple

from pydantic import model_validator

from bikefactory.aim import aim, refuse_what_played_for_points
from bikefactory.factory import DataError, Factory, _load, _Record
from bikefactory.genetic import JUDGING_WEEKS
from bikefactory.rules import (
    Method,
    Network,
    _fingerprint,
    _with_fingerprints,
    can_buy,
    can_fill_up,
    can_pay_for_sooner,
    can_wait,
    has_more_choices,
    learned_from_few,
    new_network,
    sees_the_season,
)
from bikefactory.runs import Runs, runs_fingerprint, runs_for, training
from bikefactory.simulator import (
    HALF_OF_THE_CORES,
    Simulation,
    Summary,
    average,
    play_games,
    play_many,
)
from bikefactory.training_file import refuse_another

GENERATIONS = 150
PAIRS = 60  # of copies: one adds a change, the other subtracts it
WEEKS = 3  # of orders that both copies of a pair get, new ones for each pair
CHANGE = 0.05  # how large the change of a number typically is
STEP = 0.02  # how far a number moves in one generation, at most or nearly

# The networks that `course` keeps, by generation: more at the start, where most is learned.
MOMENTS = (0, 1, 2, 5, 10, 15, 20, 30, 50, 100)

NOTHING = "nothing"  # where a training starts: random numbers
UNSEEN_WEEKS = range(2601, 2901)  # tuning runs that nobody learned from or was picked on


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
    """Where the network stands, and how it has been moving. With this memory, known as Adam, luck
    that pushes back and forth cancels out, and a direction that keeps helping is followed."""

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
        return worth.index(max(worth))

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
    """A new training, from random numbers, or from a network that learned something before."""
    knows = here = ""
    if start and learned_from_few(start):
        knows, here = "learned when only a few conversions were offered", "all of them are"
    elif start and sees_the_season(start) != (factory.orders_vary is not None):
        knows, here = (
            ("learned with orders that go up and down", "every week brings as many")
            if sees_the_season(start)
            else ("never learned with orders that go up and down", "they do")
        )
    # Whoever sees the season has numbers for all that follows, even where it isn't there.
    elif start and sees_the_season(start):
        pass
    elif start and can_wait(start) != factory.people_may_wait:
        knows, here = (
            ("learned to let people wait on purpose", "nobody may")
            if can_wait(start)
            else ("never learned to let people wait on purpose", "it has to decide that")
        )
    # Whoever knows how to wait has numbers for all that follows, even where it isn't there.
    elif start and can_wait(start):
        pass
    elif start and can_fill_up(start) != factory.has_large_machines:
        knows, here = (
            ("learned with large machines", "there is none")
            if can_fill_up(start)
            else ("never learned with large machines", "there are some")
        )
    # Whoever knows large machines has numbers for all that follows, even where it isn't there.
    elif start and can_fill_up(start):
        pass
    elif start and has_more_choices(start) != factory.has_more_choices:
        knows, here = (
            ("learned to convert machines", "none can be converted")
            if has_more_choices(start)
            else ("never learned to convert machines", "it has to decide that")
        )
    elif start and can_buy(start) != bool(factory.stock):
        knows, here = (
            ("learned to buy material", "all of it is always there")
            if can_buy(start)
            else ("never learned to buy material", "it has to decide that")
        )
    # Whoever can buy has numbers for this too, even where nothing like that is for sale.
    elif start and not can_buy(start) and can_pay_for_sooner(start) != factory.has_sooner_for_money:
        knows, here = (
            ("learned to pay for a machine to work again sooner", "nothing like that is for sale")
            if can_pay_for_sooner(start)
            else (
                "never learned to pay for a machine to work again sooner",
                "it has to decide that",
            )
        )
    if knows:
        raise DataError(
            f"The network to start from {knows}, but in this factory {here}. The facts that it "
            "knows don't fit, so it can't go on learning here. Train a new one from nothing: "
            "without --start-from"
        )
    new = new_network(
        seed,
        factory.has_more_choices,
        factory.has_sooner_for_money,
        bool(factory.stock),
        factory.has_large_machines,
        factory.people_may_wait,
        factory.orders_vary is not None,
    )
    numbers = tuple((start or new).numbers)
    about: dict[str, str | int | float] = {
        "seed": seed,
        "started_from": f"network {_fingerprint(json.dumps(numbers))}" if start else NOTHING,
        "pairs": PAIRS,
        "weeks_a_pair": WEEKS,
        "size_of_a_change": CHANGE,
        "size_of_a_step": STEP,
        "runs_fingerprint": runs_fingerprint(factory),
    }
    nothing = (0.0,) * len(numbers)
    return Training(
        about=_with_fingerprints(about, factory),
        now=Position(numbers=numbers, direction=nothing, square=nothing),
    )


def learn(
    factory: Factory,
    so_far: Training,
    generations: int = GENERATIONS,
    judging_weeks: Iterable[int] = JUDGING_WEEKS,
    cores: int = HALF_OF_THE_CORES,
) -> Iterator[Training]:
    """Goes on until there are this many generations, and gives the whole training after each one:
    it can be saved and stopped at any of them."""
    with training(factory) as runs:  # from here on, no test week can be made
        judging = Runs(factory, "tuning").started(judging_weeks)
        while len(so_far.generations) <= generations:
            began = time.perf_counter()
            now, number = so_far.now, len(so_far.generations)
            if number:  # the first has learned nothing yet
                now = _after_a_step(so_far, _lesson(so_far, number, runs), cores)
            judged = _judged(Network(now.numbers), judging, cores, began)
            so_far = Training(
                about=so_far.about, now=now, generations=(*so_far.generations, judged)
            )
            yield so_far


class _Lesson(NamedTuple):
    """What a generation tries, drawn before it plays: for each pair a change and its weeks."""

    changes: list[list[float]]
    weeks: list[list[Simulation]]


def _lesson(training: Training, number: int, runs: Runs) -> _Lesson:
    """All the luck of a generation comes from its number, not from what was drawn before. So a
    training that was stopped goes on exactly as if it had not been."""
    about = training.about
    luck = random.Random(f"network {about['seed']} from {about['started_from']}, {number}")
    lesson = _Lesson([], [])
    for _ in range(PAIRS):
        lesson.changes.append([luck.gauss(0, 1) for _ in training.now.numbers])
        lesson.weeks.append(runs.started(luck.randrange(10**9) for _ in range(runs_for(WEEKS))))
    return lesson


def _after_a_step(so_far: Training, lesson: _Lesson, cores: int) -> Position:
    number, now, changes = len(so_far.generations), so_far.now, lesson.changes
    games: list[tuple[Simulation, Network]] = []
    for change, weeks in zip(changes, lesson.weeks, strict=True):
        for size in (CHANGE, -CHANGE):
            numbers = [old + size * new for old, new in zip(now.numbers, change, strict=True)]
            games += [(week, Network(numbers)) for week in weeks]

    worth = [aim(week) for week in play_games(games, cores)]
    copies = [statistics.fmean(weeks) for weeks in batched(worth, runs_for(WEEKS))]
    gains = _by_place([added - subtracted for added, subtracted in batched(copies, 2)])
    # So that a step is as large whatever the number of pairs.
    typical = math.sqrt(statistics.fmean(gain**2 for gain in gains)) or 1.0
    helped = [
        math.sumprod(gains, of_one_number) / typical / PAIRS
        for of_one_number in zip(*changes, strict=True)
    ]

    direction = [0.9 * old + 0.1 * new for old, new in zip(now.direction, helped, strict=True)]
    square = [0.99 * old + 0.01 * new**2 for old, new in zip(now.square, helped, strict=True)]
    # The memory began with zeros. This makes up for them as long as they still count.
    fill, fill_square = 1 / (1 - 0.9**number), 1 / (1 - 0.99**number)
    steps = [
        STEP * fill * mean / (math.sqrt(fill_square * mean_square) + 1e-8)
        for mean, mean_square in zip(direction, square, strict=True)
    ]
    # Four decimals are enough. They are also what plays, so the file holds exactly what is judged.
    moved = [round(old + step, 4) for old, step in zip(now.numbers, steps, strict=True)]
    return Position(numbers=tuple(moved), direction=tuple(direction), square=tuple(square))


def _by_place(gains: Sequence[float]) -> list[float]:
    """1 for the smallest difference that a change made, 2 for the next one and so on, and below 0
    if it did harm. Equal ones share their place. Counted in dollars, a few pairs would decide
    alone: a copy that converts machines all the time can lose $588,000 a week."""
    sizes = sorted(map(abs, gains))
    places = [(bisect_left(sizes, abs(gain)) + bisect(sizes, abs(gain)) + 1) / 2 for gain in gains]
    return [
        place if gain > 0 else -place if gain < 0 else 0.0
        for place, gain in zip(places, gains, strict=True)
    ]


def _judged(network: Network, weeks: Sequence[Simulation], cores: int, began: float) -> Generation:
    """Always on the same weeks, so that the generations can be compared."""
    played = average(play_games([(week, network) for week in weeks], cores))
    return Generation(
        profit=aim(played),
        score=played.score,
        on_time=played.on_time,
        hours_in_factory=played.hours_in_factory,
        colour_changes=played.colour_changes,
        seconds=round(time.perf_counter() - began, 1),
        numbers=tuple(network.numbers),
    )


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
