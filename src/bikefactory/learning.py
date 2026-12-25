"""The neural network learns from nothing, only by running the factory (D-018, D-033).

Nobody tells it which choice was good. In each generation it tries 60 small random changes of its
numbers. One copy of the network adds a change, another one subtracts it, and both play the same
weeks. If the first did better, the change helps; if the second did, its opposite helps. Then the
network takes one small step towards everything that helped. This is known as evolution strategies.

First it learns for the points only: the main training. Then a second, short one teaches it to save
paint when asked. It works the same way, but only 16 numbers move, the slider is at 1, and each
colour change costs a part of a point. At 0 the slider makes those numbers count for nothing, so
the network plays as the main training left it.

Three kinds of weeks, never the same ones: it learns on training weeks, picks the best generation
on the tuning weeks that also judge the genetic algorithm, and is compared on tuning weeks 2601 to
2900, or 4301 to 4600 for the slider. The test weeks are out of reach in here.
"""

import json
import math
import random
import statistics
import time
from collections.abc import Iterable, Iterator, Mapping, Sequence
from itertools import batched
from pathlib import Path
from typing import Any

import bikefactory_core
from pydantic import model_validator

from bikefactory.factory import DataError, Factory, _load, _Record
from bikefactory.genetic import JUDGING_WEEKS
from bikefactory.rules import (
    Method,
    Network,
    _fingerprint,
    _with_fingerprints,
    has_more_choices,
    new_network,
)
from bikefactory.runs import Runs, training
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
WEEKS = 3  # that both copies of a pair play, new ones for each pair
CHANGE = 0.05  # how large the change of a number typically is
STEP = 0.02  # how far a number moves in one generation, at most or nearly

# The second step, for saving paint.
PAINT_GENERATIONS = 80
POINTS_PER_COLOUR_CHANGE = 0.05  # what one costs a week, with the slider at 1 (D-033)

_FOR_PAINT = range(*bikefactory_core.network_numbers_for_saving_paint())

# The networks that `course` keeps, by generation: more at the start, where most is learned.
MOMENTS = (0, 1, 2, 5, 10, 15, 20, 30, 50, 100)

# What the main training raises (D-027), as the training room calls it. If the network learns for
# something else one day, only this and `aim` change.
AIM = {"name": "score", "unit": "points", "decimals": 1}

NOTHING = "nothing"  # where a training starts: random numbers
UNSEEN_WEEKS = range(2601, 2901)  # tuning weeks that nobody learned from or was picked on
SLIDER_WEEKS = range(4301, 4601)  # others, to see what the slider for saving paint does


class Generation(_Record):
    """The network after a generation, and how it plays the judging weeks."""

    score: float
    on_time: float  # share of the accepted orders
    hours_in_factory: float
    colour_changes: float
    refused: float = 0  # orders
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
    def _not_from_an_earlier_version(cls, data: Any) -> Any:
        """One sentence instead of two mistakes per generation."""
        about = data.get("about") if isinstance(data, dict) else None
        if isinstance(about, dict) and "points_per_hour" in about:
            raise ValueError(
                "this training is from an earlier version of the program, when the network had two "
                "priorities to learn. It can't be shown or continued: move the file away and train "
                "again, or give another file with --training FILE"
            )
        return data

    @property
    def price(self) -> float:
        """Points that a colour change costs: 0 in the main training."""
        return float(self.about.get("points_per_colour_change", 0))

    def worth(self, week: Summary | Generation) -> float:
        """What this training raises."""
        return aim(week) - self.price * week.colour_changes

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
        worth = [self.worth(generation) for generation in self.generations]
        return worth.index(max(worth))

    @property
    def best_network(self) -> Network:
        return Network(self.generations[self.best].numbers)

    @property
    def note(self) -> dict[str, str | int | float]:
        """How its best network was made, for whoever reads the file of that network."""
        what = "points_per_colour_change" if self.price else "started_from"
        return {"seed": self.about["seed"], "generation": self.best, what: self.about[what]}


def aim(week: Summary | Generation) -> float:
    """What the main training raises, of anybody who played."""
    return week.score


def begin(factory: Factory, seed: int, start: Network | None = None) -> Training:
    """A new training, from random numbers, or from a network that learned something before. What
    that one knew about saving paint is forgotten: it would not fit the other numbers any more."""
    if start and has_more_choices(start) != factory.has_more_choices:
        knows, here = (
            ("learned to refuse orders and convert machines", "it can do neither")
            if has_more_choices(start)
            else ("never learned to refuse orders or convert machines", "it has to decide that")
        )
        raise DataError(
            f"The network to start from {knows}, but in this factory {here}. The facts that it "
            "knows don't fit, so it can't go on learning here. Train a new one from nothing: "
            "without --start-from"
        )
    return _begun(factory, seed, start, {})


def begin_saving_paint(factory: Factory, seed: int, network: Network) -> Training:
    """The second step, for any trained network. If it took this step before, it begins again."""
    return _begun(factory, seed, network, {"points_per_colour_change": POINTS_PER_COLOUR_CHANGE})


def _begun(
    factory: Factory, seed: int, start: Network | None, price: Mapping[str, float]
) -> Training:
    numbers = tuple(
        0.0 if place in _FOR_PAINT else number
        for place, number in enumerate(
            (start or new_network(seed, factory.has_more_choices)).numbers
        )
    )
    about: dict[str, str | int | float] = {
        "seed": seed,
        "started_from": f"network {_fingerprint(json.dumps(numbers))}" if start else NOTHING,
        **price,
        "pairs": PAIRS,
        "weeks_a_pair": WEEKS,
        "size_of_a_change": CHANGE,
        "size_of_a_step": STEP,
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
            now = _after_a_step(so_far, runs, cores) if so_far.generations else so_far.now
            judged = _judged(_player(so_far, now.numbers), judging, cores, began)
            so_far = Training(
                about=so_far.about, now=now, generations=(*so_far.generations, judged)
            )
            yield so_far


def _player(training: Training, numbers: Sequence[float]) -> Network:
    """The network as it plays in this training: with the slider at 1 if it learns to save paint."""
    return Network(numbers, save_paint=1 if training.price else 0)


def _after_a_step(so_far: Training, runs: Runs, cores: int) -> Position:
    """All the luck of a generation comes from its number, not from what was drawn before. So a
    training that was stopped goes on exactly as if it had not been."""
    number, now = len(so_far.generations), so_far.now
    about = so_far.about
    luck = random.Random(f"network {about['seed']} from {about['started_from']}, {number}")
    # The main training moves all the others: no game there says anything about saving paint.
    learns = [(place in _FOR_PAINT) == bool(so_far.price) for place in range(len(now.numbers))]
    changes = []
    games: list[tuple[Simulation, Network]] = []
    for _ in range(PAIRS):
        change = [luck.gauss(0, 1) if it_learns else 0.0 for it_learns in learns]
        weeks = runs.started(luck.randrange(10**9) for _ in range(WEEKS))
        for size in (CHANGE, -CHANGE):
            numbers = [old + size * new for old, new in zip(now.numbers, change, strict=True)]
            games += [(week, _player(so_far, numbers)) for week in weeks]
        changes.append(change)

    worth = [so_far.worth(week) for week in play_games(games, cores)]
    copies = [statistics.fmean(weeks) for weeks in batched(worth, WEEKS)]
    gains = [added - subtracted for added, subtracted in batched(copies, 2)]
    # Only which changes helped more than others counts, not by how many points.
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
    moved = [
        round(old + step, 4) if it_learns else old
        for old, step, it_learns in zip(now.numbers, steps, learns, strict=True)
    ]
    return Position(numbers=tuple(moved), direction=tuple(direction), square=tuple(square))


def _judged(network: Network, weeks: Sequence[Simulation], cores: int, began: float) -> Generation:
    """Always on the same weeks, so that the generations can be compared."""
    played = average(play_games([(week, network) for week in weeks], cores))
    return Generation(
        score=played.score,
        on_time=played.on_time,
        hours_in_factory=played.hours_in_factory,
        colour_changes=played.colour_changes,
        refused=played.refused,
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


def play_slider_weeks(
    factory: Factory, network: Network, cores: int = HALF_OF_THE_CORES
) -> dict[float, list[Summary]]:
    """How the network plays the same weeks, that no training used, with the slider for saving
    paint at 0, in the middle, and at 1."""
    weeks = Runs(factory, "tuning").started(SLIDER_WEEKS)
    sliders = (0.0, 0.5, 1.0)
    networks = [Network(network.numbers, save_paint=slider) for slider in sliders]
    return dict(zip(sliders, play_many(weeks, networks, cores), strict=True))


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
