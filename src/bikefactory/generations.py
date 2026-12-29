"""Plays the generations of a training on this computer.

What they play and what is learned from it is decided in rust/src/training.rs, and what stands in
the file in rust/src/training_file.rs. A web page uses both too. Here is only what a terminal adds:
the cores, the clock, and the lock on the test runs.
"""

import threading
import time
from collections.abc import Callable, Iterable, Iterator, Mapping
from concurrent.futures import Future
from contextlib import contextmanager
from functools import partial
from typing import Any, NamedTuple

import bikefactory_core

from bikefactory.factory import DataError, Factory
from bikefactory.runs import training


class Played(NamedTuple):
    """A generation that is over."""

    now: Mapping[str, Any]  # where the training stands: all it needs to go on
    judged: Mapping[str, Any]  # as it stands in the file, but for the seconds
    seconds: float


@contextmanager
def refusals_are_explained() -> Iterator[None]:
    """What Rust refuses becomes the error that a terminal shows as a sentence."""
    try:
        yield
    except ValueError as problem:
        raise DataError(str(problem)) from problem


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
        file: bikefactory_core._TrainingFile = {"about": dict(about), "now": dict(start)}
        with refusals_are_explained():
            here = factory.model_dump(mode="json")
            going_on = bikefactory_core.Training(here, list(judging_weeks), file, learned)
        while True:
            began, judged = time.perf_counter(), None
            while judged is None:  # a lesson, then the judging weeks
                judged = going_on.go_on(_still_listening(partial(going_on.play, cores)))
            yield Played(going_on.now(), judged, round(time.perf_counter() - began, 1))


def _still_listening[T](work: Callable[[], T]) -> T:
    """`work()`, on a thread of its own. Python hears Ctrl+C only between two of its own steps, and
    playing is one step in Rust that can last minutes. This one waits, and can be stopped."""
    done: Future[T] = Future()

    def run() -> None:
        try:
            done.set_result(work())
        except BaseException as problem:  # also a panic of Rust: it belongs to whoever waits
            done.set_exception(problem)

    threading.Thread(target=run, daemon=True).start()  # daemon: it ends with the program
    return done.result()


def check_seed(seed: int) -> None:
    if not 0 <= seed < 2**53:  # JavaScript can't tell larger ones apart
        raise DataError(f"a seed is a whole number from 0 to {2**53 - 1}, not {seed}")
