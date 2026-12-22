"""Who can do what and how long it takes (D-009, D-010). The only place speed is applied."""

import math
from collections.abc import Iterable
from dataclasses import dataclass
from fractions import Fraction
from typing import Protocol

from bikefactory.factory import Factory


class Line(Protocol):
    """What raw_load needs from an order; frozen models fit."""

    @property
    def model(self) -> str: ...

    @property
    def quantity(self) -> int: ...


@dataclass(frozen=True)
class RawLoad:
    """Worker-minutes a day's orders need, against what the workers have."""

    by_step: tuple[tuple[str, int], ...]  # (step, needed), in production order
    by_shift: tuple[tuple[str, int, int], ...]  # (shift, workers, minutes each)

    @property
    def needed(self) -> int:
        return sum(minutes for _, minutes in self.by_step)

    @property
    def available(self) -> int:
        return sum(workers * minutes for _, workers, minutes in self.by_shift)

    def __str__(self) -> str:
        steps = ", ".join(f"{step} {minutes}" for step, minutes in self.by_step)
        shifts = ", ".join(f"{name} {n} x {minutes}" for name, n, minutes in self.by_shift)
        return (
            f"needed {self.needed} worker-minutes ({steps}) vs "
            f"{self.available} available ({shifts})"
        )


class DurationError(ValueError):
    """An unknown name, a bike that skips the step, or a worker who cannot do it."""


def _check_known(kind: str, name: str, known: Iterable[str]) -> None:
    if name not in known:
        raise DurationError(f"unknown {kind} '{name}'")


def effective_duration(
    factory: Factory, model: str, step: str, worker: str, quantity: int = 1
) -> int:
    """Whole minutes for `worker` to do `step` on `quantity` bikes of `model`.

    The time for one bike is ceil(base / speed) (D-009), then multiplied by the
    quantity (D-010): round first, then multiply.
    """
    _check_known("model", model, factory.models)
    _check_known("step", step, factory.steps)
    _check_known("worker", worker, factory.workers)
    if step not in factory.models[model].minutes:
        raise DurationError(f"model '{model}' skips step '{step}'")
    if step not in factory.workers[worker].speed:
        raise DurationError(f"worker '{worker}' cannot do step '{step}'")
    # The speed's decimal text, not its binary float: 21 / 0.7 must be 30, not 30.000...04.
    speed = Fraction(str(factory.workers[worker].speed[step]))
    return quantity * math.ceil(factory.models[model].minutes[step] / speed)


def eligible_workers(factory: Factory, step: str) -> tuple[str, ...]:
    """The workers who can do `step`, in file order."""
    _check_known("step", step, factory.steps)
    return tuple(name for name, worker in factory.workers.items() if step in worker.speed)


def raw_load(factory: Factory, orders: Iterable[Line]) -> RawLoad:
    """A day's load before any scheduling.

    needed = sum of quantity x BASE minutes over the steps of each bike: no speeds, because
    no worker is assigned yet. available = each worker for the length of their own shift.
    """
    needed = dict.fromkeys(factory.steps, 0)
    for order in orders:
        _check_known("model", order.model, factory.models)
        for step, minutes in factory.models[order.model].minutes.items():
            needed[step] += order.quantity * minutes
    present = [worker.shift for worker in factory.workers.values()]
    by_shift = [(name, present.count(name), s.minutes) for name, s in factory.shifts.items()]
    return RawLoad(tuple(needed.items()), tuple(by_shift))
