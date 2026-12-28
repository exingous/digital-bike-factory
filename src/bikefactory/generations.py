"""Plays the generations of a training on this computer.

What they play and what is learned from it is decided in rust/src/training.rs, which a web page
uses too. Here is only what a terminal adds: the cores, the clock, and the lock on the test runs.
"""

import time
from collections.abc import Iterable, Iterator, Mapping
from typing import Any, NamedTuple

import bikefactory_core

from bikefactory.factory import DataError, Factory
from bikefactory.runs import luck_for_rust, training
from bikefactory.simulator import factory_for_rust


class Played(NamedTuple):
    """A generation that is over."""

    now: Mapping[str, Any]  # where the training stands: all it needs to go on
    judged: Mapping[str, Any]  # its averages on the judging weeks, and the `numbers` that played
    seconds: float


def play_generations(
    factory: Factory,
    about: Mapping[str, str | int | float],
    start: Mapping[str, Any],
    learned: int,
    judging_weeks: Iterable[int],
    cores: int,
) -> Iterator[Played]:
    """Goes on without end after the `learned` generations that are over, from where the training
    stands at the start. Whoever stops asking stops it."""
    with training(factory):  # from here on, no test week can be made
        numbers = factory_for_rust(factory), luck_for_rust(factory)
        file: bikefactory_core._TrainingFile = {"about": dict(about), "now": dict(start)}
        try:
            going_on = bikefactory_core.Training(*numbers, list(judging_weeks), file, learned)
        except ValueError as problem:
            raise DataError(str(problem)) from problem
        while True:
            began, judged = time.perf_counter(), None
            while judged is None:  # a lesson, then the judging weeks
                judged = going_on.go_on(going_on.play(cores))
            yield Played(going_on.now(), judged, round(time.perf_counter() - began, 1))


def check_seed(seed: int) -> None:
    if not 0 <= seed < 2**53:  # JavaScript can't tell larger ones apart
        raise DataError(f"a seed is a whole number from 0 to {2**53 - 1}, not {seed}")
